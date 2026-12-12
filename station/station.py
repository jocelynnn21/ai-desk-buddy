"""Offline single-user posture station. All durations are seconds."""
import secrets, base64
import argparse, os, time, json, threading, signal, uuid, re, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue import SimpleQueue
import cv2
if __package__:
    from .phone import PhoneTracker
    from .fishing import Fishing
    from .music import TempoTracker
else:
    from phone import PhoneTracker
    from fishing import Fishing
    from music import TempoTracker
import numpy as np
try:
    from .presence import PersonDetector, PresencePose, close_to_empty, foreground, scene_features
except ImportError:
    from presence import PersonDetector, PresencePose, close_to_empty, foreground, scene_features

ROOT=Path(__file__).resolve().parent
KEYS=('UP','DOWN','OTHER','UNCLEAR','NO_FACE','CALIBRATE','OFFLINE')
def clock():
    return time.clock_gettime(time.CLOCK_BOOTTIME) if hasattr(time,'CLOCK_BOOTTIME') else time.monotonic()

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(obj,f,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    if os.name=='posix':
        fd=os.open(path.parent,os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)

class Ledger:
    def __init__(self,path,now):
        self.path=path
        self.data=json.loads(path.read_text()) if path.exists() else dict.fromkeys(KEYS,0.)
        self.focus=None
        for key in ('FOCUS','PHONE','AWAY','DISTRACTED'):
            self.data.setdefault(key,0.)
        self.last=now
        self.state='OFFLINE'
        self.reason=None
        self.data['OFFLINE']+=max(0,now-self.data.get('uptime',0))
        self.data['uptime']=now

    def tick(self,t,state,reason=None,focus=None):
        dt=max(0,t-self.last)
        if dt<=2 and self.focus in ('FOCUS','PHONE','AWAY','DISTRACTED'):
            self.data[self.focus]+=dt
        self.focus=focus
        self.data[self.state if dt<=2 else 'OFFLINE']+=dt
        if dt<=2 and self.reason and self.state in ('UNCLEAR','OTHER','NO_FACE'):
            breakdown=self.data.setdefault('reason_seconds',{})
            breakdown[self.reason]=breakdown.get(self.reason,0.)+dt
        if dt<=2 and self.reason and self.reason.startswith('estimated_') and self.state in ('UP','DOWN'):
            estimates=self.data.setdefault('estimated_seconds',{})
            estimates[self.state]=estimates.get(self.state,0.)+dt
        self.last,self.state=t,state
        self.reason=reason
        self.data['uptime']=t

class Camera:
    """Reads USB video on its own thread. A slow or stuck camera can no longer
    stop serial frames, voice commands or the web panel. Before this, one
    blocked read longer than 5 s made the OLED show Waiting for Pi."""
    def __init__(self,index,v4l2):
        self.cond=threading.Condition()
        self.frame=None
        self.seq=self.used=0
        self.started=self.at=clock()
        self.failed=self.closing=False
        self.thread=threading.Thread(target=self.run,args=(index,v4l2),daemon=True)
        self.thread.start()

    def run(self,index,v4l2):
        cap=None
        try:
            cap=cv2.VideoCapture(index,cv2.CAP_V4L2) if v4l2 else cv2.VideoCapture(index)
            if v4l2:
                # Compressed frames leave USB bandwidth for the camera microphone.
                cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*'MJPG'))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
            cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
            while not self.closing:
                ok,frame=cap.read()
                if not ok:
                    break
                with self.cond:
                    self.frame,self.at=frame,clock()
                    self.seq+=1
                    self.cond.notify_all()
        except cv2.error as exc:
            print('Camera error:',exc,flush=True)
        finally:
            if cap is not None:
                cap.release()
            with self.cond:
                self.failed=True
                self.cond.notify_all()

    def read(self,timeout):
        with self.cond:
            self.cond.wait_for(lambda:self.failed or self.seq!=self.used,timeout)
            if self.failed or self.frame is None or clock()-self.at>.6:
                return False,None
            self.used=self.seq
            return True,self.frame

    def dead(self,now):
        # Opening can take a few seconds. A camera with no frame for 6 s is reset.
        return self.failed or now-self.at>6

    def release(self,wait=True):
        # A healthy camera closes in well under 0.5 s, freeing the device for
        # the next open. A stuck one is left to finish on its own thread.
        self.closing=True
        if wait and not self.failed and clock()-self.at<1:
            self.thread.join(.5)

def features(row):
    # Rotate into eye-line coordinates to tolerate camera roll.
    a,b,n,l,r=np.asarray(row[4:14],float).reshape(5,2)
    d=b-a
    w=np.linalg.norm(d)
    if w<15: return None
    u=d/w
    v=np.array([-u[1],u[0]])
    nose=n-(a+b)/2
    mouth=(l+r-a-b)/2
    if mouth@v < .25*w: return None
    x=np.array([nose@v/w,mouth@v/w,nose@u/w])
    # A very large eye-to-mouth ratio often means the detector estimated
    # tightly clustered eyes on a strongly occluded or overexposed face.
    return x if np.isfinite(x).all() and x[1]<=2.5 else None

def face_fits_frame(row,width,height):
    x,y,w,h=row[:4]
    if w<=0 or h<=0:
        return False
    points=np.asarray(row[4:14]).reshape(5,2)
    # The detector box may extend beyond the image even when every landmark
    # used by the calibrated pose calculation remains visible.
    return (np.all((points[:,0]>=3)&(points[:,0]<width-3)) and
            np.all((points[:,1]>=3)&(points[:,1]<height-3)))

def reference_rows(refs,key):
    return np.asarray(refs.get(key,[]),dtype=float).reshape(-1,3)

def assess(x,refs):
    if x is None:
        return 'UNCLEAR','poor_landmarks'
    up,down=(reference_rows(refs,k) for k in ('UP','DOWN'))
    if not len(up) or not len(down):
        return 'UNCLEAR','missing_reference'
    # Select each comparison by vertical geometry. Yaw can veto a
    # classification, but cannot turn a glance sideways into looking down.
    a,b=(rows[np.linalg.norm(rows[:,:2]-x[:2],axis=1).argmin()] for rows in (up,down))
    axis=(b-a)[:2]
    span=np.linalg.norm(axis)
    if span<.055:
        return 'UNCLEAR','overlapping_reference'
    if min(abs(x[2]-a[2]),abs(x[2]-b[2]))>.38:
        return 'OTHER','side_angle'
    p=(x[:2]-a[:2])@axis/span**2
    if min(np.linalg.norm((x-y)[:2]) for y in (a,b))>max(.16,.8*span):
        return 'OTHER','outside_reference'
    if .38<=p<=.62:
        return 'UNCLEAR','between_zones'
    label,rows=('UP',up) if p<.38 else ('DOWN',down)
    if not np.any((abs(rows[:,2]-x[2])<=.38) &
                  (np.linalg.norm(rows[:,:2]-x[:2],axis=1)<=max(.16,.8*span))):
        return 'OTHER','side_angle'
    return label,None

def classify(x,refs):
    return assess(x,refs)[0]

def add_pose_reference(refs,label,samples):
    center=np.median(samples,axis=0)
    spread=np.median(np.linalg.norm(samples-center,axis=1))
    opposite=reference_rows(refs,'DOWN' if label=='UP' else 'UP')
    if spread>=.09:
        return 'retry'
    if len(opposite) and np.min(np.linalg.norm(opposite[:,:2]-center[:2],axis=1))<max(.075,2*spread):
        return 'overlap'
    current=reference_rows(refs,label)
    # Replace a close sample instead of spending a slot on a duplicate.
    if len(current):
        distances=np.linalg.norm(current-center,axis=1)
        if distances.min()<.035:
            current=np.delete(current,distances.argmin(),axis=0)
    refs[label]=np.vstack((current,center))[-4:].tolist()
    return 'saved '+label

class Stable:
    def __init__(self): self.label,self.start=None,0
    def update(self,label,t):
        if label!=self.label or t-getattr(self,'last',t)>2:
            self.label,self.start=label,t
        self.last=t
        if label in ('UP','DOWN') and t-self.start<.45: return 'UNCLEAR'
        return label

class TolerantPose:
    def __init__(self):
        self.last_label=None
        self.last_seen=0.

    def remember(self,label,t):
        self.last_label=label
        self.last_seen=t

    def recent(self,t):
        return self.last_label if t-self.last_seen<=1.2 else None

    def resolve(self,label,reason,x,refs,t):
        if label in ('NO_FACE','OFFLINE','PAUSED','CALIBRATE') or reason in (
                'missing_reference','overlapping_reference','multiple_faces'):
            self.last_label=None
            return label,reason
        if label in ('UP','DOWN'):
            return label,reason
        previous=self.recent(t)
        if x is None:
            if previous and reason in ('clipped_face','poor_landmarks'):
                return previous,'estimated_hold'
            return label,reason
        up,down=(reference_rows(refs,k) for k in ('UP','DOWN'))
        if not len(up) or not len(down):
            return label,reason
        up_distance,down_distance=(
            np.min(np.linalg.norm(rows[:,:2]-x[:2],axis=1)) for rows in (up,down))
        gap=abs(up_distance-down_distance)
        if previous and gap<.18*max(.075,up_distance+down_distance):
            return previous,'estimated_hold'
        if gap<1e-8:
            return label,reason
        return ('UP' if up_distance<down_distance else 'DOWN'),'estimated_nearest'

def outline(frame):
    gray=cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(128,96),interpolation=cv2.INTER_AREA)
    gray=cv2.GaussianBlur(gray,(5,5),0)
    parts=[]
    for dx,dy in ((1,0),(0,1)):
        edges=np.abs(cv2.Sobel(gray,cv2.CV_32F,dx,dy))
        parts.append(np.sqrt(cv2.resize(edges,(12,10),interpolation=cv2.INTER_AREA)[:8]))
    v=np.asarray(parts).flatten()
    return v/max(float(np.linalg.norm(v)),1e-6)

def fit_outline(groups):
    if min(map(len,groups))<5:return None
    centers=np.array([np.median(g,axis=0) for g in groups])
    noise=max(np.percentile(np.linalg.norm(g-c,axis=1),80) for g,c in zip(groups,centers))
    if np.linalg.norm(centers[0]-centers[1])<max(.065,2.2*noise):return None
    return centers.round(5).tolist()

def estimate_pose(label,reason,source,x,refs,shapes,frame):
    # Reliable face geometry has priority, including evidence that the person
    # is turned sideways or between the calibrated poses.
    if source=='face' and reason not in ('missing_reference','clipped_face','poor_landmarks'):
        return label,reason,None
    if source=='foreground':
        return 'UNCLEAR','presence_only',None
    if not shapes:
        return 'UNCLEAR',('body_only' if source=='body' else reason or 'need_outline'),None
    centers=np.asarray(shapes)
    v=outline(frame)
    u,d=(float(np.linalg.norm(v-c)) for c in centers)
    distances=[u,d]
    span=float(np.linalg.norm(centers[0]-centers[1]))
    if min(u,d) > max(.045,.75*span):
        return 'OTHER','outside_outline',distances
    if abs(u-d) < max(.025,.22*span):
        return 'UNCLEAR','ambiguous_outline',distances
    return ('UP' if u<d else 'DOWN'),'estimated_outline',distances

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--camera',type=int,default=0)
    ap.add_argument('--serial',default='')
    ap.add_argument('--web',type=int,default=8765)
    ap.add_argument('--lan',action='store_true')
    ap.add_argument('--open',action='store_true')
    args=ap.parse_args()
    cv2.setNumThreads(2)
    model=cv2.FaceDetectorYN.create(str(ROOT/'yunet.onnx'),'',(320,320),.78)
    boot=Path('/proc/sys/kernel/random/boot_id')
    ident=boot.read_text().strip() if boot.exists() else str(uuid.uuid4())
    origin=0 if boot.exists() else clock()
    folder=ROOT/'records'
    folder.mkdir(exist_ok=True)
    profile=folder/f'left-{args.camera}.json'
    refs=json.loads(profile.read_text()) if profile.exists() else {}
    empty_file=folder/f'empty-{args.camera}.json'
    empty_reference=np.asarray(json.loads(empty_file.read_text()),dtype=np.float32) if empty_file.exists() else None
    try:
        person_detector=PersonDetector(ROOT/'person_model')
    except (AttributeError,cv2.error) as exc:
        print(f'Person detector unavailable: {exc}',flush=True)
        person_detector=None
    ledger=Ledger(folder/f'boot-{ident}.json',clock()-origin)
    commands=SimpleQueue()
    settings=folder/'display.json'
    mode=json.loads(settings.read_text())['mode'] if settings.exists() else 'STATS'
    counting_settings=folder/'counting.json'
    counting=json.loads(counting_settings.read_text()) if counting_settings.exists() else {}
    tolerant=counting.get('tolerant',True)
    if __package__: from .stars import Stars
    else: from stars import Stars
    shape_file=folder/f'outline-{args.camera}.json'
    shapes=json.loads(shape_file.read_text()) if shape_file.exists() else []
    training=reaction=None
    aquarium=folder/'aquarium.json'
    collection=json.loads(aquarium.read_text()) if aquarium.exists() else [0,0,0]
    saved_catches=sum(collection)
    game=None
    voice_game=False
    tempo=TempoTracker()
    music=False
    probe_until=interactive_send_at=0
    music_ack_at=fish_ack_at=None
    paused=counting.get('paused',False)
    auth=None
    if args.lan:
        key=folder/'wifi-key'
        if not key.exists():
            with os.fdopen(os.open(key,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as f:
                f.write(secrets.token_urlsafe(12)+'\n')
        password=key.read_text().strip()
        if len(password)<8: raise ValueError('Invalid wifi-key')
        auth=b'Basic '+base64.b64encode(('buddy:'+password).encode())
        print('Wi-Fi login: buddy. Password file:',key,flush=True)
    stop=threading.Event()
    if __package__: from .voice import Listener
    else: from voice import Listener
    mic=Listener(stop,commands)
    wall_offset=None
    status=b'{}'
    jpeg=b''
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def send(self,kind,body):
            self.send_response(200)
            self.send_header('Content-Type',kind)
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def allowed(self):
            if auth is None or secrets.compare_digest(self.headers.get('Authorization','').encode(),auth):
                return True
            self.send_response(401)
            self.send_header('WWW-Authenticate','Basic realm="Desk Buddy"')
            self.end_headers()
            return False
        def do_GET(self):
            if not self.allowed(): return
            path=self.path.split('?')[0]
            if path=='/': self.send('text/html; charset=utf-8',(ROOT/'index.html').read_bytes())
            elif path=='/history':
                history=[]
                for path in sorted(folder.glob('boot-*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:30]:
                    try:
                        history.append(dict(json.loads(path.read_text()),updated=time.strftime('%Y-%m-%d %H:%M',time.localtime(path.stat().st_mtime))))
                    except (OSError,ValueError): pass
                self.send('application/json',json.dumps(history).encode())
            elif path=='/status': self.send('application/json',status)
            elif path=='/view' and jpeg: self.send('image/jpeg',jpeg)
            else: self.send_error(404)
        def do_POST(self):
            if not self.allowed(): return
            if self.headers.get('X-Buddy')!='1' or self.path not in ('/SYNC','/MIC_ON','/MIC_OFF','/GUIDE','/HEART','/WINK','/SMILE','/PLAY','/FISH','/MUSIC','/HOME','/REEL','/AIM','/END','/PING','/UP','/DOWN','/RESET_POSES','/EMPTY_SEAT','/PAUSE','/RESUME','/TOLERANT','/STRICT','/STATS','/CLOCK','/EYES','/DARK'):
                return self.send_error(403)
            if self.path=='/AIM':
                value=self.headers.get('X-Hook','')
                if not value.isascii() or not value.isdigit() or len(value)>3 or int(value)>127:
                    return self.send_error(400)
                commands.put('AIM_'+value)
            elif self.path=='/SYNC':
                value=self.headers.get('X-Clock','')
                if not value.isdigit() or len(value)>5 or int(value)>=86400:return self.send_error(400)
                commands.put('SYNC_'+value)
            else:commands.put(self.path[1:])
            self.send('text/plain',b'ok')
    server=ThreadingHTTPServer(('0.0.0.0' if args.lan else '127.0.0.1',args.web),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{args.web}'
    print(url,flush=True)
    if args.open: webbrowser.open(url)
    signal.signal(signal.SIGTERM,lambda *_:stop.set())
    cap=link=target=None
    display=None
    display_at=0
    serial_pending=b''
    retry=serial_retry=write_at=send_at=preview_at=0
    persist_display=False
    note=''
    phone=PhoneTracker(ROOT)
    stable=Stable()
    tolerance=TolerantPose()
    presence_pose=PresencePose()
    empty_start=None
    empty_samples=[]
    last_frame_at=-10.
    body_until=body_check_at=0.
    foreground_since=None
    try:
        while not stop.is_set():
            t=clock()
            if game and not voice_game and t-game.ping>4:
                commands.put('EXPIRE_GAME')
            if (game or not paused) and cap is None and t>=retry:
                cap=Camera(args.camera,bool(game) and Path("/dev/video%d"%args.camera).exists())
            ok,frame=cap.read(.03 if game else .06) if cap is not None and commands.empty() else (False,None)
            face_limit=None
            x=None
            label='OFFLINE'
            reason=None
            source=None
            if not ok:
                jpeg=b''
                body_until=0.
                foreground_since=None
                if cap is not None and cap.dead(clock()):
                    cap.release(wait=False)
                    cap=None
                    retry=clock()+3
            elif game:
                jpeg=b""
            else:
                h,w=frame.shape[:2]
                scale=320/max(h,w)
                W,H=round(w*scale),round(h*scale)
                img=np.zeros((320,320,3),np.uint8)
                img[:H,:W]=cv2.resize(frame,(W,H))
                rows=model.detect(img)[1]
                label='NO_FACE' if rows is None else 'UNCLEAR'
                reason='no_face' if rows is None else 'multiple_faces'
                if rows is not None and len(rows)>0:
                    source='face'
                if person_detector and (empty_start is not None or not source) and t>=body_check_at:
                    if person_detector.present(img[:H,:W]):
                        body_until=clock()+1.8
                    body_check_at=clock()+.7
                if not source and clock()<body_until:
                    source='body' if tolerant else None
                scene=scene_features(img[:H,:W]) if empty_start is not None or empty_reference is not None else None
                if tolerant and not source and empty_reference is not None and foreground(empty_reference,scene):
                    if foreground_since is None:
                        foreground_since=t
                    if t-foreground_since>=.45:
                        source='foreground'
                else:
                    foreground_since=None
                matches_empty=tolerant and empty_reference is not None and close_to_empty(empty_reference,scene)
                if matches_empty and not (rows is not None and len(rows)>0) and t>=body_until:
                    label,reason,source='NO_FACE','empty_match',None
                    body_until=0.
                elif rows is not None and len(rows)==1:
                    row=rows[0]
                    i,j,w,h=map(int,row[:4])
                    face_limit=480*(row[1]+1.7*row[3])/H
                    if face_fits_frame(row,W,H):
                        x=features(row)
                        label,reason=assess(x,refs)
                    else:
                        reason='clipped_face'
                    cv2.rectangle(img,(i,j),(i+w,j+h),(70,230,150) if x is not None else (0,180,255),2)
                if t>=preview_at:
                    if phone.box and phone.last is not None and t-phone.last<=3:
                        x1,y1,x2,y2=phone.box
                        cv2.rectangle(img,(int(x1*W),int(y1*H)),(int(x2*W),int(y2*H)),(255,170,40),2)
                    jpeg=cv2.imencode('.jpg',img[:H,:W])[1].tobytes()
                    preview_at=t+.4
            t=clock()
            while not commands.empty():
                cmd=commands.get()
                if cmd=='EXPIRE_GAME':
                    if not game or voice_game or t-game.ping<=4:continue
                    cmd='END'
                if cmd.startswith('SYNC_'):
                    wall_offset=int(cmd[5:])-clock()
                    continue
                if cmd in ('MIC_ON','MIC_OFF'):
                    mic.enabled=cmd=='MIC_ON'
                    if music and not mic.enabled:
                        tempo.reset()
                    continue
                spoken=cmd.startswith('VOICE_')
                if spoken:
                    cmd=cmd[6:]
                    if not mic.enabled:continue
                    # Home always works, even during calibration, games and music.
                    if cmd not in ('HOME','END','DARK','MUSIC') and (training is not None or target or empty_start is not None):continue
                    if cmd=='REEL' and not isinstance(game,Fishing):continue
                    # Saying Fish again during fishing must not restart anything.
                    if (game or music) and cmd not in ('END','REEL','HOME','DARK','MUSIC'):continue
                    mic.last=cmd
                    if cmd=='END':cmd='HOME'
                    print(f'Voice {mic.last} -> {cmd}',flush=True)
                    send_at=0
                if cmd in ('HOME','DARK','MUSIC'):
                    training=target=empty_start=reaction=None
                    note=''
                    mic.busy=False
                    if link and (game or music) and hasattr(link,'reset_output_buffer'):
                        try:
                            link.reset_output_buffer()
                            link.write(b'\n')
                        except OSError:
                            pass
                if cmd=='REEL' or cmd.startswith('AIM_'):
                    if isinstance(game,Fishing):
                        if cmd=='REEL': game.reel(t)
                        else: game.aim(int(cmd[4:]),t)
                    continue
                if cmd=='PING':
                    if game: game.ping=t
                    continue
                if cmd in ('HEART','WINK','SMILE'):
                    if not game:
                        reaction=cmd[0]
                        mode='EYES'
                        save(settings,dict(mode=mode))
                        send_at=0
                    continue
                if cmd!='END' and training is not None:
                    training=None
                    note=''
                if cmd in ('PLAY','FISH'):
                    protocol='FISH1' if cmd=='FISH' else 'STAR1'
                    if (not game or game.protocol!=protocol) and target is None and empty_start is None:
                        probe_until=t+1.3
                        interactive_send_at=0
                        game=Fishing(t,collection) if cmd=='FISH' else Stars(t)
                        music=False
                        mic.music=None
                        tempo.reset()
                        voice_game=spoken
                        jpeg=b''
                        if cmd=='PLAY':
                            if cap is not None: cap.release()
                            cap=None
                            ok=False
                    continue
                if cmd=='MUSIC':
                    if target is None and empty_start is None and (not music or tempo.snapshot()['phase']=='result'):
                        if game:
                            game=None
                            voice_game=False
                        tempo.reset()
                        mic.music=tempo
                        music=True
                        probe_until=t+1.3
                        interactive_send_at=0
                    continue
                if game:
                    game=None
                    voice_game=False
                    if paused and cap is not None:
                        cap.release(wait=False)
                        cap=None
                        ok=False
                    send_at=0
                if music:
                    music=False
                    mic.music=None
                    tempo.reset()
                    send_at=0
                if cmd=='HOME':
                    target=empty_start=None
                    note=''
                    reaction=None
                    persist_display |= mode!='EYES'
                    mode='EYES'
                    send_at=0
                    continue
                if cmd=='END': continue
                if cmd=='GUIDE':
                    if paused:
                        note='Resume tracking before calibrating the side view.'
                    else:
                        target=empty_start=None
                        training=t
                        groups=[[],[]]
                    continue
                if cmd in ('TOLERANT','STRICT'):
                    tolerant=cmd=='TOLERANT'
                    save(counting_settings,dict(tolerant=tolerant,paused=paused))
                    stable=Stable()
                    tolerance=TolerantPose()
                    presence_pose=PresencePose()
                    continue
                if cmd=='EMPTY_SEAT':
                    paused=False
                    save(counting_settings,dict(tolerant=tolerant,paused=paused))
                    empty_start=t+5
                    empty_samples=[]
                    target=None
                    continue
                if cmd=='RESET_POSES':
                    refs={}
                    save(profile,refs)
                    shapes=[]
                    save(shape_file,shapes)
                    target=None
                    empty_start=None
                    label,reason='UNCLEAR','missing_reference'
                    note='reset'
                    continue
                if cmd in ('STATS','CLOCK','EYES','DARK'):
                    persist_display |= mode!=cmd
                    mode=cmd
                    send_at=0
                    continue
                if cmd in ('PAUSE','RESUME'):
                    paused=cmd=='PAUSE'
                    save(counting_settings,dict(tolerant=tolerant,paused=paused))
                    target=None
                    empty_start=None
                    if paused:
                        if cap is not None:
                            cap.release()
                            cap=None
                        jpeg=b''
                        body_until=0.
                        foreground_since=None
                        presence_pose=PresencePose()
                    note=''
                    continue
                paused=False
                save(counting_settings,dict(tolerant=tolerant,paused=paused))
                target=cmd
                empty_start=None
                start=t+3
                samples=[]
            if empty_start is not None:
                if ok:
                    label,reason='CALIBRATE',None
                note=f'EMPTY {max(0,int(empty_start+3-t)+1)} s'
                # The user confirms the seat is empty. A wall photo should
                # remain in this reference even if a model flags it.
                if ok and t>=empty_start and scene is not None:
                    empty_samples.append(scene)
                if t>=empty_start+3:
                    note='empty retry'
                    if len(empty_samples)>=5:
                        candidate=np.median(empty_samples,axis=0)
                        if np.mean([close_to_empty(candidate,item) for item in empty_samples])>=.8:
                            empty_reference=candidate
                            save(empty_file,empty_reference.round(2).tolist())
                            note='empty saved'
                    empty_start=None
            if target:
                if t>=start and x is not None: samples.append(x)
                note=f'{target}  {max(0,int(start+5-t)+1)} s   ({len(samples)})'
                if ok: label,reason='CALIBRATE',None
                if t>=start+5:
                    note='retry'
                    if len(samples)>=8:
                        note=add_pose_reference(refs,target,samples)
                        if note.startswith('saved '):
                            save(profile,refs)
                    target=None
            if training is not None:
                elapsed=t-training
                stage=int(elapsed>=8)
                local=elapsed-8*stage
                if ok and source and 3<=local<8:groups[stage].append(outline(frame))
                label,reason='CALIBRATE',None
                note=('Look at your screen' if not stage else 'Look down at your desk')+(' · Get ready ' if local<3 else ' · Hold still ')+str(max(0,int((3 if local<3 else 8)-local+.99)))+' s'
                if elapsed>=16:
                    candidate=fit_outline(groups)
                    if candidate:
                        shapes=candidate
                        save(shape_file,shapes)
                        note='Side view saved. Profile tracking is active.'
                    else:note='Could not distinguish the two poses. Adjust the camera and try again. Previous settings kept.'
                    training=None
            mic.busy=bool(training is not None or target or empty_start is not None)
            distances=None
            if game: game.step(frame if ok else None,t)
            if sum(collection)!=saved_catches:
                save(aquarium,collection)
                saved_catches=sum(collection)
            if paused or game: label,reason='PAUSED',None
            ledger.data.setdefault('PAUSED',0.)
            if tolerant and source and ok and label not in ('PAUSED','CALIBRATE') and reason!='multiple_faces':
                label,reason,distances=estimate_pose(label,reason,source,x,refs,shapes,frame)
            active=ok and label not in ('PAUSED','OFFLINE','CALIBRATE') and reason!='multiple_faces'
            present=bool(source) or t<body_until
            # Missing face alone cannot establish absence when the body model is unavailable.
            # A transient missing frame should not discard slow YOLO work.
            if ok: last_frame_at=t
            if not ok and not paused and not game and training is None and target is None and empty_start is None and t-last_frame_at<1:
                focus='UNKNOWN'
            else:
                focus=phone.update(t,frame,active,present,label,face_limit)
            if focus=='AWAY' and person_detector is None and phone.activity!='absent' and reason!='empty_match':
                focus='UNKNOWN'

            if active and tolerant and phone.activity and phone.last is not None and t-phone.last<=2.5:
                pose={'computer':'UP','reading_writing':'DOWN','looking_away':'OTHER'}.get(phone.activity)
                if label in ('UP','DOWN') and reason in (None,'estimated_outline'):
                    # Calibrated face/profile geometry takes priority over all trained behaviors.
                    pose=None
                if pose and (phone.model_face or (pose=='OTHER' and phone.model_person)):
                    label,reason=pose,'trained_behavior'
                elif phone.activity=='unknown' and label not in ('UP','DOWN','OTHER'):
                    label,reason='UNCLEAR','uncertain_behavior'
            if ok:
                filtered=stable.update(label,t)
                if filtered!=label:label,reason=filtered,'stabilizing'
            ledger.tick(t-origin,label,reason,focus)
            data=ledger.data
            if t>=write_at:
                save(ledger.path,data)
                write_at=t+10
            if args.serial and link is None and t>=serial_retry:
                try:
                    import serial
                    link=serial.Serial(args.serial,115200,timeout=0,write_timeout=.4)
                    display=None
                    serial_pending=b''
                    fish_ack_at=music_ack_at=None
                    probe_until=t+1.3
                    interactive_send_at=0
                except (ImportError,OSError): serial_retry=t+5
            if link:
                try:
                    if link.in_waiting:
                        serial_pending+=link.read(512)
                        while b'\n' in serial_pending:
                            line,_,serial_pending=serial_pending.partition(b'\n')
                            line=line.strip()
                            if line in (b'DISPLAY1,READY',b'DISPLAY1,INIT_FAILED'):
                                display=None
                                display_at=0
                                fish_ack_at=None
                                music_ack_at=None
                                probe_until=t+1.3
                                interactive_send_at=0
                                send_at=0
                            if line in (b'DISPLAY1,STATS',b'DISPLAY1,CLOCK',b'DISPLAY1,EYES',b'DISPLAY1,DARK',b'DISPLAY1,FISH',b'DISPLAY1,MUSIC',b'DISPLAY1,GAME'):
                                display=line.split(b',')[1].decode('ascii')
                                display_at=t
                                if display=='FISH':
                                    fish_ack_at=t
                                if display=='MUSIC':
                                    music_ack_at=t
                        if len(serial_pending)>128:
                            serial_pending=b''
                    if isinstance(game,Fishing):
                        if t>=interactive_send_at:
                            native=(fish_ack_at is not None and t-fish_ack_at<=3) or t<probe_until
                            link.write(game.display_packet(native,data))
                            interactive_send_at=t+(.08 if native else .4)
                    elif game:
                        link.write((game.protocol+','+','.join(map(str,game.state()))+chr(10)).encode())
                    elif music and t>=interactive_send_at:
                        heard=tempo.snapshot()
                        native=(music_ack_at is not None and t-music_ack_at<=3) or t<probe_until
                        if native:
                            progress=heard['remaining'] if heard['phase']=='recording' else (-1 if heard['phase']=='analyzing' else 0)
                            link.write(('MUSIC1,%d,%d,%d,%d\n'%(heard['bpm'],heard['level'],heard['mic'],progress)).encode())
                        else:
                            hint='MUSIC_'+heard['mood']
                            link.write(('MODE,STATS\nTIME1,%s,%d,%d,%d\n' %
                                       (hint,data['uptime'],data['UP'],data['DOWN'])).encode())
                        interactive_send_at=t+(.1 if native else .4)
                except serial.SerialTimeoutException:
                    # A busy display is not a broken port. Reopening the port
                    # can reset the Feather, which also shows Waiting for Pi.
                    pass
                except OSError:
                    link.close()
                    link=None
                    serial_retry=t+1
            if link and not game and not music and t>=send_at:
                try:
                    link.write(('MODE,'+mode+'\n').encode())
                    if mode=='CLOCK':
                        if wall_offset is None:
                            local=time.localtime()
                            wall=local.tm_hour*3600+local.tm_min*60+local.tm_sec
                        else:
                            wall=int((clock()+wall_offset)%86400)
                        link.write(('WALL,'+str(wall)+chr(10)).encode())
                    link.write(('FOCUS1,%s,%d,%d,%d\n'%(focus,data['FOCUS'],data['PHONE'],data['AWAY'])).encode())
                    link.write(('TIME1,%s,%d,%d,%d\n'%(label,data['uptime'],data['UP'],data['DOWN'])).encode())
                    if reaction:
                        link.write(("REACT,"+reaction+chr(10)).encode())
                        reaction=None
                    # Older OLED firmware needs a BUDDY1 heartbeat. It cannot
                    # display posture durations and must never beep for them.
                    if mode!='DARK':link.write(b'BUDDY1,Unknown,0,0\n')
                except serial.SerialTimeoutException:
                    pass
                except OSError:
                    link.close()
                    link=None
                    serial_retry=t+5
                send_at=t+1
            if persist_display:
                save(settings,dict(mode=mode))
                persist_display=False
            desired_display='FISH' if isinstance(game,Fishing) else 'GAME' if game else 'MUSIC' if music else mode
            confirmed=display if link and t-display_at<=3 else None
            status=json.dumps(dict(data,desired_display=desired_display,music=tempo.snapshot() if music else None,collection=collection,fishing=isinstance(game,Fishing),voice_game=voice_game,focus=focus,behavior=phone.activity,behavior_confidence=phone.confidence,behavior_error=bool(phone.model_error),phone_error=bool(phone.error),phone_evidence=phone.evidence,phone_box=phone.box,mic=mic.enabled,voice=mic.state,last_voice=mic.last,clock_synced=wall_offset is not None,distances=distances,outline_ready=bool(shapes),training=training is not None,game=game.state() if game else None,fps=game.fps() if game and ok else 0,camera_ok=ok,mode=mode,state=label,reason=reason,note=note,presence=source,person_detector=person_detector is not None,empty_reference=empty_reference is not None,refs=list(refs),ref_counts={k:len(reference_rows(refs,k)) for k in ('UP','DOWN')},tolerant=tolerant,serial=bool(link),display=confirmed,boot=ident)).encode()
            stop.wait(max(.003,(1/30 if game else .15)-(clock()-t)))
    except KeyboardInterrupt: pass
    finally:
        ledger.tick(clock()-origin,'OFFLINE')
        phone.close()
        save(ledger.path,ledger.data)
        if cap is not None: cap.release()
        if link: link.close()
        server.shutdown()
        server.server_close()

if __name__=='__main__': main()

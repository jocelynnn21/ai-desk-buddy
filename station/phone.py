"""Offline phone-use estimates. Only one camera sample can be in flight."""
from concurrent.futures import ThreadPoolExecutor
import json
import math

if __package__:
    from .behavior import Behavior
else:
    from behavior import Behavior

import cv2
import numpy as np


def accepts(config, confidence, area):
    a, b = config['weights']
    score = config['bias'] + a * confidence + b * math.log1p(100 * area)
    threshold = config['threshold']
    return score >= math.log(threshold / (1 - threshold))


class Detector:
    def __init__(self, root):
        self.config = json.loads((root / 'phone_filter.json').read_text())
        self.phone = cv2.dnn.readNet(str(root / 'phone.onnx'))
        self.palm = cv2.dnn.readNet(str(root / 'palm.onnx'))
        self.crop_index = 0
        self.last_region = None
        # MediaPipe palm anchors, in the same order as the team's palm benchmark.
        self.centers = np.array([((x + .5) / grid, (y + .5) / grid)
                                 for grid, copies in [(24, 2), (12, 6)]
                                 for y in range(grid) for x in range(grid)
                                 for _ in range(copies)])

    def palms(self, image):
        square = cv2.copyMakeBorder(image, 0, 160, 0, 0, cv2.BORDER_CONSTANT)
        rgb = cv2.cvtColor(cv2.resize(square, (192, 192)), cv2.COLOR_BGR2RGB)
        self.palm.setInput(rgb[None].astype(np.float32) / 255)
        outputs = self.palm.forward(self.palm.getUnconnectedOutLayersNames())
        boxes, logits = sorted(outputs, key=lambda x: -x.shape[-1])
        for i in np.flatnonzero(logits[0, :, 0] >= 0):
            x, y = (self.centers[i] + boxes[0, i, :2] / 192) * 640
            w, h = boxes[0, i, 2:4] * (640 / 192)
            yield x, y, w, h

    def candidates(self, image, region):
        x0, y0, width, height = region
        crop=image[y0:y0+height,x0:x0+width]
        self.phone.setInput(cv2.dnn.blobFromImage(crop,1/255,(640,480),swapRB=True))
        pred=self.phone.forward()[0]
        if region==(0,0,640,480):
            self.objects={}
            top_class=pred[4:].argmax(axis=0)
            for name,cls in (('phone',67),('person',0)):
                conf=np.where(top_class==cls,pred[4+cls],0.)
                i=int(conf.argmax())
                score=float(conf[i])
                area=None
                if score>=.25:
                    x,y,w,h=pred[:4,i]
                    box=np.clip([(x-w/2)/640,(y-h/2)/480,(x+w/2)/640,(y+h/2)/480],0.,1.)
                    area=float((box[2]-box[0])*(box[3]-box[1]))
                self.objects[name+'_confidence']=score if area is not None else 0.
                self.objects[name+'_area']=area
        scores=pred[71]
        ids=np.flatnonzero(scores>=.10)
        if not len(ids):
            return []
        # Keep near-ties for a partly occluded phone, but require class evidence.
        ids=ids[scores[ids]>=.85*pred[4:,ids].max(axis=0)]
        boxes=[]
        for i in ids[np.argsort(scores[ids])[::-1]]:
            x,y,w,h=pred[:4,i]
            x=x0+x*width/640; y=y0+y*height/480
            w=w*width/640; h=h*height/480
            if min(w,h)<5 or w*h>.65*640*480:continue
            if any(abs(x-bx)<bw*.35 and abs(y-by)<bh*.35 for _,bx,by,bw,bh in boxes):continue
            boxes.append((float(scores[i]),float(x),float(y),float(w),float(h)))
            if len(boxes)>=4:break
        return boxes

    def scan(self, frame):
        image=cv2.resize(frame,(640,480))
        hands=list(self.palms(image))
        candidates=self.candidates(image,(0,0,640,480))
        def evidence(box):
            prob,x,y,w,h=box
            supports=any(abs(px-x)<=w/2+max(14,pw*1.1) and
                         abs(py-y)<=h/2+max(14,ph*1.1) for px,py,pw,ph in hands)
            tuned=accepts(self.config,prob,w*h/(640*480))
            if supports and (prob>=.18 or tuned):return 2
            if prob>=.40 or (prob>=.18 and tuned):return 1
            return 0
        # Keep at most two YOLO passes per sampled frame. Magnify a hand or
        # weak phone proposal; otherwise sweep overlapping zones on the desk.
        if not any(evidence(c)==2 for c in candidates):
            idx=self.crop_index
            self.crop_index+=1
            if self.last_region is not None and idx%3!=2:
                cx,cy,width,height=self.last_region
            elif idx%4==3 and (hands or candidates):
                if candidates: cx,cy=candidates[0][1:3]
                else: cx,cy,_,_=max(hands,key=lambda v:v[2]*v[3])
                width,height=320,240
            else:
                grid=(idx-idx//4)%14
                if grid<5:
                    cx,cy=((160,120),(480,120),(320,240),(160,360),(480,360))[grid]
                    width,height=320,240
                else:
                    grid-=5
                    cx=(.24,.5,.76)[grid%3]*640
                    cy=(.56,.26,.77)[grid//3]*480
                    width,height=272,204
            x0=int(np.clip(cx-width/2,0,640-width))
            y0=int(np.clip(cy-height/2,0,480-height))
            zoom=self.candidates(image,(x0,y0,width,height))
            self.last_region=(cx,cy,width,height) if any(evidence(c) for c in zoom) else None
            candidates+=zoom
        best=max(candidates,key=lambda c:(evidence(c),c[0]),default=None)
        rank=evidence(best) if best else 0
        if not rank:return 'none',None
        _,x,y,w,h=best
        return ('held' if rank==2 else 'visible'),[round(v,3) for v in
                 (max(0,(x-w/2)/640),max(0,(y-h/2)/480),
                  min(1,(x+w/2)/640),min(1,(y+h/2)/480))]

    def detect(self,frame,pose,face):
        return self.scan(frame)[0]=='held'


class PhoneTracker:
    max_age = 8.0

    def __init__(self, root):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.detector = None
        self.error = None
        self.away_since = None
        self.generation=0
        self.worker_generation=None
        self.root=root
        self.model=None
        self.model_error=None
        self.reset()
        try:
            self.detector = Detector(root)
        except (OSError, ValueError, cv2.error) as exc:
            self.error = str(exc)
            print('Phone detector unavailable:', exc, flush=True)

    def reset(self):
        self.generation+=1
        self.valid = False
        self.last = self.since = self.last_held = None
        self.hits=0
        self.state = 'UNKNOWN'
        self.evidence='none'
        self.box=None
        self.activity=None
        self.confidence=0.
        self.model_face=self.model_person=False

    def analyze(self,frame,sample,generation):
        evidence,box=self.detector.scan(frame)
        if self.model is None and self.model_error is None:
            try:
                self.model=Behavior(self.root)
            except Exception as exc:
                self.model_error=str(exc)
                print('Behavior model unavailable:',exc,flush=True)
        prediction=None
        if self.model is not None:
            if generation!=self.worker_generation:
                self.model.history.rows.clear()
                self.worker_generation=generation
            prediction=self.model.predict(frame,sample,self.detector.objects)
        return evidence,box,prediction,self.detector.objects['person_confidence']>0

    def update(self, now, frame, active, present, pose, face):
        if not active:
            self.reset()
            self.away_since=None
            return 'INACTIVE'
        if self.detector is None:return 'ERROR'
        if self.pending is not None and self.pending.done():
            future,self.pending=self.pending,None
            if self.valid and now-self.sample<=self.max_age:
                try:
                    evidence,box,prediction,self.model_person=future.result()
                    if prediction is not None:
                        self.activity,self.confidence,self.model_face=prediction
                    used=evidence=='held' or (self.activity=='phone' and (evidence=='visible' or self.model_face or self.model_person))
                    self.observe(self.sample,used)
                    self.evidence,self.box=evidence,box
                    self.error=None
                except Exception as exc:
                    self.reset()
                    self.error=str(exc)
        if self.last is not None and now-self.last>self.max_age:self.reset()
        if frame is not None and self.pending is None and (self.last is None or now-self.last>=.5):
            self.sample=now
            self.valid=True
            self.pending=self.pool.submit(self.analyze,frame.copy(),now,self.generation)
        present=present or self.model_face or self.model_person
        if not present and self.evidence!='held' and self.state not in ('PHONE','CHECKING'):
            self.since=self.last_held=None
            self.hits=0
            if self.away_since is None:self.away_since=now
            return 'AWAY' if now-self.away_since>=3 else 'UNKNOWN'
        self.away_since=None
        if self.error:return 'ERROR'
        if self.activity is not None and self.state=='FOCUS':
            if self.activity=='looking_away':return 'DISTRACTED'
            if self.activity not in ('computer','reading_writing'):return 'UNKNOWN'
        return self.state

    def observe(self, sample, used):
        if self.last is None or sample-self.last>self.max_age:
            self.since=self.last_held=None
            self.hits=0
        self.last=sample
        if used:
            if self.since is None:self.since=sample
            self.last_held=sample
            self.hits+=1
            self.state='PHONE' if self.hits>=2 and sample-self.since>=3 else 'CHECKING'
        elif self.last_held is not None and sample-self.last_held<=1.25:
            self.state='CHECKING'
        else:
            self.since=self.last_held=None
            self.hits=0
            self.state='FOCUS'

    def close(self):
        self.pool.shutdown(wait=True)
        if self.model is not None:self.model.close()

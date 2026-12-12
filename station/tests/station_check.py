"""Main-loop regression without hardware: stuck camera, voice Fish, Home and Music.
Run from the folder that contains station/:  python tests/station_check.py
The fake serial port behaves like OLED firmware WITHOUT FISH1 support, which is
the case that produced the game / time-page flicker."""
from pathlib import Path
import sys, json, tempfile, time, threading, types, urllib.request
from unittest.mock import Mock, patch
import numpy as np
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root/'station' if (root/'station').exists() else root))
sys.modules['presence'] = Mock()
try:
    import cv2  # noqa: F401
except ImportError:
    sys.modules['cv2'] = Mock(error=RuntimeError)
import station, voice


class Port:
    def __init__(self):
        self.packets = []
        self.pending = b''
        self.lock = threading.Lock()

    @property
    def in_waiting(self):
        return len(self.pending)

    def read(self, n):
        r, self.pending = self.pending[:n], self.pending[n:]
        return r

    def write(self, b):
        with self.lock:
            self.packets.append((time.monotonic(), b))
        if b.startswith(b'MODE,'):
            self.pending += b'DISPLAY1,' + b[5:b.index(b'\n')] + b'\n'
        if b.startswith(b'STAR1,'):
            self.pending += b'DISPLAY1,GAME\n'
        if native_fish and b.startswith(b'FISH1,'):
            self.pending += b'DISPLAY1,FISH\n'
        if not native_fish and b.startswith(b'MUSIC1,'):
            self.pending += b'DISPLAY1,MUSIC\n'

    def close(self):
        pass

    def since(self, t):
        with self.lock:
            return [(s, b) for s, b in self.packets if s >= t]


class SerialTimeout(OSError):
    pass


native_fish='--native-fish' in sys.argv
web_port=18771 if native_fish else 18770
port = Port()
sys.modules['serial'] = types.SimpleNamespace(Serial=lambda *a, **k: port, SerialTimeoutException=SerialTimeout)


def stuck_camera(*a):
    # Opens, then every read hangs for 7 s, longer than the OLED's 5 s watchdog.
    def read():
        time.sleep(7)
        return False, None
    return Mock(read=read, set=lambda *a: True, release=lambda: None)


errors = []


class Mic:
    def __init__(self, stop, q):
        self.enabled = True
        self.state = 'listening'
        self.last = ''
        self.busy = False
        self.music = None
        threading.Thread(target=self.script, args=(stop, q), daemon=True).start()

    def script(self, stop, q):
        def status():
            return json.load(urllib.request.urlopen(f'http://127.0.0.1:{web_port}/status', timeout=1))
        try:
            time.sleep(1)
            start = time.monotonic()
            q.put('VOICE_FISH')
            time.sleep(6)
            s = status()
            assert s['fishing'] and s['voice_game'] and s['desired_display']=='FISH', s
            sent = port.since(start)
            assert any(b.startswith(b'FISH1,') for _,b in sent)
            stable=[(t,b) for t,b in sent if t>start+2]
            assert len(stable)>5 and all(b.startswith(b'FISH1,' if native_fish else b'MODE,STATS\nTIME1,FISH_') for _,b in stable), stable
            assert not any(b'STAR1,' in b for _,b in sent)
            # Saying Fish again, or a stray Clock, must not restart or flip the screen.
            q.put('VOICE_FISH')
            q.put('VOICE_CLOCK')
            time.sleep(.5)
            s = status()
            assert s['fishing'] and s['mode'] != 'CLOCK', s

            t = time.monotonic()
            q.put('VOICE_END')
            time.sleep(.55)
            s = status()
            assert not s['game'] and s['mode'] == 'EYES', s
            assert any(b == b'MODE,EYES\n' for _, b in port.since(t))

            t = time.monotonic()
            q.put('VOICE_FISH')
            time.sleep(.35)
            q.put('VOICE_MUSIC')
            time.sleep(.4)
            assert self.music, 'music mode must listen to the microphone'
            half = np.zeros(8000, np.int16)
            half[:800] = 12000
            chunk = half.tobytes()
            for i in range(24):  # 12 s of 120 BPM clicks, fed like the mic thread
                for k in range(0, len(chunk), 3200):
                    self.music.feed(chunk[k:k+3200])
                time.sleep(.01)
            time.sleep(.5)
            s = status()
            assert s['music'],s
            assert abs(s['music']['bpm']-120) <= 4 and s['music']['mood'] == 'GROOVE', s['music']
            frames = port.since(t+.3)
            assert any(b.startswith(b'MUSIC1,') for _, b in frames)
            if native_fish:  # This profile lacks MUSIC1; its legacy text must be visible.
                time.sleep(1.5)
                assert any(b'TIME1,MUSIC_' in b for _,b in port.since(t))
            else:
                assert s['display']=='MUSIC'
                assert not any(b'TIME1,' in b for _, b in frames)
            q.put('VOICE_PAUSE')
            time.sleep(.4)
            assert status()['music'], 'words heard in songs must not change modes'
            q.put('VOICE_HOME')
            time.sleep(1)
            s = status()
            assert not s['music'] and s['mode'] == 'EYES' and self.music is None, s
            for entry in ('VOICE_PLAY','VOICE_FISH','VOICE_MUSIC'):
                q.put(entry)
                time.sleep(.35)
                if entry=='VOICE_PLAY':
                    s=status()
                    assert s['desired_display']=='GAME' and s['display']=='GAME',s
                q.put('VOICE_DARK')
                time.sleep(.4)
                s=status()
                assert s['mode']=='DARK' and not s['music'] and not s['game'],s
                assert any(b==b'MODE,DARK\n' for _,b in port.since(time.monotonic()-.45))
                q.put('VOICE_HOME')
                time.sleep(.3)
                assert status()['mode']=='EYES'
            # Home also cancels calibration.
            q.put('RESUME')
            q.put('GUIDE')
            time.sleep(.4)
            assert status()['training']
            q.put('VOICE_HOME')
            time.sleep(.4)
            assert not status()['training']
        except BaseException as e:
            errors.append(e)
        finally:
            stop.set()


with tempfile.TemporaryDirectory() as temp, \
        patch.object(station, 'ROOT', Path(temp)), \
        patch.object(station.cv2, 'FaceDetectorYN', Mock()), \
        patch.object(station.cv2, 'VideoCapture', side_effect=stuck_camera), \
        patch.object(station, 'PhoneTracker', return_value=Mock(error=None, activity=None, confidence=0., model_error=None, evidence='none', box=None, update=lambda *a: 'INACTIVE')), \
        patch.object(voice, 'Listener', Mic), \
        patch.object(sys, 'argv', ['station', '--web', str(web_port), '--serial', 'virtual']):
    station.main()
if errors:
    raise errors[0]
print('Passed: stuck camera keeps the OLED fed, no time-page flicker, repeated Fish ignored, '
      'Home from game, music and calibration, Music tempo frames.')

"""One seven-second, in-memory measurement from the 16 kHz speech microphone."""
import math
import threading
import time
import numpy as np

RATE = 16000
SECONDS = 7
CAPTURE_BYTES = 2 * RATE * SECONDS


def mood(bpm):
    if bpm == 0:
        return 'LISTEN'
    return 'CHILL' if bpm < 70 else 'GROOVE' if bpm <= 130 else 'FIRE'


def broadband_pulse(audio):
    # A repeated full-band accent can expose the slower tactus even when
    # bass notes and hi-hats alternate more quickly.
    frames=np.lib.stride_tricks.sliding_window_view(audio,512)[::160]
    spectra=np.log1p(np.abs(np.fft.rfft(frames*np.hanning(512),axis=1)))
    onset=np.maximum(np.diff(spectra,axis=0),0).sum(axis=1)
    onset=np.sqrt(np.maximum(onset-np.median(onset),0))
    onset=np.convolve(onset,[.25,.5,.25],mode='same')
    onset-=onset.mean()
    corr=np.correlate(onset,onset,'full')[len(onset)-1:][:154]
    if corr[0]<=1e-6:return 0
    corr=corr/corr[0]*len(onset)/(len(onset)-np.arange(len(corr)))
    peaks=[i for i in range(24,152) if corr[i]>=corr[i-1] and corr[i]>corr[i+1]]
    best=max((corr[i] for i in peaks),default=0)
    if best<.24:return 0
    lag=next(i for i in peaks if corr[i]>=.65*best)
    a,b,c=corr[lag-1:lag+2]
    return round(6000/(lag+.5*(a-c)/(a-2*b+c)))


def estimate(pcm):
    audio = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
    if len(audio) != RATE * SECONDS or np.sqrt(np.mean(audio**2)) < .001:
        return 0
    # Separate bass, body and treble onsets. A busy hi-hat should not set the
    # beat for the whole song when the kick and lower instruments disagree.
    frames = np.lib.stride_tricks.sliding_window_view(audio, 1024)[::160]
    spectrum = np.abs(np.fft.rfft(frames*np.hanning(1024), axis=1))
    flux = np.maximum(np.diff(np.log1p(spectrum),axis=0),0)
    combined = np.zeros(156)
    band_scores = {}
    weight_sum = 0
    for lo,hi,weight in ((2,13,.50),(13,100,.36),(100,480,.14)):
        onset = flux[:,lo:hi].mean(axis=1)
        prominence = np.percentile(onset,97) - np.median(onset)
        if prominence < .003:
            continue
        onset = np.sqrt(np.maximum(onset-np.median(onset),0))
        onset = np.convolve(onset,[.25,.5,.25],mode='same')
        onset -= onset.mean()
        corr = np.correlate(onset,onset,'full')[len(onset)-1:][:156]
        if corr[0] <= 1e-7:
            continue
        corr = corr/corr[0] * len(onset)/(len(onset)-np.arange(len(corr)))
        band_scores[lo] = corr
        combined += weight*corr
        weight_sum += weight
    if not weight_sum:
        return 0
    corr = combined / weight_sum
    # Isolated, regularly spaced attacks (e.g. hand claps) directly specify
    # a pulse; retain the full slow/fast range for these.
    strength = np.maximum(flux[:,2:14].mean(axis=1)-np.median(flux[:,2:14].mean(axis=1)),0)
    threshold = .20*strength.max()
    attacks=[]
    for j in range(1,len(strength)-1):
        if strength[j]>threshold and strength[j]>=strength[j-1] and strength[j]>strength[j+1]:
            if not attacks or j-attacks[-1]>15:
                attacks.append(j)
            elif strength[j]>strength[attacks[-1]]:
                attacks[-1]=j
    gaps=np.diff(attacks)
    if len(gaps)>=4:
        step=float(np.mean(gaps))
        if 27<=step<=151 and np.max(np.abs(gaps-step))<=2 and np.mean(strength>threshold)<.20:
            return round(6000/step)
    peaks = [i for i in range(28,152) if corr[i] >= corr[i-1] and corr[i] > corr[i+1]]
    pulse=broadband_pulse(audio)
    if 46<=pulse<=78:
        return pulse
    if not peaks or max(corr[i] for i in peaks)<.19:
        return 0
    def rating(i):
        # Repeated equally strong pulses also correlate at 2x and 3x their
        # period. Penalize those multiples, while retaining accented slow beats.
        bpm=6000/i
        at=lambda lag: float(np.interp(lag,np.arange(len(corr)),corr,right=0))
        # Reinforcement at half and double periods lets independent drum
        # layers support the same pulse. For ambiguous meters, favor a
        # comfortable tapping rate rather than the fastest subdivision.
        return (corr[i] + .28*max(0,at(i*2)) + .20*max(0,at(i/2))
                - .42*abs(math.log2(bpm/98))**1.35)
    lag = max(peaks,key=rating)
    # A fast subdivision is credible as the main pulse when it repeats
    # strongly across all three bands and agrees with the metrical period.
    if pulse>=135 and abs(pulse/(6000/lag)-2)<.10:
        i=round(6000/pulse)
        if all(k in band_scores and max(band_scores[k][i-1:i+2])>=minimum
               for k,minimum in ((2,.26),(13,.43),(100,.25))):
            return pulse
    a,b,c = corr[lag-1:lag+2]
    return round(6000/(lag+.5*(a-c)/(a-2*b+c)))


class TempoTracker:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.buffer = bytearray()
            self.phase = 'recording'
            self.bpm = self.level = 0
            self.fed_at = None

    def feed(self, data, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            if self.phase != 'recording':
                self.fed_at = now
                if len(data)>=2:
                    self.level=min(100,round(500*np.sqrt(np.mean((np.frombuffer(data,'<i2')/32768.)**2))))
                return
            if self.fed_at is not None and now-self.fed_at>1.5:
                self.buffer.clear()
            self.fed_at = now
            take = min(len(data),CAPTURE_BYTES-len(self.buffer))
            self.buffer.extend(data[:take])
            if len(self.buffer)<CAPTURE_BYTES:
                return
            self.phase = 'analyzing'
            recording = self.buffer
        bpm = estimate(recording)
        level = min(100,round(np.sqrt(np.mean((np.frombuffer(recording,'<i2')/32768.)**2))*500))
        with self.lock:
            if self.buffer is recording:
                self.bpm, self.level = bpm, level
                self.phase = 'result'
                self.buffer.clear()

    def snapshot(self, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            mic = self.fed_at is not None and now-self.fed_at < 1.5
            seconds = math.ceil((CAPTURE_BYTES-len(self.buffer))/(2*RATE)) if self.phase=='recording' else 0
            return dict(bpm=self.bpm, level=self.level, mood=mood(self.bpm), mic=mic,
                        phase=self.phase, remaining=seconds)

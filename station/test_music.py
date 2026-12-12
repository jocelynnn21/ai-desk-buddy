"""Synthetic rhythms check the tempo bands without a microphone."""
import unittest

import numpy as np

from music import TempoTracker, mood

RATE = 16000
from test_voice import choose


def song(bpm, seconds=12, hats=False, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(RATE*seconds))/RATE
    audio = .02*rng.standard_normal(len(t))
    period = 60/bpm
    hit = np.arange(int(.08*RATE))/RATE
    kick = .7*np.sin(2*np.pi*70*hit)*np.exp(-hit*35)
    hat = .15*rng.standard_normal(len(hit))*np.exp(-hit*90)
    beat = 0
    while beat*period < seconds-.1:
        start = int(beat*period*RATE)
        part = audio[start:start+len(kick)]
        part += kick[:len(part)]
        if hats:
            half = int((beat+.5)*period*RATE)
            part = audio[half:half+len(hat)]
            part += hat[:len(part)]
        beat += 1
    # A sustained chord keeps the signal musical rather than pure clicks.
    audio += .08*np.sin(2*np.pi*220*t)
    return (np.clip(audio, -1, 1)*32767).astype('<i2').tobytes()


def listen(data):
    tracker = TempoTracker()
    for i in range(0, len(data), 3200):
        tracker.feed(data[i:i+3200], now=i/2/RATE)
    return tracker.snapshot(now=len(data)/2/RATE)


class MusicTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(mood(0), 'LISTEN')
        self.assertEqual(mood(60), 'CHILL')
        self.assertEqual(mood(70), 'GROOVE')
        self.assertEqual(mood(130), 'GROOVE')
        self.assertEqual(mood(131), 'FIRE')

    def test_tempo(self):
        for bpm, hats, expected in [(60, False, 'CHILL'), (64, True, 'CHILL'),
                                    (100, False, 'GROOVE'), (118, True, 'GROOVE'),
                                    (150, False, 'FIRE'), (172, False, 'FIRE')]:
            state = listen(song(bpm, hats=hats, seed=bpm))
            self.assertAlmostEqual(state['bpm'], bpm, delta=4, msg=(bpm, state))
            self.assertEqual(state['mood'], expected)
            self.assertTrue(state['mic'])

    def test_capture_then_hold(self):
        tracker=TempoTracker()
        audio=song(100,7)
        for sec in range(7):
            status=tracker.snapshot(now=sec)
            self.assertEqual((status['phase'],status['remaining'],status['bpm']),('recording',7-sec,0))
            tracker.feed(audio[sec*32000:(sec+1)*32000],now=sec)
        self.assertEqual(tracker.snapshot()['phase'],'result')
        bpm=tracker.snapshot()['bpm']
        tracker.feed(song(160,7))
        self.assertEqual(tracker.snapshot()['bpm'],bpm)
        tracker.reset()
        self.assertEqual(tracker.snapshot()['remaining'],7)

    def test_silence_has_no_tempo(self):
        state = listen(bytes(RATE*2*8))
        self.assertEqual(state['bpm'], 0)
        self.assertEqual(state['mood'], 'LISTEN')

    def test_microphone_gap(self):
        tracker = TempoTracker()
        tracker.feed(song(100, 6), now=0)
        self.assertFalse(tracker.snapshot(now=5)['mic'])

    def test_band_edges_exact(self):
        t = np.arange(RATE*10)/RATE
        for bpm in (48, 69, 70, 129, 130, 131, 160, 180):
            pulses = (np.sin(2*np.pi*110*t)*np.exp(-35*(t % (60/bpm)))*28000).astype('<i2').tobytes()
            state = listen(pulses)
            self.assertEqual(state['bpm'], bpm)

    def test_noise_has_no_tempo(self):
        noise = np.random.default_rng(23).normal(0, 3000, RATE*10).astype('<i2').tobytes()
        self.assertEqual(listen(noise)['bpm'], 0)

    def test_commands(self):
        # Like Game, Home and Music are single words so speech and lyrics
        # cannot trigger them by accident.
        self.assertEqual(choose('music'), 'MUSIC')
        self.assertEqual(choose('Music'), 'MUSIC')
        self.assertEqual(choose('home'), 'HOME')
        for phrase in ('stop music', 'stop the music', 'quit'):
            self.assertEqual(choose(phrase), 'END', phrase)
        for phrase in ('I like music', 'play music', 'going home', 'home work', 'hey buddy home'):
            self.assertIsNone(choose(phrase), phrase)


if __name__ == '__main__':
    unittest.main()

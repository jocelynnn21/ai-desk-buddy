import unittest

import cv2
import numpy as np

from fishing import Fishing
from test_voice import choose


class FishingTests(unittest.TestCase):
    def setUp(self):
        self.game = Fishing(0, [0,0,0])
        self.game.step(None,.01)
        self.assertEqual(self.game.phase, Fishing.NIBBLE)

    def test_commands(self):
        for phrase in ('fish','fishing','start fishing','play the fishing game'):
            self.assertEqual(choose(phrase),'FISH')
        self.assertEqual(choose('reel in'),'REEL')
        self.assertEqual(choose('stop fishing'),'END')

    def test_catch_once(self):
        self.game.step(None,.8)
        self.game.reel(1)
        self.game.reel(1.1)
        self.assertEqual(self.game.collection,[0,1,0])
        self.assertEqual(self.game.score,2)
        self.game.aim(25,1.2)
        self.game.step(None,3)
        self.assertEqual(self.game.x,25)
        self.assertEqual(self.game.phase,Fishing.SEEK)

    def test_silent_touch_catch(self):
        self.game.aim(25,.1)
        self.game.step(None,.11)
        self.game.step(None,.2)
        self.assertEqual(self.game.phase,Fishing.NIBBLE)
        for t in (.5,1.,1.5):
            self.game.step(None,t)
        self.assertEqual(self.game.collection,[1,0,0])
        self.assertEqual(self.game.phase,Fishing.CAUGHT)

    def test_only_fishing_renderers(self):
        counters = dict(uptime=99,UP=12,DOWN=3)
        for second in range(12):
            self.game.step(None,.1+second)
            native=self.game.display_packet(True,counters)
            legacy=self.game.display_packet(False,counters)
            self.assertTrue(native.startswith(b'FISH1,'))
            self.assertEqual(native.count(b'\n'),1)
            self.assertTrue(legacy.startswith(b'MODE,STATS\nTIME1,FISH_'))
            self.assertNotIn(b'STAR1',native+legacy)

    def test_drag_away(self):
        self.game.aim(20,.2)
        self.game.step(None,.21)
        self.assertEqual(self.game.phase,Fishing.SEEK)

if __name__ == '__main__':
    unittest.main()

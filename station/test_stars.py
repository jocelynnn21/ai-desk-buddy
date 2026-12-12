import unittest

import cv2
import numpy as np

from stars import Stars


def hand(x):
    frame = np.zeros((120, 160, 3), np.uint8)
    cv2.ellipse(frame, (x, 65), (15, 22), 0, 0, 360, (230, 230, 230), -1)
    return frame


def track(game, positions, fps=30):
    paddle = []
    for i, x in enumerate(positions):
        game.step(hand(x), i/fps)
        paddle.append(game.state()[0])
    return paddle


class PaddleTests(unittest.TestCase):
    def test_small_tremor(self):
        positions = [80, 82, 79, 81, 78, 80] * 15
        paddle = track(Stars(0), positions)[10:]
        self.assertLessEqual(max(paddle)-min(paddle), 4)

    def test_sweep_and_freeze(self):
        for fps in (15, 30):
            game = Stars(0)
            sweep = np.linspace(35, 125, fps+1).astype(int)
            paddle = track(game, [*sweep, *sweep[::-1]], fps)
            self.assertLess(paddle[fps], 35)
            self.assertGreater(paddle[-1], 93)
            for i in range(1, 3*fps):
                game.step(hand(35), game.last+1/fps)
            self.assertFalse(game.active)
            before = game.state()
            game.step(hand(35), game.last+.1)
            self.assertEqual(before, game.state())

    def test_reconnect_waits_for_motion(self):
        game = Stars(0)
        game.seen = .1
        game.step(None, .2)
        game.step(hand(80), .25)
        self.assertFalse(game.active)
        self.assertEqual(game.y, 0)

    def test_one_bad_sample(self):
        game = Stars(0)
        for i, x in enumerate([80, 80, 80, 15, 80, 80]):
            game.move(x, i/30, 1/30)
            self.assertEqual(game.state()[0], 64)


if __name__ == '__main__':
    unittest.main()

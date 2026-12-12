"""Exercise the same action selection used for Vosk alternatives."""
import json
import unittest
from unittest.mock import patch

import voice


def choose(*phrases):
    data = json.dumps({'alternatives': [{'text': p} for p in phrases]})
    return voice.Decoder.choose(None, data)


class VoiceTests(unittest.TestCase):
    @patch('voice.threading.Thread')
    def test_listens_before_any_panel_request(self, thread):
        listener = voice.Listener(None, None)
        self.assertTrue(listener.enabled)
        self.assertFalse(listener.busy)
        thread.return_value.start.assert_called_once()

    def test_independent_phrases(self):
        for action, aliases in voice.ALIASES.items():
            if action in ('PLAY','HOME','MUSIC'):
                self.assertEqual(choose(aliases), action)
                continue
            unique = set()
            for phrase in aliases.split('|'):
                unique.add(voice.normalized(voice.words(phrase)))
                self.assertEqual(choose(phrase), action, phrase)
                self.assertEqual(choose('Hey Buddy, ' + phrase + ' please'), action, phrase)
            self.assertGreaterEqual(len(unique), 100, action)

    def test_intent_and_confusions(self):
        for phrase, action in [
            ('start', 'RESUME'), ('Game', 'PLAY'),
            ('stop', 'PAUSE'), ('stop the game', 'END'),
            ('show my study time', 'STATS'), ('time', 'CLOCK'),
            ('turn the screen off', 'DARK'), ('turn the screen on', 'EYES'),
            ('paws', 'PAUSE'), ('thyme', 'CLOCK'),
            ('could you start um the star catch game please', None),
            ('let’s play', None), ('quit', 'END'),
        ]:
            self.assertEqual(choose(phrase), action, phrase)
        self.assertEqual(choose('start', 'start game'), 'RESUME')
        self.assertEqual(choose('stop', 'stop game'), 'PAUSE')
        self.assertEqual(choose('clock', 'show my stats'), 'CLOCK')

    def test_rejections(self):
        for phrase in ['star', 'stars', 'start game', 'play star catch', 'game time', 'games', 'hey buddy game', "don't start the game", 'do not stop', 'never sleep',
                       'going home', 'play some music', 'do not go home', 'I like fishing', 'I saw a star', 'maybe play a game later', 'fish for dinner', 'play music', 'play a video', '[unk]', '']:
            self.assertIsNone(choose(phrase, 'play'), phrase)
        self.assertIsNone(choose('start stop'))


if __name__ == '__main__':
    unittest.main()

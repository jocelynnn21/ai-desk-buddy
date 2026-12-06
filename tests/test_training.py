import tempfile
import unittest
from pathlib import Path
import joblib
import numpy as np
from train_model import MODEL_FEATURES, load_sessions, split_sessions, train, vector
from config import BEHAVIORS


class TrainingTests(unittest.TestCase):
    def test_identity_and_target_are_not_features(self):
        row = dict.fromkeys(MODEL_FEATURES, '1')
        row.update(label='Focused', behavior='computer', participant_id='P1', elapsed_s='25')
        self.assertEqual(vector(row), [1.0]*len(MODEL_FEATURES))
        self.assertTrue(np.isnan(vector({})[0]))

    def test_holdout_requires_two_sessions_of_every_behavior(self):
        sessions = [dict(metadata=dict(behavior=b, session_id=f'{take}_{b}'))
                    for take in (1,2) for b in BEHAVIORS]
        training, test = split_sessions(sessions)
        self.assertFalse(set(training) & set(test))
        self.assertEqual(len(test),5)
        self.assertTrue(all(sessions[i]['metadata']['session_id'].startswith('2_') for i in test))
        self.assertEqual(split_sessions(sessions[:5]), (list(range(5)), []))

    def test_local_recordings_train_and_reload_without_fake_evaluation(self):
        directory = Path(__file__).resolve().parents[1]/'data/recordings'
        if not directory.is_dir() or not list(directory.glob('*.csv')):
            self.skipTest('Local participant recordings are not distributed')
        sessions = load_sessions(directory, schema_version=2)
        with tempfile.TemporaryDirectory() as out:
            report = train(directory, Path(out), schema_version=2)
            bundle = joblib.load(Path(out)/'focus_model.joblib')
            prediction = bundle['pipeline'].predict(sessions[0]['x'][:2])
            self.assertEqual(len(prediction),2)
            self.assertTrue(set(prediction).issubset({'Focused','Distracted','Absent'}))
            self.assertEqual(bool(report['evaluation']), bool(report['test_sessions']))
            self.assertFalse(set(report['train_sessions']) & set(report['test_sessions']))


if __name__ == '__main__':
    unittest.main()

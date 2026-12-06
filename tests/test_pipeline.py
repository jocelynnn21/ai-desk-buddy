import csv
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
import numpy as np
from collect_data import collect, parser
from object_detector import phone_features
from feature_extractor import empty_features, eye_features, features_from_result


class PhoneTests(unittest.TestCase):
    def test_no_phone(self):
        result = phone_features([], [])
        self.assertEqual(result['phone_detected'], 0)
        self.assertEqual(result['phone_count'], 0)
        self.assertIsNone(result['phone_x1'])

    def test_multiple_phones_selects_highest_confidence(self):
        result = phone_features(np.array([[.1,.2,.3,.4],[.2,.3,.6,.8]]), [.4,.9])
        self.assertEqual(result['phone_count'], 2)
        self.assertAlmostEqual(result['phone_x1'], .2)
        self.assertAlmostEqual(result['phone_area'], .2)


class FeatureTests(unittest.TestCase):
    def test_no_face_is_missing_not_zero_angles(self):
        result = features_from_result(SimpleNamespace(face_landmarks=[]), 640, 480)
        self.assertEqual(result['face_detected'], 0)
        self.assertIsNone(result['yaw_deg'])

    def test_eye_geometry(self):
        points = np.array([(0,0),(1,-1),(3,-1),(4,0),(3,1),(1,1),(2,0)], float)
        ear, x, y = eye_features(points, range(6), (6,))
        self.assertAlmostEqual(ear, .5)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 0)

    def test_pose_and_eye_features(self):
        points = [SimpleNamespace(x=.5,y=.5) for _ in range(478)]
        for indices in ((362,385,387,263,373,380),(33,160,158,133,153,144)):
            for i, (x,y) in zip(indices, ((.3,.5),(.35,.48),(.45,.48),(.5,.5),(.45,.52),(.35,.52))):
                points[i] = SimpleNamespace(x=x,y=y)
        result = features_from_result(SimpleNamespace(face_landmarks=[points], facial_transformation_matrixes=[np.eye(4)]),640,480)
        self.assertEqual(result['feature_valid'], 1)
        self.assertAlmostEqual(result['yaw_deg'], 0)
        self.assertGreater(result['ear_mean'], 0)


class CollectionTests(unittest.TestCase):
    def test_session_writes_labels_missing_values_and_metadata(self):
        class Source:
            closed = False
            def __init__(self, source): pass
            def read(self): return np.zeros((480,640,3), dtype=np.uint8)
            def close(self): Source.closed = True
        class Extractor:
            closed = False
            def __init__(self, model): pass
            def extract(self, frame, timestamp): return empty_features()
            def close(self): Extractor.closed = True
        with tempfile.TemporaryDirectory() as directory:
            args = parser().parse_args(['--participant','P1','--behavior','absent',
                '--duration','.45','--countdown','.001','--no-preview','--output',directory])
            class Phone:
                def __init__(self, model): pass
                def extract_with_presence(self, frame):
                    return (phone_features(np.array([[.1,.2,.3,.6]]), [.9]),
                            {k.replace('phone_', 'person_'):v for k,v in phone_features([],[]).items()})
                def close(self): pass
            path = collect(args, Source, Extractor, Phone)
            with path.open() as file:
                rows = list(csv.DictReader(file))
            self.assertGreaterEqual(len(rows), 2)
            self.assertEqual(rows[0]['label'], 'Absent')
            self.assertEqual(rows[0]['phone_detected'], '1')
            self.assertEqual(rows[0]['phone_confidence'], '0.9')
            self.assertEqual(rows[0]['yaw_deg'], '')
            self.assertTrue(all(row['session_id'] == rows[0]['session_id'] for row in rows))
            intervals = np.diff([float(row['elapsed_s']) for row in rows])
            self.assertTrue(all(intervals >= .19))
            metadata = json.loads(path.with_suffix('.json').read_text())
            self.assertEqual(metadata['status'], 'completed')
            self.assertEqual(metadata['schema_version'], 3)
            self.assertEqual(rows[0]['person_detected'], '0')
            self.assertEqual(rows[0]['person_x1'], '')
            self.assertEqual(metadata['rows'], len(rows))
            self.assertTrue(Source.closed and Extractor.closed)

    def test_invalid_arguments(self):
        for value in ('nan','inf','0','-1'):
            with self.assertRaises(SystemExit):
                parser().parse_args(['--participant','P1','--behavior','phone','--duration',value])


if __name__ == '__main__':
    unittest.main()

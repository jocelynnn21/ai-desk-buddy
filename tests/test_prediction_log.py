import csv
from pathlib import Path
import tempfile
import unittest
from prediction_log import PredictionLog


class PredictionLogTests(unittest.TestCase):
    def test_records_missing_features_and_scores_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'diagnostic.csv'
            log=PredictionLog(path,['Absent','Distracted','Focused'])
            log.write(1.2,{'face_detected':0},[.8,.1,.1],[.4,.5,.1])
            log.close()
            with path.open() as file: rows=list(csv.DictReader(file))
            self.assertEqual(rows[0]['predicted_label'],'Absent')
            self.assertEqual(rows[0]['smoothed_label'],'Distracted')
            self.assertEqual(rows[0]['yaw_deg'],'')
            self.assertNotIn('label',rows[0])
            with self.assertRaises(FileExistsError):
                PredictionLog(path,['Absent'])

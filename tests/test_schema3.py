import csv
import json
from pathlib import Path
import tempfile
import unittest
import joblib
from config import CSV_FIELDS, BEHAVIORS
from train_model import MODEL_FEATURES, load_sessions, train, vector


class Schema3Tests(unittest.TestCase):
    def test_no_schema3_data_does_not_replace_old_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'old.csv').write_text('old data')
            (root/'old.json').write_text(json.dumps(dict(status='completed',schema_version=2)))
            out=root/'model'; out.mkdir()
            model=out/'focus_model.joblib'; model.write_bytes(b'keep previous model')
            with self.assertRaisesRegex(ValueError,'schema-3'):
                train(root,out)
            self.assertEqual(model.read_bytes(),b'keep previous model')

    def test_person_features_train_and_persist_with_session_holdout(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for take in (1,2):
                for behavior,label in BEHAVIORS.items():
                    session=f'{take}_{behavior}'
                    meta=dict(status='completed',schema_version=3,rows=4,session_id=session,
                              participant_id='TEST',behavior=behavior,label=label)
                    (root/f'{session}.json').write_text(json.dumps(meta))
                    with (root/f'{session}.csv').open('w',newline='') as f:
                        writer=csv.DictWriter(f,fieldnames=CSV_FIELDS);writer.writeheader()
                        for i in range(4):
                            row=dict.fromkeys(CSV_FIELDS,'')
                            row.update(participant_id='TEST',session_id=session,behavior=behavior,label=label,
                                person_detected=int(behavior!='absent'),person_count=int(behavior!='absent'),
                                person_confidence=.9 if behavior!='absent' else 0)
                            writer.writerow(row)
            sessions=load_sessions(root)
            report=train(root,root/'out')
            bundle=joblib.load(root/'out/focus_model.joblib')
            self.assertEqual(bundle['schema_version'],3)
            self.assertEqual(tuple(bundle['features']),MODEL_FEATURES)
            self.assertIn('person_area',bundle['features'])
            self.assertEqual(len(report['test_sessions']),5)
            self.assertFalse(set(report['test_sessions']) & set(report['train_sessions']))
            self.assertEqual(len(bundle['pipeline'].predict(sessions[0]['x'])),4)

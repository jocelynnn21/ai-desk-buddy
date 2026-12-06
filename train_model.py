"""Train an exploratory classifier; evaluate only on disjoint complete sessions."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.pipeline import make_pipeline
from config import BEHAVIORS, FEATURES
from object_detector import PHONE_FIELDS, PERSON_FIELDS

ROOT = Path(__file__).resolve().parent
LEGACY_FEATURES = (*FEATURES, *PHONE_FIELDS)
MODEL_FEATURES = (*LEGACY_FEATURES, *PERSON_FIELDS)
CLASSES = ['Absent', 'Distracted', 'Focused']


def vector(features, names=MODEL_FEATURES):
    """Only sensor features: never identity, behavior, label, timestamps or session."""
    result = []
    for name in names:
        value = features.get(name)
        result.append(float(value) if value not in (None, '') else np.nan)
    return result


def load_sessions(directory, schema_version=3):
    names = MODEL_FEATURES if schema_version == 3 else LEGACY_FEATURES
    sessions = []
    seen = set()
    for path in sorted(directory.glob('*.csv')):
        meta = json.loads(path.with_suffix('.json').read_text())
        if meta.get('status') != 'completed' or meta.get('schema_version') != schema_version:
            continue
        if meta['session_id'] in seen:
            raise ValueError('Duplicate session: ' + meta['session_id'])
        seen.add(meta['session_id'])
        with path.open() as file:
            reader = csv.DictReader(file)
            if not set(names).issubset(reader.fieldnames or []):
                raise ValueError(f'Missing feature columns: {path}')
            rows = list(reader)
        if not rows or len(rows) != meta['rows']:
            raise ValueError(f'Empty session or row-count mismatch: {path}')
        for row in rows:
            if (row['session_id'] != meta['session_id'] or
                row['participant_id'] != meta['participant_id'] or
                row['behavior'] != meta['behavior'] or
                row['label'] != BEHAVIORS[meta['behavior']]):
                raise ValueError(f'Inconsistent labels/identity: {path}')
        x = np.array([vector(row, names) for row in rows])
        if np.isinf(x).any():
            raise ValueError(f'Infinite features: {path}')
        sessions.append(dict(path=str(path), metadata=meta, x=x,
                             sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    if set(s['metadata']['behavior'] for s in sessions) != set(BEHAVIORS):
        raise ValueError(f'Need completed schema-{schema_version} sessions for all five behaviors; do not invent missing person features for old recordings')
    return sessions


def split_sessions(sessions):
    """Hold latest session per behavior out only when every behavior has >=2."""
    by_behavior = {behavior: [] for behavior in BEHAVIORS}
    for index, session in enumerate(sessions):
        by_behavior[session['metadata']['behavior']].append(index)
    if any(len(indices) < 2 for indices in by_behavior.values()):
        return list(range(len(sessions))), []
    test = [max(indices, key=lambda i: sessions[i]['metadata']['session_id'])
            for indices in by_behavior.values()]
    return [i for i in range(len(sessions)) if i not in test], test


def arrays(sessions, indices):
    return (np.concatenate([sessions[i]['x'] for i in indices]),
            np.concatenate([[sessions[i]['metadata']['label']]*len(sessions[i]['x']) for i in indices]))


def train(data_dir, output, schema_version=3):
    names = MODEL_FEATURES if schema_version == 3 else LEGACY_FEATURES
    sessions = load_sessions(data_dir, schema_version)
    train_indices, test_indices = split_sessions(sessions)
    x, y = arrays(sessions, train_indices)
    pipeline = make_pipeline(SimpleImputer(strategy='median', add_indicator=True,
                                           keep_empty_features=True),
        RandomForestClassifier(n_estimators=200, max_depth=8, min_samples_leaf=5,
                               class_weight='balanced', random_state=42, n_jobs=-1))
    pipeline.fit(x, y)
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(),
        exploratory=True, sklearn_version=sklearn.__version__, schema_version=schema_version, features=list(names),
        training_rows=len(y), training_class_counts=dict(Counter(y)),
        train_sessions=[sessions[i]['metadata']['session_id'] for i in train_indices],
        test_sessions=[sessions[i]['metadata']['session_id'] for i in test_indices],
        participants=sorted({s['metadata']['participant_id'] for s in sessions}),
        sources=[dict(path=s['path'], sha256=s['sha256'], session_id=s['metadata']['session_id'],
                      behavior=s['metadata']['behavior'], rows=len(s['x'])) for s in sessions],
        evaluation=None,
        limitations=['Session holdout is not participant holdout; results do not establish unseen-person generalization.',
                     'Phone detector false positives and missing faces remain in the input data.',
                     'RF probability scores are uncalibrated and do not measure psychological attention.'])
    if test_indices:
        xt, yt = arrays(sessions, test_indices)
        pred = pipeline.predict(xt)
        report['evaluation'] = dict(method='latest complete session per behavior held out',
            rows=len(yt), classes=CLASSES,
            confusion_matrix=confusion_matrix(yt, pred, labels=CLASSES).tolist(),
            classification_report=classification_report(yt, pred, labels=CLASSES,
                                                       output_dict=True, zero_division=0))
    else:
        report['limitations'].insert(0, 'Not evaluated: need at least two independent sessions per behavior; no random frame split or training accuracy is reported.')
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(pipeline=pipeline, features=names,
                     schema_version=schema_version, report=report), output/'focus_model.joblib')
    (output/'training_report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('training_rows','training_class_counts','evaluation','limitations')}, indent=2))
    print('Saved model and report to', output)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT/'data/recordings_v3')
    parser.add_argument('--output', type=Path, default=ROOT/'models/presence')
    parser.add_argument('--schema', type=int, choices=(2,3), default=3, help='3 for new person features; 2 only for explicit legacy training')
    args = parser.parse_args()
    train(args.data, args.output, args.schema)

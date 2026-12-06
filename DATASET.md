# Shared recordings and trained classifiers

This repository now includes the completed P1 feature recordings and both trained behavior classifiers. No raw images, video or audio are included. Practice sessions, failed/cancelled sessions, excluded recordings, local model backups and virtual environments remain untracked.

| Directory | Contents | Sessions | Rows |
| --- | --- | --- | --- |
| `data/recordings/` | Schema 2: face + phone features | 15 | 4,497 |
| `data/recordings_v3/` | Schema 3: face + phone + person features | 10 | 2,250 |
| `models/baseline/` | Schema-2 classifier, training report and comparison | — | — |
| `models/presence/` | Schema-3 classifier, training report and per-behavior evaluation | — | — |

Each CSV has a matching JSON with participant/session ID, prescribed behavior, recording status and collection metadata. Labels are operator-selected observable behaviors, not independently verified psychological attention. Detection failures and phone false positives were preserved; missing geometry is blank. All recordings are from P1, so these samples do not establish performance on other participants. Timestamps are UTC, including when a filename's UTC date differs from the local recording date.

Training reports list the exact train/test session IDs and CSV hashes; source paths are repository-relative. The latest whole session per behavior is held out. Avoid random splits of adjacent frames. These test results have already been inspected during development: reserve fresh sessions or participants for a final independent evaluation.

The schema-3 model scores 75.1% raw per-frame accuracy on its held-out P1 sessions, but only 0.4% correct on the computer-operation session; it is not a reliable finished classifier. The raw model metrics exclude the runtime person-presence guard and smoothing. See the JSON reports for full breakdowns. Do not compare the schema-2 and schema-3 scores as a controlled improvement: the test recordings differ.

## Run the shared model

Follow the macOS setup in README. After cloning, create your own virtual environment, install `requirements-hardware.txt`, then run `python setup_model.py` to download the pretrained MediaPipe/YOLO feature detectors. Those upstream weights are not stored in Git. The small project-trained `.joblib` classifiers are already included, so retraining is optional.

```bash
source .venv/bin/activate
python predict_live.py --model models/presence/focus_model.joblib
```

Add `--serial-port` with your actual device to connect the OLED. Load only trusted joblib artifacts; use the pinned training dependencies for compatibility.

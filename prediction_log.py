"""Opt-in numeric diagnostics; no image, video, audio or ground-truth labels."""
import csv
from datetime import datetime, timezone
from pathlib import Path
from train_model import MODEL_FEATURES


class PredictionLog:
    def __init__(self, path, classes):
        self.classes = list(classes)
        self.file = Path(path).open('x', newline='')
        self.writer = csv.DictWriter(self.file, fieldnames=[
            'timestamp_utc','elapsed_s','predicted_label','smoothed_label',
            'output_label','output_score','guard_reason','person_detected','person_confidence',
            *MODEL_FEATURES, *['score_'+c for c in self.classes],
            *['smoothed_score_'+c for c in self.classes]])
        self.writer.writeheader()

    def write(self, elapsed, features, probabilities, smoothed, output_label=None, output_score=None, guard_reason=None):
        row = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), elapsed_s=elapsed,
                   predicted_label=self.classes[max(range(len(probabilities)),key=lambda i: probabilities[i])],
                   smoothed_label=self.classes[max(range(len(smoothed)),key=lambda i: smoothed[i])])
        row.update(output_label=output_label or row['smoothed_label'], output_score=output_score,
                   guard_reason=guard_reason, person_detected=features.get('person_detected'),
                   person_confidence=features.get('person_confidence'))
        row.update({k: features.get(k) for k in MODEL_FEATURES})
        row.update({'score_'+c: float(p) for c,p in zip(self.classes,probabilities)})
        row.update({'smoothed_score_'+c: float(p) for c,p in zip(self.classes,smoothed)})
        self.writer.writerow(row)
        self.file.flush()

    def close(self):
        self.file.close()

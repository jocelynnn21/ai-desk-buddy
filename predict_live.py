"""Local exploratory preview; no frames are saved; numeric diagnostics require an explicit flag."""
import argparse
from collections import deque
from pathlib import Path
import time
import cv2
import joblib
import numpy as np
from camera import OpenCVSource
from config import FPS
from feature_extractor import FeatureExtractor
from object_detector import PhoneDetector
from train_model import MODEL_FEATURES, LEGACY_FEATURES, vector
from hardware_output import SerialOutput
from prediction_log import PredictionLog
from presence_guard import PresenceGuard

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostic-log', type=Path, help='Optional new CSV path for numeric prediction diagnostics; no images')
    parser.add_argument('--model', type=Path, default=(ROOT/'models/presence/focus_model.joblib' if (ROOT/'models/presence/focus_model.joblib').exists() else ROOT/'models/baseline/focus_model.joblib'))
    parser.add_argument('--serial-port', help='Optional HUZZAH USB serial device')
    parser.add_argument('--source', default='0')
    args = parser.parse_args()
    # Load only a model created locally by train_model.py, not an untrusted joblib file.
    bundle = joblib.load(args.model)
    if not ((bundle['schema_version'] == 3 and tuple(bundle['features']) == MODEL_FEATURES) or
            (bundle['schema_version'] == 2 and tuple(bundle['features']) == LEGACY_FEATURES)):
        raise ValueError('Incompatible model features; retrain using current code')
    print(f"Loaded schema-{bundle['schema_version']} model: {args.model}")
    face = phone = camera = output = log = None
    recent = deque(maxlen=5)
    guard = PresenceGuard()
    text = 'Waiting for first prediction'
    latest = None
    try:
        if args.diagnostic_log:
            log = PredictionLog(args.diagnostic_log, bundle['pipeline'].classes_)
        face = FeatureExtractor(ROOT/'models/face_landmarker.task')
        phone = PhoneDetector(ROOT/'models/yolo11n.pt')
        if args.serial_port:
            output = SerialOutput(args.serial_port)
        camera = OpenCVSource(int(args.source) if args.source.isdecimal() else args.source)
        start = time.monotonic()
        next_sample = start
        print('Exploratory model; probability scores are not calibrated. Q/Esc or Ctrl-C stops.')
        while True:
            frame = camera.read()
            now = time.monotonic()
            if now >= next_sample:
                latest = face.extract(frame, int((now-start)*1000))
                phone_features, presence = phone.extract_with_presence(frame)
                latest.update(phone_features)
                latest.update(presence)
                probabilities = bundle['pipeline'].predict_proba([vector(latest, bundle['features'])])[0]
                recent.append(probabilities)
                average = np.mean(recent, axis=0)
                best = int(np.argmax(average))
                decision, score, reason = guard.update(
                    str(bundle['pipeline'].classes_[best]), float(average[best]),
                    latest['face_detected'], latest['person_detected'], now)
                if log is not None:
                    log.write(now-start, latest, probabilities, average, decision, score, reason)
                if output is not None:
                    output.send(decision, score, time.monotonic())
                text = f"{decision} | score {score:.2f}"
                next_sample = max(now+1/FPS, time.monotonic())
            cv2.putText(frame, 'EXPLORATORY / not independently validated' if not bundle['report']['evaluation']
                        else 'EXPLORATORY / session holdout only', (10,25),
                        cv2.FONT_HERSHEY_SIMPLEX, .45, (0,165,255), 1)
            cv2.putText(frame, text, (10,55), cv2.FONT_HERSHEY_SIMPLEX, .7, (0,255,0), 2)
            if latest:
                cv2.putText(frame, f"face={latest['face_detected']} phone={latest['phone_detected']} person={latest['person_detected']}",
                            (10,80), cv2.FONT_HERSHEY_SIMPLEX, .5, (0,255,255), 1)
                if latest['phone_detected']:
                    x1,y1,x2,y2 = (int(latest[k]*size) for k,size in zip(
                        ('phone_x1','phone_y1','phone_x2','phone_y2'), (640,480,640,480)))
                    cv2.rectangle(frame,(x1,y1),(x2,y2),(0,165,255),2)
                    cv2.putText(frame, f"phone {latest['phone_confidence']:.2f}",
                                (x1,max(100,y1-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,165,255),1)
            cv2.imshow('AI Desk Buddy - exploratory prediction',frame)
            if cv2.waitKey(1) & 0xff in (27,ord('q')):
                break
    except KeyboardInterrupt:
        pass
    finally:
        for resource in (log, output, camera, phone, face):
            if resource is not None:
                resource.close()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()

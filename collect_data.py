"""One prescribed behavior per session; labels are supplied by the operator."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import time
import uuid
import cv2
from camera import OpenCVSource
from config import BEHAVIORS, CSV_FIELDS, FPS, WIDTH, HEIGHT
from feature_extractor import FeatureExtractor
from object_detector import PhoneDetector

ROOT = Path(__file__).resolve().parent


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('Must be a finite positive number')
    return number


def participant(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value):
        raise argparse.ArgumentTypeError('Use 1–40 letters, numbers, underscores or hyphens')
    return value


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--participant', required=True, type=participant)
    p.add_argument('--behavior', required=True, choices=BEHAVIORS)
    p.add_argument('--duration', type=positive, default=120, help='Recording seconds (default 120)')
    p.add_argument('--countdown', type=positive, default=5, help='Preparation seconds')
    p.add_argument('--source', default='0', help='Camera index or HTTP/MJPEG URL')
    p.add_argument('--model', type=Path, default=ROOT/'models/face_landmarker.task')
    p.add_argument('--phone-model', type=Path, default=ROOT/'models/yolo11n.pt')
    p.add_argument('--output', type=Path, default=ROOT/'data/recordings_v3')
    p.add_argument('--no-preview', action='store_true', help='Use Ctrl-C to stop')
    p.add_argument('--notes', default='', help='Lighting, distance, posture, etc.; avoid personal information')
    return p


def collect(args, source_factory=OpenCVSource, extractor_factory=FeatureExtractor,
            phone_factory=PhoneDetector):
    session = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:12]
    args.output.mkdir(parents=True, exist_ok=True)
    base = args.output / f'{args.participant}_{session}'
    source = extractor = phone = None
    rows = valid = 0
    status = 'initializing'
    started = None
    try:
        extractor = extractor_factory(args.model)
        phone = phone_factory(args.phone_model)
        source = source_factory(int(args.source) if args.source.isdecimal() else args.source)
        preparation = time.monotonic() + args.countdown
        print(f'Prepare for {args.behavior}; recording begins in {args.countdown:g}s. Q/Esc or Ctrl-C stops.')
        # Drain frames throughout preparation and between samples to avoid stale buffers.
        while time.monotonic() < preparation:
            frame = source.read()
            if not args.no_preview:
                cv2.putText(frame, 'PREPARE', (15,30), cv2.FONT_HERSHEY_SIMPLEX, .7, (0,255,255), 2)
                cv2.imshow('AI Desk Buddy', frame)
                if cv2.waitKey(1) & 0xff in (27, ord('q')):
                    status = 'cancelled'
                    return None
        started = time.monotonic()
        next_sample = started
        status = 'recording'
        with base.with_suffix('.csv').open('x', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
            writer.writeheader()
            while time.monotonic() - started < args.duration:
                frame = source.read()
                now = time.monotonic()
                if now - started >= args.duration:
                    break
                if now >= next_sample:
                    features = extractor.extract(frame, int((now-started)*1000))
                    phone_features, presence = phone.extract_with_presence(frame)
                    features.update(phone_features)
                    features.update(presence)
                    writer.writerow(dict(participant_id=args.participant, session_id=session,
                        behavior=args.behavior, label=BEHAVIORS[args.behavior],
                        timestamp_utc=datetime.now(timezone.utc).isoformat(),
                        elapsed_s=round(now-started,6), frame_index=rows,
                        width=WIDTH, height=HEIGHT, **features))
                    file.flush()
                    rows += 1
                    valid += features['feature_valid']
                    # Never emit catch-up bursts after slow inference.
                    next_sample = max(next_sample + 1/FPS, time.monotonic())
                if not args.no_preview:
                    if rows and features['phone_detected']:
                        x1, y1, x2, y2 = (int(features[key] * size) for key, size in
                            zip(('phone_x1','phone_y1','phone_x2','phone_y2'), (WIDTH,HEIGHT,WIDTH,HEIGHT)))
                        cv2.rectangle(frame, (x1,y1), (x2,y2), (0,165,255), 2)
                        cv2.putText(frame, 'PHONE (last sample)', (x1,max(20,y1-5)),
                                    cv2.FONT_HERSHEY_SIMPLEX, .5, (0,165,255), 1)
                    cv2.putText(frame, f'{args.behavior} | {rows} rows | Q to stop', (10,30),
                                cv2.FONT_HERSHEY_SIMPLEX, .6, (0,255,0), 2)
                    if rows:
                        cv2.putText(frame, f"person={features['person_detected']} conf={features['person_confidence']:.2f}",
                                    (10,55), cv2.FONT_HERSHEY_SIMPLEX, .55, (255,255,0), 1)
                        if features['person_detected']:
                            px1,py1,px2,py2 = (int(features[key]*size) for key,size in zip(
                                ('person_x1','person_y1','person_x2','person_y2'),(WIDTH,HEIGHT,WIDTH,HEIGHT)))
                            cv2.rectangle(frame,(px1,py1),(px2,py2),(255,255,0),1)
                    cv2.imshow('AI Desk Buddy', frame)
                    if cv2.waitKey(1) & 0xff in (27, ord('q')):
                        status = 'stopped'
                        break
            else:
                status = 'completed'
            if status == 'recording':
                status = 'completed'
    except KeyboardInterrupt:
        status = 'interrupted'
    except Exception:
        status = 'error'
        raise
    finally:
        elapsed = time.monotonic()-started if started is not None else 0
        if source is not None:
            source.close()
        if extractor is not None:
            extractor.close()
        if phone is not None:
            phone.close()
        if not args.no_preview:
            cv2.destroyAllWindows()
        metadata = dict(session_id=session, participant_id=args.participant,
            behavior=args.behavior, label=BEHAVIORS[args.behavior], status=status,
            requested_duration_s=args.duration, elapsed_s=elapsed, target_fps=FPS,
            achieved_fps=rows/elapsed if elapsed else 0, rows=rows, valid_feature_rows=valid,
            width=WIDTH, height=HEIGHT, notes=args.notes, schema_version=3,
            model=args.model.name, phone_model=args.phone_model.name, phone_confidence_threshold=0.25, person_confidence_threshold=0.25, raw_images_saved=False)
        base.with_suffix('.json').write_text(json.dumps(metadata, indent=2)+'\n')
        print(f'{status}: {rows} rows ({valid} valid feature rows); {base}')
    return base.with_suffix('.csv')


def main():
    args = parser().parse_args()
    try:
        collect(args)
    except (RuntimeError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from error


if __name__ == '__main__':
    main()

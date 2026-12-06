"""Pretrained YOLO phone presence features; not a phone-use classifier."""
from pathlib import Path
import numpy as np

PHONE_FIELDS = ('phone_detected', 'phone_count', 'phone_confidence',
                'phone_x1', 'phone_y1', 'phone_x2', 'phone_y2', 'phone_area')

PERSON_FIELDS = ('person_detected', 'person_count', 'person_confidence',
                 'person_x1', 'person_y1', 'person_x2', 'person_y2', 'person_area')


def phone_features(boxes, confidences):
    """Normalized xyxy boxes, highest-confidence phone selected for geometry."""
    out = dict.fromkeys(PHONE_FIELDS)
    out.update(phone_detected=0, phone_count=0, phone_confidence=0.0)
    if len(confidences):
        best = int(np.argmax(confidences))
        x1, y1, x2, y2 = np.clip(boxes[best], 0, 1).tolist()
        out.update(phone_detected=1, phone_count=len(confidences),
                   phone_confidence=float(confidences[best]), phone_x1=x1,
                   phone_y1=y1, phone_x2=x2, phone_y2=y2,
                   phone_area=max(0, x2-x1)*max(0, y2-y1))
    return out


class PhoneDetector:
    def __init__(self, model_path):
        from ultralytics import YOLO
        if not Path(model_path).is_file():
            raise FileNotFoundError(f'Missing {model_path}. Run python setup_model.py first.')
        self.model = YOLO(str(model_path))
        self.classes = [i for i, name in self.model.names.items() if name == 'cell phone']
        if not self.classes:
            raise ValueError('Detector model must include a cell phone class')
        self.person_classes = [i for i, name in self.model.names.items() if name == 'person']
        if not self.person_classes:
            raise ValueError('Detector model must include a person class')
        # Warm up before recording so startup overhead is not charged to the session.
        self.extract(np.zeros((480, 640, 3), dtype=np.uint8))

    def extract(self, frame):
        # Keep the existing collector schema exactly as before.
        return self._detect(frame, include_person=False)[0]

    def extract_with_presence(self, frame):
        return self._detect(frame, include_person=True)

    def _detect(self, frame, include_person):
        classes = self.classes + self.person_classes if include_person else self.classes
        result = self.model.predict(frame, classes=classes, conf=0.25,
                                    imgsz=640, device='cpu', verbose=False,
                                    save=False)[0]
        ids = result.boxes.cls.cpu().numpy().astype(int)
        boxes = result.boxes.xyxyn.cpu().numpy()
        confidence = result.boxes.conf.cpu().numpy()
        phones = np.isin(ids, self.classes)
        persons = np.isin(ids, self.person_classes)
        # Same normalized highest-confidence-box convention as phone features.
        presence = {key.replace('phone_', 'person_'): value for key, value in
                    phone_features(boxes[persons], confidence[persons]).items()}
        return phone_features(boxes[phones], confidence[phones]), presence

    def close(self):
        self.model = None

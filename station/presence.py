"""Low-rate person detection and optional empty-seat comparison."""
import cv2
import numpy as np


class PersonDetector:
    def __init__(self, folder):
        self.net = cv2.dnn.readNetFromCaffe(str(folder / 'deploy.prototxt'),
                                          str(folder / 'mobilenet_iter_73000.caffemodel'))

    def present(self, frame):
        blob = cv2.dnn.blobFromImage(frame, .007843, (300, 300), (127.5,)*3)
        self.net.setInput(blob)
        for detection in self.net.forward().reshape(-1, 7):
            if int(detection[1]) != 15 or detection[2] < .45:
                continue
            left, top, right, bottom = np.clip(detection[3:7], 0, 1)
            if (right-left)*(bottom-top) >= .028:
                return True
        return False


def scene_features(frame):
    ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
    gray = ycrcb[:, :, 0]
    edges = cv2.Laplacian(gray, cv2.CV_32F)
    cells = cv2.resize(ycrcb.astype(np.float32), (16, 12), interpolation=cv2.INTER_AREA)
    texture = cv2.resize(abs(edges), (16, 12), interpolation=cv2.INTER_AREA)
    return np.dstack((cells, texture))


def foreground(reference, current):
    difference = current-reference
    # A uniform illumination change should not provide presence evidence.
    difference -= np.median(difference, axis=(0, 1))
    changed = ((abs(difference[:, :, 0]) > 25) &
               ((abs(difference[:, :, 1:3]).max(axis=2) > 8) |
                (abs(difference[:, :, 3]) > 8)))
    changed |= abs(difference[:, :, 1:3]).max(axis=2) > 17
    if changed.mean() > .55:
        return False
    _, _, components, _ = cv2.connectedComponentsWithStats(changed.astype(np.uint8))
    return bool(np.any(components[1:, cv2.CC_STAT_AREA] >= 4))

def close_to_empty(reference, current):
    difference=current-reference
    difference-=np.median(difference,axis=(0,1))
    changed=np.any(abs(difference)>np.array([14,9,9,6]),axis=2)
    return changed.mean()<.035


class PresencePose:
    def __init__(self):
        self.last_pose = None
        self.last_present = None

    def count(self, label, reason, source, now, tentative=None):
        if not source:
            if self.last_present is not None and now-self.last_present > 2:
                self.last_pose = None
                self.last_present = None
            return label, reason
        self.last_present = now
        if label in ('UP', 'DOWN'):
            self.last_pose = label
            return label, reason
        if label in ('NO_FACE', 'UNCLEAR', 'OTHER'):
            if tentative in ('UP','DOWN'):
                return tentative,'estimated_transition'
            return 'UNCLEAR','need_outline'
        return label,reason

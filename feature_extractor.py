"""MediaPipe Tasks features. Gaze is an uncalibrated iris-position proxy."""
import math
from pathlib import Path
import cv2
import numpy as np
from config import FEATURES


def empty_features():
    return {name: (0 if name in ('face_detected', 'feature_valid') else None)
            for name in FEATURES}


def eye_features(points, indices, iris_indices):
    p = points[list(indices)]
    width = np.linalg.norm(p[0] - p[3])
    if width < 1e-6:
        raise ValueError('Degenerate eye width')
    ear = (np.linalg.norm(p[1] - p[5]) + np.linalg.norm(p[2] - p[4])) / (2 * width)
    # Projection onto local eye axes reduces sensitivity to head roll.
    horizontal = (p[3] - p[0]) / width
    vertical = np.array([-horizontal[1], horizontal[0]])
    center = (p[0] + p[3]) / 2
    iris = points[list(iris_indices)].mean(axis=0)
    return float(ear), float(np.dot(iris-center, horizontal)/width), float(np.dot(iris-center, vertical)/width)


def features_from_result(result, width, height):
    out = empty_features()
    if not result.face_landmarks:
        return out
    out['face_detected'] = 1
    landmarks = result.face_landmarks[0]
    if len(landmarks) < 478 or not result.facial_transformation_matrixes:
        return out
    points = np.array([(p.x * width, p.y * height) for p in landmarks])
    try:
        left = eye_features(points, (362,385,387,263,373,380), (474,475,476,477))
        right = eye_features(points, (33,160,158,133,153,144), (469,470,471,472))
        matrix = np.asarray(result.facial_transformation_matrixes[0])[:3,:3]
        # Remove numerical scale before XYZ Euler decomposition (Rz Ry Rx).
        u, _, vt = np.linalg.svd(matrix)
        rotation = u @ vt
        pitch = math.atan2(rotation[2,1], rotation[2,2])
        yaw = math.atan2(-rotation[2,0], math.hypot(rotation[0,0], rotation[1,0]))
        roll = math.atan2(rotation[1,0], rotation[0,0])
        values = dict(pitch_deg=math.degrees(pitch), yaw_deg=math.degrees(yaw),
                      roll_deg=math.degrees(roll), ear_left=left[0], ear_right=right[0],
                      ear_mean=(left[0]+right[0])/2, gaze_x=(left[1]+right[1])/2,
                      gaze_y=(left[2]+right[2])/2)
        if all(math.isfinite(v) for v in values.values()):
            out.update(values, feature_valid=1)
    except (ValueError, np.linalg.LinAlgError):
        pass
    return out


class FeatureExtractor:
    def __init__(self, model_path):
        import mediapipe as mp
        if not Path(model_path).is_file():
            raise FileNotFoundError(f'Missing {model_path}. Run python setup_model.py first.')
        self.mp = mp
        options = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO, num_faces=1,
            output_facial_transformation_matrixes=True)
        self.detector = mp.tasks.vision.FaceLandmarker.create_from_options(options)
        self.last_timestamp = -1

    def extract(self, frame, timestamp_ms):
        timestamp_ms = max(timestamp_ms, self.last_timestamp + 1)
        self.last_timestamp = timestamp_ms
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.detector.detect_for_video(
            self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb), timestamp_ms)
        return features_from_result(result, frame.shape[1], frame.shape[0])

    def close(self):
        self.detector.close()

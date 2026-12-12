"""Offline behavior inference. Landmark geometry follows the collection pipeline."""
import json, math, sys, platform
from collections import deque
from pathlib import Path
import cv2
import numpy as np

FEATURES=('face_detected','feature_valid','pitch_deg','yaw_deg','roll_deg','ear_left','ear_right','ear_mean','gaze_x','gaze_y')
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



def runtime_supported():
    # This bundled Linux ARM64 binary requires AES CPU instructions.
    # A SIGILL cannot be caught by the worker's Python exception handler.
    if platform.system()=='Linux' and platform.machine().lower() in ('aarch64','arm64'):
        try:
            features=Path('/proc/cpuinfo').read_text().lower().split()
        except OSError:
            return False
        return 'aes' in features
    return True


class Behavior:
    def __init__(self,root):
        if not runtime_supported():
            raise RuntimeError('Behavior model requires AES CPU support; using calibrated posture and phone detection')
        sys.path.insert(0,str(root/'behavior_bindings.zip'))
        from mediapipe.tasks.python.vision import face_landmarker as face
        from mediapipe.tasks.python.vision.core.image import Image, ImageFormat
        from mediapipe.tasks.python.vision.core.vision_task_running_mode import VisionTaskRunningMode
        from mediapipe.tasks.python.core.base_options import BaseOptions
        self.image,self.format=Image,ImageFormat.SRGB
        options=face.FaceLandmarkerOptions(BaseOptions(model_asset_path=str(root/'face_landmarker.task')),
            running_mode=VisionTaskRunningMode.VIDEO,num_faces=1,output_facial_transformation_matrixes=True)
        self.detector=face.FaceLandmarker.create_from_options(options)
        self.model=json.loads((root/'behavior_model.json').read_text())
        self.last=-1
        self.history=PhoneWindow()

    def predict(self,frame,now,phone):
        stamp=max(self.last+1,int(now*1000))
        self.last=stamp
        result=self.detector.detect_for_video(self.image(self.format,cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)),stamp)
        features=features_from_result(result,frame.shape[1],frame.shape[0])
        features.update(phone)
        return classify(self.model,features,self.history.sample(now,phone))

    def close(self):
        self.detector.close()


def votes(model,values):
    scores=np.zeros(len(model['classes']))
    for tree in model['trees']:
        node=tree[0]
        while len(node)==4:
            field,threshold,left,right=node
            node=tree[left if values[field]<=threshold else right]
        scores+=node
    return scores/len(model['trees'])


class PhoneWindow:
    """Causal detector history, cleared at session boundaries and on long gaps."""
    def __init__(self):
        self.rows=deque()

    def sample(self,now,objects):
        score=objects.get('phone_confidence') or 0.
        area=objects.get('phone_area') or 0.
        while self.rows and now-self.rows[0][0]>3.0:
            self.rows.popleft()
        self.rows.append((now,score,area))
        return [score,area,max(r[1] for r in self.rows),max(r[2] for r in self.rows),
                sum(r[1] for r in self.rows)/len(self.rows)]


def classify(model,features,window):
    values=[-999 if features.get(k) is None else features[k] for k in model['fields']]
    phone_probability=votes(model['phone_use'],window)[1]
    if window[2]>0 and phone_probability>=.60:
        return 'phone',float(phone_probability),bool(features['feature_valid'])
    valid=bool(features['feature_valid'])
    person=features.get('person_confidence')
    # Person fields were not recorded in older sessions. A missing field is
    # distinct from a completed full-frame search with no person detected.
    if valid:
        posture=model['posture']
        prob=votes(posture,values[1:7])
        i=int(np.argmax(prob))
        return (posture['classes'][i] if prob[i]>=.55 else 'unknown'),float(prob[i]),True
    scores=votes(model,values)
    allowed=np.ones(len(scores),dtype=bool)
    classes=model['classes']
    allowed[classes.index('phone')]=False
    if person is not None and person>0:
        allowed[classes.index('absent')]=False
    elif person is None and not features.get('phone_confidence'):
        return 'unknown',0.,valid
    for name in ('computer','reading_writing'):
        allowed[classes.index(name)]=False
    scores[~allowed]=0
    winner=int(np.argmax(scores))
    confidence=float(scores[winner])
    return (classes[winner] if confidence>=.45 else 'unknown'),confidence,valid


def self_check(root):
    if not runtime_supported():
        print('Behavior model disabled on this CPU. Calibrated posture and phone detection remain available.',flush=True)
        return False
    m=Behavior(root)
    try:
        m.predict(np.zeros((480,640,3),np.uint8),0,
                  dict(phone_confidence=0.,phone_area=None,person_confidence=0.,person_area=None))
    finally:
        m.close()

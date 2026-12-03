"""Download the official pretrained feature detector; this does not train a model."""
from pathlib import Path
from urllib.request import urlopen
import os
import ssl
import certifi

URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'


def download_face():
    target = Path(__file__).resolve().parent / 'models/face_landmarker.task'
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        print(f'Already present: {target}')
        return
    temporary = target.with_suffix('.download')
    try:
        with urlopen(URL, timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as response, temporary.open('wb') as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    print(target)


def main():
    download_face()
    from ultralytics import YOLO
    target = Path(__file__).resolve().parent / 'models/yolo11n.pt'
    if not target.exists():
        YOLO(str(target))
    if not target.is_file():
        raise RuntimeError('Phone model download failed; retry setup_model.py')
    print(target)


if __name__ == '__main__':
    main()

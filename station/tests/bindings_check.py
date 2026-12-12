"""Check ZIP package discovery before loading platform-native inference."""
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parent.parent
with zipfile.ZipFile(root / 'behavior_bindings.zip') as archive:
    names = set(archive.namelist())
    for name in names:
        if not name.startswith('mediapipe/') or not name.endswith('.py'):
            continue
        parent = Path(name).parent
        while str(parent) != '.':
            assert str(parent / '__init__.py') in names, parent
            parent = parent.parent

code = """
import sys
sys.path.insert(0, sys.argv[1])
from mediapipe.tasks.python.vision import face_landmarker
from mediapipe.tasks.python.vision.core.image import Image, ImageFormat
from mediapipe.tasks.python.core.base_options import BaseOptions
print('MediaPipe bindings import OK')
"""
subprocess.run([sys.executable, '-c', code, str(root / 'behavior_bindings.zip')], check=True)

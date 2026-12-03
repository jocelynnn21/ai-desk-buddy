"""BGR frame-source boundary: replace this adapter for future ESP32 input."""
from typing import Protocol
import cv2
from config import WIDTH, HEIGHT


class FrameSource(Protocol):
    def read(self): ...
    def close(self): ...


class OpenCVSource:
    """Local webcam index or future HTTP/MJPEG stream supported by OpenCV."""
    def __init__(self, source=0):
        self.capture = cv2.VideoCapture(source)
        if not self.capture.isOpened():
            self.capture.release()
            raise RuntimeError('Cannot open camera/stream. Check source and camera permission.')
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
        self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def read(self):
        ok, frame = self.capture.read()
        if not ok or frame is None:
            raise RuntimeError('Camera/stream stopped returning frames; session ended.')
        return cv2.resize(frame, (WIDTH, HEIGHT))

    def close(self):
        self.capture.release()

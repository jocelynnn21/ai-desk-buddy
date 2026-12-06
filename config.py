"""Collection protocol and stable CSV schema."""
from object_detector import PHONE_FIELDS, PERSON_FIELDS

WIDTH, HEIGHT, FPS = 640, 480, 5
BEHAVIORS = {
    'computer': 'Focused',
    'reading_writing': 'Focused',
    'looking_away': 'Distracted',
    'phone': 'Distracted',
    'absent': 'Absent',
}
FEATURES = ('face_detected', 'feature_valid', 'pitch_deg', 'yaw_deg', 'roll_deg',
            'ear_left', 'ear_right', 'ear_mean', 'gaze_x', 'gaze_y')
CSV_FIELDS = ('participant_id', 'session_id', 'behavior', 'label', 'timestamp_utc',
              'elapsed_s', 'frame_index', 'width', 'height', *FEATURES, *PHONE_FIELDS, *PERSON_FIELDS)

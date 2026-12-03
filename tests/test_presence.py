import unittest
from presence_guard import PresenceGuard


class PresenceGuardTests(unittest.TestCase):
    def test_head_turn_never_absent_while_person_visible(self):
        guard = PresenceGuard()
        for t in range(30):
            self.assertEqual(guard.update('Absent', .9, False, True, t)[0], 'Unknown')

    def test_face_alone_blocks_absent(self):
        self.assertEqual(PresenceGuard().update('Absent',.9,True,False,0)[0],'Unknown')

    def test_absence_requires_continuous_missing_detections(self):
        guard=PresenceGuard()
        for t in (0,1,2):
            self.assertEqual(guard.update('Absent',.9,False,False,t)[0],'Unknown')
        self.assertEqual(guard.update('Absent',.9,False,False,3)[0],'Absent')
        self.assertEqual(guard.update('Absent',.9,False,True,4)[0],'Unknown')
        self.assertEqual(guard.update('Absent',.9,False,False,5)[0],'Unknown')

    def test_gap_does_not_count_as_continuous_absence(self):
        guard=PresenceGuard()
        guard.update('Absent',.9,False,False,0)
        self.assertEqual(guard.update('Absent',.9,False,False,10)[0],'Unknown')

    def test_other_predictions_are_unchanged(self):
        self.assertEqual(PresenceGuard().update('Focused',.8,True,True,0),
                         ('Focused',.8,'model'))

class DetectionFilteringTests(unittest.TestCase):
    def test_person_box_never_becomes_phone(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        import numpy as np
        from object_detector import PhoneDetector
        class Tensor:
            def __init__(self, data): self.data=np.array(data)
            def cpu(self): return self
            def numpy(self): return self.data
        detector=PhoneDetector.__new__(PhoneDetector)
        detector.classes=[67]
        detector.person_classes=[0]
        detector.model=Mock()
        detector.model.predict.return_value=[SimpleNamespace(boxes=SimpleNamespace(
            cls=Tensor([0,67]),xyxyn=Tensor([[0,0,1,1],[.2,.3,.4,.5]]),conf=Tensor([.95,.8])))]
        phone,presence=detector.extract_with_presence(np.zeros((480,640,3),dtype=np.uint8))
        self.assertEqual(phone['phone_count'],1)
        self.assertAlmostEqual(phone['phone_confidence'],.8)
        self.assertEqual(presence['person_detected'],1)
        self.assertAlmostEqual(presence['person_confidence'],.95)

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
from phone import Detector, PhoneTracker
from station import Ledger, KEYS, estimate_pose, Stable

ROOT = Path(__file__).parent


class PhoneTests(unittest.TestCase):
    def test_camera_models_and_geometry(self):
        detector = Detector(ROOT)
        frame = np.zeros((480,640,3), np.uint8)
        self.assertFalse(detector.detect(frame, 'DOWN', None))
        self.assertEqual(list(detector.palms(frame)), [])
        output = np.zeros((1,84,1))
        output[0,:4,0] = [300,360,90,140]
        output[0,71,0] = .8
        detector.phone = Mock()
        detector.phone.forward.return_value = output
        detector.palms = lambda image: []
        self.assertFalse(detector.detect(frame,'DOWN',220))
        detector.palms = lambda image: [(330,385,60,60)]
        self.assertTrue(detector.detect(frame,'DOWN',220))
        self.assertTrue(detector.detect(frame,'UP',220))
        self.assertTrue(detector.detect(frame,'UP',400))

    @patch('phone.Detector')
    def test_confirmation_and_interruption(self, detector):
        tracker = PhoneTracker(ROOT)
        self.addCleanup(tracker.close)
        for t in range(3):
            tracker.observe(t, True)
            self.assertEqual(tracker.state,'CHECKING')
        tracker.observe(3, True)
        self.assertEqual(tracker.state,'PHONE')
        tracker.observe(4, False)
        self.assertEqual(tracker.state,'CHECKING')
        tracker.observe(4.5, False)
        self.assertEqual(tracker.state,'FOCUS')
        tracker.observe(5, True)
        tracker.observe(14, True)
        self.assertEqual(tracker.state,'CHECKING')
        self.assertEqual(tracker.update(10,None,False,True,None,None),'INACTIVE')
        self.assertEqual(tracker.update(11,None,True,False,None,None),'UNKNOWN')
        self.assertEqual(tracker.update(14,None,True,False,None,None),'AWAY')

    def test_uncertain_postures(self):
        frame=np.zeros((40,40,3),np.uint8)
        shapes=[[0.,0.],[1.,1.]]
        result=lambda label,reason,source,x: estimate_pose(label,reason,source,x,{},shapes,frame)[0]
        self.assertEqual(result('OTHER','side_angle','face',[0,0,1]),'OTHER')
        self.assertEqual(result('UNCLEAR','between_zones','face',[0,.5,0]),'UNCLEAR')
        self.assertEqual(result('NO_FACE',None,'foreground',None),'UNCLEAR')
        with patch('station.outline',return_value=np.array([.5,.5])):
            self.assertEqual(result('NO_FACE',None,'body',None),'UNCLEAR')
        with patch('station.outline',return_value=np.array([3.,3.])):
            self.assertEqual(result('NO_FACE',None,'body',None),'OTHER')
        stable=Stable()
        self.assertEqual(stable.update('UP',0),'UNCLEAR')
        self.assertEqual(stable.update('UP',.5),'UP')
        self.assertEqual(stable.update('DOWN',.6),'UNCLEAR')

    def test_old_record_and_parallel_clocks(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'boot.json'
            path.write_text(json.dumps(dict.fromkeys(KEYS,0)))
            ledger = Ledger(path,0)
            ledger.tick(0,'DOWN',focus='PHONE')
            ledger.tick(1,'UP',focus='FOCUS')
            ledger.tick(2,'NO_FACE',focus='AWAY')
            ledger.tick(3,'UP',focus='PHONE')
            ledger.tick(9,'OFFLINE')
            for key in ('PHONE','FOCUS','AWAY','DOWN','UP'):
                self.assertEqual(ledger.data[key],1)
            self.assertEqual(ledger.data['OFFLINE'],6)


if __name__ == '__main__':
    unittest.main()

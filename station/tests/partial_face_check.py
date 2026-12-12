from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from unittest.mock import patch
import numpy as np
from station import face_fits_frame,estimate_pose
# A detector can place its box partly outside while all five used landmarks
# remain visible. The calibration only uses those landmarks.
row=np.array([-25,5,90,100, 10,30,40,30,25,55,15,75,35,75,.95])
assert face_fits_frame(row,80,120)
row[4]=-2
assert not face_fits_frame(row,80,120)
with patch('station.outline',return_value=np.array([0.,0.])):
    label,reason,_=estimate_pose('UNCLEAR','clipped_face','face',None,{},
                                [[0.,0.],[1.,1.]],np.zeros((10,10,3),np.uint8))
    assert (label,reason)==('UP','estimated_outline'),(label,reason)
print('Visible landmarks and calibrated outline fallback accepted')

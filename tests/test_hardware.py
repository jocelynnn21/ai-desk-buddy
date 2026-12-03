import unittest
from unittest.mock import patch
from hardware_output import AlertPolicy, SerialOutput, packet


class HardwareTests(unittest.TestCase):
    def test_protocol(self):
        self.assertEqual(packet('Focused', .88), b'BUDDY1,Focused,88,0\n')
        for state, score in [('bad', .8),('Focused',float('nan')),('Absent',1.1)]:
            with self.assertRaises(ValueError): packet(state, score)

    def test_continuity_cooldown_and_reset(self):
        policy = AlertPolicy()
        for t in range(5): self.assertFalse(policy.update('Distracted',t))
        self.assertTrue(policy.update('Distracted',5))
        self.assertFalse(policy.update('Distracted',6))
        self.assertFalse(policy.update('Focused',7))
        for t in range(8,35): self.assertFalse(policy.update('Distracted',t))
        self.assertTrue(policy.update('Distracted',35))
        self.assertFalse(policy.update('Absent',36))
        self.assertFalse(policy.update('Distracted',40))
        self.assertFalse(policy.update('Distracted',50))  # gap resets timer

    def test_serial_output_and_shutdown(self):
        class Serial:
            def __init__(self,*args,**kwargs): self.writes=[]; self.closed=False
            def reset_input_buffer(self): pass
            def write(self,data): self.writes.append(data)
            def close(self): self.closed=True
        with patch('hardware_output.time.sleep'):
            output = SerialOutput('fake',Serial)
        for t in range(6): output.send('Distracted',.8,t)
        self.assertEqual(output.serial.writes[-1],b'BUDDY1,Distracted,80,1\n')
        output.close()
        self.assertEqual(output.serial.writes[-1],b'BUDDY1,Unknown,0,0\n')
        self.assertTrue(output.serial.closed)

"""Receipt must match this request; writing alone is not success."""
import unittest
from unittest.mock import patch

from serial_roundtrip import probe


class FakeSerial:
    def __init__(self, respond=True):
        self.respond = respond
        self.request = b''

    def reset_input_buffer(self):
        pass

    def write(self, request):
        self.request = request

    def read_until(self, *args, **kwargs):
        if self.respond:
            return self.request.replace(b'PING1,', b'PONG1,')
        return b'PONG1,0000000000000000\n'


class RoundtripTests(unittest.TestCase):
    @patch('serial_roundtrip.time.sleep')
    def test_matching_reply(self, _sleep):
        probe(FakeSerial(), count=2)

    @patch('serial_roundtrip.secrets.token_hex', return_value='123456789abcdef0')
    def test_stale_reply_fails(self, _token):
        with self.assertRaises(TimeoutError):
            probe(FakeSerial(False), count=1, timeout=.01)

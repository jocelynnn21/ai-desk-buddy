from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import behavior

with patch('behavior.platform.system',return_value='Linux'), \
     patch('behavior.platform.machine',return_value='aarch64'), \
     patch.object(Path,'read_text',return_value='Features : fp asimd evtstrm crc32'):
    assert not behavior.runtime_supported()
    assert behavior.self_check(Path.cwd()) is False
    try:
        behavior.Behavior(Path.cwd())
    except RuntimeError as exc:
        assert 'AES' in str(exc)
    else:
        raise AssertionError('Unsupported binary must not be loaded')
with patch('behavior.platform.system',return_value='Linux'), \
     patch('behavior.platform.machine',return_value='aarch64'), \
     patch.object(Path,'read_text',return_value='Features : fp asimd aes crc32'):
    assert behavior.runtime_supported()
print('Unsupported CPU is rejected before native code executes')

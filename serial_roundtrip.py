"""Verify a Feather reply over USB serial, without camera, sensors or sound."""
import argparse
import secrets
import sys
import time


def probe(connection, count=5, timeout=2.0):
    for index in range(count):
        token = secrets.token_hex(8)
        expected = f'PONG1,{token}'.encode('ascii')
        connection.reset_input_buffer()
        start = time.monotonic()
        connection.write(f'PING1,{token}\n'.encode('ascii'))
        deadline = start + timeout
        while time.monotonic() < deadline:
            reply = connection.read_until(b'\n', size=128).strip()
            if reply == expected:
                print(f'PASS {index+1}/{count}: {reply.decode()} '
                      f'{(time.monotonic()-start)*1000:.1f} ms', flush=True)
                break
        else:
            raise TimeoutError('No matching PONG1. Check port, firmware and baud; '
                               'close other serial programs.')
        time.sleep(.2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--port')
    parser.add_argument('--count', type=int, default=5)
    args = parser.parse_args()
    if args.count < 1:
        parser.error('--count must be positive')
    import serial
    if args.list:
        from serial.tools import list_ports
        for port in list_ports.comports():
            print(port.device, port.description)
        return 0
    if not args.port:
        parser.error('Provide --port or --list')
    try:
        with serial.Serial(args.port, 115200, timeout=.1, write_timeout=1) as connection:
            time.sleep(3)  # USB opening may reset the ESP32.
            probe(connection, args.count)
    except (serial.SerialException, TimeoutError, OSError) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

"""Exercise LCD/buzzer without a camera or trained model."""
import argparse
import time
from hardware_output import SerialOutput


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', help='USB serial device; use --list to inspect')
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args()
    if args.list:
        from serial.tools import list_ports
        for port in list_ports.comports():
            print(port.device, port.description)
        return
    if not args.port:
        parser.error('Provide --port or --list')
    output = SerialOutput(args.port)
    try:
        for state in ('Focused', 'Distracted', 'Absent', 'Unknown'):
            print(state, flush=True)
            end = time.monotonic()+8
            while time.monotonic() < end:
                output.send(state, .8 if state != 'Unknown' else 0, time.monotonic())
                time.sleep(.2)
    except KeyboardInterrupt:
        pass
    finally:
        output.close()


if __name__ == '__main__':
    main()

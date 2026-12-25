#!/usr/bin/env python3
"""Try one part. Default is simulation; --hardware explicitly enables it."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from hardware.devices import Head, Lights, HelpButton


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('feature', choices=['servo', 'leds', 'button', 'touch'])
    parser.add_argument('--hardware', action='store_true')
    parser.add_argument('--channel', type=int, default=0)
    parser.add_argument('--seconds', type=float, default=5)
    args = parser.parse_args()
    if not 0 < args.seconds <= 30:
        parser.error('Choose a duration between 0 and 30 seconds')
    cfg = json.loads((ROOT / 'hardware_settings.json').read_text())
    print('HARDWARE MODE' if args.hardware else 'SIMULATION — no GPIO accessed')
    device = None
    try:
        if args.feature == 'servo':
            cfg['servos']['channels'] = [args.channel]
            device = Head(cfg['servos'], hardware=args.hardware)
            for angle in [90, 85, 95, 90]:
                device.move(args.channel, angle)
                time.sleep(0.5 if args.hardware else 0)
        elif args.feature == 'leds':
            device = Lights(cfg['leds'], hardware=args.hardware)
            start = time.monotonic()
            for state in ['idle', 'listening', 'thinking', 'speaking', 'reminder', 'away']:
                print(state, device.show(state, time.monotonic() - start))
                time.sleep(args.seconds / 6 if args.hardware else 0)
        elif args.feature == 'button':
            device = HelpButton(cfg['button'], lambda: print('LOCAL HELP REQUEST — no external message sent'), hardware=args.hardware)
            if args.hardware:
                print('Button: GPIO22 to GND. Press during the test window.')
                time.sleep(args.seconds)
            else:
                device.press()
                device.press()
                print('Second immediate press should be ignored')
        else:
            pin = cfg['touch'].get('gpio')
            if not args.hardware:
                print('Touch sensor remains optional. No GPIO chosen; no action taken.')
                return
            if type(pin) is not int or pin in {0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 12, 17, 18, 19, 20, 21, 22, 25, 27}:
                parser.error('Choose a verified unused touch GPIO in hardware_settings.json first')
            from gpiozero import DigitalInputDevice
            device = DigitalInputDevice(pin, pull_up=False)
            device.when_activated = lambda: print('Touch detected; behaviour not yet assigned')
            time.sleep(args.seconds)
    finally:
        close = getattr(device, 'close', None)
        if close:
            close()


if __name__ == '__main__':
    main()

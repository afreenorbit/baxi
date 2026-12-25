#!/usr/bin/env python3
"""Select DS3231 by sysfs identity, never blindly use the Pi 5's rtc0."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def find_ds3231(root=Path('/sys/class/rtc')):
    found = []
    for folder in sorted(root.glob('rtc*')):
        name = (folder / 'name').read_text().strip()
        print(folder.name, name)
        # The observed board uses rtc-ds1307 at I2C address 1-0068.
        if 'rtc-ds1307' in name and '1-0068' in name:
            found.append('/dev/' + folder.name)
    if len(found) != 1:
        raise RuntimeError('Expected exactly one DS3231 at I2C bus 1 address 0x68')
    return found[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write', action='store_true', help='Copy synchronized system time into DS3231')
    p.add_argument('--restore', action='store_true', help='Restore system time; requires verified backup flag')
    args = p.parse_args()
    if args.write and args.restore:
        p.error('Choose only one operation')
    device = find_ds3231()
    if args.write:
        synced = subprocess.check_output(['timedatectl', 'show', '-p', 'NTPSynchronized', '--value'], text=True).strip()
        if synced != 'yes':
            p.error('System clock is not NTP synchronized; refusing to write unverified time')
        subprocess.run(['sudo', 'hwclock', '--rtc=' + device, '--systohc', '--utc'], check=True)
    if args.restore:
        cfg = json.loads((ROOT / 'hardware_settings.json').read_text())
        if not cfg['rtc'].get('battery_backup_verified', False):
            p.error('Battery backup has NOT been verified; restore disabled')
        synced = subprocess.check_output(['timedatectl', 'show', '-p', 'NTPSynchronized', '--value'], text=True).strip()
        if synced == 'yes':
            print('NTP already synchronized; keeping system time')
            return
        subprocess.run(['sudo', 'hwclock', '--rtc=' + device, '--hctosys', '--utc'], check=True)
    subprocess.run(['sudo', 'hwclock', '--rtc=' + device, '--show'], check=True)


if __name__ == '__main__':
    main()

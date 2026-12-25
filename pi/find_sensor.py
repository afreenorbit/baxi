#!/usr/bin/env python3
"""Finds which pin the presence sensor's signal wire is on, and saves it. Only reads pins. Stop Baxi first.

    ~/baxi-venv/bin/python find_sensor.py
"""
import re
import sys
import time
from pathlib import Path

PINS = {17: 11, 24: 18}                                    # GPIO number: position on the header
SETTINGS = Path("~/.config/baxi/baxi2.env")


def save(gpio, path=SETTINGS):
    """Sets BAXI_PIR_GPIO and leaves every other line alone."""
    path = Path(path).expanduser()
    text, line = path.read_text("utf-8"), f"BAXI_PIR_GPIO={gpio}"
    text, found = re.subn(r"^BAXI_PIR_GPIO=.*$", line, text, flags=re.M)
    path.write_text(text if found else text.rstrip("\n") + f"\n{line}\n", "utf-8")


def pick(seen):
    """The one pin that ever saw movement, or None if it's none of them or more than one."""
    moving = [gpio for gpio, count in seen.items() if count]
    return moving[0] if len(moving) == 1 else None


def main():
    if not SETTINGS.expanduser().is_file():
        sys.exit("Run this first:  bash ~/baxi2/setup_pi.sh")
    from gpiozero import DigitalInputDevice
    sensors, seen = {g: DigitalInputDevice(g, pull_up=False) for g in PINS}, dict.fromkeys(PINS, 0)
    print("Wave your hand in front of the sensor for 20 seconds...", flush=True)
    end = time.monotonic() + 20
    while time.monotonic() < end:
        for gpio, sensor in sensors.items():
            if sensor.value:
                if not seen[gpio]:
                    print(f"  movement on GPIO {gpio} (pin {PINS[gpio]})", flush=True)
                seen[gpio] += 1
        time.sleep(0.1)
    gpio = pick(seen)
    if not gpio:
        sys.exit("Movement on both pins, so I can't tell. Nothing was saved." if any(seen.values()) else
                 "No movement on pin 11 or pin 18. Nothing was saved. The sensor needs a minute after power-on; try once more.")
    save(gpio)
    print(f"Saved: the sensor is on GPIO {gpio} (pin {PINS[gpio]}).")


if __name__ == "__main__":
    main()

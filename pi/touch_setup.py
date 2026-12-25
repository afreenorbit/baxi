#!/usr/bin/env python3
"""Turns on touch: checks the pins, then asks you to touch four crosses on the LCD. Stop Baxi first.

    ~/baxi-venv/bin/python touch_setup.py
    ~/baxi-venv/bin/python touch_setup.py --off

It expects the wiring in WIRES. For other pins, give GPIO numbers, not positions: --clk 21 --cs 18 --din 20 --do 19 --irq 16
Nothing is saved unless all four touches fit.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

from baxi.touch import FILE, H, W, Touch, make_fit, place, problem

WIRES = {"clk": 21, "cs": 18, "din": 20, "do": 19, "irq": 16}      # header positions 40, 12, 38, 35 and 36
CROSSES = [(40, 40), (W - 40, 40), (W - 40, H - 40), (40, H - 40)]


def picture(cross=None, text=""):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    if cross:
        x, y = cross
        d.line((x - 14, y, x + 14, y), fill="white", width=3)
        d.line((x, y - 14, x, y + 14), fill="white", width=3)
    d.text((W / 2, H / 2), text, fill="orange", anchor="mm")
    return img


def wait(touch, pressed, seconds=30):
    end = time.monotonic() + seconds
    last = None
    while time.monotonic() < end:
        raw = touch.raw()
        if pressed and raw and last:
            return raw
        if not pressed and raw is None and last is None:
            return True
        last = raw
        time.sleep(0.05)
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, gpio in WIRES.items():
        p.add_argument("--" + name, type=int, default=gpio)
    p.add_argument("--off", action="store_true")
    a = p.parse_args()
    path = Path(FILE).expanduser()
    if a.off:
        path.unlink(missing_ok=True)
        return print("Touch is off.")
    pins = {k: getattr(a, k) for k in WIRES}
    wrong = problem(pins)
    if wrong:
        sys.exit("These pins won't work: " + wrong)
    from baxi.lcd import LCD
    lcd, touch = LCD(), Touch(pins)
    raw = []
    for i, cross in enumerate(CROSSES, 1):
        lcd.show(picture(cross, f"Touch the cross ({i} of 4)"))
        print(f"Touch cross {i} of 4 on the LCD", flush=True)
        got = wait(touch, True)
        if not got:
            lcd.show(picture(text="No touch felt"))
            sys.exit("No touch felt in 30 seconds, so nothing was saved. The wiring or a pin number is probably different.")
        raw.append(got)
        lcd.show(picture(text="Let go"))
        wait(touch, False)
    fit = make_fit(raw, CROSSES)
    off = max(abs(x - u) + abs(y - v) for r, (u, v) in zip(raw, CROSSES) for x, y in [place(fit, r)])
    if off > 25:
        sys.exit(f"The touches don't fit together (off by {off} dots), so nothing was saved. Please try again.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**pins, "fit": fit}), "utf-8")
    lcd.show(picture(text="Touch is ready"))
    print("Touch is ready. Start Baxi again.")


if __name__ == "__main__":
    main()

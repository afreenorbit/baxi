#!/usr/bin/env python3
"""Finds where the touch and presence sensor wires really are, when find_sensor.py or touch_setup.py didn't. Stop Baxi first.

    ~/baxi-venv/bin/python find_wires.py

It takes about a minute. First it only listens on the free pins. Then, while you hold the screen, it tries the touch wires in each order.
It never uses the LCD's pins for this, and saves only a sensor pin it is sure of.
"""
import itertools
import time

from baxi.touch import PRESSED, X, Y, Z1, Z2, WireBus
from find_sensor import SETTINGS, save
from touch_setup import WIRES, picture

# Every free GPIO and its position on the header. Left out: the LCD's pins, and those the Pi uses itself, such as 7 (the second CS of the LCD's bus).
FREE = {4: 7, 5: 29, 6: 31, 12: 32, 13: 33, 16: 36, 17: 11, 18: 12, 19: 35, 20: 38, 21: 40, 22: 15, 23: 16, 24: 18, 26: 37}
TOUCH = set(WIRES.values())


def name(gpio):
    return f"pin {FREE[gpio]} (GPIO {gpio})"


def open_inputs(make, gpios, **how):
    """{gpio: input} for every pin that can be opened. One that something else is using is skipped."""
    out = {}
    for g in gpios:
        try:
            out[g] = make(g, **how)
        except Exception as e:
            print(f"   ({name(g)} is in use, skipped: {e})", flush=True)
    return out


def listen(inputs, seconds, clock=time.monotonic, pause=time.sleep):
    """{gpio: (times seen high, times it changed)}, out of how many looks."""
    seen, last, looks, end = {g: [0, 0] for g in inputs}, {}, 0, clock() + seconds
    while clock() < end:
        looks += 1
        for g, wire in inputs.items():
            v = int(wire.value)
            seen[g][0] += v
            seen[g][1] += last.get(g, v) != v
            last[g] = v
        pause(0.02)
    return {g: tuple(x) for g, x in seen.items()}, looks


def went_low(rest, held, looks_rest, looks_held):
    """Pins that are high at rest and low while the screen is pressed: the touch chip's T_IRQ."""
    return [g for g in rest if rest[g][0] > .9 * looks_rest and held[g][0] < .5 * looks_held]


def went_high(seen, looks):
    """Pins that were ever high, though they are pulled low: something is driving them."""
    return [g for g, (high, _) in seen.items() if high >= 3]


def try_orders(gpios, make_bus=WireBus):
    """[(clk, cs, din, do)] that read a steady, sensible touch. The usual order is tried first."""
    usual, good = (WIRES["clk"], WIRES["cs"], WIRES["din"], WIRES["do"]), []
    for order in sorted(itertools.permutations(gpios, 4), key=lambda o: o != usual):
        bus = make_bus(dict(zip(("clk", "cs", "din", "do"), order)))
        try:
            looks = [[bus.read(c) for c in (Z1, Z2, X, Y)] for _ in range(4)]
        finally:
            for part in (bus.clk, bus.din, bus.cs, bus.do):
                part.close()
        steady = all(max(v) - min(v) < 200 for v in zip(*looks))
        z1, z2, x, y = looks[-1]
        if steady and 0 < z1 < 4095 and z1 + 4095 - z2 > PRESSED and all(60 < v < 4035 for v in (x, y)) and len({z1, x, y}) == 3:
            good.append(order)
    return good


def main():
    from gpiozero import DigitalInputDevice
    lcd = None
    try:
        from baxi.lcd import LCD
        lcd = LCD()
    except Exception as e:
        print("LCD problem:", type(e).__name__, e)

    def tell(text):
        print(">>", text, flush=True)
        if lcd:
            lcd.show(picture(text=text))

    def inputs(**how):
        return open_inputs(DigitalInputDevice, FREE, **how)

    def close(wires):
        for w in wires.values():
            w.close()

    tell("Hands off for 4 seconds")
    wires = inputs(pull_up=True)
    # With pull_up, gpiozero counts low as "on", so turn it round: 1 means the wire is high.
    flipped = {g: type("Wire", (), {"value": property(lambda self, w=w: 1 - w.value)})() for g, w in wires.items()}
    time.sleep(1)
    rest, a = listen(flipped, 3)
    tell("PRESS AND HOLD the screen")
    time.sleep(3)
    held, b = listen(flipped, 4)
    close(wires)
    irq = went_low(rest, held, a, b)
    try:
        orders = try_orders(sorted(TOUCH | set(irq)) if len(TOUCH | set(irq)) <= 6 else sorted(TOUCH))
    except Exception as e:                                 # still show what was heard
        print("Couldn't try the touch wires:", type(e).__name__, e)
        orders = []
    tell("Let go. Now wave at the sensor")
    wires = inputs(pull_up=False)
    time.sleep(1)
    seen, looks = listen(wires, 25)
    close(wires)
    tell("Finished")

    print("\n===== RESULT (paste from here) =====")
    print("LCD:", "ok" if lcd else "NOT working")
    print("Press felt on:", ", ".join(map(name, irq)) or "no pin")
    print("Always low even with nothing pressed:", ", ".join(name(g) for g in rest if rest[g][0] < .1 * a) or "none")
    for clk, cs, din, do in orders[:3]:
        print(f"Touch reads with: --clk {clk} --cs {cs} --din {din} --do {do}")
    if not orders:
        print("Touch reads with: no order of the wires")
    high = went_high(seen, looks)
    print("High while waving:", ", ".join(f"{name(g)} {100 * seen[g][0] // looks}%, changed {seen[g][1]}x" for g in high) or "no pin")
    sensor = [g for g in high if g not in TOUCH and g not in irq]
    if len(sensor) == 1 and SETTINGS.expanduser().is_file():
        save(sensor[0])
        print("Saved: the sensor is on", name(sensor[0]))
    print("===== END =====")


if __name__ == "__main__":
    main()

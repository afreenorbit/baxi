"""The touch layer of the LCD (an XPT2046 chip). Off until ~/.config/baxi/touch.json exists; touch_setup.py makes that file.

It holds the pins as GPIO numbers and how to turn a touch into a place on the picture:
    {"clk": 21, "cs": 18, "din": 20, "do": 19, "irq": 16, "fit": [[a, b, c], [d, e, f]]}
"""
import json
import threading
import time
from pathlib import Path

FILE = Path("~/.config/baxi/touch.json")
W, H = 320, 240
TAKEN = {8: "the LCD's CS", 25: "the LCD's DC", 27: "the LCD's RESET", 17: "the presence sensor", 24: "the presence sensor"}
LCD_BUS = {"clk": 11, "din": 10}                     # touch may share these two with the LCD
X, Y, Z1, Z2 = 0xD0, 0x90, 0xB0, 0xC0
PRESSED = 400


def problem(pins):
    """What's wrong with these pins, or None. Checked before any pin is used."""
    used = [pins.get(k) for k in ("clk", "cs", "din", "do")]
    if not all(isinstance(p, int) and 2 <= p <= 27 for p in used + ([pins["irq"]] if pins.get("irq") is not None else [])):
        return "clk, cs, din and do must be GPIO numbers from 2 to 27"
    everything = used + ([pins["irq"]] if pins.get("irq") is not None else [])
    if len(set(everything)) != len(everything):
        return "two touch wires can't use the same GPIO"
    for p in everything:
        if p in TAKEN:
            return f"GPIO {p} is already {TAKEN[p]}"
    shared = [pins[k] == LCD_BUS[k] for k in LCD_BUS]
    if any(p in LCD_BUS.values() for p in everything) and not (all(shared) and pins["do"] == 9):
        return "GPIO 10 and 11 belong to the LCD. Touch may share them only together: CLK on 11, DIN on 10 and DO on 9"
    return None


class HardwareBus:
    """Shares the LCD's SPI wires. The kernel keeps the two apart."""

    def __init__(self, pins):
        import spidev
        self.spi = spidev.SpiDev()
        self.spi.open(0, 1)
        self.spi.max_speed_hz = 1_000_000
        self.cs = None
        if pins["cs"] != 7:                                # GPIO 7 is the bus's own second CS
            from gpiozero import DigitalOutputDevice
            self.cs = DigitalOutputDevice(pins["cs"], initial_value=True)

    def read(self, command):
        if self.cs:
            self.cs.off()
        _, a, b = self.spi.xfer2([command, 0, 0])
        if self.cs:
            self.cs.on()
        return ((a << 8 | b) >> 3) & 0xFFF


class WireBus:
    """Touch on wires of its own, on any free pins."""

    def __init__(self, pins):
        from gpiozero import DigitalInputDevice, DigitalOutputDevice
        self.clk, self.din = DigitalOutputDevice(pins["clk"]), DigitalOutputDevice(pins["din"])
        self.cs, self.do = DigitalOutputDevice(pins["cs"], initial_value=True), DigitalInputDevice(pins["do"])

    def read(self, command):
        self.cs.off()
        for i in range(7, -1, -1):
            self.din.value = command >> i & 1
            self.clk.on()
            self.clk.off()
        self.din.off()
        value = 0
        for _ in range(16):                                # twelve bits of data, then four empty ones
            self.clk.on()
            self.clk.off()
            value = value << 1 | self.do.value
        self.cs.on()
        return value >> 4 & 0xFFF


def place(fit, raw):
    """A raw touch as (x, y) on the picture."""
    x, y = (a * raw[0] + b * raw[1] + c for a, b, c in fit)
    return min(W - 1, max(0, round(x))), min(H - 1, max(0, round(y)))


def make_fit(raw, shown):
    """The numbers that turn raw touches into places, from a few touches on known places. Any rotation works."""
    import numpy as np
    a = np.array([[x, y, 1] for x, y in raw], float)
    return [np.linalg.lstsq(a, np.array([p[i] for p in shown], float), rcond=None)[0].tolist() for i in (0, 1)]


class Touch:
    def __init__(self, pins, on_tap=None, bus=None):
        wrong = problem(pins)
        if wrong:
            raise ValueError(wrong)
        self.bus = bus or (HardwareBus if pins["clk"] == LCD_BUS["clk"] else WireBus)(pins)
        self.fit, self.on_tap = pins.get("fit"), on_tap
        self.steady, self.down = 0, False

    def raw(self):
        """(x, y) while a finger is down, otherwise None."""
        z1, z2 = self.bus.read(Z1), self.bus.read(Z2)
        if z1 in (0, 4095) or z1 + 4095 - z2 < PRESSED:    # 0 or 4095 is also what a loose wire gives
            return None
        got = [(self.bus.read(X), self.bus.read(Y)) for _ in range(5)]
        xs, ys = sorted(g[0] for g in got), sorted(g[1] for g in got)
        if xs[3] - xs[1] > 150 or ys[3] - ys[1] > 150:
            return None                                    # jumping about: a finger arriving or leaving
        return xs[2], ys[2]

    def step(self):
        """One look. Returns a place once for each tap, when the finger has settled."""
        raw = self.raw()
        self.steady = self.steady + 1 if (raw is not None) != self.down else 0
        if self.steady < 2:
            return None
        self.steady, self.down = 0, raw is not None
        return raw and place(self.fit, raw)

    def start(self):
        def loop():
            while True:
                try:
                    at = self.step()
                    if at:
                        self.on_tap(*at)
                except Exception as e:
                    print("Touch problem:", type(e).__name__, e)
                    time.sleep(5)
                time.sleep(0.03)
        threading.Thread(target=loop, daemon=True, name="touch").start()


def load(path=FILE):
    path = Path(path).expanduser()
    return json.loads(path.read_text("utf-8")) if path.is_file() else None

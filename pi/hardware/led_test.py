"""
LED neck ring test for the Raspberry Pi 5 (WS2812B 5 V pixel strip, 12 LEDs).

Uses the Pi 5's own PIO hardware through Adafruit's Pi 5 NeoPixel driver,
so no config.txt changes or overlays are needed.

Install once (in the BAXI venv):
    pip install adafruit-circuitpython-neopixel adafruit-blinka-raspberry-pi5-neopixel
Run:
    python led_test.py
If it says "permission denied" on /dev/pio0, run:
    sudo ~/baxi-venv/bin/python led_test.py
"""
import math
import time

import board
import neopixel

NUM_LEDS = 12
BRIGHTNESS = 0.3          # keep at 0.3 or lower while powered from the Pi
ORDER = neopixel.GRB      # if red/green are swapped, try neopixel.RGB

pixels = neopixel.NeoPixel(board.D12, NUM_LEDS, brightness=BRIGHTNESS,
                           auto_write=False, pixel_order=ORDER)


def fill(colour, seconds):
    pixels.fill(colour)
    pixels.show()
    time.sleep(seconds)


try:
    for name, colour in [("RED", (255, 0, 0)), ("GREEN", (0, 255, 0)),
                         ("BLUE", (0, 0, 255)), ("WHITE", (255, 255, 255))]:
        print("All LEDs", name)
        fill(colour, 1.5)

    print("Counting: one LED at a time (check all 12 light up)")
    for i in range(NUM_LEDS):
        pixels.fill((0, 0, 0))
        pixels[i] = (255, 120, 0)
        pixels.show()
        time.sleep(0.25)

    print("BAXI breathing (warm orange), 10 seconds")
    start = time.time()
    while time.time() - start < 10:
        level = (math.sin((time.time() - start) * 1.5) + 1) / 2   # 0..1
        fill((int(255 * level), int(110 * level), int(20 * level)), 0.03)
finally:
    fill((0, 0, 0), 0)
    print("Done, LEDs off.")

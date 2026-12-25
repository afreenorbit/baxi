"""
Minimal driver for SPI TFT displays (ILI9341 and ST7789), written for the Raspberry Pi 5.

Pure user-space: it only uses /dev/spidev0.0 and two GPIO pins (DC, RESET).
It does NOT install kernel drivers, overlays or framebuffer services, so it can't
break booting or Wi-Fi. If the display misbehaves, just stop the program.

Wiring (2.8" 240x320 ILI9341 board):  see WIRING_LCD.md
"""
import time

import numpy as np
import spidev
from gpiozero import DigitalOutputDevice

# ---- settings you may need to change (see WIRING_LCD.md, "If the picture looks wrong") ----
CONTROLLER = "ili9341"   # "ili9341" (most 2.8" red boards) or "st7789"
WIDTH, HEIGHT = 320, 240  # landscape
MADCTL = 0x28            # rotation: try 0x28, 0xE8, 0x48 or 0x88 if the face is rotated/mirrored
BGR = True               # set False if red and blue look swapped
INVERT = False           # set True if colours look like a photo negative (common on ST7789)
SPI_HZ = 32_000_000      # lower to 16_000_000 if the picture has noise or glitches
DC_PIN, RST_PIN = 25, 27  # BCM GPIO numbers (physical pins 22 and 13)


class LCD:
    def __init__(self):
        self.dc = DigitalOutputDevice(DC_PIN)
        self.rst = DigitalOutputDevice(RST_PIN, initial_value=True)
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)  # SPI0, CE0 (GPIO 8, physical pin 24)
        self.spi.max_speed_hz = SPI_HZ
        self.spi.mode = 0
        self._init()

    def _cmd(self, c, data=None):
        self.dc.off()
        self.spi.writebytes([c])
        if data:
            self.dc.on()
            self.spi.writebytes(list(data))

    def _init(self):
        self.rst.off(); time.sleep(0.02)
        self.rst.on(); time.sleep(0.15)
        self._cmd(0x01); time.sleep(0.15)          # software reset
        self._cmd(0x11); time.sleep(0.12)          # sleep out
        self._cmd(0x3A, [0x55])                    # 16-bit colour (RGB565)
        madctl = MADCTL | (0x08 if BGR else 0x00)
        self._cmd(0x36, [madctl])                  # rotation + colour order
        self._cmd(0x21 if INVERT else 0x20)        # inversion on/off
        self._cmd(0x13)                            # normal display mode
        self._cmd(0x29); time.sleep(0.05)          # display on

    def wake(self):
        """Sends the settings again, without the slow reset. A screen that is fine doesn't notice; one that a loose wire
        or a power dip has reset, and gone black, comes back."""
        self._cmd(0x11); time.sleep(0.006)         # sleep out
        self._cmd(0x3A, [0x55])
        self._cmd(0x36, [MADCTL | (0x08 if BGR else 0x00)])
        self._cmd(0x21 if INVERT else 0x20)
        self._cmd(0x13)
        self._cmd(0x29)                            # display on

    def show(self, image):
        """Send a PIL RGB image of WIDTH x HEIGHT to the screen."""
        a = np.asarray(image.convert("RGB"), dtype=np.uint16)
        rgb565 = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
        data = rgb565.astype(">u2").tobytes()
        self._cmd(0x2A, [0, 0, (WIDTH - 1) >> 8, (WIDTH - 1) & 0xFF])    # columns
        self._cmd(0x2B, [0, 0, (HEIGHT - 1) >> 8, (HEIGHT - 1) & 0xFF])  # rows
        self._cmd(0x2C)                                                  # write memory
        self.dc.on()
        self.spi.writebytes2(data)

    def off(self):
        self._cmd(0x28)  # display off
        self.spi.close()


if __name__ == "__main__":
    # Colour test: red, green, blue, white, then black. Run with:  python lcd.py
    from PIL import Image

    lcd = LCD()
    for name, colour in [("red", (255, 0, 0)), ("green", (0, 255, 0)),
                         ("blue", (0, 0, 255)), ("white", (255, 255, 255)),
                         ("black", (0, 0, 0))]:
        print("Showing", name)
        lcd.show(Image.new("RGB", (WIDTH, HEIGHT), colour))
        time.sleep(1.5)
    print("Colour test done.")

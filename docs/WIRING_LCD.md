# Connecting the 2.8" SPI LCD safely (no reflash this time)

Display: 2.8" TFT SPI, 240x320 (usually an **ILI9341** red board with an SD slot and touch pins).

## Why the Wi-Fi broke last time, and how we avoid it

We checked the old card: the boot settings were clean, so the cause was one of these.
The rules below block all of them.

| Likely cause | Rule this time |
|---|---|
| Pulling power while the Pi was running, which corrupts the SD card | Always shut down first (rule 2) |
| A wiring mistake (5 V on a signal pin, or a short) crashing the Pi | Wire with power OFF, check against the table, send a photo first (rules 3–4) |
| An LCD "install script" (LCD-show etc.) changing system files | Never run them. BAXI drives the screen from Python only (rule 5) |

## The 6 rules

1. **Back up the SD card once** (≈15 min). If anything ever goes wrong, you restore this backup
   instead of redoing every setup step. See "Backup" below.
2. **Shut down before touching any wire:** run `sudo shutdown now` (or press the Pi's power button),
   wait until **only the red light** is on, *then* unplug the power.
3. **Never connect 5 V to anything except a VCC pin.** All display wires go to 3.3 V, GND or GPIO pins.
4. **Wire with the power off, check every wire against the table, and send a photo before powering on.**
5. **Don't run any LCD script** from the seller (LCD-show, LCD28-show, etc.) and **don't add any
   `dtoverlay=...` line for the display** to `config.txt`. The only system change is turning SPI on.
6. **First power-on: watch the Pi.** If the green light doesn't flicker normally, or anything gets hot,
   unplug immediately.

## Wiring table (power OFF while wiring)

Use **female-to-female** jumper wires. Pin numbers are the **physical pin numbers** on the Pi header
(pin 1 is at the end of the header **away from the USB ports**, in the row **closer to the middle
of the board**, and has a square solder pad underneath). Odd pins (1, 3, 5…) are the inner row,
even pins (2, 4, 6…) are the outer row along the board edge.

| LCD pin | Connect to Pi pin | Pi pin name |
|---|---|---|
| VCC | **Pin 17** | 3.3 V |
| GND | **Pin 20** | GND |
| CS | **Pin 24** | GPIO 8 (SPI CE0) |
| RESET (RST) | **Pin 13** | GPIO 27 |
| DC (or RS / A0) | **Pin 22** | GPIO 25 |
| SDI (MOSI) | **Pin 19** | GPIO 10 (SPI MOSI) |
| SCK | **Pin 23** | GPIO 11 (SPI SCLK) |
| LED (backlight) | **Pin 1** | 3.3 V |
| SDO (MISO) | *not connected* | |
| T_CLK, T_CS, T_DIN, T_DO, T_IRQ | *not connected* | (touch, not used) |
| SD card pins (SD_CS etc.) | *not connected* | |

Pin names differ a little between boards. If your board's labels don't match this table,
**stop and send me a photo of the pin labels.**

## Touch (optional)

Baxi can use the touch layer: YES, NO and the four reasons work as buttons, and a touch anywhere else is **Talk**. It stays off until you
run `touch_setup.py` on the Pi and touch four crosses. It refuses pins the LCD or the sensor uses.

| LCD pin | Connect to Pi pin | Pi pin name |
|---|---|---|
| T_CLK | **Pin 40** | GPIO 21 |
| T_CS | **Pin 12** | GPIO 18 |
| T_DIN | **Pin 38** | GPIO 20 |
| T_DO (or T_OUT) | **Pin 35** | GPIO 19 |
| T_IRQ | **Pin 36** | GPIO 16 (not used yet) |

```bash
cd ~/baxi2 && ~/baxi-venv/bin/python touch_setup.py
```

No touch felt? `~/baxi-venv/bin/python find_wires.py` watches every free pin and shows where the wires really are. Turn it off with `--off`. **Code:** `pi/baxi/touch.py`, `screens.touched`, `tap` in `baxi_server.py`.

## Steps

### 1. Turn on SPI (one safe setting) — Pi powered on, nothing connected
```bash
sudo raspi-config nonint do_spi 0
```
```bash
sudo apt install -y python3-spidev python3-gpiozero python3-lgpio python3-pil python3-numpy
```
Then shut down:
```bash
sudo shutdown now
```
Wait for **only the red light**, then unplug the power.

### 2. Wire the display using the table above. Send a photo before powering on.

### 3. Power on and run the colour test
```bash
source ~/baxi-venv/bin/activate
cd ~/baxi2
python -m baxi.lcd
```
You should see **red, green, blue, white, black**, 1.5 seconds each.

### 4. Run BAXI with the face
```bash
cd ~/baxi2 && python baxi_server.py
```
The eyes appear, blink and look around. Talk to BAXI from the laptop and the eyes react.
The laptop page shows a live copy of the screen.

## If the picture looks wrong

All fixes are settings at the top of `lcd.py`. Edit with `nano ~/baxi2/baxi/lcd.py`, save, run again.

| What you see | Fix |
|---|---|
| Backlight on but screen stays **white** | Check CS, DC, RESET, SDI, SCK wires. Then try `SPI_HZ = 16_000_000` |
| Red shows as **blue** (and blue as red) | `BGR = False` |
| Colours look like a **negative** | `INVERT = True` |
| Face is **rotated or mirrored** | Try `MADCTL = 0xE8`, then `0x48`, then `0x88` |
| Only part of the screen updates | Your board may be an ST7789: `CONTROLLER = "st7789"`, `INVERT = True` |
| Screen is **dark** (no backlight) | Check the LED wire to pin 1 |
| `No such file /dev/spidev0.0` | SPI isn't on: repeat step 1 and reboot |

## Backup (do this once, now that everything works)

On Windows, with the Pi **shut down** and the card in the laptop:
1. Install **Win32 Disk Imager** (win32diskimager on SourceForge).
2. Run it as administrator. Pick the card's drive letter, type a file name such as
   `baxi_backup.img`, tick **"Read Only Allocated Partitions"**, and click **Read**.
3. To restore later: same program, pick the `.img`, click **Write**.

The backup contains your Wi-Fi password and keys, so keep it on your own laptop only.

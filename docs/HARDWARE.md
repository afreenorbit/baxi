# Optional robot parts

Everything here is **off** until `pi/hardware/hardware_settings.json` turns it on, and none of it is tested on the robot yet.
Try each part alone first. Without `--hardware`, `try_part.py` only simulates. On the Pi:

```bash
cd ~/baxi2 && source ~/baxi-venv/bin/activate
python hardware/try_part.py servo
```

Turn a part on by setting its `enabled` to `true`, then restart Baxi.

## Head (two servos)

**Before you start:** the PCA9685 board needs 3.3 V on VCC from the Pi, a separate regulated 5 V supply for the motors on V+, and
a common ground. Check the wire order. Leave the horns off for the first test.

```bash
pip install adafruit-circuitpython-servokit
python hardware/try_part.py servo --hardware --channel 0
```

Test channel 1 the same way, then set `channels` to `[0, 1]`. The angles (75 to 105) are careful starting values, not measured
limits: fit the head, then find the real limits slowly.

## Lights

GPIO 12 (physical pin 32), through the level shifter, with their own supply and a common ground.

```bash
pip install adafruit-circuitpython-neopixel adafruit-blinka-raspberry-pi5-neopixel
ls -l /dev/pio0
python hardware/try_part.py leds --hardware
```

If `/dev/pio0` is missing, update the Pi's system; don't use an older light library on a Pi 5. Brightness starts at 0.10 and
can't go above 0.30. `led_test.py` is a separate colour test. Idle is amber, listening blue, thinking purple, speaking green.

## Help button

GPIO 22 (physical pin **15**, not pin 22) to GND.

```bash
python hardware/try_part.py button --hardware --seconds 15
```

A press makes Baxi ask what you need. **It never contacts anyone** and is not an emergency alarm.

## Robot speaker

**Blocked:** the bare 8 ohm, 0.5 W speaker needs an amplifier or a USB sound card. Never connect it to the Pi's pins. Then find its
name with `aplay -l`, and set `speaker.device` (such as `plughw:CARD=NAME,DEV=0`). Volume starts at 0.10, at most 0.30. The laptop
still plays the same voice, so mute one of them.

## Clock with a battery (DS3231)

```bash
python hardware/rtc.py
python hardware/rtc.py --write
```

Writing works only when the Pi's own time is right. Until a battery is fitted and a real power cut is tested, leave
`battery_backup_verified` as `false` and don't install `rtc_restore.service.example`.

## Presence sensor

OUT goes to pin 11 (GPIO 17) or pin 18 (GPIO 24). `~/baxi-venv/bin/python ~/baxi2/find_sensor.py` finds out which and saves it.

## Touch sensor

Pick a free 3.3 V pin, put it in the settings, then `python hardware/try_part.py touch --hardware`. Nothing happens on a touch yet.

## Camera on the Pi

It isn't working at the moment, so the laptop recognises faces. If it is repaired, install `python3-picamera2`, copy the `laptop` folder
to the Pi and run `python face_to_pi.py --camera picamera --no-window --pi http://127.0.0.1:5000`.

## Reminder at the exact start

Baxi reminds you 20 and 5 minutes before events. Set `BAXI_ALERT_AT_START=1` in `baxi2.env` for one more at the start.

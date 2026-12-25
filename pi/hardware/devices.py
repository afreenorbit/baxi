"""Opt-in device adapters. No hardware imports occur until an adapter is enabled."""
import array
import io
import math
import subprocess
import threading
import time
import wave


class Head:
    def __init__(self, cfg, hardware=False, kit=None):
        self.cfg, self.hardware = cfg, hardware
        lo, hi, center = cfg['min_angle'], cfg['max_angle'], cfg['center']
        if not 0 <= lo <= center <= hi <= 180:
            raise ValueError('Invalid servo angle limits')
        if not 0 < cfg['step_degrees'] <= 5 or not 0.01 <= cfg['step_seconds'] <= 1:
            raise ValueError('Invalid servo movement speed')
        if not 500 <= cfg['min_pulse_us'] < cfg['max_pulse_us'] <= 2500:
            raise ValueError('Invalid pulse widths')
        channels = cfg['channels']
        if not channels or len(set(channels)) != len(channels) or any(type(c) is not int or not 0 <= c < 16 for c in channels):
            raise ValueError('Choose distinct PCA9685 channels 0..15')
        self.kit, self.position = kit, {c: center for c in channels}
        if hardware and kit is None:
            from adafruit_servokit import ServoKit
            self.kit = ServoKit(channels=16, frequency=50)
        if hardware:
            for channel in channels:
                servo = self.kit.servo[channel]
                servo.actuation_range = 180
                servo.set_pulse_width_range(cfg['min_pulse_us'], cfg['max_pulse_us'])

    def move(self, channel, target, stop=None):
        if channel not in self.position:
            raise ValueError('Channel is not configured')
        if not self.cfg['min_angle'] <= target <= self.cfg['max_angle']:
            raise ValueError('Target exceeds configured limits')
        if not self.hardware:
            self.position[channel] = target
            print('DRY RUN servo', channel, '->', target)
            return
        value = self.position[channel]
        # The first command assumes a horn-off bench test; physical position is unknown.
        while abs(value - target) > 0.001:
            if stop and stop.is_set():
                return
            delta = min(self.cfg['step_degrees'], abs(target - value))
            value += delta if target > value else -delta
            self.kit.servo[channel].angle = value
            self.position[channel] = value
            if stop:
                stop.wait(self.cfg['step_seconds'])
            else:
                time.sleep(self.cfg['step_seconds'])
        self.kit.servo[channel].angle = target

    def gesture(self, state, stop=None):
        center = self.cfg['center']
        channel = self.cfg['channels'][0]
        amount = 5 if state in {'speaking', 'reminder', 'help'} else 0
        for target in ([center - amount, center + amount, center] if amount else [center]):
            target = max(self.cfg['min_angle'], min(self.cfg['max_angle'], target))
            self.move(channel, target, stop)
            if stop and stop.is_set():
                break

    def close(self):
        if self.hardware and self.kit:
            for channel in self.position:
                self.kit.servo[channel].angle = None


COLORS = {'idle': (255, 100, 10), 'listening': (0, 140, 255),
          'thinking': (150, 40, 255), 'speaking': (20, 220, 80),
          'reminder': (255, 130, 0), 'help': (255, 30, 0),
          'error': (255, 0, 0), 'away': (0, 0, 0)}


def led_color(state, elapsed):
    base = COLORS.get(state, COLORS['idle'])
    level = 0.35 + 0.65 * (1 + math.sin(elapsed * 2)) / 2
    return tuple(int(x * level) for x in base)


class Lights:
    def __init__(self, cfg, hardware=False):
        self.pixels = None
        if not 0 <= cfg['brightness'] <= 0.30 or not 1 <= cfg['count'] <= 64:
            raise ValueError('Check LED count / brightness (maximum 0.30)')
        if cfg['gpio'] != 12:
            raise ValueError('This build reserves GPIO12 for LEDs; review wiring before changing it')
        if cfg['order'] not in {'GRB', 'RGB'}:
            raise ValueError('Unsupported pixel order')
        if hardware:
            from pathlib import Path
            if not Path('/dev/pio0').exists():
                raise RuntimeError('Pi 5 PIO driver missing: check firmware/kernel and /dev/pio0')
            import board
            import neopixel
            self.pixels = neopixel.NeoPixel(board.D12, cfg['count'], brightness=cfg['brightness'],
                                           auto_write=False, pixel_order=getattr(neopixel, cfg['order']))

    def show(self, state, elapsed=0):
        color = led_color(state, elapsed)
        if self.pixels:
            self.pixels.fill(color)
            self.pixels.show()
        return color

    def close(self):
        if self.pixels:
            self.pixels.fill((0, 0, 0))
            self.pixels.show()
            self.pixels.deinit()


def quiet_wav(data, volume):
    """Attenuate signed 16-bit WAV data; reject formats rather than corrupting audio."""
    if not 0 <= volume <= 0.30:
        raise ValueError('Staging volume must be between 0 and 0.30')
    with wave.open(io.BytesIO(data), 'rb') as reader:
        params = reader.getparams()
        if params.sampwidth != 2 or params.comptype != 'NONE':
            raise ValueError('Expected uncompressed 16-bit PCM WAV')
        samples = array.array('h', reader.readframes(reader.getnframes()))
    import sys
    if sys.byteorder != 'little':
        samples.byteswap()
    for i in range(len(samples)):
        samples[i] = round(samples[i] * volume)
    if sys.byteorder != 'little':
        samples.byteswap()
    out = io.BytesIO()
    with wave.open(out, 'wb') as writer:
        writer.setparams(params)
        writer.writeframes(samples.tobytes())
    return out.getvalue()


class Speaker:
    def __init__(self, cfg, hardware=False):
        if not 0 <= cfg['volume'] <= 0.30:
            raise ValueError('Staging volume limit exceeded')
        if hardware and not cfg['device']:
            raise ValueError('Set an explicit ALSA device after testing aplay -l')
        self.cfg, self.hardware = cfg, hardware

    def play(self, data):
        scaled = quiet_wav(data, self.cfg['volume'])
        if self.hardware:
            subprocess.run(['aplay', '-q', '-D', self.cfg['device']], input=scaled,
                           check=True, timeout=45, stdout=subprocess.DEVNULL)
        return scaled


class HelpButton:
    """Local help request only: never calls, texts or emails anyone."""
    def __init__(self, cfg, callback, hardware=False):
        self.device = None
        self.lock = threading.Lock()
        self.last_press = -float('inf')
        self.cooldown, self.callback = cfg['cooldown_seconds'], callback
        if cfg['gpio'] != 22 or self.cooldown < 1:
            raise ValueError('Expected GPIO22 and cooldown >= 1 second')
        if hardware:
            from gpiozero import Button
            self.device = Button(cfg['gpio'], pull_up=True, bounce_time=0.08)
            self.device.when_pressed = self.press

    def press(self):
        with self.lock:
            now = time.monotonic()
            if now - self.last_press < self.cooldown:
                return False
            self.last_press = now
        self.callback()
        return True

    def close(self):
        if self.device:
            self.device.close()

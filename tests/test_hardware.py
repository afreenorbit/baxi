import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pi'))
from hardware.devices import Head, Lights, HelpButton, quiet_wav, led_color
from hardware.runtime import HardwareRuntime
from hardware.rtc import find_ds3231

CFG = json.loads((ROOT / 'pi/hardware/hardware_settings.json').read_text())


class DeviceTests(unittest.TestCase):
    def test_servo_simulation_bounds(self):
        head = Head(CFG['servos'])
        head.move(0, 95)
        self.assertEqual(head.position[0], 95)
        with self.assertRaises(ValueError):
            head.move(0, 180)
        with self.assertRaises(ValueError):
            head.move(1, 90)
    def test_invalid_servo_config_rejected(self):
        for override in [{'min_angle': 100}, {'step_degrees': 0}, {'channels': [0, 0]}]:
            with self.assertRaises(ValueError):
                Head(dict(CFG['servos'], **override))
    def test_led_simulation_and_brightness_limit(self):
        lights = Lights(CFG['leds'])
        self.assertEqual(lights.show('away'), (0, 0, 0))
        with self.assertRaises(ValueError):
            Lights(dict(CFG['leds'], brightness=1))
    def test_led_palette_values_bounded(self):
        for state in ['idle', 'listening', 'thinking', 'speaking', 'reminder', 'error', 'away']:
            for elapsed in [0, 0.3, 1, 9]:
                self.assertTrue(all(0 <= c <= 255 for c in led_color(state, elapsed)))
    def test_button_cooldown_and_no_external_action(self):
        calls = []
        button = HelpButton(CFG['button'], lambda: calls.append('local'))
        self.assertTrue(button.press())
        self.assertFalse(button.press())
        self.assertEqual(calls, ['local'])
    def test_wav_attenuation_preserves_format(self):
        raw = io.BytesIO()
        with wave.open(raw, 'wb') as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(16000)
            writer.writeframes(struct.pack('<hh', 10000, -10000))
        result = quiet_wav(raw.getvalue(), 0.1)
        with wave.open(io.BytesIO(result), 'rb') as reader:
            self.assertEqual(reader.getframerate(), 16000)
            self.assertEqual(struct.unpack('<hh', reader.readframes(2)), (1000, -1000))
        with self.assertRaises(ValueError):
            quiet_wav(raw.getvalue(), 1)
    def test_runtime_defaults_do_not_enable_hardware(self):
        runtime = HardwareRuntime(ROOT / 'pi/hardware/hardware_settings.json')
        try:
            self.assertEqual(runtime.health()['enabled'], [])
            self.assertFalse(runtime.play(b'not needed when disabled'))
            runtime.set_state('listening')
        finally:
            runtime.close()
    def test_runtime_invalid_config_does_not_crash_server(self):
        with tempfile.TemporaryDirectory() as temp:
            runtime = HardwareRuntime(Path(temp) / 'missing.json')
            self.assertIn('config', runtime.health()['errors'])
            runtime.close()
    def test_rtc_identification_avoids_pi5_internal_clock(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, driver in [('rtc0', 'rpi-rtc soc@107c000000:rpi_rtc'), ('rtc1', 'rtc-ds1307 1-0068')]:
                folder = root / name
                folder.mkdir()
                (folder / 'name').write_text(driver)
            self.assertEqual(find_ds3231(root), '/dev/rtc1')


if __name__ == '__main__':
    unittest.main()

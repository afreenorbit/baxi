import io
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pi"))
import pi_audio


def frame(level):
    return struct.pack("<" + "h" * 1600, *([level] * 1600))


class FakeRecorder:
    def __init__(self, data):
        self.stdout = io.BytesIO(data)
        self.stderr = io.BytesIO()
        self.terminated = False

    def terminate(self):
        self.terminated = True

    def communicate(self, timeout=None):
        return b"", b""


class PiAudioTests(unittest.TestCase):
    def test_rms_and_wav_format(self):
        self.assertEqual(pi_audio.rms(frame(1000)), 1000)
        with wave.open(io.BytesIO(pi_audio.wav_from_pcm(frame(1000))), "rb") as reader:
            self.assertEqual((reader.getnchannels(), reader.getframerate(), reader.getsampwidth()),
                             (1, 16000, 2))

    def test_voice_trigger_stops_after_silence(self):
        recorder = FakeRecorder(frame(0) * 3 + frame(1200) * 6 + frame(0) * 9)
        with patch.object(pi_audio.subprocess, "Popen", return_value=recorder):
            result = pi_audio.capture("plughw:CARD=Mic,DEV=0", 550, 12)
        self.assertTrue(recorder.terminated)
        with wave.open(io.BytesIO(result), "rb") as reader:
            self.assertGreater(reader.getnframes(), 1600 * 6)

    def test_announcement_leaves_capture_before_playback(self):
        recorder = FakeRecorder(frame(0) * 10)
        with patch.object(pi_audio.subprocess, "Popen", return_value=recorder):
            result = pi_audio.capture("plughw:CARD=Mic,DEV=0", 550, 12,
                                      lambda: ({"X-Reply": "Reminder"}, b"wav"))
        self.assertEqual(result[0]["X-Reply"], "Reminder")
        self.assertTrue(recorder.terminated)


if __name__ == "__main__":
    unittest.main()

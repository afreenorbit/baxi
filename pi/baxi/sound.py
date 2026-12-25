"""Small jobs on WAV recordings: make quiet speech louder, cut long ones, join pieces."""
import io
import math
import wave

import numpy as np


def seconds(wav):
    with wave.open(io.BytesIO(wav), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def pack(frames, rate):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return out.getvalue()


def _open(wav):
    with wave.open(io.BytesIO(wav), "rb") as w:
        return w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())


def louder(wav):
    """One channel at a good volume, or None if it's too short or too quiet to hold any words."""
    channels, width, rate, frames = _open(wav)
    if width != 2:
        return wav
    pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
    if channels > 1:
        pcm = pcm.reshape(-1, channels).mean(axis=1)
    peak = float(np.abs(pcm).max()) if len(pcm) else 0.0
    if len(pcm) < rate * .3 or peak < 300:
        return None
    pcm = np.clip(pcm * min(20.0, 26000.0 / peak), -32768, 32767).astype(np.int16)
    return pack(pcm.tobytes(), rate)


def split(wav, longest=28):
    """Pieces of at most `longest` seconds, because Saaras takes up to 30 seconds at a time."""
    channels, width, rate, frames = _open(wav)
    if channels != 1 or width != 2 or len(frames) <= longest * rate * width:
        return [wav]
    samples = len(frames) // width                         # equal pieces, so the last one is never a useless scrap
    size = math.ceil(samples / math.ceil(samples / (longest * rate))) * width
    return [pack(frames[i:i + size], rate) for i in range(0, len(frames), size)]


def join(wavs):
    if len(wavs) == 1:
        return wavs[0]
    parts = [_open(w) for w in wavs]
    return pack(b"".join(p[3] for p in parts), parts[0][2])

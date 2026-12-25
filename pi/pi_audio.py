"""Use a Pi USB microphone for BAXI input and an optional Pi audio device for output.

Requires alsa-utils (arecord/aplay). Run alongside baxi_server.py. No laptop app
is needed for capture. Without --output, replies and reminders print as text.
"""
import argparse
from array import array
from collections import deque
import io
import math
import os
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote
from urllib.request import Request, urlopen
import wave


RATE = 16000
FRAME_MS = 100
FRAME_BYTES = RATE * FRAME_MS // 1000 * 2


def wav_from_pcm(pcm):
    out = io.BytesIO()
    with wave.open(out, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(RATE)
        writer.writeframes(pcm)
    return out.getvalue()


def rms(frame):
    samples = array("h")
    samples.frombytes(frame)
    if sys.byteorder != "little":
        samples.byteswap()
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples)) if samples else 0


def capture(device, threshold, max_seconds, event_check=None, on_start=None):
    """Return one voice-triggered WAV, or an announcement to deliver."""
    command = ["arecord", "-q", "-D", device, "-f", "S16_LE", "-r", str(RATE),
               "-c", "1", "-t", "raw"]
    recorder = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lead = deque(maxlen=3)
    chunks = []
    high = silent = frames = voiced = 0
    started = False
    try:
        while True:
            frame = recorder.stdout.read(FRAME_BYTES)
            if len(frame) != FRAME_BYTES:
                error = recorder.stderr.read().decode(errors="replace").strip()
                raise RuntimeError("Microphone stopped: " + (error or "no audio received"))
            frames += 1
            level = rms(frame)
            if not started:
                lead.append(frame)
                high = high + 1 if level >= threshold else 0
                if high >= 2:
                    started = True
                    chunks.extend(lead)
                    if on_start:
                        on_start()
                    print("Speech detected; recording...", flush=True)
                elif event_check and frames % 10 == 0:
                    event = event_check()
                    if event:
                        return event
            else:
                chunks.append(frame)
                if level >= threshold:
                    voiced += 1
                silent = silent + 1 if level < threshold else 0
                if silent >= 9 or len(chunks) * FRAME_MS >= max_seconds * 1000:
                    # Skip accidental short noises; keep the listener running.
                    if voiced < 4:
                        return None
                    return wav_from_pcm(b"".join(chunks))
    finally:
        recorder.terminate()
        try:
            recorder.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            recorder.kill()
            recorder.communicate()


def call(server, path, body=None, timeout=10):
    headers = {"X-Baxi-Key": os.environ.get("BAXI_KEY", "")}
    if body is not None:
        headers["Content-Type"] = "audio/wav"
    request = Request(server + path, data=body, headers=headers)
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.headers, response.read()


def play(wav_bytes, device):
    result = subprocess.run(["aplay", "-q", "-D", device, "-t", "wav", "-"],
                            input=wav_bytes, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, timeout=60)
    if result.returncode:
        raise RuntimeError("Playback failed: " + result.stderr.decode(errors="replace").strip())


def deliver(headers, audio, output):
    heard = unquote(headers.get("X-Transcript", ""))
    reply = unquote(headers.get("X-Reply", ""))
    if heard:
        print("You:", heard, flush=True)
    print("BAXI:", reply or "(no reply text)", flush=True)
    if output and audio:
        play(audio, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default="http://127.0.0.1:5000")
    parser.add_argument("--input", help="ALSA capture name, e.g. plughw:CARD=Device,DEV=0")
    parser.add_argument("--output", help="ALSA playback name; omit until a speaker is connected")
    parser.add_argument("--threshold", type=int, default=550,
                        help="Voice trigger RMS level; adjust after testing the mic (default 550)")
    parser.add_argument("--max-seconds", type=int, default=12)
    parser.add_argument("--list-devices", action="store_true")
    parser.add_argument("--record-test", metavar="WAV_FILE",
                        help="Capture one utterance locally without sending it")
    parser.add_argument("--play-test", metavar="WAV_FILE",
                        help="Play a local WAV through --output")
    args = parser.parse_args()
    if args.list_devices:
        for command in (["arecord", "-l"], ["aplay", "-l"]):
            print("$", " ".join(command), flush=True)
            subprocess.run(command, check=False)
        return
    if args.play_test:
        if not args.output:
            parser.error("--play-test requires --output")
        with open(args.play_test, "rb") as file:
            play(file.read(), args.output)
        print("Playback test finished")
        return
    if not args.input:
        parser.error("--input is required for capture")
    if args.threshold <= 0 or not 1 <= args.max_seconds <= 30:
        parser.error("threshold must be positive; max-seconds must be 1..30")
    if args.record_test:
        print("Speak once. Waiting for voice...", flush=True)
        wav = None
        while wav is None:
            wav = capture(args.input, args.threshold, args.max_seconds)
        with open(args.record_test, "wb") as file:
            file.write(wav)
        with wave.open(io.BytesIO(wav), "rb") as reader:
            print("Saved", args.record_test, "-", round(reader.getnframes() / RATE, 1),
                  "seconds, RMS", round(rms(reader.readframes(reader.getnframes()))))
        return
    server = args.server.rstrip("/")
    print("Listening on", args.input, "| playback:", args.output or "text only", flush=True)
    print("Speak naturally; pause for about one second to send. Ctrl+C stops.", flush=True)

    def poll_event():
        status, headers, audio = call(server, "/events", timeout=5)
        if status == 204:
            return None
        return headers, audio

    try:
        while True:
            try:
                result = capture(args.input, args.threshold, args.max_seconds, poll_event,
                                 lambda: call(server, "/state", b"listening", timeout=5))
                if isinstance(result, tuple):
                    deliver(result[0], result[1], args.output)
                    continue
                if result is None:
                    continue
                _, headers, audio = call(server, "/talk", result, timeout=90)
                deliver(headers, audio, args.output)
            except (OSError, HTTPError, URLError, RuntimeError, subprocess.TimeoutExpired) as error:
                print("Audio client error:", error, file=sys.stderr, flush=True)
                time.sleep(2)
    except KeyboardInterrupt:
        print("\nAudio client stopped")


if __name__ == "__main__":
    main()

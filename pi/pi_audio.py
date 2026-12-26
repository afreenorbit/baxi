"""Use a Pi USB microphone for BAXI input and an optional Pi audio device for output.

    python pi_audio.py --laptop      the Pi listens, and the laptop page talks (start_pi.sh runs this)

Requires alsa-utils (arecord/aplay). Run alongside baxi_server.py. No laptop app
is needed for capture. Without --output, replies and reminders print as text.
"""
import argparse
from array import array
from collections import deque
import io
import json
import math
import os
import re
import subprocess
import sys
import threading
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


# ---------------------------------------------------------- the Pi listens, the laptop talks ---
SLICE_MS = 60
USUAL = 60.0                               # seconds at most in one go, but a note may be longer: then the server says so
SLICE_BYTES = RATE * SLICE_MS // 1000 * 2


class SilenceWatch:
    """Notices when someone has stopped talking. The same rules as SilenceWatch in laptop/ui/index.html. Loudness is 0 to 1, times are seconds.

    The room is the quietest moment of the last 4 seconds until you start, and of the last 15 after that, so your own voice is never taken
    for the room. Starting takes a clear voice; going on takes much less, because people get softer towards the end of a sentence.
    Going on looks at half a second at a time, without its two loudest moments: a fan is never quite steady, and a key press isn't a voice.
    Judged moment by moment, a fan sounded like someone who never stops, and Baxi waited a whole minute."""

    def __init__(self, now, silence=5.0):
        self.voice_at, self.silence, self.spoke, self.run, self.recent, self.loudest = now, silence, False, 0, deque(), 0.0
        self.last, self.steady, self.voice = deque(maxlen=8), deque(), 0.0

    def hear(self, loudness, now):
        self.recent.append((now, loudness))
        while now - self.recent[0][0] > (15 if self.spoke else 4):
            self.recent.popleft()
        self.room = min(0.02, max(0.001, min(x for _, x in self.recent)))
        self.loudest = max(self.loudest, loudness)
        self.last.append(loudness)
        smooth = sum(sorted(self.last)[:6]) / min(6, len(self.last))
        self.steady.append((now, smooth))
        while now - self.steady[0][0] > (15 if self.spoke else 4):
            self.steady.popleft()
        if not self.spoke:
            self.run = self.run + 1 if loudness > max(0.005, self.room * 2.5) else 0
            if self.run >= 3:                              # a single click or tap is not speech
                self.spoke, self.voice_at = True, now
        else:
            self.voice = max(self.voice * 0.998, smooth)   # how loud they usually are
            hum = min(0.02, max(0.001, min(x for _, x in self.steady)))
            if smooth > max(0.002, hum * 1.7, self.voice * 0.1):
                self.voice_at = now
        return self.spoke and now - self.voice_at >= self.silence


def find_microphone():
    """The first microphone plugged into the Pi, by name, so its number may change."""
    listed = subprocess.run(["arecord", "-l"], capture_output=True, text=True).stdout
    m = re.search(r"^card \d+: (\S+) \[.*?\], device (\d+):", listed, re.M)
    return f"plughw:CARD={m[1]},DEV={m[2]}" if m else None


class Turns:
    """Cuts one turn of speech out of the sound, but only while the server says the mic is open."""

    def __init__(self, silence=5.0, longest=USUAL):
        self.silence, self.longest, self.woke, self.levels = silence, longest, False, ""
        self.reset()

    def reset(self):
        self.watch, self.pcm, self.now, self.lead = None, [], 0.0, deque(maxlen=8)

    @property
    def hearing(self):
        return bool(self.watch and self.watch.spoke)

    def add(self, piece, state):
        """A WAV when someone has finished talking, otherwise None."""
        if state not in ("open", "hearing", "send", "ear") or (state == "open" and self.hearing and self.confirmed):
            self.reset()                                   # shut, or shut and opened again: forget what was heard
        if state in ("off", "thinking"):
            return None
        self.now += SLICE_MS / 1000
        self.watch = self.watch or SilenceWatch(self.now, self.silence)
        # Quick to notice a bare "hello Baxi", but as patient as ever with a whole sentence that starts with it.
        greeting = state == "ear" and len(self.pcm) * SLICE_MS / 1000 - (self.now - self.watch.voice_at) < 2
        self.watch.silence = min(1.0, self.silence) if greeting else self.silence
        done = self.watch.hear(rms(piece) / 32768, self.now)
        if not self.hearing:
            self.confirmed = False
            self.lead.append(piece)
            return None
        if not self.pcm:
            self.pcm.extend(self.lead)
        self.pcm.append(piece)
        self.confirmed = self.confirmed or state in ("hearing", "send")
        if not (done or state == "send" or len(self.pcm) * SLICE_MS / 1000 >= (30 if state == "ear" else self.longest)):
            return None
        self.woke = state == "ear"
        self.levels = f"voice {self.watch.loudest:.3f}, room {self.watch.room:.3f}"
        quiet = max(0, int((self.now - self.watch.voice_at - 1.2) * 1000 / SLICE_MS))      # leave out the silence at the end
        wav = wav_from_pcm(b"".join(self.pcm[:len(self.pcm) - quiet]))
        self.reset()
        return wav


def listen_for_laptop(server, device, silence):
    """Runs until stopped. Sound leaves this program only while the mic is open, and only for one turn at a time."""
    turns, shared = Turns(silence), {"state": "off", "hearing": False, "told": None, "longest": USUAL}

    def ask():
        while True:
            try:
                _, _, body = call(server, f"/mic?hearing={int(shared['hearing'])}", timeout=4)
                answer = json.loads(body)
                shared["state"], shared["longest"] = answer["state"], answer.get("longest") or USUAL
                shared["told"] = None
            except (OSError, ValueError) as error:         # the server is starting, or has stopped
                shared["state"] = "off"
                if shared["told"] is None and not isinstance(getattr(error, "reason", None), ConnectionRefusedError):
                    print("Microphone: can't reach Baxi:", error, flush=True)
                shared["told"] = True
            time.sleep(0.2)

    def send(wav, woke):
        try:
            status, _, body = call(server, "/pi_talk" + "?wake=1" * woke, wav, timeout=120)
            if status != 200:
                return None if woke else print("(only noise)", flush=True)
            got = json.loads(body)
            print(f"({(len(wav) - 44) / 2 / RATE:.1f}s of sound, {turns.levels})", flush=True)
            print("You:", got["heard"] or "(no words) Baxi said: " + got["reply"], flush=True)
            if got.get("english"):
                print("     in English:", got["english"], flush=True)
            if got["heard"]:
                print("BAXI:", got["reply"], flush=True)
            if len(got["seconds"]) == 3:
                print("     to hear {}s, think {}s, make the voice {}s".format(*got["seconds"]), flush=True)
        except (OSError, ValueError, KeyError) as error:
            print("Microphone: that didn't reach Baxi:", error, flush=True)

    threading.Thread(target=ask, daemon=True).start()
    while True:
        recorder = subprocess.Popen(["arecord", "-q", "-D", device, "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-t", "raw"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            while len(piece := recorder.stdout.read(SLICE_BYTES)) == SLICE_BYTES:
                turns.longest = shared["longest"]
                wav = turns.add(piece, shared["state"])
                shared["hearing"] = turns.hearing
                if wav:
                    shared["state"] = "thinking"           # don't start another turn before the server says so
                    threading.Thread(target=send, args=(wav, turns.woke), daemon=True).start()
            time.sleep(1)                                  # when Baxi is being stopped, this program ends here, without a message
            print("Microphone stopped:", recorder.stderr.read().decode(errors="replace").strip() or "no sound", "- trying again", flush=True)
        finally:
            recorder.kill()
            recorder.wait()
        turns.reset()
        time.sleep(3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default="http://127.0.0.1:5000")
    parser.add_argument("--input", help="ALSA capture name, e.g. plughw:CARD=Device,DEV=0")
    parser.add_argument("--output", help="ALSA playback name; omit until a speaker is connected")
    parser.add_argument("--threshold", type=int, default=550,
                        help="Voice trigger RMS level; adjust after testing the mic (default 550)")
    parser.add_argument("--max-seconds", type=int, default=12)
    parser.add_argument("--laptop", action="store_true", help="listen here, and let the laptop page do the talking")
    parser.add_argument("--silence", type=float, default=5.0, help="with --laptop: seconds of silence that end your turn (default 5)")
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
    if args.laptop:
        device = args.input or find_microphone()
        if not device:
            sys.exit("No microphone found on the Pi, so the laptop's own microphone is used.")
        print("Microphone on the Pi:", device, "| Baxi talks on the laptop | waits for", f"{max(1.0, args.silence):g} quiet seconds", flush=True)
        try:
            listen_for_laptop(args.server.rstrip("/"), device, max(1.0, args.silence))
        except KeyboardInterrupt:
            pass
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

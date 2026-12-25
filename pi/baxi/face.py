"""
BAXI's animated eyes: warm glowing eyes on a black face, like the BAXI render.

Emotions (chosen by the AI for each reply): neutral, happy, sad, surprised, sleepy, love
States (set by the server):              idle, listening, thinking, speaking

Idle behaviour: blinks every few seconds, glances around, and gets sleepy after
5 minutes without talking.

Preview on any computer (no display needed):  python face.py
  -> writes face_preview.gif showing every emotion.
"""
import math
import random
import threading
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 320, 240
EYE_COLOUR = (255, 168, 64)  # warm orange glow
FPS = 20
EMOTIONS = ("neutral", "happy", "sad", "surprised", "sleepy", "love")
SLEEPY_AFTER = 300  # seconds without talking before BAXI gets sleepy
GLOW_LUT = [int(v * 0.9) for v in range(256)] * 3


def _rounded(d, cx, cy, w, h, r, colour):
    h = max(h, 6)
    r = min(r, h / 2, w / 2)
    d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=r, fill=colour)


def _happy(d, cx, cy, colour):
    # Closed, smiling eye: an arc like "^" with round ends.
    a, b, width = 40, 38, 18
    box = (cx - a, cy - b + 18, cx + a, cy + b + 18)
    d.arc(box, start=200, end=340, fill=colour, width=width)
    ecx, ecy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    for ang in (200, 340):
        t = math.radians(ang)
        # centre line of the stroke sits half a stroke inside the ellipse edge
        px = ecx + (a - width / 2) * math.cos(t)
        py = ecy + (b - width / 2) * math.sin(t)
        d.ellipse((px - width / 2, py - width / 2, px + width / 2, py + width / 2), fill=colour)


def _sad(d, cx, cy, side, openness, colour):
    w, h = 56, 66 * openness
    _rounded(d, cx, cy, w, h, 22, colour)
    if openness > 0.3:
        # droop: cut the top outer corner so the eyelid slopes down to the outside
        top = cy - h / 2 - 2
        outer = cx + side * (w / 2 + 2)
        inner = cx - side * (w / 2 + 2)
        d.polygon([(outer, top), (inner, top), (outer, top + h * 0.55)], fill=(0, 0, 0))


def _heart(d, cx, cy, size, colour):
    r = size * 0.28
    d.ellipse((cx - 2 * r, cy - r * 1.6, cx, cy + r * 0.4), fill=colour)
    d.ellipse((cx, cy - r * 1.6, cx + 2 * r, cy + r * 0.4), fill=colour)
    d.polygon([(cx - 1.95 * r, cy - r * 0.35), (cx + 1.95 * r, cy - r * 0.35), (cx, cy + size * 0.6)],
              fill=colour)


def draw_face(emotion, state, openness=1.0, look=(0.0, 0.0), t=0.0, colour=EYE_COLOUR):
    """Return one PIL frame. openness 0..1 is for blinking; look is a pixel offset."""
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    bob = 3 * math.sin(t * 9) if state == "speaking" else 0
    lx, ly = look
    if state == "thinking":
        lx, ly = 22, -20
    if emotion == "sad":
        ly += 10
    cy = H / 2 + ly + bob
    for side, cx in ((-1, W / 2 - 62 + lx), (1, W / 2 + 62 + lx)):
        if state == "thinking":
            _rounded(d, cx, cy, 50, 56 * openness, 20, colour)
        elif state == "listening" and emotion == "neutral":
            pulse = 1 + 0.05 * math.sin(t * 4)
            _rounded(d, cx, cy, 62 * pulse, 86 * pulse * openness, 26, colour)
        elif emotion == "happy":
            _happy(d, cx, cy, colour)
        elif emotion == "sad":
            _sad(d, cx, cy, side, openness, colour)
        elif emotion == "surprised":
            s = 76 * (1 + 0.03 * math.sin(t * 6))
            hh = s * openness
            d.ellipse((cx - s / 2, cy - hh / 2, cx + s / 2, cy + hh / 2), fill=colour)
        elif emotion == "sleepy":
            _rounded(d, cx, cy + 14, 58, 14 * openness, 7, colour)
        elif emotion == "love":
            _heart(d, cx, cy, 64 * (1 + 0.08 * math.sin(t * 7)), colour)
        else:  # neutral
            _rounded(d, cx, cy, 56, 76 * openness, 24, colour)
    glow = img.filter(ImageFilter.GaussianBlur(9)).point(GLOW_LUT)
    return ImageChops.lighter(img, glow)  # soft halo around the eyes, the colour itself stays the same


class Face:
    def __init__(self, display=None):
        self.display = display
        self.emotion = "neutral"
        self.state = "idle"
        self.state_until = 0.0
        self.emotion_until = 0.0
        self.last_talk = time.time()
        self.away = None  # None = no presence sensor; True/False from the PIR
        self.look = [0.0, 0.0]
        self.look_target = [0.0, 0.0]
        self.next_glance = time.time() + 2
        self.next_blink = time.time() + 3
        self.frame = draw_face("neutral", "idle")
        self._lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    # ---- called by the server ----
    def listening(self):
        with self._lock:
            self.state, self.state_until = "listening", time.time() + 30
            self.emotion = "neutral"
            self.last_talk = time.time()

    def thinking(self):
        with self._lock:
            self.state, self.state_until = "thinking", time.time() + 30
            self.last_talk = time.time()

    def speak(self, emotion, seconds):
        with self._lock:
            self.emotion = emotion if emotion in EMOTIONS else "neutral"
            self.state, self.state_until = "speaking", time.time() + seconds
            self.emotion_until = time.time() + seconds + 4  # keep the feeling a moment
            self.last_talk = time.time()

    def set_away(self, away):
        with self._lock:
            self.away = away

    # ---- animation loop ----
    def _openness(self, now):
        if now >= self.next_blink:
            phase = (now - self.next_blink) / 0.18
            if phase >= 1:
                self.next_blink = now + random.uniform(2.5, 6) * (2 if self.emotion == "sleepy" else 1)
                return 1.0
            return abs(1 - 2 * phase)  # 1 -> 0 -> 1
        return 1.0

    def _run(self):
        while True:
            start = time.time()
            with self._lock:
                now = start
                if self.state != "idle" and now > self.state_until:
                    self.state = "idle"
                if self.state == "idle" and now > self.emotion_until:
                    if self.away is None:  # no sensor: sleepy after a quiet spell
                        sleepy = now - self.last_talk > SLEEPY_AFTER
                    else:                  # sensor: sleepy only while you're away
                        sleepy = self.away
                    self.emotion = "sleepy" if sleepy else "neutral"
                if self.state == "idle" and now > self.next_glance:
                    self.look_target = [random.uniform(-22, 22), random.uniform(-10, 10)]
                    if random.random() < 0.4:
                        self.look_target = [0.0, 0.0]
                    self.next_glance = now + random.uniform(1.5, 4.5)
                for i in (0, 1):
                    self.look[i] += (self.look_target[i] - self.look[i]) * 0.25
                emotion, state, look = self.emotion, self.state, tuple(self.look)
                openness = self._openness(now)
            frame = draw_face(emotion, state, openness, look, now)
            self.frame = frame
            if self.display is not None:
                try:
                    self.display.show(frame)
                except Exception as e:  # keep running without the screen
                    print("Display error, continuing without the LCD:", e)
                    self.display = None
            time.sleep(max(0.0, 1 / FPS - (time.time() - start)))


if __name__ == "__main__":
    # Preview: build an animated GIF of every emotion and state.
    frames = []
    t = 0.0
    scenes = [(e, "speaking") for e in EMOTIONS] + [("neutral", "listening"), ("neutral", "thinking")]
    for emotion, state in scenes:
        for i in range(20):
            openness = 1.0 if i not in (8, 9) else (0.15 if i == 8 else 0.6)
            img = draw_face(emotion, state, openness, (0, 0), t)
            ImageDraw.Draw(img).text((8, 8), f"{emotion} / {state}", fill=(120, 120, 120))
            frames.append(img)
            t += 1 / FPS
    frames[0].save("face_preview.gif", save_all=True, append_images=frames[1:], duration=60, loop=0)
    for e in EMOTIONS:
        draw_face(e, "idle").save(f"face_{e}.png")
    print("Wrote face_preview.gif and face_<emotion>.png")

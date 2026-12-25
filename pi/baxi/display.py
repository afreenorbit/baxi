"""Keeps the LCD moving: blinking, glancing, the countdown, and whichever screen the assistant chose."""
import random
import threading
import time

from . import screens
from .face import EMOTIONS

FPS = 15
WAKE = 1.0           # seconds between checks that the LCD is awake: it can't tell us if it has gone black


class Display:
    def __init__(self, get_screen, lcd=None, clock=time.time):
        """get_screen() -> the assistant's current screen dict."""
        self.get_screen, self.lcd, self.clock = get_screen, lcd, clock
        self.emotion, self.emotion_until = "neutral", 0.0
        self.state, self.state_until = "idle", 0.0
        self.look, self.target = [0.0, 0.0], [0.0, 0.0]
        self.next_glance = self.next_blink = 0.0
        self.asleep = True
        self.someone = lambda: False           # True while the camera knows who is here: then Baxi never dozes off
        self.wake_at, self.lcd_told = 0.0, False
        self.stopped, self.thread = False, None
        self.frame = screens.render({"kind": "face"})

    def set_state(self, state, seconds):
        self.state, self.state_until = state, self.clock() + seconds

    def feel(self, emotion, seconds):
        self.emotion = emotion if emotion in EMOTIONS else "neutral"
        self.emotion_until = self.clock() + seconds

    def draw(self):
        now = self.clock()
        if now > self.state_until:
            self.state = "idle"
        if now > self.emotion_until:
            self.emotion = "sleepy" if self.asleep and self.state == "idle" and not self.someone() else "neutral"
        if now > self.next_glance:
            self.target = [random.uniform(-22, 22), random.uniform(-10, 10)] if random.random() < .6 else [0.0, 0.0]
            self.next_glance = now + random.uniform(1.5, 4.5)
        for i in (0, 1):
            self.look[i] += (self.target[i] - self.look[i]) * .25
        phase = (now - self.next_blink) / .2
        openness = abs(1 - 2 * phase) if 0 <= phase < 1 else 1.0
        if phase >= 1:
            self.next_blink = now + random.uniform(2.5, 6)
        screen = self.get_screen()
        if screen["kind"] == "viva" and self.state in ("speaking", "thinking"):
            screen = {**screen, "kind": "face"}      # the question is there only while it's your turn; after that, just Baxi's face
        self.frame = screens.render(screen, self.emotion, self.state, openness, tuple(self.look), now)
        return self.frame

    def step(self):
        """One picture, for the LCD and the laptop page alike. Neither is ever left black or empty."""
        try:
            frame = self.draw()
        except Exception as e:                 # one bad screen must not freeze the robot
            print("Screen drawing error:", type(e).__name__, e)
            frame = self.frame = screens.render({"kind": "face"})
        if self.lcd is None:
            return
        now = time.monotonic()
        try:
            if now >= self.wake_at:
                self.wake_at = now + WAKE
                self.lcd.wake()
            self.lcd.show(frame)
            self.lcd_told = False
        except Exception as e:                 # keep trying: a wire may come back
            if not self.lcd_told:
                print("LCD problem, trying again. The laptop page still shows the screen:", type(e).__name__)
            self.lcd_told = True

    def run(self):
        while not self.stopped:
            start = time.monotonic()
            self.step()
            time.sleep(max(0.0, 1 / FPS - (time.monotonic() - start)))

    def start(self):
        self.thread = threading.Thread(target=self.run, daemon=True, name="display")
        self.thread.start()

    def stop(self):
        """Baxi is being switched off: leaves sleeping eyes on the LCD, never an old question or timer."""
        self.stopped = True
        if self.thread:
            self.thread.join(1)
        self.get_screen, self.wake_at = (lambda: {"kind": "face", "emotion": "sleepy"}), 0.0
        self.state_until = self.emotion_until = 0.0
        self.asleep, self.someone, self.next_blink = True, lambda: False, self.clock() + 60
        self.look, self.target = [0.0, 0.0], [0.0, 0.0]
        self.step()

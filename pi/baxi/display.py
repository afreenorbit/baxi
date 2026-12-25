"""Keeps the LCD moving: blinking, glancing, the countdown, and whichever screen the assistant chose."""
import random
import threading
import time

from . import screens
from .face import EMOTIONS

FPS = 15


class Display:
    def __init__(self, get_screen, lcd=None, clock=time.time):
        """get_screen() -> the assistant's current screen dict."""
        self.get_screen, self.lcd, self.clock = get_screen, lcd, clock
        self.emotion, self.emotion_until = "neutral", 0.0
        self.state, self.state_until = "idle", 0.0
        self.look, self.target = [0.0, 0.0], [0.0, 0.0]
        self.next_glance = self.next_blink = 0.0
        self.asleep = True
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
            self.emotion = "sleepy" if self.asleep and self.state == "idle" else "neutral"
        if now > self.next_glance:
            self.target = [random.uniform(-22, 22), random.uniform(-10, 10)] if random.random() < .6 else [0.0, 0.0]
            self.next_glance = now + random.uniform(1.5, 4.5)
        for i in (0, 1):
            self.look[i] += (self.target[i] - self.look[i]) * .25
        phase = (now - self.next_blink) / .2
        openness = abs(1 - 2 * phase) if 0 <= phase < 1 else 1.0
        if phase >= 1:
            self.next_blink = now + random.uniform(2.5, 6)
        self.frame = screens.render(self.get_screen(), self.emotion, self.state, openness, tuple(self.look), now)
        return self.frame

    def run(self):
        while True:
            start = time.monotonic()
            try:
                frame = self.draw()
            except Exception as e:            # one bad screen must not freeze the robot
                print("Screen drawing error:", type(e).__name__, e)
                frame = None
            if frame is not None and self.lcd is not None:
                try:
                    self.lcd.show(frame)
                except Exception as e:
                    print("LCD stopped; the laptop page still shows the screen:", type(e).__name__)
                    self.lcd = None
            time.sleep(max(0.0, 1 / FPS - (time.monotonic() - start)))

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="display").start()

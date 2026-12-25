"""When the microphone on the Pi is open. The voice comes out of the laptop, so the mic must stay shut while Baxi talks.

pi_audio.py --laptop asks `state` several times a second and records only when it says so. The mic opens for a few seconds
after everything Baxi says to someone it knows, so a whole conversation or viva needs no buttons, and when Talk is pressed.
"""
import time
from collections import deque

OPEN = 10.0            # seconds to start talking before it shuts again
TAIL = 0.8             # the laptop starts playing a little late, and rooms echo
REST = 60.0            # after four sounds in a row that weren't for Baxi, it stops listening for its name this long
KEEP = 20.0            # a reply no laptop page collects in this time is dropped


class Mic:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.asked = -1e9                                  # when the microphone program last asked
        self.open_until = self.quiet_until = 0.0
        self.hearing = self.thinking = self.send = False
        self.wake, self.anyone = False, lambda: False      # listen for "hello Baxi" too, but only while someone it knows is there, alone
        self.on_call = lambda: False                       # a call goes through the laptop's microphone, so this one stays shut
        self.ignored, self.rest_until = 0, 0.0
        self.misses = 0                                    # sounds in a row that weren't words
        self.waiting = deque(maxlen=3)                     # replies for the laptop page: (time, person, everything needed to say it)

    def here(self):
        return self.clock() - self.asked < 3

    def state(self):
        """off, open (waiting for you to speak), hearing, send (you pressed Send), thinking, or ear (only listening for its name)."""
        now = self.clock()
        while self.waiting and now - self.waiting[0][0] > KEEP:
            self.waiting.popleft()
        if self.thinking or self.waiting:
            return "thinking"
        if now < self.quiet_until or self.on_call():
            return "off"
        if self.hearing:
            return "send" if self.send else "hearing"
        if now < self.open_until:
            return "open"
        return "ear" if self.wake and now >= self.rest_until and self.anyone() else "off"

    def poll(self, hearing):
        """From the microphone program: whether it's hearing someone right now."""
        self.asked = self.clock()
        if self.hearing and not hearing:
            self.send = False
            self.open_until = 0.0                          # they've finished: one turn at a time
        if hearing and not self.hearing and self.state() != "open":
            hearing = False
        self.hearing = hearing
        return self.state()

    def spoke(self, seconds, listen):
        """Baxi is about to say something on the laptop. Afterwards the mic opens, if there's someone to listen to."""
        self.hearing = self.send = False
        self.misses = self.ignored = 0
        self.quiet_until = self.clock() + seconds + TAIL
        self.open_until = self.quiet_until + OPEN if listen else 0.0

    def missed(self):
        """That was a noise, not words. Listen again, but only twice, so a noisy room can't spend credits for ever."""
        self.misses += 1
        if self.misses <= 2:
            self.open_until = self.clock() + OPEN

    def not_for_me(self, trouble=False):
        """Someone talked, but not to Baxi. A lecture or a phone call must not be sent on for ever."""
        self.ignored += 1
        if trouble or self.ignored >= 4:
            self.ignored, self.rest_until = 0, self.clock() + REST

    def press(self, what):
        """The Talk button: on, off or send."""
        if what == "send":
            self.send = self.hearing
        elif what == "on":
            self.misses = 0
            self.quiet_until, self.open_until = 0.0, self.clock() + OPEN
        else:
            self.open_until, self.hearing, self.send = 0.0, False, False

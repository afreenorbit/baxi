import datetime as dt
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pi"), str(ROOT / "laptop")]

from baxi.config import Person, Settings  # noqa: E402
from baxi.practice_ai import PracticeAI  # noqa: E402
from baxi_server import build  # noqa: E402

TZ = ZoneInfo("Asia/Kolkata")
START = dt.datetime(2030, 1, 7, 10, 0, tzinfo=TZ)      # a Monday, 10 am


class FakeMailer:
    def __init__(self, result="sent"):
        self.result, self.sent = result, []

    def send(self, person, to, subject, body):
        self.sent.append((person.name, to, subject, body))
        return self.result


class FakeCalendar:
    def __init__(self):
        self.added, self.ok, self.day = [], True, []

    def free_slot(self, minutes, now, before=None):
        return now.replace(hour=17, minute=0, second=0, microsecond=0)

    def free_times(self, minutes, now, before=None):
        end = now.replace(hour=21, minute=0) + dt.timedelta(days=1)
        return [(now.replace(hour=16, minute=0), now.replace(hour=21, minute=0)), (end.replace(hour=9), end)]

    def is_free(self, start, minutes):
        return start.hour != 13

    def find_day(self, day, title="", clock="", everything=False):
        return [e for e in self.day if e["start"]["dateTime"].startswith(day.isoformat())]

    def add(self, spec, now=None):
        self.added.append(spec)
        return self.ok, ""


class Robot:
    """A whole Baxi with a clock we can move. No hardware, no internet."""

    def __init__(self, tmp_path, ai=None, mail="sent", key=""):
        self.t = 0.0
        self.settings = Settings(data_dir=tmp_path, key=key, settle=0)         # most tests are about what comes after the hello
        self.people = {"Afreen": Person("Afreen", email="me@example.com"),
                       "Akshay": Person("Akshay", language="kn-IN")}
        self.mailer, self.calendar = FakeMailer(mail), FakeCalendar()
        now = lambda: START + dt.timedelta(seconds=self.t)
        self.ai = ai or PracticeAI(lambda: now().date())
        self.app, self.a, self.display, _ = build(
            self.settings, self.people, clock=lambda: 1000 + self.t, now=now, ai=self.ai, mailer=self.mailer,
            calendars={"Afreen": self.calendar}, start_worker=False)
        self.store = self.a.store

    def sit(self, *names, unknown=0, seconds=4):
        """The camera sees these people for a few seconds."""
        for _ in range(seconds):
            self.t += 1
            before = self.a.person
            self.a.seen(list(names), unknown)
            if self.a.person != before and self.a.person:
                self.hello = self.a.next_line().text       # the page plays the greeting at once; what follows comes after it
            if self.a.jobs.queue and self.a.jobs.queue[0][0] == "today":
                self.a.run_job(self.a.jobs.get())
            self.a.tick()
            self.a.current_screen()

    def leave(self, seconds=130):
        for _ in range(seconds):
            self.t += 1
            self.a.seen([], 0)
            self.a.tick()
        assert self.a.person is None

    def work(self):
        """Lets the background worker finish everything waiting."""
        while not self.a.jobs.empty():
            self.a.run_job(self.a.jobs.get())

    def said(self):
        out = []
        while line := self.a.next_line():
            out.append(line.text)
        return " ".join(out)

    def say(self, text, lang="en-IN"):
        self.said()                        # the page plays what Baxi said before you answer
        return self.a.heard(text, lang).text

    def screen(self):
        return self.a.current_screen()


@pytest.fixture
def robot(tmp_path):
    return Robot(tmp_path)

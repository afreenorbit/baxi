"""One person's Baxi on the website: the robot's own program, put to sleep when they leave and woken up exactly where it was."""
import hashlib
import pickle
import re
import shutil
import tempfile
import threading
import time
import types
from collections import deque
from pathlib import Path

from baxi import words
from baxi.config import LANGUAGES, TRANSLATED, Person, Settings
from baxi.gcal import Calendar
from baxi.phone_app import PhoneApp
from baxi.store import Store
from baxi.voice_agent import Phone, VoiceAgent
from baxi_server import build, watch_calendar
from public_demo import PretendCalendar
from talk_app import create_app

# What makes Baxi pick up where it was. Nothing else of the assistant is kept, so a new version of the program can always start.
KEPT = ("person", "streak", "face_at", "moved_at", "mode", "ctx", "until", "screen", "screen_until", "shown_at", "pending", "documents", "history", "said",
        "sat_since", "idle_since", "next_up", "flash", "day_told", "offer_after_day", "reading_day", "tell_day", "settled_at", "left_at", "events", "last_offer",
        "named", "booked", "timers", "hush_until", "just_added", "phoned", "rang", "call_next", "no_calls", "pages", "year_first")
RESTLESS = ("face_at", "moved_at", "streak", "events")     # these change all the time, and aren't worth saving again for
PEOPLE_TABLES = ("tasks", "contacts", "log", "wellness")
FOREVER = "9999-12-31"
NUMBER = re.compile(r"\+91[6-9]\d{9}")                      # Indian mobiles only, so nobody can run up a foreign bill


def number(text):
    """+919876543210 from what people type, "" for nothing, or None if it isn't an Indian mobile number."""
    digits = re.sub(r"[\s()-]", "", text or "")
    if not digits:
        return ""
    digits = digits if digits.startswith("+") else "+91" + digits.removeprefix("0") if len(digits.removeprefix("0")) == 10 else "+" + digits
    return digits if NUMBER.fullmatch(digits) else None


class Purse:
    """What everyone together has spent today, on every copy of the website."""

    def __init__(self, cloud, limit):
        self.cloud, self.limit, self.lock = cloud, limit, threading.Lock()
        self.day, self.total, self.new = "", 0.0, 0.0

    def add(self, day, rupees):
        with self.lock:
            self._turn(day)
            self.new += rupees

    def full(self, day, more):
        with self.lock:
            self._turn(day)
            return self.total + self.new + more > self.limit

    def _turn(self, day):
        if day != self.day:
            self.day, self.total, self.new = day, 0.0, 0.0

    def tell(self, day):
        """Adds ours to everyone's, and learns the sum."""
        with self.lock:
            self._turn(day)
            mine, self.new = self.new, 0.0
            self.total += mine
        try:
            total = self.cloud.spend(day, mine)
            with self.lock:
                if day == self.day:
                    self.total = total
        except Exception as e:                             # it may or may not have arrived. It stays counted here, so the limit still holds
            print("Spending wasn't saved:", type(e).__name__)


class WebStore(Store):
    purse = None

    def add_spend(self, day, product, rupees):
        super().add_spend(day, product, rupees)
        self.purse.add(day, rupees)

    def over_limit(self, day, more, settings, keep=0.0):
        return super().over_limit(day, more, settings, keep) or ("limit" if self.purse.full(day, more) else "")


class Chats(PhoneApp):
    """Their own chats, for the Chats page. The same as for the phone app, but locked, and into the website's tables."""

    def __init__(self, store, cloud, lock, me, name, profile):
        super().__init__(store, "", "", "", "")
        self.cloud, self.box, self.me, self.read_at = cloud, lock, me, float("inf")
        self.profiles = {name: {k: profile.get(k) for k in ("what_i_do", "working_on", "about", "save_chats")}}

    def _ask(self, name, b):
        return self.cloud.say(id=self.me, chat=b["p_session"], title=self.box.shut(b["p_title"]), first=b["p_first"], line=b["p_id"], role=b["p_role"],
                              body=self.box.shut(b["p_body"]), at=b["p_at"]), 0


class WebPhone(Phone):
    """Rings the number they gave for themselves. The daily limit is for the person and for the number, whoever typed it."""

    def __init__(self, env, cloud, lock, me, mine, most, everyone, day):
        super().__init__(env)
        self.cloud, self.box, self.me, self.mine, self.most, self.everyone, self.day = cloud, lock, me, mine, most, everyone, day

    def of(self, person):
        return self.mine or None

    def _names(self):
        return f"calls:{self.box.name_for('person', self.me)}", f"calls:{self.box.name_for('number', self.mine)}", f"stop:{self.box.name_for('number', self.mine)}"

    def left(self):
        me, them, stop = self._names()
        return 0 if self.cloud.counted(stop, FOREVER) else max(0, self.most - max(self.cloud.counted(me, self.day()), self.cloud.counted(them, self.day())))

    def ring(self, person, told):
        me, them, stop = self._names()
        if self.cloud.counted(stop, FOREVER) or not all(self.cloud.count(what, self.day(), most) for what, most in ((me, self.most), (them, self.most), ("calls:everyone", self.everyone))):
            return None
        return super().ring(person, told)

    def outcome(self, attempt):
        result = super().outcome(attempt)
        if result and any(words.no_calls(text) for text in result["said"]):       # whoever answered doesn't want this. That number is never rung again
            self.cloud.count(self._names()[2], FOREVER, 1)
        return result


class WebAllowance:
    """Emails the Sarvam agent wrote for this account today. It counts online, so a new visit or another copy of the website starts no new ten."""

    def __init__(self, cloud, lock, me):
        self.cloud, self.what = cloud, f"emails:{lock.name_for('person', me)}"

    def take(self, account, day, most):
        try:
            return self.cloud.count(self.what, day, most)
        except Exception as e:                             # the spending limits still hold, and "you've used all ten" would be wrong
            print("An email wasn't counted:", type(e).__name__)
            return True

    def give_back(self, account, day):
        """A try that failed counts here: it may have cost something, and the online count only goes up."""

    def used(self, account, day):
        return self.cloud.counted(self.what, day)


class OneBaxi:
    def __init__(self, me, profile, kept, site):
        self.me, self.profile, self.site, self.guest = me, profile, site, bool(profile.get("guest"))
        self.folder = Path(tempfile.mkdtemp(prefix="baxi-web-"))
        self.name = profile["name"]
        lang = profile.get("language") or "en-IN"
        person = Person(self.name, *(("en-IN", lang) if lang in TRANSLATED else (lang if lang in LANGUAGES else "en-IN", "")), colour=profile.get("colour") or "")
        kept = kept or {}
        if kept.get("db"):
            (self.folder / "baxi.db").write_bytes(kept["db"])
        mine = Settings(data_dir=self.folder, ai=site.ai, tz=site.tz, session_minutes=profile.get("minutes") or 10, settle=60, offer_gap=5 * 60, offer_wait=90,
                        chat_rupees=0, emails_a_day=site.emails_a_day, daily_rupees=site.guest_rupees if self.guest else site.person_rupees, nudges=profile.get("nudges", True), wake=False)
        store = WebStore(self.folder / "baxi.db")
        store.purse = site.purse
        if kept.get("name") and kept["name"] != self.name:                     # they changed their name: their things stay theirs
            for table in PEOPLE_TABLES:
                store._run(f"UPDATE {table} SET person=? WHERE person=?", (self.name, kept["name"]))
        self.pretend = None
        if profile.get("calendar") and site.google:
            calendar = Calendar(site.google.calendar(profile["calendar"]["refresh"], profile["calendar"]["allowed"]))
        else:
            self.pretend = PretendCalendar()
            self.pretend.saved, self.pretend.version = kept.get("events") or {}, len(kept.get("events") or {})
            calendar = Calendar(self.pretend)
        pi, self.assistant, self.display, self.ai = build(mine, {self.name: person}, store=store, calendars={self.name: calendar}, start_worker=False)
        self.ai.voice = profile.get("voice") or ""
        a = self.assistant
        a.caller, a.phone = None, None
        a.allowance, a.own_mail = WebAllowance(site.cloud, site.lock, me), True
        a.signs = "[your name]" if self.guest and self.name == "Guest" else ""
        if site.calls and not self.guest:
            a.caller, a.phone_a_day = VoiceAgent.from_env(site.env), site.calls_a_day
            a.phone = WebPhone(site.env, site.cloud, site.lock, me, profile.get("phone", ""), site.calls_a_day, site.calls_everyone, site.today) if Phone.from_env(site.env) else None
        a.chat_app = Chats(store, site.cloud, site.lock, me, self.name, profile)
        self.display.asleep = False
        if kept.get("name") == self.name:
            for k, v in (kept.get("state") or {}).items():
                if k in KEPT:
                    setattr(a, k, v)
            a.chat_app.chats, a.wellness.told = kept.get("chats") or {}, kept.get("told") or {}
            a.outbox = deque(kept.get("outbox") or [], maxlen=6)
            if a.reading_day:                              # it was still asking Google when it was put to sleep
                a.jobs.put(("today", self.name))
        self.pi, self.version, self.busy, self.refreshed = pi, 0, 0, {}
        self.lock, self.saving, self.sure_at, self.seen_at, self.saved_as = threading.Lock(), threading.Lock(), time.monotonic(), time.monotonic(), None
        self.page = create_app("", "", send=self._send, hosts=None)
        a.tick()                                           # if they were away for long, Baxi notices that first, and then says hello again
        for _ in range(3):
            a.seen([self.name])

    def _send(self, method, url, **how):
        """What the laptop would ask the Pi over Wi-Fi, asked directly."""
        r = self.pi.test_client().open(url, method=method, data=how.get("data"), headers=how.get("headers"))
        return types.SimpleNamespace(content=r.data, status_code=r.status_code, headers=r.headers)

    def language(self):
        p = self.assistant.people[self.name]
        return p.speaks or p.language

    def tick(self, workers):
        a = self.assistant
        a.seen([self.name])
        a.tick()
        while not a.jobs.empty():
            self.busy += 1
            workers.submit(self._work, a.jobs.get())
        if time.monotonic() - self.refreshed.get("asked", -100) >= 20 and not self.refreshed.get("asking"):
            self.refreshed["asking"] = True                # Google may be slow, and the other people shouldn't wait for it
            workers.submit(self._look_at_calendar)
        if not self.refreshed.get("telling") and a.store.next_for_app():
            self.refreshed["telling"] = True
            workers.submit(self._send_chats)

    def _work(self, job):
        try:
            self.assistant.run_job(job)
        finally:
            self.busy -= 1

    def _look_at_calendar(self):
        try:
            watch_calendar(self.assistant, self.assistant.now, self.refreshed)
        except Exception as e:
            print("Calendar problem:", type(e).__name__)
        finally:
            self.refreshed.update(asked=time.monotonic(), asking=False)

    def _send_chats(self):
        try:
            self.assistant.chat_app.step()
        finally:
            self.refreshed["telling"] = False

    def picture(self):
        with self.lock:
            self.display.step()
            return self.display.frame

    # ---------- put to sleep, and woken up ----------
    def state(self):
        a = self.assistant
        with a.lock:
            state = {k: getattr(a, k) for k in KEPT}
            out = {"name": self.name, "language": self.language(), "events": self.pretend and self.pretend.saved, "chats": a.chat_app.chats, "told": a.wellness.told, "outbox": list(a.outbox)}
            for k in list(state):
                try:
                    pickle.dumps(state[k])
                except Exception:                          # something new that can't be kept: the rest still can
                    del state[k]
            return pickle.loads(pickle.dumps({**out, "state": state}))              # a copy, so nothing changes while it's being saved

    def changed(self, state):
        look = {**state, "state": {k: v for k, v in state["state"].items() if k not in RESTLESS}}
        return hashlib.sha256(repr(look).encode()).hexdigest() + str(self.assistant.store.db.total_changes)

    def to_keep(self):
        """(locked, what it looked like), or (None, same) if nothing has changed since it was last saved."""
        state = self.state()
        look = self.changed(state)
        if look == self.saved_as:
            return None, look
        with self.assistant.store.lock:
            state["db"] = self.assistant.store.db.serialize()
        return self.site.lock.shut_robot(state), look

    def close(self):
        with self.assistant.lock, self.assistant.store.lock:                       # closing it under a query would crash the whole program
            self.assistant.store.db.close()
        shutil.rmtree(self.folder, ignore_errors=True)

"""Baxi's behaviour: who is here, what to say, what to show, and what is allowed.

One Assistant is shared by the web server, the clock (tick) and the worker that prepares tasks.
`mode` says what Baxi is waiting for:

  idle -> offered -> reviewing -> confirm_send      (an email)
                  -> confirm_book                   (a calendar slot)
                  -> confirm_slots                  (times the Sarvam agent picked for a task it started)
                  -> working -> check_done          (10 minutes together)
  offered twice with no start -> why -> offered (a smaller step)
  notice photo -> confirm_date
  calendar request -> (need_more: "What time?") -> (choose_event) -> confirm_add / confirm_move / confirm_delete
  "I said the 26th, not today" -> confirm_move      (what Baxi has just booked, or an event they name)
  "forget this task" -> confirm_forget
  a new task that can't work as said ("10 litres of water a day") -> sense (Baxi says why and offers one that does; nothing is saved before they agree)
  several things in one sentence -> confirm_events (only the calendar part needs a yes)
  "take my viva" -> viva (3 questions from their document) -> confirm_viva (put the weak topic on today's list?)
  "I finished the report" -> ticked, for a moment, so that "no" puts it back
  ignored twice, a booked time missed, or "call me" -> ringing -> calling (a Sarvam Voice Agent) -> whatever they decided;
                  a new time still goes through confirm_slots

Safety rules, tested in tests/test_assistant.py:
  1. Nothing is sent, booked or deleted without a clear yes to a question that says exactly what will happen.
  2. That yes counts only while the task's owner is recognised and nobody else is there.
  3. What is sent is exactly the draft and address that were read out.
  4. Tasks are shown or spoken only to their owner, alone.
"""
import datetime as dt
import math
import queue
import random
import re
import threading
from collections import deque
from dataclasses import dataclass, replace

from . import calendar_voice, dates, timer, voice_agent, words
from . import day as days
from .agent import MINUTES, Job
from .brain import EASIEST, TOPIC, blanks, spoken_numbers
from .mail_agent import Allowance, MailJob
from .config import give_colours
from .mailer import valid_address
from .phone_app import checklist, letter
from .sarvam_ai import MAX_PAGES, NAME_ALOUD, SHOWN, AIError
from .screens import can_draw, screen_language
from .wellness import Wellness
from .words import EN, say, say_clock, say_day, say_time

# (days until it's due, hours without any work on it) -> Baxi asks what's in the way
QUIET_RULE = ((1, 4), (3, 18), (7, 36), (10_000, 72))
CONFIRMS = ("confirm_send", "confirm_book", "confirm_slots", "confirm_date", "confirm_dates", "confirm_add", "confirm_events", "confirm_move", "confirm_delete",
            "confirm_forget", "confirm_viva")
# What the Sarvam agent did, for the laptop page. The next thing it's likely to do goes on Baxi's screen.
DID = {"read_page": "read your assignment", "web_search": "searched the web", "save_first_page": "wrote your first page",
       "save_steps": "made small steps", "get_free_times": "checked when you're free", "suggest_times": "picked times to suggest", "save_email": "wrote your email"}
NEXT = {"read_page": "web_search", "web_search": "save_first_page", "save_first_page": "save_steps", "save_steps": "suggest_times"}
PHONE_A_DAY, PHONE_GAP = 5, 120        # phone calls to one person: at most this many a day, and this many seconds apart
CALL_GAP = 3 * 3600                    # seconds before Baxi calls about the same task again by itself
MISSED = (5, 45)                       # minutes after a booked time began: nothing started, so Baxi calls
PRIVATE = ("call", "clock", "reminder", "today", "year", "doing", "paused", "drift", "viva")      # screens only their owner may see
FOCUS = ("code", "write", "read", "learn", "meeting")                    # Baxi doesn't interrupt these with a task


@dataclass
class Line:
    """Something Baxi says."""
    text: str
    lang: str = EN
    emotion: str = "neutral"
    private: bool = True          # private lines are dropped if someone else walks up
    person: str = ""
    expires: float = 0.0
    exact: str = ""               # the part that must stay word for word, such as an email draft
    letter: str = ""              # the same draft for their chats, so the phone app can copy it or open it in an email app


class Assistant:
    def __init__(self, settings, store, people, brain, mailer, calendars, clock, now, start_worker=True):
        self.s, self.store, self.people = settings, store, people
        self.brain, self.mailer, self.calendars = brain, mailer, calendars
        self.clock, self.now = clock, now                 # seconds, and a timezone-aware datetime
        self.lock = threading.RLock()
        self.outbox = deque(maxlen=6)                      # lines Baxi starts by itself
        self.person = None                                 # who is sitting here
        self.streak = ("", 0)
        self.face_at = self.moved_at = self.stranger_since = 0.0
        self.company = False
        self.doubt = False                                 # the last face was someone else's
        self.colours = give_colours(people)
        self.mode, self.ctx, self.until = "idle", {}, 0.0
        self.screen, self.screen_until = {"kind": "face"}, 0.0
        self.shown_at = 0.0                                # a touch just after the screen changed was meant for the last one
        self.busy = {}                                     # person -> "reading" | "making"
        self.pending = {}                                  # person -> (notice info, language, not before)
        self.wellness = Wellness(store, now)
        self.documents = {}                                # person -> the last document they shared, in memory only
        self.history = {}                                  # person -> recent talk, dropped when they leave
        self.said = ("", 0.0)                              # their last words, in case they say what they want from a file
        self.sat_since = self.idle_since = 0.0
        self.next_up = None                                # (title, due) for the clock screen
        self.flash = (None, 0.0)                           # an event reminder shown over other screens
        self.day_told = {}                                 # person -> the last day Baxi read out to them
        self.offer_after_day, self.reading_day = False, None
        self.tell_day, self.settled_at = False, 0.0        # nothing about tasks before settled_at, unless they ask
        self.left_at = {}                                  # person -> when they got up
        self.events = {}                                   # person -> (day, that day's calendar events)
        self.board = []                                    # today's list, renewed every second
        self.activity = days.Activity(clock)               # one word from the laptop: what they're busy with
        self.last_offer = -1e9
        self.named = None                          # (person, task, when): the task Baxi last read out as the next one
        self.booked = {}                                   # person -> (time, events Baxi just added), so "no, on the 26th" can move them
        self.sarvam = deque(maxlen=12)                     # (person, time, product, what it did): shown on the laptop page
        self.pages = {}                                    # task -> the page it came from, in memory only, for the agent
        self.allowance = Allowance(settings.data_dir / "limits.db")      # agent emails used today. A website can share one
        self.account = None                                # whose allowance it is, when not the person's name (public_demo.py)
        self.signs = ""                                    # how emails are signed when Baxi doesn't know their real name
        self.year_first = None                             # (person, task): something they are waiting for, such as the next thing on the year's list. Brought up as soon as it's ready
        self.own_mail = False                              # the website: they send emails from their own email app, never from here
        self.running = {}                                  # person -> jobs being done for them now
        self.timers = {}                                   # person -> their own timer. It goes on when they walk away
        self.called_back = []                              # calls to repeat for someone who isn't back yet: (person, when, line)
        self.hush_until = 0.0                              # they said no or later: no offers before this, unless they ask
        self.just_added = (None, None, -1e9)               # (person, task, when), in case Baxi got them wrong
        self.given = set()                                 # tasks they gave Baxi since they sat down: these are told when ready, settled in or not
        self.chat_app = None                               # keeps chats for the phone app, when it's set up (phone_app.py)
        self.in_their_words = lambda line: line.text       # the server puts the interpreter in these three: their history is in their language,
        self.call_in = lambda told, person: told           # calls greet them in it,
        self.from_call = lambda person, texts: texts       # and what they said in a call comes back in English
        self.caller = None                                 # the Sarvam Voice Agent, when it's set up (baxi_server.py)
        self.phone = None                                  # rings real phones, when a number is rented (baxi_server.py)
        self.phone_a_day = PHONE_A_DAY                     # the website allows fewer (website/one_baxi.py)
        self.phoned = []                                   # phone calls going on: dicts with who, which call and when to look again
        self.rang, self.call_next = {}, set()              # task -> when Baxi last called about it; tasks to call about next
        self.no_calls = {}                                 # person -> the day they told Baxi to stop calling
        if hasattr(brain.ai, "on_use"):
            brain.ai.on_use = lambda product: self._used(*SHOWN[product])
        self.jobs = queue.Queue()
        for task_id in store.unprepared():
            self.jobs.put(("task", task_id))
        if start_worker:
            for n in (1, 2):                               # two, so a long job doesn't hold up reading a page
                threading.Thread(target=self._work, daemon=True, name=f"worker {n}").start()

    # ------------------------------------------------------------- who is here ---
    def seen(self, names, unknown=0):
        """The laptop reports who the camera sees, about once a second. Names only, no pictures."""
        with self.lock:
            now = self.clock()
            known = [n for n in dict.fromkeys(names) if n in self.people]
            strangers = unknown + sum(n not in self.people for n in names)
            if len(known) + strangers == 0:
                self.stranger_since = 0.0
                if self.company and now - self.face_at > 5:
                    self.company = False
                self.streak = ("", 0)
                return
            if len(known) == 1 and strangers == 0:
                self.stranger_since, self.company = 0.0, False
                name = known[0]
                self.streak = (name, self.streak[1] + 1 if self.streak[0] == name else 1)
                if name == self.person:
                    self.face_at, self.doubt = now, False
                elif self.streak[1] < 3:                   # three in a row, so a flicker can't log in
                    self.doubt = bool(self.person)         # but hide private things from the first one
                else:
                    self._leave()
                    self.person, self.face_at = name, now
                    self._arrive()
                return
            # One lone "Unknown" may be you turning your head, so give it 4 seconds.
            self.streak = ("", 0)
            if len(known) + strangers == 1:
                self.stranger_since = self.stranger_since or now
                if now - self.stranger_since < 4:
                    return
            self.company = True
            self.face_at = now if self.person in known else self.face_at
            self._hide()

    def moved(self):
        """The presence sensor saw movement."""
        self.moved_at = self.clock()

    def alone(self):
        """True when it's safe to show or approve this person's private things."""
        return bool(self.person) and not self.company and not self.doubt and self.clock() - self.face_at <= self.s.face_fresh

    def _hide(self):
        """Someone else is here: drop questions and private text, but let a running timer finish."""
        self.outbox = deque((x for x in self.outbox if not x.private), maxlen=6)
        if self.mode == "noting":
            self._end_note()
        elif self.mode not in ("working", "idle"):
            self._idle()
        if self.mode in ("working", "idle") and self.screen["kind"] != "countdown":
            self._show({"kind": "face"})

    def _leave(self):
        if self.person:
            if self.mode == "working":
                self.store.log(self.person, "left_session", self.ctx.get("task_id"))
            self.wellness.got_up(self.person, self.sat_since)
            self.history.pop(self.person, None)
            if self.chat_app:
                self.chat_app.end(self.person)
            self.outbox.clear()
            self.flash, self.next_up, self.said = (None, 0.0), None, ("", 0.0)
            self.offer_after_day, self.reading_day = False, None
            self.left_at[self.person] = self.clock()
            self.activity.reset()
            self.board, self.last_offer, self.hush_until = [], -1e9, 0.0
            self.given.clear()
            self._idle()
            self.person, self.doubt = None, False

    def _arrive(self):
        """You come first. Baxi says hello and asks how you are; what there is to do waits until you've settled in, or ask."""
        self.store.log(self.person, "arrived")
        self.store.new_conversation()
        now, lang = self.clock(), self.lang()
        self.sat_since, self.idle_since = self.now().timestamp(), now
        self.settled_at = now + self.s.settle
        self._show({"kind": "greeting", "name": self.person}, 12)
        self._announce(self._welcome(), lang, "happy" if self.now().hour < 22 else "love", name=self.person)
        if self.day_told.get(self.person) != self.today():
            self._new_day()
        else:
            self.offer_after_day = True                    # back again: one task, once they've settled in

    def _welcome(self):
        """Which hello fits: the time of day the first time today, even after a restart, and a shorter one when you come back."""
        first = self.store.claim(f"hello:{self.person}:{self.today()}")
        if not first and self.clock() - self.left_at.get(self.person, -1e9) < 600:
            return "welcome_soon"
        if not first:
            return random.choice(("welcome_back", "welcome_back2", "welcome_back3"))
        hour = self.now().hour
        return "welcome_morning" if 5 <= hour < 12 else "welcome_day" if hour < 17 and hour >= 12 else "welcome_evening" if 17 <= hour < 22 else "welcome_late"

    def _new_day(self):
        """Looks up today's events in the background. Nothing is read out yet: _tell_day does that later."""
        self.day_told[self.person] = self.today()
        self.reading_day = self.person                     # tick() waits for it before bringing anything up
        self.jobs.put(("today", self.person))              # asking Google can take a while, so not here

    def read_events(self, person):
        """Today's events from their Google Calendar, kept for the day's list."""
        calendar = self.calendars.get(person)
        if calendar:
            try:
                self.events[person] = (self.today(), calendar.find_day(self.today(), everything=True))
            except Exception as e:                         # no internet or an old sign-in: carry on without it
                print("Calendar problem:", type(e).__name__)

    def _items(self, lang):
        day, events = self.events.get(self.person, (None, []))
        return days.board(self.store, self.person, self.now(), events if day == self.today() else [],
                          lambda t: say_clock(t, lang), calendar_voice.name, calendar_voice.starts)

    def _read_day(self, person):
        self.read_events(person)
        with self.lock:
            if self.reading_day == person:
                self.reading_day, self.tell_day = None, True

    def _tell_day(self):
        """Once a day, after they've settled in: what's on, without pushing. False if there is nothing to tell."""
        lang = self.lang()
        left = [i for i in self._items(lang) if i["mark"] != "done"]
        if not left:
            return False
        self._show_board(25)
        say_it = lambda i: f"{i['clock']} " * bool(i["clock"]) + (say("due_item", lang, title=i["title"]) if i["due"] else i["title"])
        self._announce("day_plan", lang, days.FACES[days.look(left)], name=self.person, items="; ".join(say_it(i) for i in left[:6]))
        due = next((i for i in left if i["due"]), None)
        if due or days.look(left) == "busy":
            self.outbox[-1].text += " " + (say("day_due", lang, title=due["title"]) if due else say("day_busy", lang))
        self.offer_after_day = bool(due)
        return True

    def _item(self, event, lang):
        start, all_day = calendar_voice.starts(event)
        return ("" if all_day else say_clock(start, lang)), calendar_voice.name(event)

    def _show_day(self, items, day):
        """The events of any one day."""
        self._show({"kind": "today", "day": self._day_name(day), "items": items}, 25)

    def _show_board(self, seconds):
        """Today's list. It keeps itself up to date while it's on the screen."""
        self.board = self._items(screen_language(self.lang()))
        self._show({"kind": "today", "live": True, **self._board_screen()}, seconds)

    def _board_screen(self):
        due = words.label("due_short", screen_language(self.lang()))
        return {"day": self._day_name(self.today()), "look": days.look(self.board),
                "items": [(i["clock"] or (due if i["due"] else ""), i["title"], i["mark"]) for i in self.board]}

    def _day_name(self, day):
        shown = say_day(day, self.today(), screen_language(self.lang()))
        return shown[0].upper() + shown[1:]

    def _used(self, product, did, person=None):
        """Something Sarvam just did. Called from any thread; adding to a deque is safe."""
        person = person or self.person
        if person:
            if product != "Sarvam agent":                  # one line each for speaking, listening and so on: the latest
                for old in [x for x in list(self.sarvam) if x[0] == person and x[2:] == (product, did)]:
                    try:
                        self.sarvam.remove(old)
                    except ValueError:
                        pass                               # another thread was quicker
            self.sarvam.append((person, self.clock(), product, did))

    # ------------------------------------------------------------- small helpers ---
    def today(self):
        return self.now().date()

    def lang(self):
        return self.people[self.person].language if self.person else EN

    def due(self, task, lang):
        if not task["deadline"]:
            return ""
        day, clock = dt.date.fromisoformat(task["deadline"]), task["due_time"]
        if task["kind"] in days.LIST and day <= self.today() and not clock:
            return ""                                      # on today's list, but nobody is waiting for it
        if not clock or day < self.today():
            return say_day(day, self.today(), lang)
        return say_time(dt.datetime.combine(day, dt.time.fromisoformat(clock)), self.today(), lang)

    def _show(self, screen, seconds=0.0):
        self.screen = {**screen, "lang": self.ctx.get("lang") or self.lang()}
        self.shown_at = self.clock()
        self.screen_until = self.clock() + seconds if seconds else 0.0

    def _set(self, mode, seconds=0.0, **ctx):
        self.mode, self.ctx = mode, ctx
        self.until = self.clock() + seconds if seconds else 0.0

    def _idle(self):
        if self.mode in ("confirm_date", "confirm_dates"):   # reading cost money, so ask again another time
            now = self.clock()
            wait = self.s.offer_gap if self.until and now > self.until else 5
            self.pending[self.person] = (self.ctx["info"], self.ctx["lang"], now + wait)
        self._set("idle")
        self.idle_since = self.clock()
        self._show({"kind": "face"})

    def _line(self, key, lang, emotion="neutral", **values):
        return Line(say(key, lang, **values), lang, emotion, person=self.person or "")

    def _announce(self, key, lang=None, emotion="neutral", **values):
        line = self._line(key, lang or self.lang(), emotion, **values)
        line.expires = self.clock() + 45
        self.outbox.append(line)

    def next_line(self):
        """The next thing Baxi wants to say by itself, or None. Checked again for privacy."""
        with self.lock:
            if self.doubt:
                return None                                # wait until it's clear who is here
            while self.outbox:
                line = self.outbox.popleft()
                if self.clock() < line.expires and (not line.private or (line.person == self.person and not self.company)):
                    self._keep_line(line)
                    return line
            return None

    def current_screen(self):
        """What to draw, in the colour of the person it's for. Called many times a second, so keep it quick."""
        person, private = self.person, self.company or self.doubt
        screen = self._screen_now()
        event, until = self.flash
        if event and self.clock() < until and self.mode not in CONFIRMS:
            screen = {**event, "lang": self.lang(), "left": event["starts"] - self.now().timestamp()}
        if private and screen["kind"] in PRIVATE:
            screen = {"kind": "face"}
        if self.doubt and screen["kind"] != "countdown":
            screen = {"kind": "face"}                      # maybe someone else sat down: show nothing private
        return {**screen, "colour": self.colours[person]} if person and not private else screen

    def _screen_now(self):
        now = self.clock()
        c = self.ctx
        if self.mode == "working" and "ends" in c:
            if "paused" in c or now < c.get("drift_until", 0):
                return {"kind": "paused" if "paused" in c else "drift", "title": c["title"], "left": c.get("paused", c["ends"] - now), "lang": c["lang"]}
            return {"kind": "countdown", "left": c["ends"] - now, "total": c["minutes"] * 60, "lang": c["lang"]}
        if self.screen_until and now > self.screen_until:
            self.screen, self.screen_until = {"kind": "face"}, 0.0
        mine = self.timers.get(self.person) if self.person else min(self.timers.values(), key=lambda t: t["ends"], default=None)
        if mine and self.mode == "idle" and self.screen["kind"] == "face":
            return {"kind": "countdown", "left": max(0, mine["ends"] - now), "total": mine["total"], "lang": mine["lang"]}
        if self.screen["kind"] == "face" and self.person and not self.company and self.busy.get(self.person):
            return {"kind": "working", "what": self.busy[self.person], "lang": self.lang()}
        if self.screen.get("live"):
            return {**self.screen, **self._board_screen()}
        if self.screen["kind"] == "face" and self.mode == "idle" and self.person:
            what, seconds, still = self.activity.now()
            if still >= days.STILL:                        # nothing has moved for a while: Baxi dozes too
                return {**self.screen, "emotion": "sleepy"}
            if now < self.settled_at:                      # just arrived: Baxi's face and the time, nothing to do yet
                return {"kind": "clock", "now": self.now(), "title": "", "due": "", "lang": self.lang()} if (now - self.idle_since) % 60 >= 45 else self.screen
            at = (now - self.idle_since) % 60              # each minute: the face, what you're doing, your day, the time
            if at >= 45:
                title, due = self.next_up or ("", "")
                return {"kind": "clock", "now": self.now(), "title": title, "due": due, "lang": self.lang()}
            if at >= 35 and self.board:
                return {"kind": "today", "lang": self.lang(), **self._board_screen()}
            if 25 <= at < 35 and what not in ("", "other") and seconds >= 60:
                return {"kind": "doing", "what": what, "minutes": int(seconds // 60), "lang": self.lang()}
        return self.screen

    # ------------------------------------------------------------- the clock ---
    def tick(self):
        """Runs once a second."""
        if not self.lock.acquire(blocking=False):
            return                                         # busy answering; try again next second
        try:
            now = self.clock()
            while self.outbox and now >= self.outbox[0].expires:
                self.outbox.popleft()                      # nobody was listening: don't let it block new lines
            self._watch_phones(now)
            self._watch_timers(now)
            if self.person and now - max(self.face_at, self.moved_at) > self.s.away_after:
                self.store.log(self.person, "left")
                self._leave()
                return
            if not self.person:
                return
            if self.person and now - self.face_at > self.s.away_after and self.mode != "working":
                self._hide()                               # movement, but no face for a while
            if self.alone() and self.mode in ("idle", "ticked"):
                self.board = self._items(screen_language(self.lang()))
            if self.mode == "working" and self._watch_session(now):
                pass
            elif self.mode == "working" and now >= self.ctx["ends"]:
                c = self.ctx
                self._set("check_done", 180, **c)
                self._show({"kind": "face"} if self.company else
                           {"kind": "confirm", "question": words.label("finished", screen_language(c["lang"]))})
                if not self.company:
                    self._announce("time_up", c["lang"], "happy")
            elif self.mode == "calling" and self._watch_call(now):
                pass
            elif self.mode in ("offered", "confirm_book", "confirm_slots", "ringing") and now > self.until:
                task_id = self.ctx["task_id"]
                self._idle()
                if self.alone():                           # you were here and ignored it
                    self._dodge(task_id)
            elif self.mode == "confirm_send" and now > self.until:
                lang = self.ctx["lang"]
                self._idle()
                self._announce("not_sent", lang)
            elif self.mode == "noting" and now > self.until:
                self._end_note()
            elif self.mode == "viva" and now > self.until:
                lang = self.ctx["lang"]
                self._idle()
                self._announce("viva_stopped", lang)
            elif self.mode not in ("idle", "working") and self.until and now > self.until:
                self._idle()
            elif self.mode == "idle" and self.alone() and not self.outbox and not self.reading_day and self.current_screen()["kind"] not in ("done", "today"):
                info, lang, after = self.pending.get(self.person, (None, None, 0))
                what, seconds, still = self.activity.now()
                if what == "meeting" or self.on_phone() or self.person in self.timers:
                    pass                                   # never talk over a meeting, or into a break
                elif self.day_told.get(self.person) != self.today() and self.now().hour >= 5:
                    self._new_day()                        # still here from last night
                elif info and now >= after:
                    del self.pending[self.person]
                    self._check_date(info, lang)
                elif self._bring_year():
                    pass
                elif now < self.settled_at:                # they've just sat down, or had a hard day: let them be
                    if self.given and now >= self.hush_until:
                        self._offer(only_new=True, among=self.given)       # but this one they asked for, just now
                elif self.tell_day:
                    self.tell_day = False
                    self._tell_day()
                elif self._recap():
                    pass
                elif self.offer_after_day and now >= self.hush_until:
                    self.offer_after_day = False
                    self._offer()
                elif not self._bring_up(now, what, seconds, still) and self.s.nudges:
                    key = self.wellness.nudge(self.person, self.sat_since)
                    if key:
                        self._announce("nudge_" + key, emotion={"mood": "love", "late": "sleepy"}.get(key, "happy"))
                        self._remember("assistant", self.outbox[-1].text)
                task = next(iter(self._tasks_in_order()), None) if self.mode == "idle" else None
                on_screen = screen_language(self.lang())
                self.next_up = (task["title"], self.due(task, on_screen)) if task else None
        finally:
            self.lock.release()

    def _watch_session(self, now):
        """During the minutes together: pauses the timer while you're away, and asks once if you've drifted.
        True if there is nothing more to do this second."""
        c = self.ctx
        what, seconds, still = self.activity.now()
        quiet = now - max(self.face_at, self.moved_at)
        if "paused" in c:
            if quiet > 3:
                return True
            c["ends"] = now + c.pop("paused")
            if not self.company:
                self._announce("back", c["lang"], "happy", minutes=max(1, math.ceil((c["ends"] - now) / 60)))
            return True
        if quiet >= days.AWAY and (not what or still >= days.AWAY) and now < c["ends"]:
            c["paused"] = c["ends"] - now + quiet          # from when you got up
            return True
        if what == "fun" and seconds >= days.DRIFT and self.alone() and now >= c.get("drift_next", 0) and now < c["ends"]:
            c["drift_until"], c["drift_next"] = now + 10, now + days.DRIFT_AGAIN
            self.store.log(self.person, "drifted", c["task_id"])
            self._announce("drift", c["lang"], "sad", title=c["title"])
        return False

    def _recap(self):
        """Once, in the evening: how much of today's list is done."""
        done = sum(i["mark"] == "done" for i in self.board)
        if self.now().hour < 20 or not done or done == len(self.board) or not self.store.claim(f"recap:{self.person}:{self.today()}"):
            return False
        self._show_board(20)
        self._announce("recap", emotion="happy", done=done, n=len(self.board))
        return True

    def _bring_up(self, now, what, seconds, still):
        """Offers a task, unless they're busy with something. Ten minutes of "fun" is a good moment to ask."""
        if self._missed_time():
            return True
        if now < self.hush_until:
            return False
        if what in FOCUS and still < days.STILL and seconds < 50 * 60 and now - self.last_offer < 3600:
            return False
        if what == "fun" and seconds >= 600 and now - self.last_offer >= 600 and self._offer(ignore_gap=True):
            return True
        return self._offer(only_new=True) or self._offer(only_quiet=True)

    def activity_seen(self, kind, still):
        """One word from the laptop, every few seconds. No titles, no pictures."""
        with self.lock:
            if self.person and kind in days.KINDS:
                self.activity.report(kind, max(0.0, float(still)))

    # ------------------------------------------------------------- offering a task ---
    def _is_quiet(self, task):
        """Offered before, but nothing has happened for longer than QUIET_RULE allows."""
        if not task["offered_at"] or task["prep"] not in ("ready", "failed"):
            return False
        days = 10_000 if not task["deadline"] else (dt.date.fromisoformat(task["deadline"]) - self.today()).days
        if days < -2:
            return False                                   # long over: asking again would only nag
        hours = next(h for limit, h in QUIET_RULE if days <= limit)
        return self.clock() - max(task["active"] or task["created"], task["asked_at"] or 0) >= hours * 3600

    def _tasks_in_order(self):
        """Work that is due comes before the day's list, even before older things left on it."""
        today = self.today().isoformat()
        return sorted(self.store.open_tasks(self.person), key=lambda t: t["kind"] in days.LIST or not t["deadline"] or t["deadline"] > today)

    def _choose(self, only_new=False, ignore_gap=False, only_quiet=False, among=None):
        now = self.clock()
        for task in self._tasks_in_order():
            if among is not None and (task["id"] not in among or task["dodges"]):
                continue                                   # one they put off waits like the others, and never makes the phone ring early
            if task["prep"] in ("new", "sending", "unknown") or now < (task["snooze_until"] or 0):
                continue
            if (only_new and task["offered_at"]) or (only_quiet and not self._is_quiet(task)):
                continue
            if task["kind"] in days.LIST and ((task["deadline"] or "") > self.today().isoformat() or
                                              (only_new and now - self.last_offer < self.s.offer_gap)):
                continue                                   # a list is brought up one thing at a time, on its day
            if not ignore_gap and task["offered_at"] and now - task["offered_at"] < self.s.offer_gap:
                continue
            slot = task["draft"].get("slot")
            if slot and dt.datetime.fromisoformat(slot) <= self.now():
                self.store.update(task["id"], prep="new", draft={})   # that free time has passed: find another
                self.jobs.put(("task", task["id"]))
                continue
            if any(dt.datetime.fromisoformat(s) <= self.now() for s in task["draft"].get("slots", [])):
                task["draft"]["slots"] = [s for s in task["draft"]["slots"] if dt.datetime.fromisoformat(s) > self.now()]
                self.store.update(task["id"], draft=task["draft"])
            return task
        return None

    def _offer(self, only_new=False, ignore_gap=False, lang=None, reply=False, only_quiet=False, task=None, among=None):
        """Brings up ONE task. Returns the Line (or True when announced), or None."""
        task = task or self._choose(only_new, ignore_gap, only_quiet, among)
        if not task:
            return None
        quiet = self._is_quiet(task)
        lang = lang or task["language"] or self.lang()     # the language they told it in: its steps are in it too
        self.store.update(task["id"], offered_at=self.clock())
        self.store.log(self.person, "offered", task["id"])
        self.last_offer = self.clock()
        if (quiet or task["dodges"] >= self.s.dodges_before_why or task["id"] in self.call_next) and not reply and self._can_call(task["id"]):
            self._ring(task, lang)
            return True
        if (quiet or task["dodges"] >= self.s.dodges_before_why) and not reply:
            line = self._ask_why(task, lang)
            if quiet:
                line.text = say("quiet", lang, title=task["title"]) + " " + line.text
        else:
            line = self._offer_line(task, lang)
        if reply:
            return line
        line.expires = self.clock() + 45
        self.outbox.append(line)
        return True

    def _offer_line(self, task, lang):
        draft, name = task["draft"], self.person
        on_screen = screen_language(lang)
        self._set("offered", self.s.offer_wait, task_id=task["id"], lang=lang)
        self._show({"kind": "greeting", "name": name, "title": task["title"], "due": self.due(task, on_screen)})
        if task["kind"] == "email" and TOPIC in blanks(draft):
            return self._review(task, lang)                # it isn't ready: Baxi has to ask something first
        if task["kind"] == "email" and draft.get("body"):
            return self._line("offer_email", lang, "happy", name=name)
        if draft.get("slot"):
            when = dt.datetime.fromisoformat(draft["slot"])
            self._set("confirm_book", self.s.offer_wait, task_id=task["id"], lang=lang, slot=draft["slot"],
                      minutes=draft["minutes"], title=task["title"], offer=True)
            self._show({"kind": "confirm", "question": words.label(
                "book", on_screen, when=say_time(when, self.today(), on_screen))})
            return self._line("offer_time", lang, "happy", name=name, title=task["title"], minutes=draft["minutes"],
                              when=say_time(when, self.today(), lang))
        if draft.get("slots") and self.calendars.get(name):
            return self._ask_slots(task, [dt.datetime.fromisoformat(s) for s in draft["slots"]], lang)
        step = self.store.next_step(task["id"])
        started = any(s["done_at"] for s in self.store.steps(task["id"]))
        if task["kind"] == "todo":
            return self._line("offer_todo", lang, "happy", name=name, title=task["title"])
        key = "offer_next" if started or not draft else "offer_form" if draft.get("needs") else "offer_work"
        return self._line(key, lang, "happy", name=name, title=task["title"], step=step["text"], minutes=step["minutes"])

    def _ask_slots(self, task, starts, lang, offer=True):
        """The Sarvam agent has started a task and picked times. They are read out, and booked only after a clear yes."""
        shown = screen_language(lang)
        self._set("confirm_slots", self.s.offer_wait, task_id=task["id"], lang=lang, slots=starts, title=task["title"])
        self._show({"kind": "confirm", "question": words.label("book", shown, when=say_time(starts[0], self.today(), shown)) if len(starts) == 1
                    else words.label("add_events", shown, n=len(starts)),
                    "times": [say_time(x, self.today(), shown) for x in starts] if len(starts) > 1 else []})
        when = f" {say('and', lang)} ".join(say_time(x, self.today(), lang, full=not offer) for x in starts)
        if not offer:
            return self._line("ask_add", lang, title=words.label("work_on", lang, title=task["title"]), minutes=MINUTES, when=when)
        return self._line("offer_slots" if task["draft"].get("first_bit") else "offer_slots_steps", lang, "happy", name=self.person,
                          title=task["title"], n=len(self.store.steps(task["id"])), when=when, minutes=MINUTES)

    def _other_time(self, text, lang):
        """"No, at 6 instead": a different time for the task, asked again before anything is booked."""
        c, first = self.ctx, self.ctx["slots"][0]
        day, clock = self.brain.when(text)
        start = dt.datetime.combine(day or first.date(), clock or first.time(), self.now().tzinfo)
        if start <= self.now():
            return self._line("past_time", lang)
        try:
            if not self.calendars.get(self.person).is_free(start, MINUTES):
                return self._line("busy_then", lang)
        except Exception as e:
            return self._google_trouble(e, lang)
        return self._ask_slots(self.store.task(c["task_id"]), [start], lang, offer=False)

    def _book_slots(self, lang):
        """After a clear yes: exactly the times that were read out."""
        c, calendar = self.ctx, self.calendars.get(self.person)
        self._idle()
        if not self.alone() or not calendar:
            return self._line("not_changed", lang)
        title = words.label("work_on", lang, title=c["title"].replace("|", " "))
        booked = [x for x in c["slots"] if x > self.now() and calendar.add(f"{title}|{x:%Y-%m-%d %H:%M}|{MINUTES}", self.now())[0]]
        self._just_booked([{"title": title, "start": x, "minutes": MINUTES} for x in booked])
        self.store.log(self.person, "booked", c["task_id"])
        self.jobs.put(("events", self.person))
        if len(booked) < len(c["slots"]):
            return self._line("dates_some", lang, "sad", done=len(booked), n=len(c["slots"]))
        self._forget_slots(c["task_id"])
        self._show({"kind": "done", "text": words.label("dates_done", screen_language(lang), n=len(booked))}, 8)
        return self._line("booked", lang, "happy", title=title, when=f" {say('and', lang)} ".join(say_time(x, self.today(), lang) for x in booked))

    def _forget_slots(self, task_id):
        draft = self.store.task(task_id)["draft"]
        draft.pop("slots", None)
        self.store.update(task_id, draft=draft)

    def _dodge(self, task_id):
        task = self.store.task(task_id)
        self.store.update(task_id, dodges=task["dodges"] + 1)
        self.store.log(task["person"], "dodged", task_id)
        return task["dodges"] + 1

    def _put_off(self, task_id, text, lang, ask=True):
        """They said no or later. The second time, Baxi kindly asks why."""
        self.hush_until = self.clock() + self.s.offer_gap      # no means no: not the next task either
        if words.says_tomorrow(text):
            tomorrow = (self.now() + dt.timedelta(days=1)).replace(hour=6, minute=0, second=0, microsecond=0)
            self.store.update(task_id, snooze_until=self.clock() + (tomorrow - self.now()).total_seconds())
        if self._dodge(task_id) >= self.s.dodges_before_why and ask:
            return self._ask_why(self.store.task(task_id), lang)
        self._idle()
        return self._line("tomorrow_ok" if words.says_tomorrow(text) else "later_ok", lang)

    # ------------------------------------------------------------- why are you stuck? ---
    def _ask_why(self, task, lang):
        self.store.update(task["id"], asked_at=self.clock())
        self._set("why", 120, task_id=task["id"], lang=lang)
        self._show({"kind": "why"})
        return self._line("why", lang, "love", title=task["title"])

    def _help(self, why, lang):
        task = self.store.task(self.ctx["task_id"])
        self.store.update(task["id"], dodges=0, snooze_until=None)
        self.store.log(self.person, f"stuck:{why}", task["id"])
        if task["kind"] == "email" and task["draft"].get("body"):
            return self._offer_line(task, lang)            # the email is written: hearing it is the small step
        step = self.store.next_step(task["id"])
        minutes = min(self.s.session_minutes, step["minutes"], 5 if why != "tired" else 3)
        try:
            small, tip = self.brain.smaller(task, step, why, lang)
            self.store.add_step_before(step, small, minutes)
        except AIError as e:                               # still help: same step, shorter time
            print("AI problem:", e)
            small, tip = step["text"], ""
        self._set("offered", self.s.offer_wait, task_id=task["id"], lang=lang, minutes=minutes)
        self._show({"kind": "greeting", "name": self.person, "title": task["title"], "due": self.due(task, screen_language(lang))})
        return self._line(f"help_{why}", lang, "love", step=small, minutes=minutes, tip=tip)

    def _break(self, lang):
        """A real rest. The task comes back by itself when it's over."""
        minutes = self.s.break_minutes
        self.store.update(self.ctx["task_id"], dodges=0, offered_at=None, snooze_until=self.clock() + minutes * 60)
        self.store.log(self.person, "break", self.ctx["task_id"])
        self._idle()
        return self._line("break_ok", lang, "love", minutes=minutes)

    # ------------------------------------------------------------- a plain timer (timer.py) ---
    def _timer(self, want, lang):
        now, mine = self.clock(), self.timers.get(self.person)
        if want["do"] == "ask":
            self._set("need_minutes", 60, lang=lang, phone=want.get("phone"), again=0)
            self._show({"kind": "face"})
            return self._line("timer_ask", lang, "happy")
        if want["do"] == "left":
            ends = mine["ends"] if mine else self.ctx["ends"] if self.mode == "working" and "paused" not in self.ctx else None
            return self._line("timer_left", lang, length=timer.spoken(max(1, ends - now), lang)) if ends else self._line("timer_none", lang)
        if want["do"] == "stop":
            return self._line("stopped" if self.timers.pop(self.person, None) else "timer_none", lang)
        if want["do"] == "more" and mine:
            mine["ends"] += want["seconds"]
            mine["total"] += want["seconds"]
            return self._line("timer_more", lang, length=timer.spoken(mine["ends"] - now, lang))
        # Whatever Baxi was asking about, the answer wasn't yes, so say honestly that it wasn't done.
        by_phone = bool(want.get("phone")) and bool(self.phone) and (want["phone"] == "yes" or bool(self.phone.of(self.person)))
        problem = self.phone_problem(lang, wait=want["seconds"]) if by_phone else ""
        first = "not_sent" if self.mode == "confirm_send" else "not_changed" if self.mode in (
            "confirm_book", "confirm_slots", "confirm_add", "confirm_events", "confirm_move", "confirm_delete") else ""
        self._idle()
        self.called_back = [x for x in self.called_back if x[0] != self.person]
        length = timer.spoken(want["seconds"], lang)
        told = self._reminder(length, lang, want.get("about", "")) if by_phone and not problem else None
        self.timers[self.person] = {"ends": now + want["seconds"], "total": want["seconds"], "lang": lang, "told": told}
        self.hush_until = now + want["seconds"] + self.s.offer_gap
        self.store.log(self.person, "timer")
        line = self._line("timer_phone" if told else "timer_rest" if want["rest"] else "timer_on", lang, "love" if want["rest"] else "happy", length=length)
        line.text = " ".join(x for x in (say(first, lang) if first else "", problem, line.text) if x)
        return line

    def _reminder(self, length, lang, about=""):
        """What the phone call says when a timer is over. about: what they wanted to be reminded of, in their own words."""
        hello = say("phone_about_hi", lang, name=self.person, about=about) if about else say("phone_timer_hi", lang, name=self.person, length=length)
        return {**self._briefing(), "hello": hello.replace("Baxi", NAME_ALOUD[lang])}

    def _call_off(self, text, lang):
        """"Don't call me": the call they had planned is off. "Stop calling me" and "no calls today" hold for the whole day."""
        mine = self.timers.get(self.person)
        if mine and mine["told"]:
            del self.timers[self.person]
        self.called_back = [x for x in self.called_back if x[0] != self.person]
        if words.has(text, "stop calling", "stop ringing", "never", "no more", "today", "anymore"):
            self.no_calls[self.person] = self.today()
        if self.mode in ("need_minutes", "why", "offered"):
            self._idle()
        return self._line("call_off", lang)

    def _wants_call(self, text, lang):
        """The AI made a task of "call me back". It's a request to Baxi: with a time it's a timer, without one Baxi asks when."""
        wait = timer.before_calling(text, self.now())
        return self._timer({"do": "start" if wait else "ask", "seconds": wait, "rest": False, "phone": "maybe"}, lang)

    def _timer_moves(self, text, lang):
        """While a timer runs: "call my phone when it's over", or "not on my phone, just here". None if it's about something else."""
        mine = self.timers.get(self.person)
        if not mine or not self.phone:
            return None
        left = timer.spoken(max(1, mine["ends"] - self.clock()), lang)
        if mine["told"] and words.only_here(text):
            mine["told"] = None
            return self._line("timer_to_here", lang, length=left)
        if not mine["told"] and (words.by_phone(text) and not words.right_now(text) or words.calls_me(text) and words.when_over(text)):
            why = self.phone_problem(lang, wait=max(1, mine["ends"] - self.clock()))
            if why:
                line = self._line("timer_left", lang, length=left)
                line.text = f"{why} {line.text}"
                return line
            mine["told"] = self._reminder(timer.spoken(mine["total"], lang), lang)
            return self._line("timer_to_phone", lang, "happy", length=left)
        return None

    def _call_out(self, person, line):
        """At the desk: now, and twice more if they aren't back."""
        now = self.clock()
        self.outbox.append(replace(line, expires=now + 20))
        self.called_back += [(person, now + 25, line), (person, now + 50, line)]

    def _watch_timers(self, now):
        """Calls them when it's over, even if they've walked away, and twice more if they aren't back. Only their name is said."""
        for person in [p for p, t in self.timers.items() if now >= t["ends"]]:
            t = self.timers.pop(person)
            line = Line(say("timer_up", t["lang"], name=person, length=timer.spoken(t["total"], t["lang"])), t["lang"], "happy", private=False, person=person)
            if person == self.person:
                self.settled_at = max(self.settled_at, now + self.s.settle)
            if t["told"]:
                why = self.phone_problem(t["lang"], person)
                if self.phone_me(person, t["told"], line):
                    continue
                line = replace(line, text=f"{line.text} {why}".strip())      # it promised to ring, so it says why it didn't
            self._call_out(person, line)
        for call in [c for c in self.called_back if now >= c[1]]:
            self.called_back.remove(call)
            person, _, line = call
            if self.person != person or now - self.face_at > 5:      # still away
                self.outbox.append(replace(line, expires=now + 20))

    # ------------------------------------------------------------- calls (voice_agent.py) ---
    def _can_call(self, task_id=None):
        """Set up, alone, enough money left, and not calling about the same task all day."""
        most = voice_agent.MINUTES * voice_agent.RUPEES_A_MINUTE
        return bool(self.caller) and self.alone() and self.no_calls.get(self.person) != self.today() and not self.store.over_limit(self.today().isoformat(), most, self.s) and (
            task_id is None or self.clock() - self.rang.get(task_id, -1e9) >= CALL_GAP)

    def _ring(self, task, lang):
        now = self.clock()
        self.rang[task["id"]] = self.last_offer = now
        self.call_next.discard(task["id"])
        self.store.update(task["id"], offered_at=now, asked_at=now)
        self.store.log(self.person, "rang", task["id"])
        self._set("ringing", 30, task_id=task["id"], lang=lang, title=task["title"])
        self._show({"kind": "call", "ringing": True, "title": task["title"]})

    def _missed_time(self):
        """A time they booked for a task has begun, and nothing was started: call about it, once."""
        day, events = self.events.get(self.person, (None, []))
        if day != self.today() or not self._can_call():
            return False
        for event in events:
            start, all_day = calendar_voice.starts(event)
            if all_day or not MISSED[0] <= (self.now() - start).total_seconds() / 60 <= MISSED[1]:
                continue
            for task in self.store.open_tasks(self.person):
                titles = [words.label("work_on", x, title=task["title"].replace("|", " ")) for x in words.LANGUAGES]
                begun = self.clock() - (task["active"] or -1e9) <= (self.now() - start).total_seconds() + 600      # from 10 minutes before
                if calendar_voice.name(event) in titles and not begun and self.store.next_step(task["id"]) and self.store.claim(
                        f"missed:{self.person}:{task['id']}:{start:%Y-%m-%d %H:%M}"):
                    self._ring(task, task["language"] or self.lang())
                    return True
        return False

    # Their own cell phone, only when they ask for it. It tells them their day and sends them back to the screen.
    # Nothing said there starts, books or finishes anything.
    def on_phone(self):
        """Baxi stays quiet at the desk while it's talking with them on the phone."""
        return any(call["person"] == self.person and not call.get("desk") for call in self.phoned)

    def at_the_desk(self):
        """They pressed Talk or typed: the call is over for them, or they declined it. Sarvam can take minutes to say so, and Baxi mustn't be deaf until then."""
        with self.lock:
            for call in self.phoned:
                if call["person"] == self.person:
                    call["desk"] = True

    def phone_problem(self, lang=EN, person=None, wait=0):
        """Why Baxi can't call their cell phone now, in plain words, or "" if it can. person: someone who asked for it before they walked away.
        wait: the call is for that many seconds from now, so a call going on at the moment doesn't matter."""
        who = person or self.person
        going_on = [c for c in self.phoned if c["person"] == who and not c.get("desk")]
        if not self.phone or not who or not person and not self.alone() or not person and not wait and self.mode in ("viva", "ringing", "calling") or going_on and wait < 60:
            return say("phone_busy", lang)
        if not self.phone.of(who):
            return say("phone_no_number", lang)
        today = [h["ts"] for h in self.store.history(who) if h["what"] == "phoned" and self.clock() - h["ts"] < 86400]
        most = voice_agent.rupees(voice_agent.MINUTES * 60)
        if self.no_calls.get(who) == self.today():
            return say("phone_stopped", lang)
        if len(today) >= self.phone_a_day:
            return say("phone_max", lang, n=self.phone_a_day)
        if self.clock() + wait - max(today, default=-1e9) < PHONE_GAP:
            return say("phone_soon", lang)
        kept = most * sum(c["id"] is not None for c in self.phoned) if wait else 0      # set aside for a call that will be over, and is free if it was declined
        over = self.store.over_limit(self.today().isoformat(), most - kept, self.s)
        if over:
            return say("phone_chat_limit" if over == "chat_limit" else "phone_day_limit", lang, cost=f"{most:g}",
                       limit=f"{self.s.chat_rupees if over == 'chat_limit' else self.s.daily_rupees:g}")
        return ""

    def phone_me(self, person=None, told=None, line=None):
        """They pressed the button or asked for it. Counts the dearest it can cost first, so the limits hold. True if it's about to ring.
        person, told and line are for a call they asked for in advance: line is said at the desk if the call can't be made."""
        with self.lock:
            if self.phone_problem(person=person):
                return False
            who, day = person or self.person, self.today().isoformat()
            self.store.add_spend(day, "phone", voice_agent.rupees(voice_agent.MINUTES * 60))
            self.store.log(who, "phoned")
            call = {"id": None, "person": who, "day": day, "began": self.clock(), "next": self.clock() + 10, "line": line}
            self.phoned.append(call)
            self.jobs.put(("phone", who, call, told or self._briefing()))
            return True

    def _briefing(self):
        """What the voice agent gets for a phone call: today's list, and the first thing to do."""
        lang = self.lang()
        items = [f"{i['clock']} " * bool(i["clock"]) + (say("due_item", lang, title=i["title"]) if i["due"] else i["title"])
                 for i in self._items(lang) if i["mark"] != "done"][:6]
        day = say("phone_day", lang, items="; ".join(items)) if items else say("phone_day_free", lang)
        task = next((t for t in self._tasks_in_order() if self.store.next_step(t["id"])), None)
        told = self._told({**dict(task), "language": lang}, self.store.next_step(task["id"]), "phone_hi", "phone", day=day) if task else {
            "language": voice_agent.LANGUAGES[lang], "hello": say("phone_hi_free", lang, name=self.person, day=day).replace("Baxi", NAME_ALOUD[lang]),
            "variables": {"person_name": self.person, "task": "nothing yet", "due": "no date given", "next_step": "tell Baxi what to do first", "minutes": "5", "place": "phone"}}
        told["variables"]["day"] = "; ".join(items) or "nothing planned"
        return told

    def _ring_phone(self, person, call, told):
        attempt = self.phone.ring(person, self.call_in(told, person))
        with self.lock:
            call["id"] = attempt
            if attempt:
                self._used("Sarvam Voice Agent", "called your cell phone", person)
                self.store.log(person, "phone_rang")
                return
            self.phoned.remove(call)
            self.store.add_spend(call["day"], "phone", -voice_agent.rupees(voice_agent.MINUTES * 60))      # Sarvam refused, so it cost nothing
            if call["line"]:                               # a timer: tell them here instead
                return self._call_out(person, call["line"])
            if self.person == person and self.alone():
                self._announce("no_phone", emotion="sad")

    def _watch_phones(self, now):
        for call in self.phoned:
            if call["id"] and now >= call["next"]:
                call["next"] = now + 5
                self.jobs.put(("phone_over", call["person"], call))

    def _phone_over(self, person, call):
        """Afterwards: the real cost, whether they said to stop calling, and back to the screen."""
        result = self.phone.outcome(call["id"])
        if result:
            result["said"] = self.from_call(person, result["said"])
        with self.lock:
            if call not in self.phoned or not result and self.clock() - call["began"] < 330:
                return
            self.phoned.remove(call)
            if result:
                self.store.add_spend(call["day"], "phone", voice_agent.rupees(result["seconds"]) - voice_agent.rupees(voice_agent.MINUTES * 60))
                if any(words.no_calls(text) for text in result["said"]):
                    self.no_calls[person] = self.today()
                    return
            if self.person != person or not self.alone() or self.mode != "idle" or call.get("desk"):
                return                                     # they're already talking here, so don't bring up the call again
            lang = self.lang()
            if result and not result["seconds"]:
                return self._announce("phone_missed", lang, name=person)
            if call["line"]:
                return                                     # it was only a reminder to come back
            line, offer = self._line("phone_back", lang, "happy", name=person), self._offer(ignore_gap=True, reply=True)
            if offer:
                offer.text = line.text + " " + offer.text
            else:
                line.text += " " + say("phone_back_free", lang)
            line = offer or line
            line.expires = self.clock() + 45
            self.outbox.append(line)

    def _told(self, task, step, hello, place, **more):
        """All that the voice agent gets to know."""
        lang, minutes = task["language"] or self.people[task["person"]].language, round(min(step["minutes"], self.s.session_minutes))
        return {"language": voice_agent.LANGUAGES[lang], "hello": say(hello, lang, name=task["person"], title=task["title"], **more).replace("Baxi", NAME_ALOUD[lang]),
                "variables": {"person_name": task["person"], "task": task["title"], "due": self.due(task, lang) or "no date given",
                              "next_step": step["text"], "minutes": str(minutes), "place": place, "day": "not known"}}

    def call_me(self, task_id=None):
        """They asked for a call, on the page or in words, so the 3-hour gap doesn't apply. True if it's ringing."""
        with self.lock:
            task = self.store.task(task_id) if task_id else next(iter(self._tasks_in_order()), None) if self.alone() else None
            if not task or task["person"] != self.person or task["status"] != "open" or not self.store.next_step(task["id"]):
                return False
            if self.mode in (*CONFIRMS, "working", "viva", "ringing", "calling") or not self._can_call():
                return False
            self._ring(task, task["language"] or self.lang())
            return True

    def answer_call(self):
        """They picked up. Returns what the voice agent is told, or None. The first minute is counted now."""
        with self.lock:
            if self.mode != "ringing" or not self.alone() or not self._can_call():
                return None
            c, now = self.ctx, self.clock()
            task, step, lang = self.store.task(c["task_id"]), self.store.next_step(c["task_id"]), c["lang"]
            self._set("calling", task_id=task["id"], lang=lang, title=task["title"], began=now, minutes=0, address=False)
            self._show({"kind": "call", "ringing": False, "title": task["title"]})
            self._watch_call(now)
            self.store.log(self.person, "answered", task["id"])
            self._used("Sarvam Voice Agent", "called you about a task")
            return {"seconds": voice_agent.MINUTES * 60, **self._told({**dict(task), "language": lang}, step, "call_hi", "screen")}

    def call_address(self):
        """The one-time address, once per call and only while it's going on."""
        with self.lock:
            if self.mode != "calling" or self.ctx["address"] or not self.alone():
                return None
            self.ctx["address"] = True
        return self.caller.address()                       # not while holding the lock: this waits for the internet

    def _watch_call(self, now):
        """Counts each started minute as Sarvam does, and gives up on a call that never ended. True while it's going on."""
        c, passed = self.ctx, now - self.ctx["began"]
        while c["minutes"] < voice_agent.MINUTES and passed >= c["minutes"] * 60:
            c["minutes"] += 1
            self.store.add_spend(self.today().isoformat(), "voice-agent", voice_agent.RUPEES_A_MINUTE)
        if passed > voice_agent.MINUTES * 60 + 20:
            self._idle()
        return True

    def end_call(self, lines, originals=None):
        """The call is over. Their own words decide what happens. Nothing is booked here: a new time is asked again.
        originals: the same lines before they were translated, for their history."""
        with self.lock:
            if self.mode != "calling" or not self.alone():
                return None
            task, lang = self.store.task(self.ctx["task_id"]), self.ctx["lang"]
            for (who, text), (_, original) in zip(lines, originals or lines):
                self._remember("user" if who == "me" else "assistant", text)
                self._keep("you" if who == "me" else "baxi", original)
            if any(who == "me" and words.feels_low(text) for who, text in lines):
                self.settled_at = max(self.settled_at, self.clock() + 1800)       # as in heard(): no more tasks for half an hour
                self.given.clear()
            what, detail = self.brain.after_call(lines, lang)
            self.store.log(self.person, f"call:{what}", task["id"])
            if what == "start":
                return self._start(task["id"], lang)
            if what == "finished":
                return self._tick_off(task, lang)
            if what == "stuck":
                return self._help(detail, lang)
            self._idle()
            if what == "time":
                return self._time_from_call(task, detail, lang)
            if what == "no_calls":
                return self._stop_calling(task, lang)
            self.store.update(task["id"], dodges=0)        # they talked about it, which is not ignoring it
            return self._line("call_over", lang, "happy", title=task["title"])

    def _stop_calling(self, task, lang):
        self.no_calls[self.person] = self.today()
        self.store.update(task["id"], dodges=0)
        self._idle()
        return self._line("no_calls", lang, title=task["title"])

    def _time_from_call(self, task, text, lang):
        """The time they named, asked again: only a clear yes books it."""
        day, clock = self.brain.when(text)
        self.store.update(task["id"], dodges=0)
        if clock:
            start = dt.datetime.combine(day or self.today(), clock, self.now().tzinfo)
            self._set("call_time", 60, task_id=task["id"], lang=lang)      # another time they say now is for this task
            if start <= self.now():
                return self._line("past_time", lang)
            calendar = self.calendars.get(self.person)
            try:
                if calendar and not calendar.is_free(start, MINUTES):
                    return self._line("busy_then", lang)
            except Exception as e:
                return self._google_trouble(e, lang)
            if calendar:
                return self._ask_slots(task, [start], lang, offer=False)
        else:
            start = dt.datetime.combine(day or self.today() + dt.timedelta(days=1), dt.time(6), self.now().tzinfo)
        self._idle()
        self.store.update(task["id"], snooze_until=self.clock() + max(0, (start - self.now()).total_seconds()))
        return self._line("call_over", lang, "happy", title=task["title"])

    # ------------------------------------------------------------- ten minutes together ---
    def _start(self, task_id, lang, minutes=None):
        step = self.store.next_step(task_id)
        minutes = min(minutes or step["minutes"], self.s.session_minutes)
        self.store.update(task_id, dodges=0, active=self.clock())
        self.store.log(self.person, "session", task_id)
        self._set("working", task_id=task_id, step_id=step["id"], minutes=minutes, lang=lang, title=self.store.task(task_id)["title"],
                  ends=self.clock() + minutes * 60)
        self._show({"kind": "countdown", "left": minutes * 60, "total": minutes * 60})
        return self._line("session", lang, "happy", minutes=minutes, step=step["text"])

    def _finish_step(self, lang):
        task = self.store.task(self.ctx["task_id"])
        done, total = self.store.finish_step(self.ctx["step_id"])
        self.store.log(self.person, "step_done", task["id"])
        self._idle()
        if done == total and self._on_year(task):
            return self._year_done(task, lang)
        if done == total and (task["kind"] in days.LIST or task["deadline"] == self.today().isoformat()):
            return self._crossed_off(task, lang)
        self._show({"kind": "done", "done": done, "total": total}, 10)
        if done == total:
            return self._line("task_done", lang, "love", title=task["title"])
        return self._line("step_done", lang, "happy", done=done, total=total)

    # ------------------------------------------------------------- the day's list ---
    def _crossed_off(self, task, lang):
        """Something on today's list is done: shows the tick, and how much is left."""
        self._show_board(12)
        left = sum(i["mark"] != "done" for i in self.board)
        return self._line("ticked" if left else "all_done", lang, "happy" if left else "love", title=task["title"], left=left)

    def _tick_off(self, task, lang):
        """They said it's finished. "No" within half a minute puts it back."""
        self.store.update(task["id"], status="done", active=self.clock())
        self.store.log(self.person, "closed", task["id"])
        self._set("ticked", 30, task_id=task["id"], lang=lang)
        if self._on_year(task):
            return self._year_done(task, lang, offer=False)            # "no" now means it isn't finished, so the next one waits
        if task["kind"] in days.LIST or task["deadline"] == self.today().isoformat():
            return self._crossed_off(task, lang)
        self._show({"kind": "done", "text": task["title"] if can_draw(task["title"]) else ""}, 10)
        return self._line("task_done", lang, "love", title=task["title"])

    def _finished(self, text, lang):
        """"I finished the lab quiz" without a session running. None if it isn't clear that they mean a task."""
        tasks = [t for t in self.store.open_tasks(self.person) if t["prep"] != "sending"]
        which = words.named(text, [t["title"] for t in tasks])
        if which is None and self.mode in ("offered", "why"):
            which = next((i for i, t in enumerate(tasks) if t["id"] == self.ctx["task_id"]), None)
        if which is not None:
            return self._tick_off(tasks[which], lang)
        if not tasks or self.mode == "which_done":
            return None
        self._show_board(20)
        self._set("which_done", 60, lang=lang)
        return self._line("which_done", lang)

    def _several(self, text, lang):
        """Several things in one sentence, or a plan for the day. Sarvam 105B picks the functions; this checks and runs them.
        Lists are saved at once, like any task. Calendar events still need a clear yes. None = treat it as one ordinary request."""
        tasks = self.store.open_tasks(self.person)
        found = self.brain.actions(text, lang, [t["title"] for t in tasks[:12]])
        if not found or (len(found) == 1 and found[0]["do"] not in ("todo", "learning")):
            return None
        if any(words.only_a_call(x["title"]) for x in found):
            return self._wants_call(text, lang)
        calendar, now, listed, events, ticked = self.calendars.get(self.person), self.now(), [], [], None
        for x in found:
            day, clock = x["day"], x["time"]
            if x["do"] == "done":
                which = words.named(x["title"], [t["title"] for t in tasks])
                if which is not None:
                    ticked = tasks.pop(which)
                    self.store.update(ticked["id"], status="done", active=self.clock())
                    self.store.log(self.person, "closed", ticked["id"])
                continue
            if x["do"] == "event" and calendar and clock:
                start = dt.datetime.combine(day or self.today(), clock, now.tzinfo)
                if start > now:
                    events.append({"title": x["title"].replace("|", " "), "start": start, "minutes": 30})
                    continue
            kind = {"learning": "learn", "task": "work"}.get(x["do"], "todo")
            day = day or (None if kind == "work" else self.today())
            task_id = self.store.add_task(self.person, x["title"], kind, text[:600], "", day and day.isoformat(), lang,
                                          f"{clock:%H:%M}" if clock and day else None)
            self.store.log(self.person, "added", task_id)
            if kind == "todo":                             # nothing to prepare, so no AI call
                self.store.set_steps(task_id, [{"text": x["title"], "minutes": self.s.session_minutes}])
                self.store.update(task_id, prep="ready")
            else:
                self.busy[self.person] = "making"
                self.given.add(task_id)
                self.jobs.put(("task", task_id))
            listed.append(x["title"])
        if not (listed or events or ticked):
            return None
        self._idle()
        self._show_board(12)
        line = self._line("listed", lang, "happy", items=", ".join(listed))
        if not listed:
            line.text = ""
        if ticked:
            left = sum(i["mark"] != "done" for i in self.board)
            line.text = f"{say('ticked' if left else 'all_done', lang, title=ticked['title'], left=left)} {line.text}".strip()
        if events:
            shown = screen_language(lang)
            ask = self._ask_add(events[0], lang, text) if len(events) == 1 else None
            if not ask:
                self._set("confirm_events", self.s.confirm_wait, lang=lang, events=events)
                self._show({"kind": "confirm", "question": words.label("add_events", shown, n=len(events))})
                ask = self._line("ask_events", lang, items="; ".join(self._when(e, lang) for e in events))
            line.text, line.emotion = f"{line.text} {ask.text}".strip(), ask.emotion
        return line

    def _when(self, event, lang):
        return f"{event['title']}, {say_time(event['start'], self.today(), lang, full=True)}"

    def _add_events(self, lang):
        """After a clear yes: exactly the events that were read out."""
        events, calendar = self.ctx["events"], self.calendars.get(self.person)
        self._idle()
        if not self.alone() or not calendar:
            return self._line("not_changed", lang)
        results = [calendar.add(f"{e['title']}|{e['start']:%Y-%m-%d %H:%M}|{e['minutes']}", self.now())[0] for e in events]
        self._just_booked([dict(e) for e, ok in zip(events, results) if ok])
        self.store.log(self.person, "calendar:add")
        self.jobs.put(("events", self.person))
        if not all(results):
            return self._line("dates_some", lang, "sad", done=sum(results), n=len(results))
        self._show({"kind": "done", "text": words.label("dates_done", screen_language(lang), n=len(results))}, 8)
        titles = [e["title"] for e in events]              # the same thing on several days: say the days instead
        return self._line("events_added", lang, "happy", items=", ".join(titles) if len(set(titles)) == len(titles) else "; ".join(self._when(e, lang) for e in events))

    # ------------------------------------------------------------- "don't carry it into 2027" ---
    def _year(self):
        """The year whose leftovers are being cleared. In spring it is still last year's."""
        now = self.today()
        return now.year if now.month >= 7 else now.year - 1

    def _on_year(self, task):
        return any(t["id"] == task["id"] for t in self.store.year_tasks(task["person"], self._year()))

    def _year_open(self):
        """What's left on the list, the easiest first."""
        return sorted((t for t in self.store.year_tasks(self.person, self._year()) if t["status"] == "open"), key=lambda t: EASIEST.index(t["kind"]))

    def _show_year(self, seconds=12):
        items = self.store.year_tasks(self.person, self._year())
        self._show({"kind": "year", "next": self._year() + 1, "look": "plain" if self._year_open() else "done",
                    "items": [("", t["title"], "open" if t["status"] == "open" else "done") for t in sorted(items, key=lambda t: t["status"] != "open")]}, seconds)

    def _with_list(self, line, lang):
        """Their chats get the whole list too, for the phone app and the website's Chats page."""
        line.letter = line.letter or checklist(words.label("not_into", lang, n=self._year() + 1), self.store.year_tasks(self.person, self._year()))
        return line

    def _old_year(self, asked, lang):
        """"Clear my 2026 list": asks what they put off, or goes on with what's left."""
        if asked == "clear" and self._year_open():
            return self._year_next(lang, say("year_listed", lang, items=", ".join(t["title"] for t in self._year_open()), next=self._year() + 1, title=self._year_open()[0]["title"]))
        self._idle()
        self._set("old_year", 180, lang=lang)
        return self._line("year_ask", lang, "happy", year=self._year())

    def _year_list(self, text, lang):
        """Their answer: every thing in it goes on the list, and Baxi starts on the easiest. None = it was about something else."""
        if self.ctx.get("applying"):
            if words.never_mind(text) or text.lower().strip(" .") == "skip":
                if self._year_open():
                    return self._old_year("clear", lang)
                self._idle()
                return self._line("later_ok", lang)
            target = re.sub(r"^(?:i(?:'m| am) )?(?:apply(?:ing)?\b *)?(?:for\b *)?", "", text.strip(" ."), flags=re.I)
            if not target or words.plain(text) or "?" in text or len(target) > 38:
                return self._line("year_apply", lang)
            title = "Apply " + (target if target.lower().startswith("to ") else "for " + target)
            return self._add_year([dict(title=title, about=title, kind="work", recipient="")], lang)
        if words.answer(text) in ("no", "later") and words.plain(text):
            self._idle()
            return self._line("later_ok", lang)
        found = self.brain.put_off(text, lang)
        if not found:
            again = self.ctx.get("again")
            self._idle()
            if again:
                return None
            self._set("old_year", 180, lang=lang, again=True)
            return self._line("year_none", lang)
        return self._add_year(found, lang)

    def _add_year(self, found, lang):
        have = {t["title"].casefold() for t in self._year_open()}
        applying = False
        for x in found:
            if lang == "en-IN" and re.fullmatch(r"apply(?:ing)?(?: for| to)?[. ]*", x["title"], re.I):
                applying = True
                continue
            if x["title"].casefold() in have:
                continue
            have.add(x["title"].casefold())
            task_id = self.store.add_task(self.person, x["title"], x["kind"], x["about"], x["recipient"], None, lang)
            self.store.put_on_year(task_id, self._year())
            self.store.log(self.person, "added", task_id)
            if x["kind"] == "todo":                        # nothing to prepare, so no AI call
                self.store.set_steps(task_id, [{"text": x["title"], "minutes": self.s.session_minutes}])
                self.store.update(task_id, prep="ready")
            else:
                self.busy[self.person] = "making"
                self.jobs.put(("task", task_id))
        left = self._year_open()
        if applying:
            self._set("old_year", 180, lang=lang, applying=True)
            line = self._line("year_apply", lang)
            if left:
                self._show_year()
                line.text = ", ".join(t["title"] for t in left) + ". " + line.text
            return line
        return self._year_next(lang, say("year_listed", lang, items=", ".join(t["title"] for t in left), next=self._year() + 1, title=left[0]["title"]))

    def _year_next(self, lang, before, wait=True):
        """Says `before`, and offers the easiest thing left, now or as soon as Baxi has prepared it."""
        self._idle()
        task = self._year_open()[0]
        if task["prep"] in ("new", "sending", "unknown"):
            self.year_first = (self.person, task["id"])
            self._show_year()
            line = self._line("year_wait", lang, "happy")
            line.text = f"{before} {line.text}" if wait else before
            return self._with_list(line, lang)
        self.year_first = None
        self.store.update(task["id"], offered_at=self.clock())
        self.last_offer = self.clock()
        line = self._offer_line(task, lang)
        line.text = f"{before} {line.text}"
        return self._with_list(line, lang)

    def _bring_year(self):
        """The thing Baxi was preparing is ready: bring it up at once, because they're waiting for it."""
        who, task_id = self.year_first or (None, None)
        task = self.store.task(task_id) if who == self.person else None
        if not task or task["prep"] == "new":
            return False
        self.year_first = None
        return task["status"] == "open" and bool(self._offer(task=task))

    def _year_done(self, task, lang, offer=True):
        """One thing less to carry. Shows the list, and goes on with the next one."""
        left, title = self._year_open(), task["title"]
        if not left:
            self._show_year(20)
            return self._with_list(self._line("year_all", lang, "love", title=title, next=self._year() + 1), lang)
        before = say("year_done", lang, title=title, next=self._year() + 1, left=", ".join(t["title"] for t in left))
        if offer:
            return self._year_next(lang, before, wait=False)
        self.year_first = (self.person, left[0]["id"])
        self._show_year()
        line = self._line("year_wait", lang, "happy")
        line.text = before
        return self._with_list(line, lang)

    # ------------------------------------------------------------- emails ---
    def _review(self, task, lang, read=True):
        d = task["draft"]
        if TOPIC in blanks(d):                             # nothing to read yet: ask what it's about
            self._set("reviewing", 180, task_id=task["id"], lang=lang)
            return self._line("mail_topic", lang)
        self._set("reviewing", 300, task_id=task["id"], lang=lang)
        self._show({"kind": "greeting", "name": self.person, "title": task["title"], "due": ""})
        text = f"{d['subject']}.\n{d['body']}\n" if read else ""
        line, missing = self._line("review_own" if self.own_mail else "review", lang, "neutral"), blanks(d)
        if missing:
            line = self._line("mail_blanks", lang, "neutral", items=", ".join(missing))
        extra = [say("mail_limit", lang, n=self.s.emails_a_day)] if d.get("limit") and read else []
        extra += [say("review_unsure", lang)] if d.get("unsure") else []
        line.text, line.exact, line.letter = text + " ".join([*extra, line.text]), text, letter(task["recipient"], d) if read else ""
        return line

    def _change_mail(self, task, text, lang):
        """Changes the draft as they asked and reads it again."""
        kept = {k: v for k, v in task["draft"].items() if k not in ("unsure", "limit")}
        if TOPIC in blanks(kept):                          # they said what it's about: now it can be written
            if words.is_question(text) or words.answer(text) and words.plain(text):
                return self._review(task, lang)
            self.store.update(task["id"], about=text, draft={"told": True}, prep="new")
            self._idle()
            self.busy[self.person], self.year_first = "making", (self.person, task["id"])
            self.jobs.put(("task", task["id"]))
            return self._line("year_wait", lang, "happy")
        filled, more = self.brain.fill(kept, text, lang) if blanks(kept) else (None, True)
        kept |= filled or {}
        new = kept | (self.brain.revise(kept, text, lang) if more or not filled else {})
        self.store.update(task["id"], draft=new)
        same = all(new[k] == task["draft"][k] for k in ("subject", "body"))      # don't read out the same email as if it had changed
        line = self._review(self.store.task(task["id"]), lang, read=not same)
        if same:
            line.text = f"{say('mail_same', lang)} {line.text}"
        return line

    def _ask_send(self, task, lang):
        if blanks(task["draft"]):                          # never sent with "[your account number]" in it
            return self._review(task, lang, read=False)
        if self.own_mail:
            self._idle()
            return self._line("mail_ready", lang, "happy")
        address = self.store.contact(self.person, task["recipient"])
        if not address:
            self._set("need_address", 600, task_id=task["id"], lang=lang)
            return self._line("need_address", lang, to=task["recipient"])
        # Freeze exactly what will be sent. A later edit has to be confirmed again.
        self._set("confirm_send", self.s.confirm_wait, task_id=task["id"], lang=lang, to=address,
                  subject=task["draft"]["subject"], body=task["draft"]["body"])
        shown_lang = screen_language(lang)
        who = task["recipient"] if can_draw(task["recipient"]) else address
        self._show({"kind": "confirm", "question": say("ask_send", shown_lang, to=who), "detail": address})
        return self._line("ask_send", lang, "surprised", to=task["recipient"])

    def _send(self, lang):
        c, person = self.ctx, self.people[self.person]
        task = self.store.task(c["task_id"])
        same = (task["draft"].get("subject"), task["draft"].get("body")) == (c["subject"], c["body"])
        if not self.alone() or task["person"] != self.person or not same or blanks(c) or not self.store.claim_send(task["id"]):
            self._idle()
            return self._line("not_sent", lang)
        result = self.mailer.send(person, c["to"], c["subject"], c["body"])
        self.store.log(self.person, f"email:{result}", task["id"])
        self.store.update(task["id"], prep={"sent": "sent", "practice": "sent", "unknown": "unknown"}.get(result, "ready"))
        self._idle()
        if result in ("sent", "practice"):
            done, total = self.store.finish_step(self.store.next_step(task["id"])["id"])
            self._show({"kind": "done", "done": done, "total": total}, 10)
            if result == "sent" and done == total and self._on_year(task):
                return self._year_done(task, lang)
        key = {"sent": "sent", "practice": "practice_sent", "unknown": "send_unknown"}.get(result, "send_failed")
        return self._line(key, lang, "love" if result == "sent" else "neutral" if result == "practice" else "sad")

    def add_contact(self, name, address):
        """Typed on the laptop page. Addresses never come from speech, photos or the AI."""
        with self.lock:
            address = address.strip()
            if not self.alone() or not words.tokens(name) or not valid_address(address):
                return None
            self.store.save_contact(self.person, name, address)
            if self.mode == "need_address":
                task = self.store.task(self.ctx["task_id"])
                if self.store.contact(self.person, task["recipient"]):
                    return self._ask_send(task, self.ctx["lang"])
            return Line("", self.lang())

    # ------------------------------------------------------------- calendar ---
    def _book(self, lang):
        c = self.ctx
        if not self.alone():
            self._idle()
            return self._line("later_ok", lang)
        when = dt.datetime.fromisoformat(c["slot"])
        calendar = self.calendars.get(self.person)
        ok = False
        if calendar:
            ok, _ = calendar.add(f"{c['title'].replace('|', ' ')}|{when:%Y-%m-%d %H:%M}|{c['minutes']:g}", self.now())
        self._idle()
        if not ok:
            return self._line("not_booked", lang, "sad")
        task = self.store.task(c["task_id"])
        self.store.log(self.person, "booked", task["id"])
        if task["kind"] == "time":
            done, total = self.store.finish_step(self.store.next_step(task["id"])["id"])
            self._show({"kind": "done", "done": done, "total": total}, 10)
        return self._line("booked", lang, "happy", title=c["title"], when=say_time(when, self.today(), lang))

    def _calendar(self, text, lang, so_far=None, adding=False):
        """Add, look up, move or delete one event. Changes are read out and need a clear yes.
        so_far: a request that lacked something Baxi has just asked about."""
        calendar = self.calendars.get(self.person)
        if not calendar:
            return self._line("no_calendar", lang)
        earlier = []
        if not so_far and words.refers_back(text):         # "add it": what they told Baxi just before
            earlier = [x["content"] for x in self.history.get(self.person, []) if x["role"] == "user"][-5:-1]
        request = self.brain.calendar(text, lang, so_far, earlier, adding or bool(earlier))
        try:
            kind, got = calendar_voice.prepare(request, calendar, self.now())
        except AIError:
            raise
        except Exception as e:
            return self._google_trouble(e, lang)
        shown = screen_language(lang)
        day = lambda d, x=lang: say_day(d, self.today(), x)
        if kind == "missing":                              # remember the request, so the answer completes it
            self._set("need_more", 90, lang=lang, request={**request, "asked": got})
            return self._line("need_" + got, lang)
        if kind == "move":
            return self._move(text, got, lang)
        if so_far:
            self._idle()
        if kind == "past" and got.hour == 0 and got.date() == self.today():      # "12 AM on the 26th", said on the 26th: the coming midnight
            kind, got = "add", {"title": request["title"], "start": got + dt.timedelta(days=1), "minutes": request["minutes"]}
        if kind == "past":
            self._set("need_more", 90, lang=lang, request={**request, "time": None, "asked": "time"})
            return self._line("past_time", lang)
        if kind == "list" or kind == "none" and request["action"] == "list":
            return self._on_day(got if kind == "none" else got[0], [] if kind == "none" else got[1], lang)
        if kind == "none":
            return self._line("no_events", lang, when=day(got))
        if kind == "many":
            return self._line("many_events", lang)
        if kind == "choose":
            self._set("choose_event", 120, lang=lang, events=got)
            items = "; ".join(f"{i}: {self._event(e, lang)}" for i, e in enumerate(got, 1))
            return self._line("which_event", lang, n=len(got), items=items)
        if kind == "delete":
            return self._ask_delete(got, lang)
        return self._ask_add(got, lang, "" if so_far else text)

    def _recent(self):
        """The events Baxi put on this person's calendar in the last 15 minutes."""
        at, events = self.booked.get(self.person, (-1e9, []))
        return events if self.clock() - at < 900 else []

    def _just_booked(self, events):
        self.booked[self.person] = (self.clock(), events)

    def _move(self, text, title, lang, moves=None):
        """"I said the 26th, not today": moves events Baxi just added, or one they name. Read out first, and only after a clear yes."""
        recent, calendar = self._recent(), self.calendars.get(self.person)
        moves = moves or (self.brain.moves(text, lang, recent) if recent else [])
        if not moves and title:
            try:
                found = calendar.find_coming(title, self.now())
            except Exception as e:
                return self._google_trouble(e, lang)
            events = []
            for e in found:
                start, ends = calendar_voice.starts(e)[0], e.get("end", {}).get("dateTime")
                long = (dt.datetime.fromisoformat(ends.replace("Z", "+00:00")) - start).total_seconds() // 60 if ends else 30
                if not e.get("recurringEventId") and not e.get("attendees"):      # one event of their own, nobody else's plans
                    events.append({"title": calendar_voice.name(e), "start": start, "minutes": max(5, int(long))})
            moves = self.brain.moves(text, lang, events) if events else []
        if not moves:
            return self._line("move_which", lang)
        if any(start <= self.now() for _, start in moves):
            return self._line("past_time", lang)
        shown = screen_language(lang)
        self._set("confirm_move", self.s.confirm_wait, lang=lang, moves=moves)
        self._show({"kind": "confirm", "question": words.label("move_event", shown, title=moves[0][0]["title"]) if len(moves) == 1
                    else words.label("move_events", shown, n=len(moves)), "times": [say_time(x, self.today(), shown) for _, x in moves]})
        return self._line("ask_move", lang, items=self._moves(moves, lang))

    def _moves(self, moves, lang):
        return "; ".join(say("move_item", lang, title=e["title"], old=say_time(e["start"], self.today(), lang),
                             new=say_time(start, self.today(), lang)) for e, start in moves)

    def _do_move(self, lang):
        """After a clear yes: adds the new time first, and removes the old one only if that worked, so nothing is ever lost."""
        moves, calendar = self.ctx["moves"], self.calendars.get(self.person)
        self._idle()
        if not self.alone() or not calendar:
            return self._line("not_changed", lang)
        done = []
        try:
            for event, start in moves:
                title = event["title"].replace("|", " ")
                old = calendar.find_day(event["start"].date(), title, f"{event['start']:%H:%M}")
                if len(old) == 1 and calendar.add(f"{title}|{start:%Y-%m-%d %H:%M}|{event['minutes']}", self.now())[0] and calendar.delete_selected(old[0])[0]:
                    done.append((event, start))
        except Exception as e:
            print("Calendar problem:", type(e).__name__)
        kept = [e for e in self._recent() if not any(e is x for x, _ in done)]
        self._just_booked(kept + [{**e, "start": start} for e, start in done])
        self.jobs.put(("events", self.person))
        if len(done) < len(moves):
            return self._line("move_part", lang, "sad")
        self.store.log(self.person, "calendar:move")
        self._show({"kind": "done", "text": words.label("moved", screen_language(lang))}, 8)
        return self._line("moved", lang, "happy", items=self._moves(done, lang))

    def _on_day(self, day, events, lang):
        """Everything on one day: what's in their calendars, and the tasks due then."""
        shown, when = screen_language(lang), say_day(day, self.today(), lang)
        due = [t["title"] for t in self.store.open_tasks(self.person) if t["deadline"] == day.isoformat()]
        items = [self._event(e, lang) for e in events[:8]] + [say("due_item", lang, title=t) for t in due]
        if not items:
            return self._line("no_events", lang, when=when)
        self._idle()
        self._show_day([self._item(e, shown) for e in events] + [(words.label("due_short", shown), t) for t in due], day)
        return self._line("events_on", lang, when=when[0].upper() + when[1:], items="; ".join(items))

    def _whats_on(self, day, tasks, lang):
        """"Do I have any work tomorrow?" It never says nothing is on without looking in their calendars."""
        calendar = self.calendars.get(self.person)
        look = lambda d: calendar.find_day(d, everything=True) if calendar else []
        try:
            if day and day != self.today():
                return self._on_day(day, look(day), lang)
            events = [e for e in look(self.today()) if calendar_voice.starts(e)[1] or calendar_voice.starts(e)[0] >= self.now()]
            if not events and not tasks and calendar:      # nothing left today: say what tomorrow brings
                tomorrow = self.today() + dt.timedelta(days=1)
                line = self._on_day(tomorrow, look(tomorrow), lang)
                line.text = say("no_events", lang, when=say_day(self.today(), self.today(), lang)) + " " + line.text
                return line
        except Exception as e:
            return self._google_trouble(e, lang)
        if not tasks:
            return self._on_day(self.today(), events, lang) if events else self._line("no_tasks", lang, "happy")
        self._idle()
        self._show_board(20)
        self.named = (self.person, tasks[0]["id"], self.clock())
        line = self._line("tasks", lang, n=len(tasks), title=tasks[0]["title"])
        if events:
            line.text = self._on_day(self.today(), events, lang).text + " " + line.text
        return line

    def _ask_add(self, got, lang, text=""):
        shown = screen_language(lang)
        days = dates.find_days(text, self.today()) if text and not words.corrects(text) else []
        if 2 <= len(days) <= 5 and got["start"].date() in days:          # "on the 26th and 29th": one on each day
            events = [e for e in ({**got, "start": dt.datetime.combine(d, got["start"].timetz())} for d in days) if e["start"] > self.now()]
            self._set("confirm_events", self.s.confirm_wait, lang=lang, events=events)
            self._show({"kind": "confirm", "question": words.label("add_events", shown, n=len(events)),
                        "times": [say_time(e["start"], self.today(), shown) for e in events]})
            return self._line("ask_events", lang, items="; ".join(self._when(e, lang) for e in events))
        self._set("confirm_add", self.s.confirm_wait, lang=lang, **got)
        self._show({"kind": "confirm", "question": words.label("add_event", shown, title=got["title"],
                                                               when=say_time(got["start"], self.today(), shown))})
        return self._line("ask_add", lang, title=got["title"], minutes=got["minutes"],
                          when=say_time(got["start"], self.today(), lang, full=True))

    def _event(self, event, lang):
        start, all_day = calendar_voice.starts(event)
        return calendar_voice.name(event) + ("" if all_day else ", " + say_clock(start, lang))

    def _ask_delete(self, event, lang):
        start, all_day = calendar_voice.starts(event)
        when = lambda x: say_day(start.date(), self.today(), x) if all_day else say_time(start, self.today(), x)
        shown, title = screen_language(lang), calendar_voice.name(event)
        self._set("confirm_delete", self.s.confirm_wait, lang=lang, event=event, title=title)
        self._show({"kind": "confirm", "question": words.label("delete_event", shown, title=title, when=when(shown))})
        line = self._line("ask_delete", lang, title=title, when=when(lang))
        note = " ".join(t for t, on in (("Only this one will be removed, not the whole series.", event.get("recurringEventId")),
                                        ("The guests may be told.", event.get("attendees"))) if on)
        line.text = f"{self.brain.ai.translate(note, lang)} {line.text}".strip()
        return line

    def _google_trouble(self, error, lang):
        from .gcal import failure_message
        print("Calendar problem:", type(error).__name__)
        return Line(self.brain.ai.translate(failure_message(error), lang), lang, "sad", person=self.person or "")

    def _change_calendar(self, lang):
        """After a clear yes: does exactly what was read out, once."""
        c, mode, calendar = self.ctx, self.mode, self.calendars.get(self.person)
        self._idle()
        if not self.alone() or not calendar:
            return self._line("not_changed", lang)
        if mode == "confirm_add":
            ok, sentence = calendar.add(f"{c['title']}|{c['start']:%Y-%m-%d %H:%M}|{c['minutes']}", self.now())
            line = self._line("booked", lang, "happy", title=c["title"], when=say_time(c["start"], self.today(), lang))
        else:
            ok, sentence = calendar.delete_selected(c["event"])
            line = self._line("event_deleted", lang, "happy", title=c["title"])
        if ok:
            if mode == "confirm_add":
                self._just_booked([{k: c[k] for k in ("title", "start", "minutes")}])
            self.store.log(self.person, "calendar:" + mode[8:])
            self.jobs.put(("events", self.person))
            return line
        return Line(self.brain.ai.translate(sentence, lang), lang, "sad", person=self.person)

    def remind(self, person, event, minutes):
        """20 and 5 minutes before an event. Returns False if it can't be said privately now."""
        with self.lock:
            if person != self.person or not self.alone():
                return False
            self.flash = ({"kind": "reminder", "title": event["title"], "starts": event["start"].timestamp()}, self.clock() + 60)
            if self.activity.now()[0] == "meeting":
                return True                                # on the screen only
            self._announce("remind" if minutes else "remind_now", emotion="surprised", title=event["title"], minutes=minutes)
            return True

    def help_pressed(self):
        """The optional button on the robot. It asks; it never contacts anyone."""
        with self.lock:
            if self.person:
                self._announce("help_button", emotion="love")

    def new_chat(self):
        with self.lock:
            if self.alone():
                self.history.pop(self.person, None)
                self.store.new_conversation()
                if self.chat_app:
                    self.chat_app.end(self.person)
                self._idle()

    # ------------------------------------------------------------- photos and documents ---
    def notice(self, data, mime, name=""):
        """A photo, PDF or Word file from the laptop. Reading happens in the background, on the Pi."""
        with self.lock:
            lang = self.lang()
            if not self.person:
                return self._line("who", lang)
            if not self.alone():
                return self._line("company" if self.company else "who", lang)
            if self.busy.get(self.person) == "reading":
                return self._line("doc_reading", lang)
            self.busy[self.person] = "reading"
            if self.mode == "idle":
                self._show({"kind": "face"})               # which turns into "reading your page..."
            said, at = self.said
            wanted = said if said and self.clock() - at < 180 else ""
            self.jobs.put(("notice", self.person, data, mime, lang, name, wanted))
            return self._line("notice_wait", lang, "happy")

    def _check_date(self, info, lang):
        """Always checks the date aloud before saving it."""
        if info.get("dates") and self.calendars.get(self.person):
            n, shown = len(info["dates"]), screen_language(lang)
            self._set("confirm_dates", 180, lang=lang, info=info)
            self._show({"kind": "confirm", "question": words.label("all_dates", shown, n=n)})
            self._announce("ask_dates", lang, "happy", n=n, items="; ".join(self._dated(x, lang) for x in info["dates"]))
            return
        self._set("confirm_date", 180, lang=lang, info=info)
        if info["deadline"]:
            shown = screen_language(lang)
            self._show({"kind": "confirm", "question": words.label("date_ok", shown, due=self._full(info, shown))})
            self._announce("notice_date", lang, "happy", summary=info["summary"], due=self._full(info, lang))
            if self.calendars.get(self.person):
                self.outbox[-1].text += " " + say("also_calendar", lang)
        else:
            self._announce("notice_no_date", lang, "neutral", summary=info["summary"])

    def _dated(self, item, lang):
        when = say_day(item["day"], self.today(), lang, full=True)
        return f"{item['title']}, {when}" + (f", {say_clock(dt.datetime.combine(item['day'], item['time']), lang)}" if item["time"] else "")

    def _save_dates(self, lang):
        """After a clear yes: every date goes on the calendar, and the page becomes one task."""
        info, calendar = self.ctx["info"], self.calendars.get(self.person)
        first = next((x for x in info["dates"] if x["day"] == info["deadline"]), info["dates"][0])
        self._set("idle")
        results = [calendar.add(f"{x['title'].replace('|', ' ')}|{x['day']} {x['time'] or dt.time(9):%H:%M}|30", self.now())[0]
                   for x in info["dates"]]
        task_id = self.store.add_task(self.person, first["title"], "form" if info["is_form"] else "work",
                                      about=info["summary"] + " Needs: " + "; ".join(info["needs"]), deadline=first["day"].isoformat(),
                                      language=lang, due_time=f"{first['time']:%H:%M}" if first["time"] else None)
        self.store.update(task_id, draft={"needs": info["needs"]}, on_calendar=int(all(results)))
        self.pages[task_id] = info.get("page", "")
        self._added(task_id, lang)
        self.store.log(self.person, "calendar:add")
        self.jobs.put(("events", self.person))
        if not all(results):
            return self._line("dates_some", lang, "sad", done=sum(results), n=len(results))
        self._show({"kind": "done", "text": words.label("dates_done", screen_language(lang), n=len(results))}, 8)
        return self._line("dates_added", lang, "happy", n=len(results), title=first["title"])

    def _full(self, info, lang):
        """The whole date, and the time if the page gave one, so a wrong one is noticed."""
        if info["time"]:
            return say_time(dt.datetime.combine(info["deadline"], info["time"]), self.today(), lang, full=True)
        return say_day(info["deadline"], self.today(), lang, full=True)

    def _save_notice(self, deadline, lang, to_calendar=False):
        info = self.ctx["info"]
        self._set("idle")
        clock = info["time"] if deadline else None
        task_id = self.store.add_task(self.person, info["title"], "form" if info["is_form"] else "work",
                                      about=info["summary"] + " Needs: " + "; ".join(info["needs"]),
                                      deadline=deadline.isoformat() if deadline else None, language=lang,
                                      due_time=f"{clock:%H:%M}" if clock else None)
        self.store.update(task_id, draft={"needs": info["needs"]})
        self.pages[task_id] = info.get("page", "")
        line = self._added(task_id, lang)
        calendar = self.calendars.get(self.person) if to_calendar and deadline else None
        if calendar:
            ok, _ = calendar.add(f"{info['title'].replace('|', ' ')} due|{deadline} {clock or dt.time(17):%H:%M}|30", self.now())
            if ok:
                self.store.update(task_id, on_calendar=1)
            line.text += " " + say("on_calendar" if ok else "not_booked", lang)
        return line

    def _document(self, text, lang):
        """Anything asked about the file they shared."""
        doc = self.documents.get(self.person)
        if not doc:
            return self._line("doc_reading" if self.busy.get(self.person) == "reading" else "doc_none", lang)
        if words.asks_received(text):                      # Baxi knows this for certain, so no AI is needed
            return self._line("doc_have", lang, "happy", title=doc["name"])
        line = self._line("doc_have", lang, "happy", title=doc["name"])
        line.text = self.brain.about_document(doc, text, lang)
        return line

    # ------------------------------------------------------------- a viva from their document ---
    def _viva(self, text, lang):
        doc = self.documents.get(self.person)
        if not doc:
            return self._line("doc_reading" if self.busy.get(self.person) == "reading" else "viva_no_doc", lang)
        asked = doc.setdefault("asked", [])                # so a second viva brings new questions
        questions = self.brain.viva(doc, text, asked, lang, words.how_many(text))
        if not questions:
            print("Viva: Sarvam's answer had no questions Baxi could use")
            return self._line("viva_failed", lang, "sad")
        asked += [x["q"] for x in questions if x["q"] not in asked]
        self.store.log(self.person, "viva")
        self._idle()                                       # a question about the page's dates is asked again after the viva
        self._set("viva", self.s.viva_wait, lang=lang, questions=questions, marks=[])
        return self._viva_ask(say("viva_start", lang, n=len(questions)), "happy")

    def _viva_ask(self, before="", emotion="neutral"):
        """Asks the next question, after anything there is to say about the last one."""
        c = self.ctx
        n, total, question = len(c["marks"]) + 1, len(c["questions"]), c["questions"][len(c["marks"])]["q"]
        self.until = self.clock() + self.s.viva_wait
        self._show({"kind": "viva", "n": n, "total": total, "question": question})
        line = self._line("viva_question", c["lang"], emotion, n=n, items=question)
        line.text = f"{before} {line.text}".strip()
        return line

    def _viva_answer(self, text):
        """Their answer to a viva question. It stays in the language the viva began in."""
        c = self.ctx
        lang, question = c["lang"], c["questions"][len(c["marks"])]
        self.until = self.clock() + self.s.viva_wait       # if the AI fails, the same question still waits
        if words.forgets_document(text):
            self._idle()
            del self.documents[self.person]
            return self._line("doc_forgot", lang)
        if words.stops_viva(text):
            self._idle()
            return self._line("viva_stopped", lang)
        if words.asks_again(text):
            return self._viva_ask()
        if words.dont_know(text):
            mark, told = "wrong", f"{say('viva_skip', lang)} {say('viva_answer', lang, summary=question['a'])}"
        else:
            mark, note = self.brain.mark(question, text, lang)
            told = f"{say('viva_' + mark, lang)} {note or say('viva_answer', lang, summary=question['a'])}"
        c["marks"].append(mark)
        if len(c["marks"]) < len(c["questions"]):
            return self._viva_ask(told, "happy" if mark == "right" else "neutral")
        return self._viva_end(told, lang)

    def _viva_end(self, told, lang):
        """The score, and an offer to put the weakest topic on today's list. Only a clear yes adds it."""
        c = self.ctx
        marks, total, shown = c["marks"], len(c["marks"]), screen_language(lang)
        right, half = marks.count("right"), marks.count("partly")
        if right == total:
            self._idle()
            self._show({"kind": "done", "text": words.label("score", shown, done=right, total=total)}, 12)
            line = self._line("viva_perfect", lang, "love", n=total)
            line.text = f"{told} {line.text}"
            return line
        topic = c["questions"][marks.index("wrong" if "wrong" in marks else "partly")]["topic"]
        title = words.label("revise", lang, title=topic)
        self._set("confirm_viva", self.s.confirm_wait, lang=lang, title=title, topic=topic)
        self._show({"kind": "confirm", "question": words.label("revise_today", shown, title=topic if can_draw(topic) else "this")})
        line = self._line("viva_ask_add", lang, "happy" if right else "neutral", title=topic)
        score = say("viva_score", lang, done=right, total=total) + (" " + say("viva_half", lang, n=half) if half else "")
        line.text = f"{told} {score} {line.text}"
        return line

    def _viva_add(self, lang):
        """After a clear yes: one small thing to learn today. No AI is needed for its step."""
        title, topic = self.ctx["title"], self.ctx["topic"]
        self._idle()
        task_id = self.store.add_task(self.person, title, "learn", topic, "", self.today().isoformat(), lang)
        self.store.set_steps(task_id, [{"text": say("viva_step", lang, title=topic), "minutes": self.s.session_minutes}])
        self.store.update(task_id, prep="ready")
        self.store.log(self.person, "added", task_id)
        self._show_board(12)
        return self._line("viva_added", lang, "happy", title=title)

    def _forget_task(self, lang):
        task = self.store.task(self.ctx["task_id"])
        self._idle()
        self.store.forget(task["id"])
        line = self._line("forgotten", lang)
        if task["on_calendar"]:
            line.text += " " + say("event_stays", lang)
        return line

    # ------------------------------------------------------------- listening ---
    def _checked(self, text, own):
        """`text` is a translation, and `own` is what the fixed words of their own language made of what they really said.
        A yes in the translation alone is unclear, and a no it lost is still a no."""
        if self.mode not in CONFIRMS:
            return text
        if own != "yes" and any(words.answer(text, strict=True, doing=d) == "yes" for d in ("", *words.DOING)):
            text = "unclear"
        return f"no, {text}" if own == "no" and words.answer(text) != "no" else text

    def heard(self, text, lang=None, own=None, original=""):
        """Something was said or typed. Always returns a Line to say back. own: see _checked; None if nothing was translated.
        original: their own words, if `text` is a translation. Only their history needs them."""
        with self.lock:
            if own is not None:
                text = self._checked(text, own)
            lang = lang if lang in words.LANGUAGES else words.typed_language(text) or self.ctx.get("lang") or self.lang()
            if not words.tokens(text):
                return self._line("not_heard", lang)
            if self.person is None:
                return self._line("who", lang)
            if self.company:
                return self._line("company", lang)
            if not self.alone():
                return self._line("who", lang)
            text = text.strip()
            self._remember("user", text)
            self._keep("you", original or text)
            if words.feels_low(text):
                self.settled_at = max(self.settled_at, self.clock() + 1800)       # no tasks for half an hour, unless they ask
                self.given.clear()
            if self.signs and words.own_name(text):        # a guest who says their name isn't asked for it again
                self.signs = words.own_name(text)
            try:
                line = self._respond(text, lang)
            except AIError as e:
                print("AI problem:", e)
                line = self._trouble(e, lang)
            self._remember("assistant", line.text)
            self._keep_line(line)
            self.said = (text, self.clock())
            return line

    def taking_note(self):
        """True if what they say next is a note, so Dictate should hear it instead of Saaras."""
        with self.lock:
            return self.mode == "noting" and self.alone()

    def _take_note(self, lang):
        """They asked for a note, whatever Baxi was doing. A session or a viva goes on afterwards; a question Baxi was asking is dropped, never answered yes."""
        going_on = (self.mode, self.ctx, self.until) if self.mode in ("working", "viva") else None
        dropped = "not_sent" if self.mode == "confirm_send" else "not_changed" if self.mode in (
            "confirm_book", "confirm_slots", "confirm_add", "confirm_events", "confirm_move", "confirm_delete") else ""
        if not going_on:
            if self.mode in ("offered", "why", "ringing"):
                self.hush_until = self.clock() + self.s.offer_gap      # they had something better to do than the task
            self._idle()
        self._set("noting", 240, lang=lang, going_on=going_on)         # long enough for two minutes of talking
        self._show({"kind": "face"})
        line = self._line("note_go", lang, "happy")
        line.text = f"{say(dropped, lang)} {line.text}" if dropped else line.text
        return line

    def _end_note(self):
        """Back to the session or viva that was going on, or to nothing."""
        going_on = self.ctx.get("going_on")
        self._idle()
        if going_on:
            self.mode, self.ctx, self.until = going_on
            if self.mode == "viva":
                self._viva_ask()                           # puts the question back on the screen, with fresh time to answer it

    def _note(self, text, lang):
        self._end_note()
        rest = words.drops_note(text)
        if rest is not None or words.never_mind(text) and len(words.tokens(text)) <= 4:
            line = self._line("note_dropped", lang)
            if rest and (words.orders(rest) or timer.read(rest)):      # "Never mind, start a timer for 2 minutes"
                more = self._respond(rest, lang)
                more.text = f"{line.text} {more.text}"
                return more
        else:
            self.wellness.add(self.person, "journal", None, text)
            line = self._line("note_saved", lang, "happy", text=text if len(text) <= 300 else text[:300].rsplit(" ", 1)[0] + "...")
        return self._viva_ask(line.text, line.emotion) if self.mode == "viva" else line

    def called(self, lang):
        """They said only "hello Baxi"."""
        with self.lock:
            lang = lang if lang in words.LANGUAGES else self.lang()
            return self._line("called", lang, "happy", name=self.person) if self.alone() else self._line("who", lang)

    def fresh_page(self):
        """The laptop page was opened: only the newest thing Baxi wanted to say still counts."""
        with self.lock:
            while len(self.outbox) > 1:
                self.outbox.popleft()

    def _trouble(self, error, lang):
        """Says what went wrong, so you know whether to wait, check the Wi-Fi or add credits."""
        key = f"err_{error.kind}"
        return self._line(key if key in words.PHRASES else "trouble", lang, "sad")

    def _remember(self, role, text):
        if self.person:
            self.history.setdefault(self.person, deque(maxlen=12)).append({"role": role, "content": text[:400]})

    def new_language(self, asked, name, can=True):
        """They asked Baxi to speak another language. The caller has already changed it."""
        with self.lock:
            line = self._line("new_language" if can else "cant_language", self.lang(), "happy" if can else "neutral", language=name)
            self._keep("you", asked)
            self._keep_line(line)
            return line

    def _keep_line(self, line):
        if self.chat_app and self.alone():
            text = self.in_their_words(line)
            if line.letter:                                # the draft on its own, then what Baxi said about it
                self._keep("baxi", line.letter)
                text = text.replace(line.exact, "", 1)
            self._keep("baxi", text)

    def _keep(self, who, text):
        """For their own phone app. Only while they are recognised and alone, like everything private."""
        if self.chat_app and self.alone():
            self.chat_app.said(self.person, who, text)

    def _respond(self, text, lang):
        mode, c = self.mode, self.ctx
        if mode == "noting":
            return self._note(text, lang)
        if words.wants_note(text):
            return self._take_note(lang)
        if self.own_mail and mode not in (*CONFIRMS, "viva", "calling", "ringing", "old_year") and words.sent_it(text):
            mails = [t for t in self.store.open_tasks(self.person) if t["kind"] == "email" and t["draft"].get("body")]
            which = 0 if len(mails) == 1 else words.named(text, [f"{t['title']} {t['recipient']}" for t in mails])
            if which is not None:
                return self._tick_off(mails[which], lang)
        if (asked := words.old_year(text)) and mode not in (*CONFIRMS, "viva", "calling", "ringing", "working"):
            return self._old_year(asked, lang)
        if mode == "old_year" and (line := self._year_list(text, lang)):
            return line
        mode, c = self.mode, self.ctx
        if mode == "viva":
            want = timer.read(text)
            return self._timer(want, lang) if want and want["sure"] and want["do"] == "start" else self._viva_answer(text)
        note = words.note_inside(text) if mode != "viva" else ""
        if note:                                           # "Take a note. I met Abhishek on Friday." in one breath
            return self._note(note, lang)
        if words.no_calls(text) and mode not in ("ringing", "calling"):
            return self._call_off(text, lang)
        if self.phone and words.asks_if_it_will_call(text):
            mine = self.timers.get(self.person)
            return self._line("call_planned", lang, length=timer.spoken(max(1, mine["ends"] - self.clock()), lang)) if mine and mine["told"] else self._line("call_not_planned", lang)
        phone = bool(self.phone) and (words.by_phone(text) or words.plans_call(text) and not dates.mentions_time(text) and bool(timer.before_calling(text, self.now())))
        want = timer.read(text, running=self.person in self.timers, asked=mode == "need_minutes", working=mode in (*CONFIRMS, "offered", "why", "check_done", "need_more"),
                          phone=phone)
        if self.phone and words.asks_why_no_call(text):
            line = self._line("phone_can", lang)
            line.text = self.phone_problem(lang) or line.text
            return line
        if self.phone and words.asks_if_called(text):
            rang = any(h["what"] == "phone_rang" and self.clock() - h["ts"] < 3600 for h in self.store.history(self.person))
            line = self._line("phone_did" if rang else "phone_didnt", lang)
            why = "" if rang or self.timers.get(self.person, {}).get("told") else self.phone_problem(lang)
            line.text = f"{line.text} {why}".strip()
            return line
        if phone and (not want or want["do"] == "ask") and not (self.person in self.timers and words.when_over(text)):
            wait = timer.before_calling(text, self.now())
            if wait is None:                               # "call my phone later": ask, and never ring at once
                want = {"do": "ask", "rest": False, "sure": True}
            elif wait:
                want = {"do": "start", "seconds": wait, "rest": False, "sure": True}
        if want:
            # "yes": they said their phone. "maybe": only "call me", which rings it if their number is known.
            want["phone"] = "" if words.only_here(text) else "yes" if phone or words.by_phone(text) else "maybe" if words.calls_me(text) else c.get("phone") if mode == "need_minutes" else ""
            want["about"] = words.reminder_about(text)
        if want and not (want["do"] == "stop" and mode == "working" and self.person not in self.timers):
            return self._timer(want, lang)
        if not want and (line := self._timer_moves(text, lang)):
            return line
        if mode == "need_minutes" and not c["again"] and not words.plain(text) and (words.is_question(text) or words.has(
                text, "did not understand", "didnt understand", "dont understand", "sorry", "samjha nahi", "समझा नहीं", "समझ नहीं आया", "ಅರ್ಥ ಆಗಲಿಲ್ಲ")):
            c["again"] = 1                                 # "What, how many minutes?": ask more clearly, and still remember the phone
            self.until = self.clock() + 60
            return self._line("timer_ask_again", lang, "love")
        if mode == "need_minutes":
            self._idle()
            if words.answer(text) in ("no", "later") and words.plain(text):
                return self._line("later_ok", lang)
            mode, c = self.mode, self.ctx
        if (mode not in (*CONFIRMS, "working") or mode in ("confirm_date", "confirm_dates")) and not dates.names_a_day(text) and (
                words.wants_viva(text) or (mode in ("confirm_date", "confirm_dates") and words.maybe_viva(text))):
            return self._viva(text, lang)
        if mode == "sense":
            return self._sense_reply(text, lang)
        if mode == "confirm_viva":
            said = words.answer(text, strict=True, doing="add")
            if said == "yes":
                return self._viva_add(lang)
            if said in ("no", "later"):
                self._idle()
                return self._line("viva_not_added", lang)
            return self._line("say_yes_no", lang)
        if mode == "confirm_send":
            said = words.answer(text, strict=True)
            if said == "yes":
                return self._send(lang)
            if said in ("no", "later"):
                self._idle()
                self.store.log(self.person, "not_sent", c["task_id"])
                return self._line("not_sent", lang)
            return self._line("say_yes_no", lang)
        if mode == "confirm_book":
            said = words.answer(text, strict=True, doing="add")
            if said == "yes":
                return self._book(lang)
            if said in ("no", "later"):
                return self._put_off(c["task_id"], text, lang)
            return self._line("say_yes_no", lang)
        if mode == "confirm_slots":
            said = words.answer(text, strict=True, doing="add")
            if said == "yes":
                return self._book_slots(lang)
            if dates.mentions_time(text) or (said != "later" and dates.names_a_day(text)):
                return self._other_time(text, lang)
            if said == "later":
                return self._put_off(c["task_id"], text, lang)
            if said == "no":                               # not then, so offer the first small step instead
                self._forget_slots(c["task_id"])
                line = self._offer_line(self.store.task(c["task_id"]), lang)
                line.text = say("not_changed", lang) + " " + line.text
                return line
            return self._line("say_yes_no", lang)
        if mode in ("confirm_add", "confirm_delete", "confirm_forget"):
            said = words.answer(text, strict=True, doing="add" if mode == "confirm_add" else "")
            if said == "yes":
                return self._forget_task(lang) if mode == "confirm_forget" else self._change_calendar(lang)
            if mode == "confirm_add" and words.asks_if_added(text):
                line = self._ask_add({k: c[k] for k in ("title", "start", "minutes")}, lang)
                line.text = f"{say('not_yet', lang)} {line.text}"
                return line
            if mode == "confirm_add" and (dates.mentions_time(text) or dates.names_a_day(text)):       # "no, at 6 PM": the same event, changed
                start = c["start"]
                return self._calendar(text, lang, so_far={"action": "add", "title": c["title"], "day": start.date(), "time": start.time(),
                                                          "minutes": c["minutes"], "asked": "time"})
            if said in ("no", "later"):
                self._idle()
                return self._line("kept" if mode == "confirm_forget" else "not_changed", lang)
            if mode == "confirm_forget" and words.says_done(text):       # "mark it as completed" isn't a yes to deleting
                return self._tick_off(self.store.task(c["task_id"]), lang)
            return self._line("say_yes_no", lang)
        if mode == "confirm_move":
            said = words.answer(text, strict=True, doing="move")
            if said == "yes":
                return self._do_move(lang)
            if said in ("no", "later") and words.plain(text):
                self._idle()
                return self._line("not_changed", lang)
            return self._move(text, "", lang) if dates.names_a_day(text) or dates.mentions_time(text) else self._line("say_yes_no", lang)
        if mode == "need_more":                            # the answer to "What time?" belongs to the request before it
            asked = c["request"]["asked"]
            if words.never_mind(text) and not dates.names_a_day(text):
                self._idle()
                return self._line("not_changed", lang)
            if not words.asks(text) and (asked == "title" or dates.names_a_day(text) or re.search(r"\d", text) or dates.mentions_time(text)):
                return self._calendar(text, lang, so_far=c["request"])
            if asked == "time" and dates.names_a_part(text) and len(words.tokens(text)) <= 4:
                return self._line("need_time", lang)       # "Morning." still needs an hour
            self._idle()                                   # they moved on to something else: answer that instead
        if mode == "choose_event":
            if words.answer(text) in ("no", "later"):
                self._idle()
                return self._line("not_changed", lang)
            n = calendar_voice.chosen(words.tokens(text), len(c["events"]))
            if n:
                return self._ask_delete(c["events"][n - 1], lang)
            return self._line("many_events", lang)
        if mode == "confirm_date" and words.asks_something(text):
            self._idle()                                   # "What's on my calendar tomorrow?" isn't the due date. The date is asked again afterwards
            mode, c = self.mode, self.ctx
        if mode == "confirm_date":
            said = words.answer(text)
            if said == "yes" and c["info"]["deadline"]:
                return self._save_notice(c["info"]["deadline"], lang, to_calendar=words.answer(text, strict=True) == "yes")
            if said == "no" and not c["info"]["deadline"] and words.plain(text):
                return self._save_notice(None, lang)       # "no date" is a fine answer
            heard = self.brain.understand(text, lang)
            deadline = heard["deadline"] or (heard["time"] and c["info"]["deadline"])   # they may correct only the time
            if deadline:
                c["info"]["time"] = heard["time"] or c["info"]["time"]
                return self._save_notice(deadline, lang)
            c["info"]["deadline"] = None
            self._show({"kind": "face"})
            return self._line("which_date", lang)
        if mode == "confirm_dates":
            said = words.answer(text, strict=True, doing="add")
            if said == "yes":
                return self._save_dates(lang)
            if said in ("no", "later"):
                self._set("idle")
                self._show({"kind": "face"})
                return self._line("not_changed", lang)
            return self._line("say_yes_no", lang)
        if mode == "confirm_events":
            said = words.answer(text, strict=True, doing="add")
            if said == "yes":
                return self._add_events(lang)
            if said in ("no", "later"):
                self._idle()
                return self._line("not_changed", lang)
            return self._line("say_yes_no", lang)
        if mode == "ticked":
            self._set("idle")                              # the list stays on the screen
            if words.answer(text) == "no" and words.plain(text):
                self.store.update(c["task_id"], status="open")
                self._show_board(12)
                return self._line("reopened", lang, title=self.store.task(c["task_id"])["title"])
        if mode == "which_done":
            line = self._finished(text, lang)
            if line:
                return line
            self._idle()
            if words.answer(text) in ("no", "later"):
                return self._line("later_ok", lang)
        if mode in ("why", "offered") and words.wants_break(text):
            return self._break(lang)
        if mode == "why":
            why = words.reason(text)
            if not why and words.answer(text) in ("no", "later") and words.plain(text):
                task_id = c["task_id"]
                line = self._put_off(task_id, text, lang, ask=False)
                self.store.update(task_id, dodges=0)       # they were asked; start counting afresh
                self.call_next.add(task_id)                # next time, Baxi calls instead of asking the same again
                return line
            why = why or self.brain.reason(text, lang)
            return self._help(why, lang) if why else self._line("why_again", lang, "love")
        if mode == "call_time":
            if dates.mentions_time(text):
                return self._time_from_call(self.store.task(c["task_id"]), text, lang)
            self._idle()
            if words.answer(text) in ("no", "later") or words.never_mind(text):
                return self._line("later_ok", lang)
        if mode == "ringing":                              # answered by talking to Baxi instead of picking up
            if words.no_calls(text):
                return self._stop_calling(self.store.task(c["task_id"]), lang)
            if words.answer(text) in ("no", "later"):
                return self._put_off(c["task_id"], text, lang, ask=False)
            line = self._ask_why(self.store.task(c["task_id"]), lang)
            return self._help(words.reason(text), lang) if words.reason(text) else line
        if mode == "calling":
            self._idle()                                   # they came back to the page without ending the call
        if mode == "working":
            if words.is_finished(text):
                return self._finish_step(lang)
            if words.wants_break(text):
                return self._break(lang)
            if words.reason(text):
                return self._help(words.reason(text), lang)
            if words.answer(text) in ("no", "later") and words.plain(text):
                self._idle()
                return self._line("stopped", lang)
            return self._talk(self.store.open_tasks(self.person), self.documents.get(self.person), lang)      # the timer goes on
        if mode == "check_done":
            if words.is_finished(text) or words.answer(text) == "yes":
                return self._finish_step(lang)
            if words.answer(text) == "no":
                self._set("offered", self.s.offer_wait, task_id=c["task_id"], lang=lang, minutes=5)
                return self._line("more", lang, "love", minutes=min(5, self.s.session_minutes))
            return self._line("say_yes_no", lang)
        if mode == "reviewing":
            task = self.store.task(c["task_id"])
            if words.is_read_again(text):
                return self._review(task, lang)
            said = words.answer(text)
            if said == "yes":
                return self._ask_send(task, lang)
            if said in ("no", "later") and words.plain(text):
                if said == "no" and not words.mentions_sending(text):
                    return self._ask_send(task, lang)      # "no changes": still needs a clear yes to send
                return self._put_off(task["id"], text, lang)
            if TOPIC in blanks(task["draft"]) or self.brain.about_mail(task["draft"], text):
                return self._change_mail(task, text, lang)
            self._idle()                                   # they moved on: the email stays as it is, and what they said is answered below
        if mode == "offered":
            said = words.answer(text)
            task = self.store.task(c["task_id"])
            if said == "yes" or words.agrees(text):
                return self._accept(lang)
            if task["kind"] == "email" and task["draft"].get("body") and words.reads_mail(text):
                return self._review(task, lang)
            if task["kind"] == "email" and task["draft"].get("body") and words.changes_mail(text):
                return self._change_mail(task, text, lang)
            if said in ("no", "later") and (words.plain(text) or len(words.tokens(text)) <= 4):
                return self._put_off(task["id"], text, lang)
            if words.reason(text) and len(words.tokens(text)) <= 6:
                self._set("why", 120, task_id=task["id"], lang=lang)
                return self._help(words.reason(text), lang)
            rest = words.after_no(text)
            if rest or (said == "later" and not words.has_to(text) and not dates.mentions_time(text)):      # "No, I want to stretch first"
                line = self._put_off(task["id"], text, lang, ask=False)
                if not rest or words.answer(rest) in ("no", "later") or not (words.orders(rest) or words.has_to(rest) or words.is_question(rest) or words.only_talking(rest)):
                    return line
                text = rest
        if mode == "idle" and (words.changes_mail(text) or words.reads_mail(text)) and not self.documents.get(self.person):
            mails = [t for t in self.store.open_tasks(self.person) if t["kind"] == "email" and t["prep"] == "ready" and t["draft"].get("body")]
            if len(mails) == 1:                            # with two of them it isn't clear which one
                return self._review(mails[0], lang) if words.reads_mail(text) else self._change_mail(mails[0], text, lang)
        if self.phone and (words.wants_phone(text) or words.by_phone(text)):
            why = self.phone_problem(lang)
            line = self._line("phoning" if not why and self.phone_me() else "no_phone", lang, "neutral" if why else "happy")
            line.text = why or line.text                   # say what's in the way, so they can fix it
            return line
        if words.wants_call(text) and self.call_me(c.get("task_id")):
            return self._line("ringing", lang, "happy", title=self.ctx["title"])
        if words.what_now(text) and self.store.open_tasks(self.person):      # name one thing and offer to begin it
            line = self._offer(ignore_gap=True, lang=lang, reply=True)
            if line:
                return line
        if mode == "idle" and words.answer(text) in ("no", "later") and (words.plain(text) or len(words.tokens(text)) <= 3):
            who, task_id, when = self.named or (None, None, 0)
            task = self.store.task(task_id) if who == self.person and self.clock() - when < 120 else None
            self.named = None
            if task and task["status"] == "open":          # "Next is the assignment." "Later.": that is putting it off
                return self._put_off(task_id, text, lang)
            if words.answer(text) == "later" and words.plain(text):      # never a new task called "later"
                return self._line("later_ok", lang)
        if self.mode == "idle" and words.answer(text) == "yes" and words.plain(text) and not words.starts_work(text):
            before = next((x["content"] for x in reversed(self.history.get(self.person, [])) if x["role"] == "assistant"), "")
            who, _, when = self.named or (None, None, 0)
            if not words.maybe_viva(before) and not (who == self.person and self.clock() - when < 120):
                return self._talk(self.store.open_tasks(self.person), self.documents.get(self.person), lang)      # yes to a sip of water, not to a viva
        return self._understand(text, lang)

    def _accept(self, lang):
        """They said yes to an offer: read the email, or begin the minutes together."""
        task = self.store.task(self.ctx["task_id"])
        if task["kind"] == "email" and task["draft"].get("body"):
            return self._review(task, lang)
        return self._start(task["id"], lang, self.ctx.get("minutes"))

    def _understand(self, text, lang):
        c, doc = self.ctx, self.documents.get(self.person)
        if doc and words.forgets_document(text):
            del self.documents[self.person]
            return self._line("doc_forgot", lang)
        if words.mentions_document(text) and not words.maybe_viva(text) and (doc or self.busy.get(self.person) == "reading" or words.asks_received(text)):
            return self._document(text, lang)              # so the AI can't deny having a file it has read
        who, added, when = self.just_added
        if who == self.person and self.clock() - when < 180 and words.got_wrong(text) and (task := self.store.task(added)) and task["status"] == "open":
            self.just_added = (None, None, -1e9)
            self._set("confirm_forget", self.s.confirm_wait, task_id=added, lang=lang)
            self._show({"kind": "confirm", "question": words.label("forget", screen_language(lang), title=task["title"])})
            return self._line("misheard", lang, "sad", title=task["title"])
        if words.asks_if_added(text):                      # only what Baxi really did
            if self._recent():
                return self._line("is_added", lang, items="; ".join(self._when(e, lang) for e in self._recent()))
            return self._line("not_added_yet" if self.calendars.get(self.person) else "no_calendar", lang)
        if words.tells_event(text) and (dates.mentions_time(text) or dates.names_a_day(text) or re.search(r"\d", text)) and self.calendars.get(self.person):
            return self._calendar(text, lang, adding=True)
        if self._recent() and words.corrects(text):        # "I said the 26th": they mean what Baxi has just booked
            moves = self.brain.moves(text, lang, self._recent())
            if moves:
                return self._move(text, "", lang, moves)
        waiting = [t for t in self.store.open_tasks(self.person) if t["prep"] != "sending"]
        done = words.done_with(text, [t["title"] for t in waiting])
        if done is not None:                               # "I'm done with the lab record, you can remove it"
            return self._tick_off(waiting[done], lang)
        if words.only_talking(text):
            return self._talk(self.store.open_tasks(self.person), doc, lang)
        if words.several(text) and not (doc and words.maybe_viva(text)):       # "another viva, five questions" isn't a list of things to do
            line = self._several(text, lang)
            if line:
                return line
        elif words.is_finished(text) and not words.has_to(text) and not words.asks(text):
            line = self._finished(text, lang)
            if line:
                return line
        current = self.store.task(c["task_id"]) if c.get("task_id") else None
        tasks = self.store.open_tasks(self.person)
        current = current or max(tasks, key=lambda t: t["id"], default=None)
        r = self.brain.understand(text, lang, current["title"] if current else "", f"{doc['name']}: {doc['summary']} {'; '.join(doc['points'])}"[:900] if doc else "")
        intent = r["intent"]
        if intent == "viva" and words.is_question(text) and not words.maybe_viva(text):
            intent = "document" if doc else "chat"         # "who won the final?" is theirs to ask, not Baxi's
        if intent == "viva":
            return self._viva(text, lang)
        if intent == "chat" and words.corrects(text) and (dates.names_a_day(text) or dates.mentions_time(text)) and self.calendars.get(self.person):
            return self._line("move_which", lang)          # never let a friendly reply claim that something was changed
        if intent == "new_task" and words.only_a_call(r["title"]):
            return self._wants_call(text, lang)
        if intent == "new_task" and not r.get("named", True) and not (words.has_to(text) and not words.wants_rest(text)):
            return self._talk(tasks, doc, lang)            # no name for it: they were only talking
        if intent == "new_task":
            return self._think_first(r, text, lang)
        if intent == "change_date" and current and (r["deadline"] or (r["time"] and current["deadline"])):
            self.store.update(current["id"], deadline=r["deadline"].isoformat() if r["deadline"] else current["deadline"],
                              due_time=f"{r['time']:%H:%M}" if r["time"] else current["due_time"])
            return self._line("date_changed", lang, title=current["title"], due=self.due(self.store.task(current["id"]), lang))
        if intent == "hear_tasks":
            return self._whats_on(r["deadline"] if dates.names_a_day(text) or re.search(r"\d", text) else None, tasks, lang)
        if intent == "start" and self.mode == "offered":
            return self._accept(lang)
        if intent == "start" and not words.starts_work(text):
            return self._talk(tasks, doc, lang)            # a task is offered only when they really ask to begin
        if intent == "start":
            if not tasks:
                return self._line("no_tasks", lang, "happy")
            ready = [t for t in tasks if t["prep"] in ("ready", "failed")]
            which = words.named(text, [t["title"] for t in ready])      # "let's start the cricket viva": that one, not the first on the list
            return self._offer(ignore_gap=True, lang=lang, reply=True, task=ready[which] if which is not None else None) or self._line("preparing", lang)
        if intent == "stuck" and current and current["prep"] in ("ready", "failed"):
            line, why = self._ask_why(current, lang), words.reason(text)
            return self._help(why, lang) if why else line      # they already said why
        if intent == "forget_task" and current:
            which = words.named(text, [t["title"] for t in tasks])       # the one they name, not the newest
            current = tasks[which] if which is not None else current
            self._set("confirm_forget", self.s.confirm_wait, task_id=current["id"], lang=lang)
            self._show({"kind": "confirm", "question": words.label("forget", screen_language(lang), title=current["title"])})
            return self._line("ask_forget", lang, title=current["title"])
        if intent == "document":
            return self._document(text, lang)
        if intent == "calendar":
            return self._calendar(text, lang)
        return self._talk(tasks, doc, lang)

    def _think_first(self, r, text, lang):
        """A new task: can it be done the way they said it? If not, Baxi says why and offers one that can, and saves nothing yet."""
        if r["kind"] == "email":
            return self._save_new(r, lang)
        try:
            got = self.brain.sense(text, lang)
        except AIError as e:                               # the check only helps: without it, the task is saved as before
            print("AI problem:", e)
            return self._save_new(r, lang)
        if got["verdict"] == "fine":
            return self._save_new(r, lang, got["spread"])
        return self._sense_ask(r, text, got, 1, lang)

    def _sense_ask(self, r, said, got, times, lang):
        shown = screen_language(lang)
        self._set("sense", 2 * self.s.confirm_wait, lang=lang, r=r, said=said, got=got, times=times)
        self._show({"kind": "confirm", "question": words.label("work_on", shown, title=got["title"]) + "?"})
        return self._line("sense_ask", lang, "love", why=got["why"], better=got["better"])

    def _sense_reply(self, text, lang):
        """Their answer to "How about this instead?": yes, no, a question about it, or another amount."""
        c, said = self.ctx, words.answer(text)
        numbers = lambda t: {int(n) for n in re.findall(r"\d+", t)} | spoken_numbers(t)
        other = numbers(text) - numbers(f"{c['got']['better']} {c['got']['title']}")      # "okay, 3 litres then" isn't a yes to 2
        if not other and (said == "yes" or words.agrees(text)):
            return self._save_new({**c["r"], "title": c["got"]["title"], "about": c["got"]["better"]}, lang, c["got"]["spread"])
        if words.never_mind(text) or (said in ("no", "later") and words.plain(text)):
            self._idle()
            return self._line("sense_no", lang)
        if words.is_question(text) and not words.has_to(text):
            self.until = self.clock() + 2 * self.s.confirm_wait      # the offer still stands
            return self._talk(self.store.open_tasks(self.person), self.documents.get(self.person), lang)
        if words.has_to(text):                             # they said it all again, or something else entirely
            self._idle()
            return self._understand(text, lang)
        got = self.brain.sense(c["said"], lang, c["got"]["better"], text)
        if got["verdict"] == "fine" and got["title"]:
            return self._save_new({**c["r"], "title": got["title"], "about": got["better"] or c["r"]["about"]}, lang, got["spread"])
        if c["times"] < 2:
            return self._sense_ask(c["r"], c["said"], got, c["times"] + 1, lang)
        if got["verdict"] == "unsafe":
            self._idle()
            return self._line("sense_unsafe", lang, "love")
        return self._save_new(c["r"], lang)                # they know it won't fit, and it's their choice

    def _save_new(self, r, lang, spread=False):
        """spread: done a little at a time through the day, so half an hour on the calendar makes no sense for it."""
        if spread and r["kind"] == "time":                 # "I want to drink water every day" can be read as wanting time for it
            r = {**r, "kind": "work"}
        task_id = self.store.add_task(self.person, r["title"], r["kind"], r["about"], r["recipient"],
                                      r["deadline"].isoformat() if r["deadline"] else None, lang,
                                      f"{r['time']:%H:%M}" if r["deadline"] and r["time"] else None)
        if spread:
            self.store.update(task_id, draft={"spread": True})
        return self._added(task_id, lang)

    def _talk(self, tasks, doc, lang):
        """An ordinary chat, and the wellness diary."""
        facts = (f"It is {self.now():%A %d %B}, {words.say_clock(self.now(), EN)}. {self.wellness.summary(self.person, self.sat_since)} Their name is {self.person}. "
                 f"Their tasks: {'; '.join(t['title'] + (', due ' + self.due(t, EN) if t['deadline'] else '') for t in tasks[:5]) or 'none on your list'}. "
                 "You can't see their calendar in this chat, so never say they are free or have nothing on. "
                 + (f"You have read their document {doc['name']}." if doc else
                    "They haven't shared a document. If they want to, they can add one on the laptop page."))
        if self.phone and self.phone.of(self.person):
            facts += (" You CAN ring their cell phone, when they say so, such as \"call my cell phone in two minutes\": never say that you can't. You leave two minutes between "
                      f"calls and make at most {self.phone_a_day} a day. You can't start a call in this reply.")
        if self.person in self.timers:
            facts += (f" A timer they asked for is running, with {timer.spoken(max(1, self.timers[self.person]['ends'] - self.clock()), EN)} left. "
                      "You can't stop or change it in this reply: they can say \"stop the timer\". Never say that it is over.")
        if self.chat_app:
            facts += self.chat_app.about(self.person)
        if words.feels_low(self.history[self.person][-1]["content"]):
            facts += (" They sound tired or low. Comfort them like a close friend: say something kind about what they told you, and ask gently or just stay with "
                      "them. Do NOT mention tasks, study, plans, timers or being productive.")
        elif words.wants_rest(self.history[self.person][-1]["content"]):
            facts += (" They want to rest or move a little. That is good for them: agree warmly, and say you can set a timer if they tell you how many minutes. "
                      "Do NOT mention tasks, study or being productive.")
        elif self.clock() < self.settled_at and self.mode != "working":
            facts += " They have only just sat down. Be warm and curious about them. Don't bring up their tasks unless they do."
        if self.mode == "working":
            facts += (f" They are in the middle of {self.ctx['minutes']:g} minutes on {self.ctx['title']}, and the timer is running. If they share a feeling or "
                      "news, answer that first and warmly. They can say \"stop\" to end it or \"done\" when they finish.")
        feeling, text, diary = self.brain.talk(list(self.history[self.person]), facts, lang)
        for kind, number, note in diary:
            self.wellness.add(self.person, kind, number, note)
        if self.phone and self.phone.of(self.person) and words.promises(text) and self.mode == "idle":
            said = self.history[self.person][-1]["content"]              # it can't start a call by promising one, so do what they asked
            return self._wants_call(said, lang)
        if not diary and words.claims_a_change(text):      # ordinary talk can't change anything, so it must not say that it did
            return self._line("move_which", lang)
        line = self._line("not_heard", lang, feeling)
        line.text = text or line.text
        return line

    def _added(self, task_id, lang):
        self._idle()
        task = self.store.task(task_id)
        self.store.log(self.person, "added", task_id)
        self.just_added = (self.person, task_id, self.clock())
        if task["kind"] not in days.LIST:
            self.given.add(task_id)
        self.busy[self.person] = "making"
        self.jobs.put(("task", task_id))
        mail = task["kind"] == "email" and task["recipient"]
        if task["deadline"]:
            return self._line("saved_mail_due" if mail else "saved_due", lang, "happy", title=task["title"], to=task["recipient"], due=self.due(task, lang))
        return self._line("saved_mail" if mail else "saved", lang, "happy", title=task["title"], to=task["recipient"])

    def close_task(self, task_id):
        """'Mark as finished' on the laptop page, for example after checking the Sent folder."""
        with self.lock:
            task = self.store.task(task_id)
            if not self.alone() or not task or task["person"] != self.person or task["prep"] == "sending":
                return False
            self.store.update(task_id, status="done", active=self.clock())
            self.store.log(self.person, "closed", task_id)
            self.board = self._items(screen_language(self.lang()))
            if self.ctx.get("task_id") == task_id:
                self._idle()
            if self._on_year(task):
                lang = task["language"] or self.lang()
                line = self._year_done(task, lang, offer=self.mode == "idle")
                line.expires = self.clock() + 45
                self.outbox.append(line)
            return True

    # ------------------------------------------------------------- the worker: starts without you ---
    def _work(self):
        while True:
            self.run_job(self.jobs.get())

    def run_job(self, job):
        person = job[1] if job[0] in ("notice", "today", "events", "phone", "phone_over") else (self.store.task(job[1]) or {}).get("person")
        with self.lock:
            self.running[person] = self.running.get(person, 0) + 1
        try:
            if job[0] == "task":
                self.prepare(job[1])
            elif job[0] == "today":
                self._read_day(person)
            elif job[0] == "events":
                self.read_events(person)
            elif job[0] == "phone":
                self._ring_phone(*job[1:])
            elif job[0] == "phone_over":
                self._phone_over(*job[1:])
            else:
                self._read_notice(*job[1:])
        except Exception as e:
            print("Worker problem:", type(e).__name__, e if isinstance(e, AIError) else "")
        finally:
            with self.lock:
                self.running[person] -= 1
                if self.jobs.empty() and not self.running[person]:
                    self.busy.pop(person, None)

    def _read_notice(self, person, data, mime, lang, name, wanted):
        read = False
        try:
            page, pages = self.brain.ai.read_document(data, mime, lang)
            if len(page.split()) < 4:
                raise AIError("notice: almost no text found")
            # Kept before anything else, so Baxi never denies having a file it has read.
            doc = {"name": name or say("doc_name", lang), "text": page, "pages": pages, "points": [], "summary": ""}
            self.documents[person], read = doc, True
            info = self.brain.notice(page, lang, wanted)
            doc.update(points=info["points"], summary=info["summary"])
            info["page"] = page
            if info["is_task"]:
                try:
                    info["dates"] = self.brain.all_dates(page, lang)
                except AIError as e:                       # the one main date still works
                    print("AI problem:", e)
        except AIError as e:
            print("AI problem:", e)
            with self.lock:
                if self.person == person:
                    if read:
                        self._announce("doc_kept", lang)
                    else:
                        key = f"err_{e.kind}"
                        self._announce(key if key in words.PHRASES else "notice_failed", lang, "sad")
            return
        with self.lock:
            if info["is_task"]:
                self.pending[person] = (info, lang, 0)     # tick() brings it up when they're free and alone
            elif self.person == person:
                self._announce("doc_read", lang, "happy", summary=info["summary"])
                if pages and pages > MAX_PAGES:
                    self.outbox[-1].text += " " + say("doc_long", lang, pages=pages, n=MAX_PAGES)

    def prepare(self, task_id):
        """Does the first bit of a task. If the AI fails, the task still works as one plain step."""
        task = self.store.task(task_id)
        if not task or task["prep"] != "new" or task["status"] != "open":
            return
        lang, minutes = task["language"], self.s.session_minutes
        draft, steps, prep = dict(task["draft"]), [{"text": task["title"], "minutes": minutes}], "ready"
        try:
            if task["kind"] == "email":
                draft.update(self._write_email(task, lang))
            elif task["kind"] == "time":
                slot = self._find_slot(task)
                if slot:
                    draft.update(slot=slot.isoformat(), minutes=30)
                else:
                    prep = "failed"
            else:
                job = self._agent(task, lang)
                if job:
                    draft.update(sources=job.sources, slots=[x.isoformat() for x in job.times])
                    draft["first_bit"], steps = job.first_page, job.steps or steps
                if not job or not job.steps:               # no agent, or it didn't finish: one plain question each instead
                    first, steps = self.brain.plan(task, lang)
                    draft["first_bit"] = draft.get("first_bit") or first
        except Exception as e:
            print("Could not prepare a task:", type(e).__name__, e if isinstance(e, AIError) else "")
            prep = "failed"
        self.store.set_steps(task_id, steps)
        self.store.update(task_id, draft=draft, prep=prep)
        self.store.log(task["person"], f"prepared:{prep}", task_id)

    def _write_email(self, task, lang):
        """The draft: from the Sarvam agent that can search the web, or a simpler one when there's no agent or today's are used up."""
        run, person, most = getattr(self.brain.ai, "run_mail_agent", None), task["person"], self.s.emails_a_day
        account, day = self.account or person, self.today().isoformat()
        signed = self.signs or person
        told = task["draft"].get("told")                   # they were asked, so don't ask again
        if not told and not self.brain.has_topic(task):
            return self.brain.empty_mail(signed)
        if not run or not most:
            return self.brain.email(task, signed, lang)
        if not self.allowance.take(account, day, most):
            return {**self.brain.email(task, signed, lang), "limit": True}
        job = MailJob(task, signed, lang, self.brain.mail_source(task))

        def step(name, detail):
            self._used("Sarvam agent", DID[name] + (f": {detail}" if detail else ""), person)
            if self.busy.get(person) != "reading":
                self.busy[person] = "web_search" if name == "web_search" else "save_email"
        if self.busy.get(person) != "reading":
            self.busy[person] = "save_email"
        self._used("Sarvam agent", f"started on {task['title']}", person)
        mail = None
        try:
            run(job, step)
        except Exception as e:                             # keep the draft if it had already saved one
            print("AI problem:", e if isinstance(e, AIError) else type(e).__name__)
        if job.mail and not (told and TOPIC in blanks(job.mail)):
            try:
                mail = self.brain.check_mail(job.mail, job.source)
            except AIError as e:
                print("AI problem:", e)
        if not mail:
            self.allowance.give_back(account, day)
            self._used("Sarvam agent", "stopped early, so Baxi wrote the email itself", person)
            return self.brain.email(task, signed, lang)
        return {**mail, "sources": job.sources, "found_to": job.address or ""}

    def _agent(self, task, lang):
        """Hands an assignment, report or form to the Sarvam agent. Returns the Job with what it made, or None if there's no agent."""
        run, person = getattr(self.brain.ai, "run_agent", None), task["person"]
        if not run or task["kind"] not in ("work", "form"):
            return None
        calendar, free = self.calendars.get(person), None
        if calendar and not task["draft"].get("spread"):
            try:
                free = calendar.free_times(MINUTES, self.now(), self._before(task))
            except Exception as e:                         # no internet or an old sign-in: start the work anyway
                print("Calendar problem:", type(e).__name__)
        job = Job(task, lang, self.now(), self.s.session_minutes, self.pages.pop(task["id"], ""), free)

        def step(name, detail):
            self._used("Sarvam agent", DID[name] + (f": {detail}" if detail else ""), person)
            if name in NEXT and self.busy.get(person) != "reading":
                self.busy[person] = NEXT[name]
        self._used("Sarvam agent", f"started on {task['title']}", person)
        try:
            run(job, step)
        except AIError as e:                               # keep whatever it had already saved
            print("AI problem:", e)
            self._used("Sarvam agent", "stopped early, so Baxi finished the plan itself", person)
        return job

    def _before(self, task):
        """When a task is due, as a moment, or None."""
        if not task["deadline"]:
            return None
        clock = dt.time.fromisoformat(task["due_time"]) if task["due_time"] else dt.time(21)
        return dt.datetime.combine(dt.date.fromisoformat(task["deadline"]), clock, self.now().tzinfo)

    def _find_slot(self, task):
        calendar = self.calendars.get(task["person"])
        if not calendar:
            return None
        return calendar.free_slot(30, self.now(), self._before(task))

    # ------------------------------------------------------------- for the laptop page ---
    def status(self):
        with self.lock:
            out = {"person": self.person, "mode": self.mode, "company": self.company, "tasks": []}
            if self.person and not self.company and not self.doubt:
                out["colour"] = self.colours[self.person]
            if not self.alone():
                return {**out, "person": None if not self.person else self.person, "mode": "private"}
            out["yes_no"] = self.mode in (*CONFIRMS, "offered", "check_done", "sense")
            out["doing"] = self.busy.get(self.person)
            out["calls"], out["phone"] = self._can_call(), bool(self.phone and self.phone.of(self.person))
            out["on_phone"] = self.on_phone()
            if self.mode in ("ringing", "calling"):
                out["call"] = {"state": self.mode, "title": self.ctx["title"]}
            out["sarvam"] = [{"ago": round(self.clock() - at), "product": product, "did": did}
                             for person, at, product, did in list(self.sarvam) if person == self.person and self.clock() - at < 600]
            what, seconds, still = self.activity.now()
            out["activity"] = {"kind": what, "minutes": int(seconds // 60), "still": still >= days.STILL} if what else None
            out["year"] = {"year": self._year(), "items": [{"id": t["id"], "title": t["title"], "done": t["status"] != "open"} for t in self.store.year_tasks(self.person, self._year())]}
            out["day"] = {"look": days.look(self.board), "items": [{k: i[k] for k in ("id", "clock", "title", "mark", "kind")} for i in self.board]}
            if self.mode == "working":
                left = self.ctx.get("paused", self.ctx["ends"] - self.clock())
                out["session"] = {"left": max(0, round(left)), "paused": "paused" in self.ctx,
                                  "step": next((s["text"] for s in self.store.steps(self.ctx["task_id"]) if s["id"] == self.ctx["step_id"]), "")}
            if self.mode == "viva":
                c = self.ctx
                out["viva"] = {"n": len(c["marks"]) + 1, "total": len(c["questions"]), "question": c["questions"][len(c["marks"])]["q"], "marks": c["marks"]}
            doc = self.documents.get(self.person)
            if doc:
                out["document"] = {k: doc[k] for k in ("name", "pages", "points", "summary")}
            today = self.wellness.day(self.person, self.today(), self.sat_since)
            out["today"] = {k: today[k] for k in ("water", "mood", "sitting", "breaks")}
            for t in self.store.open_tasks(self.person):
                out["tasks"].append({"due": self.due(t, EN)}
                                    | ({"missing": blanks(t["draft"])} if t["draft"].get("body") else {})
                                    | {k: t[k] for k in ("id", "title", "kind", "deadline", "prep", "recipient", "draft")}
                                    | {"steps": [{"text": s["text"], "done": bool(s["done_at"])}
                                                 for s in self.store.steps(t["id"])]})
            if self.mode == "need_address":
                task = self.store.task(self.ctx["task_id"])
                out["need_address"], out["found_to"] = task["recipient"], task["draft"].get("found_to", "")
            return out

    def report(self):
        """The weekly wellness page, only for the person sitting here alone."""
        with self.lock:
            return self.wellness.report(self.person, self.sat_since) if self.alone() else None

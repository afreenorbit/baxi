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
  several things in one sentence -> confirm_events (only the calendar part needs a yes)
  "I finished the report" -> ticked, for a moment, so that "no" puts it back

Safety rules, tested in tests/test_assistant.py:
  1. Nothing is sent, booked or deleted without a clear yes to a question that says exactly what will happen.
  2. That yes counts only while the task's owner is recognised and nobody else is there.
  3. What is sent is exactly the draft and address that were read out.
  4. Tasks are shown or spoken only to their owner, alone.
"""
import datetime as dt
import math
import queue
import re
import threading
from collections import deque
from dataclasses import dataclass

from . import calendar_voice, dates, words
from . import day as days
from .agent import MINUTES, Job
from .config import give_colours
from .mailer import valid_address
from .sarvam_ai import MAX_PAGES, SHOWN, AIError
from .screens import can_draw, screen_language
from .wellness import Wellness
from .words import EN, say, say_clock, say_day, say_time

# (days until it's due, hours without any work on it) -> Baxi asks what's in the way
QUIET_RULE = ((1, 4), (3, 18), (7, 36), (10_000, 72))
CONFIRMS = ("confirm_send", "confirm_book", "confirm_slots", "confirm_date", "confirm_dates", "confirm_add", "confirm_events", "confirm_move", "confirm_delete",
            "confirm_forget")
# What the Sarvam agent did, for the laptop page. The next thing it's likely to do goes on Baxi's screen.
DID = {"read_page": "read your assignment", "web_search": "searched the web", "save_first_page": "wrote your first page",
       "save_steps": "made small steps", "get_free_times": "checked when you're free", "suggest_times": "picked times to suggest"}
NEXT = {"read_page": "web_search", "web_search": "save_first_page", "save_first_page": "save_steps", "save_steps": "suggest_times"}
PRIVATE = ("clock", "reminder", "today", "doing", "paused", "drift")      # screens only their owner may see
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
        self.events = {}                                   # person -> (day, that day's calendar events)
        self.board = []                                    # today's list, renewed every second
        self.activity = days.Activity(clock)               # one word from the laptop: what they're busy with
        self.last_offer = -1e9
        self.booked = {}                                   # person -> (time, events Baxi just added), so "no, on the 26th" can move them
        self.sarvam = deque(maxlen=12)                     # (person, time, product, what it did): shown on the laptop page
        self.pages = {}                                    # task -> the page it came from, in memory only, for the agent
        self.running = {}                                  # person -> jobs being done for them now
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
        if self.mode not in ("working", "idle"):
            self._idle()
        elif self.screen["kind"] != "countdown":
            self._show({"kind": "face"})

    def _leave(self):
        if self.person:
            if self.mode == "working":
                self.store.log(self.person, "left_session", self.ctx.get("task_id"))
            self.wellness.got_up(self.person, self.sat_since)
            self.history.pop(self.person, None)
            self.outbox.clear()
            self.flash, self.next_up, self.said = (None, 0.0), None, ("", 0.0)
            self.offer_after_day, self.reading_day = False, None
            self.activity.reset()
            self.board, self.last_offer = [], -1e9
            self._idle()
            self.person, self.doubt = None, False

    def _arrive(self):
        self.store.log(self.person, "arrived")
        self.sat_since, self.idle_since = self.now().timestamp(), self.clock()
        if self.day_told.get(self.person) != self.today():
            self._new_day()                                # first time today: their day comes before any one task
        else:
            self._greet()

    def _new_day(self):
        self.day_told[self.person] = self.today()
        self._show({"kind": "greeting", "name": self.person}, 20)
        self.reading_day = self.person                     # tick() waits for it before offering anything
        self.jobs.put(("today", self.person))              # asking Google can take a while, so not here

    def _greet(self):
        if not self._offer():
            lang = self.lang()
            self._show({"kind": "greeting", "name": self.person}, 6)
            self._announce("hello", emotion="happy", name=self.person, lang=lang)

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
        """The start of a day: shows and reads out what's on it. Then it brings up one task."""
        self.read_events(person)
        with self.lock:
            if self.reading_day == person:
                self.reading_day = None
            if self.person != person or not self.alone() or self.mode != "idle":
                return
            lang = self.lang()
            items = self._items(lang)
            look = days.look(items)
            if not items and self.store.open_tasks(person):
                return self._greet()
            self._show_board(25)
            if not items:
                return self._announce("day_free", lang, "happy", name=person)
            left = [i for i in items if i["mark"] != "done"]
            say_it = lambda i: f"{i['clock']} " * bool(i["clock"]) + (say("due_item", lang, title=i["title"]) if i["due"] else i["title"])
            self._announce("day_plan", lang, days.FACES[look], name=person, items="; ".join(say_it(i) for i in (left or items)[:6]))
            due = next((i for i in left if i["due"]), None)
            if due or look == "busy":
                self.outbox[-1].text += " " + (say("day_due", lang, title=due["title"]) if due else say("day_busy", lang))
            self.offer_after_day = True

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


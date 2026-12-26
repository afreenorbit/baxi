#!/usr/bin/env python3
"""Baxi as a web page anyone can open. Every visitor gets a Baxi of their own, and it is deleted when they leave.

    python public_demo.py            free practice mode, on http://localhost:7860
    BAXI_AI=sarvam python public_demo.py       real Sarvam, with SARVAM_API_KEY from the host's secrets. Spends credits

It is the same program as the robot, with these differences:
  - "Guest" is always sitting there alone, because there is no camera to recognise anyone
  - the calendar is a pretend one, kept in memory. Emails are never sent, and there are no phone calls
  - each account gets BAXI_EMAILS_A_DAY emails from the Sarvam agent (10), counted in BAXI_LIMITS_FILE
  - spending stops at BAXI_VISITOR_RUPEES for one visitor and BAXI_DEMO_RUPEES a day for everyone together

It must run as one process, because the visitors are kept in its memory. See docs/PUBLIC_DEMO.md.
"""
import datetime as dt
import hashlib
import logging
import os
import secrets
import shutil
import sys
import tempfile
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "pi"), str(ROOT / "laptop")]

from flask import Flask, Response, request  # noqa: E402

from baxi.config import Person, Settings  # noqa: E402
from baxi.mail_agent import Allowance  # noqa: E402
from baxi.gcal import Calendar  # noqa: E402
from baxi.store import Store  # noqa: E402
from baxi_server import build, watch_calendar  # noqa: E402
from talk_app import create_app  # noqa: E402

COOKIE = "baxi_visitor"
NOTE = ("Public demo. The calendar here is a pretend one, and emails are never really sent. {} "
        "This Baxi is deleted about 20 minutes after you leave.")

GOES_TO = {"sarvam": "Your words go to Sarvam AI, so please don't share anything private.",
           "practice": "It is in practice mode, with simple English rules and no AI."}


class PretendCalendar:
    """Just enough of Google Calendar's service for baxi/gcal.py, in memory."""

    def __init__(self):
        self.saved, self.version = {}, 0

    def calendarList(self):
        return types.SimpleNamespace(list=lambda **_: _Do(lambda: {"items": []}))

    def events(self):
        return self

    def list(self, timeMin, timeMax, **_):
        start, end = dt.datetime.fromisoformat(timeMin), dt.datetime.fromisoformat(timeMax)
        when = lambda e, side: dt.datetime.fromisoformat(e[side]["dateTime"])
        return _Do(lambda: {"items": sorted((e for e in list(self.saved.values()) if when(e, "end") > start and when(e, "start") < end), key=lambda e: when(e, "start"))})

    def insert(self, calendarId, body):
        def do():
            self.version += 1
            self.saved[body["id"]] = {**body, "etag": str(self.version), "status": "confirmed"}
            return self.saved[body["id"]]
        return _Do(do)

    def get(self, calendarId, eventId):
        return _Do(lambda: self.saved.get(eventId) or {"status": "cancelled"})

    def delete(self, calendarId, eventId, **_):
        return _Do(lambda: self.saved.pop(eventId, None))


class _Do:
    """Google's requests do nothing until .execute()."""

    def __init__(self, do):
        self.execute, self.headers = do, {}


class Purse:
    """What everyone together has spent today."""

    def __init__(self, limit):
        self.limit, self.day, self.spent, self.lock = limit, "", 0.0, threading.Lock()

    def add(self, day, rupees):
        with self.lock:
            if day != self.day:
                self.day, self.spent = day, 0.0
            self.spent += rupees

    def full(self, day, more):
        with self.lock:
            return (self.spent if day == self.day else 0.0) + more > self.limit


class VisitorStore(Store):
    """A visitor can't get a new allowance with "New chat", and everyone's spending counts together."""
    purse = None

    def add_spend(self, day, product, rupees):
        super().add_spend(day, product, rupees)
        self.purse.add(day, rupees)

    def new_conversation(self):
        pass

    def over_limit(self, day, more, settings, keep=0.0):
        return super().over_limit(day, more, settings, keep) or ("limit" if self.purse.full(day, more) else "")


class Visitor:
    def __init__(self, settings, purse, allowance=None, account=None):
        self.folder = Path(tempfile.mkdtemp(prefix="baxi-visitor-"))
        self.lock, self.drawn = threading.Lock(), 0.0
        mine = Settings(data_dir=self.folder, ai=settings.ai, session_minutes=2, settle=45, offer_gap=60, offer_wait=60, break_minutes=1,
                        chat_rupees=settings.chat_rupees, daily_rupees=0, emails_a_day=settings.emails_a_day)
        store = VisitorStore(self.folder / "baxi.db")
        store.purse = purse
        pi, self.assistant, self.display, _ = build(mine, {"Guest": Person("Guest")}, store=store, calendars={"Guest": Calendar(PretendCalendar())}, start_worker=False)
        self.assistant.caller = self.assistant.phone = None                      # never a call, whatever the host's settings hold
        self.display.asleep = False
        if allowance:                                                            # counted for the account, so a new Baxi doesn't get new ones
            self.assistant.allowance, self.assistant.account = allowance, account
        self.seen_at, self.busy = time.monotonic(), 0
        self.page = create_app("", "", send=lambda method, url, **how: self._send(pi, method, url, how), hosts=None)

    def _send(self, pi, method, url, how):
        """What the laptop would ask the Pi over Wi-Fi, asked directly."""
        if url.startswith("/screen.png"):
            with self.lock:                                                      # drawn when looked at, not all day
                if time.monotonic() - self.drawn > .1:
                    self.display.step()
                    self.drawn = time.monotonic()
        r = pi.test_client().open(url, method=method, data=how.get("data"), headers=how.get("headers"))
        return types.SimpleNamespace(content=r.data, status_code=r.status_code, headers=r.headers)

    def close(self):
        with self.assistant.lock, self.assistant.store.lock:                     # closing it under a query would crash the whole program
            self.assistant.store.db.close()
        shutil.rmtree(self.folder, ignore_errors=True)


def create_demo(settings, everyone=150.0, most=40, idle=20 * 60, each_hour=12, clock=time.monotonic, start=True, limits=None):
    """limits: the file that counts each account's agent emails. Keep it on a disk that survives a restart."""
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    purse, visitors, opened, lock = Purse(everyone), {}, {}, threading.Lock()
    workers = ThreadPoolExecutor(8, thread_name_prefix="work")
    app.visitors, app.purse = visitors, purse
    allowance = Allowance(limits) if limits else None

    def newcomer(address):
        """A new Baxi, or None when there are too many. Call this holding the lock."""
        now = clock()
        opened[address] = [t for t in opened.get(address, []) if now - t < 3600]
        if len(visitors) >= most or len(opened[address]) >= each_hour:
            return None, None
        opened[address].append(now)
        key = secrets.token_urlsafe(24)
        visitors[key] = Visitor(settings, purse, allowance, hashlib.sha256(address.encode()).hexdigest())     # no sign-in here: one connection is one account
        return key, visitors[key]

    def tick():
        """Once a second, for everyone: the clock, the waiting work, and forgetting whoever has gone."""
        for key, v in list(visitors.items()):
            try:
                if clock() - v.seen_at > idle and not v.busy:
                    with lock:
                        visitors.pop(key, None)
                    v.close()
                    continue
                v.assistant.seen(["Guest"])
                v.assistant.tick()
                watch_calendar(v.assistant, v.assistant.now, v.__dict__.setdefault("refreshed", {}))
                while not v.assistant.jobs.empty():
                    v.busy += 1
                    workers.submit(work, v, v.assistant.jobs.get())
            except Exception as e:                                              # one visitor's problem must not stop the others
                print("Visitor problem:", type(e).__name__)
        for address in [a for a, times in list(opened.items()) if all(clock() - t > 3600 for t in times)]:
            opened.pop(address, None)
    app.tick = tick

    def work(v, job):
        try:
            v.assistant.run_job(job)
        finally:
            v.busy -= 1

    @app.get("/health")
    def health():
        return {"ok": True, "visitors": len(visitors)}

    @app.route("/", defaults={"path": ""}, methods=["GET", "POST"])
    @app.route("/<path:path>", methods=["GET", "POST"])
    def everything(path):
        key = request.cookies.get(COOKIE, "")
        v = visitors.get(key)
        if not v:
            if path:                                                            # only opening the page makes a new Baxi
                return Response("This Baxi has gone to sleep. Reload the page for a new one.", status=410)
            address = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
            with lock:
                key, v = newcomer(address)
            if not v:
                return Response("Baxi is talking to a lot of people right now. Please try again in a while.", status=503)
            for _ in range(3):
                v.assistant.seen(["Guest"])                                     # already sitting there when the page opens
        v.seen_at = clock()
        answer = v.page.test_client().open(request.full_path if request.query_string else request.path, method=request.method,
                                           data=request.get_data(), headers={k: x for k, x in request.headers if k.lower() not in ("host", "cookie", "content-length")})
        body = answer.data
        if not path:
            body = body.replace(b"<!--note-->", f'<p id="note">{NOTE.format(GOES_TO[settings.ai])}</p>'.encode())
        out = Response(body, status=answer.status_code, headers=[(k, x) for k, x in answer.headers if k.lower() not in ("content-length", "set-cookie", "etag", "last-modified")])
        if not path:
            out.headers["Cache-Control"] = "no-store"
            out.set_cookie(COOKIE, key, httponly=True, secure=request.headers.get("X-Forwarded-Proto") == "https", samesite="Lax")
        return out

    def loop():
        while True:
            tick()
            time.sleep(1)
    if start:
        threading.Thread(target=loop, daemon=True, name="visitors").start()
    return app


def main():
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    ai = os.environ.get("BAXI_AI", "practice").strip().lower()
    if ai not in ("practice", "sarvam"):
        raise SystemExit("BAXI_AI must be 'practice' or 'sarvam'")
    if ai == "sarvam" and not os.environ.get("SARVAM_API_KEY"):
        raise SystemExit("SARVAM_API_KEY is missing. Add it to the host's secrets, never to a file here")
    settings = Settings(data_dir=Path("."), ai=ai, chat_rupees=float(os.environ.get("BAXI_VISITOR_RUPEES", 8)),
                        emails_a_day=int(os.environ.get("BAXI_EMAILS_A_DAY", 10)))
    limits = os.environ.get("BAXI_LIMITS_FILE") or str(Path(tempfile.gettempdir()) / "baxi-limits.db")
    everyone, port = float(os.environ.get("BAXI_DEMO_RUPEES", 150)), int(os.environ.get("PORT", 7860))
    print(f"Baxi for everyone on port {port} | AI: {ai} | at most ₹{settings.chat_rupees:g} a visitor, ₹{everyone:g} a day", flush=True)
    from waitress import serve
    serve(create_demo(settings, everyone, limits=limits), host="0.0.0.0", port=port, threads=96, channel_timeout=130)


if __name__ == "__main__":
    main()

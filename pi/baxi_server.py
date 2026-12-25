#!/usr/bin/env python3
"""Baxi's main program. Runs on the Raspberry Pi and does all the work except recognising faces.

    python baxi_server.py                 free practice mode (no key, no credits, sends nothing)
    BAXI_AI=sarvam python baxi_server.py  real Sarvam AI (spends credits, up to BAXI_DAILY_RUPEES)

The Sarvam key is read from ../.env. Settings: baxi.env.example. Web routes: ../docs/API.md.
"""
import atexit
import datetime as dt
import hmac
import io
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote, unquote

from flask import Flask, Response, abort, jsonify, request

from baxi.assistant import Assistant
from baxi.brain import Brain
from baxi.config import load, load_people
from baxi.day import KINDS
from baxi.display import Display
from baxi.mailer import Mailer
from baxi.sarvam_ai import WORD, AIError, SarvamAI
from baxi.sound import seconds as wav_seconds
from baxi.store import Store
from baxi.voice_agent import VoiceAgent
from baxi.words import OFTEN_SAID

HERE = Path(__file__).resolve().parent
MAX_FILE = 40 * 1024 * 1024


def file_type(data):
    """What a file really is, from its first bytes, or None if Baxi can't read it."""
    for start, mime in ((b"%PDF", "application/pdf"), (b"\x89PNG", "image/png"), (b"\xff\xd8\xff", "image/jpeg")):
        if data.startswith(start):
            return mime
    return WORD if data.startswith(b"PK") and b"word/document.xml" in data else None


class Calendars(dict):
    """Each person's own Google Calendar, connected the first time it's needed."""

    def __init__(self, people):
        super().__init__()
        self.people = people

    def token(self, name):
        """Their sign-in file: the one in people.json, or google_token_Akshay.json in Baxi's data folder."""
        if name not in self.people:
            return ""
        path = os.path.expanduser(self.people[name].calendar_token or f"{os.environ.get('BAXI_DATA', '~/baxi2_data')}/google_token_{name}.json")
        return path if os.path.isfile(path) else ""

    def get(self, name, default=None):
        path = self.token(name)
        if name not in self and path:
            try:
                from baxi.gcal import Calendar
                self[name] = Calendar(token_path=path)
            except Exception as e:
                print("Calendar not connected:", type(e).__name__)
        return super().get(name, default)


def create_app(settings, assistant, ai, display, robot=None):
    """robot: the optional lights, head and speaker (hardware/runtime.py), or None."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE
    voice_lock = threading.Lock()

    @app.before_request
    def check_key():
        if request.path == "/health" or not settings.key:
            return
        if not hmac.compare_digest(request.headers.get("X-Baxi-Key", "").encode(), settings.key.encode()):
            abort(401)

    def show(state, seconds):
        display.set_state(state, seconds)
        if robot:
            robot.set_state(state, seconds)

    def spoken(line, heard=""):
        """Turns a Line into sound, with the words in headers for captions."""
        with voice_lock:
            try:
                wav = ai.speak(line.text, line.lang)
                seconds = wav_seconds(wav)
            except AIError as e:               # no voice, but the caption still shows
                print("AI problem:", e)
                wav, seconds = b"", 3
        display.feel(line.emotion, seconds + 3)
        show("speaking", seconds + .5)
        if robot and wav:
            robot.play(wav)
        return Response(wav, mimetype="audio/wav" if wav else "text/plain", headers={
            "X-Transcript": quote(heard), "X-Reply": quote(line.text[:3000]), "X-Emotion": line.emotion,
            "X-Language": line.lang, "Cache-Control": "no-store"})

    @app.post("/seen")
    def seen():
        d = request.get_json()
        names, unknown = d.get("names", []), d.get("unknown", 0)
        if not (isinstance(names, list) and len(names) <= 20 and all(isinstance(n, str) for n in names)
                and isinstance(unknown, int) and 0 <= unknown <= 50):
            abort(400)
        assistant.seen(names, unknown)
        return jsonify(person=assistant.person)

    @app.post("/activity")
    def activity():
        """What the laptop is busy with: one word and how long nothing was touched. Never titles or pictures."""
        d = request.get_json()
        kind, still = d.get("kind"), d.get("still", 0)
        if kind not in KINDS or isinstance(still, bool) or not isinstance(still, (int, float)) or not 0 <= still < 1e6:
            abort(400)
        assistant.activity_seen(kind, still)
        return "", 204

    @app.post("/talk")
    def talk():
        show("thinking", 30)
        wav = request.get_data()
        try:
            if not 0.3 <= wav_seconds(wav) <= 120:
                raise ValueError
        except Exception:
            abort(400, "Send a WAV of 0.3 to 120 seconds")
        me = assistant.person                  # their own names and task titles help Saaras hear them right
        mine = [*assistant.store.contact_names(me), *(t["title"] for t in assistant.store.open_tasks(me)[:20])] if me else []
        try:
            text, lang = ai.transcribe(wav, ["Baxi", *assistant.people, *mine, *OFTEN_SAID], assistant.lang())
        except AIError as e:
            print("AI problem:", e)
            return spoken(assistant._trouble(e, assistant.lang()))
        return spoken(assistant.heard(text, lang), text)

    @app.post("/text")
    def text():
        show("thinking", 30)
        said = request.get_data(as_text=True).strip()[:2000]
        return spoken(assistant.heard(said), said)

    @app.post("/notice")
    def notice():
        data = request.get_data()
        mime = file_type(data)
        if not mime:
            abort(400, "I can read PDF, Word (.docx), JPG and PNG files")
        name = re.sub(r"[^\w .()-]", "", unquote(request.headers.get("X-File-Name", "")))[-80:].strip()
        return spoken(assistant.notice(data, mime, name))

    @app.post("/new_chat")
    def new_chat():
        assistant.new_chat()
        return "", 204

    @app.get("/report")
    def report():
        page = assistant.report()
        return page or ("Your report shows only when Baxi sees you, alone.", 403)

    @app.post("/contact")
    def contact():
        d = request.get_json()
        line = assistant.add_contact(str(d.get("name", ""))[:60], str(d.get("email", "")))
        if line is None:
            abort(400, "Check the address, and make sure Baxi can see only you")
        return spoken(line) if line.text else ("", 204)

    @app.post("/close/<int:task_id>")
    def close(task_id):
        return ("", 204) if assistant.close_task(task_id) else abort(400)

    @app.post("/call/<int:task_id>")
    def call_me(task_id):
        return ("", 204) if assistant.call_me(task_id) else abort(400, "Baxi can't call about that right now")

    @app.post("/call/answer")
    def answer_call():
        told = assistant.answer_call()
        return jsonify(told) if told else abort(409, "That call is over")

    @app.get("/voice/<path:_>")
    def call_address(_):
        """Sarvam's page program asks for its one-time address here, so the key stays on Baxi."""
        address = assistant.call_address()
        return (jsonify(address), 200, {"Cache-Control": "no-store"}) if address else abort(503, "The call didn't connect")

    @app.post("/call/end")
    def end_call():
        lines = (request.get_json() or {}).get("lines")
        if not (isinstance(lines, list) and all(isinstance(x, list) and len(x) == 2 and x[0] in ("me", "baxi") and isinstance(x[1], str) for x in lines)):
            abort(400)
        show("thinking", 30)
        line = assistant.end_call([(who, text.strip()[:400]) for who, text in lines[-60:] if text.strip()])
        return spoken(line) if line else ("", 204)

    @app.post("/state")
    def state():
        if request.get_data(as_text=True).strip() == "listening":
            show("listening", 30)
        return "", 204

    @app.get("/events")
    def events():
        line = assistant.next_line()
        return spoken(line) if line else ("", 204)

    @app.get("/status")
    def status():
        return jsonify({**assistant.status(), "ai": settings.ai, "sends_email": settings.send_email,
                        "spent_today": round(assistant.store.spent(assistant.today().isoformat()), 2)})

    @app.get("/screen.png")
    def screen():
        out = io.BytesIO()
        display.frame.save(out, "PNG")
        return Response(out.getvalue(), mimetype="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/health")
    def health():
        return jsonify(ok=True, ai=settings.ai, lcd=display.lcd is not None)

    return app


def build(settings, people, **parts):
    """Puts the pieces together. Tests pass their own clock, AI, mailer or calendars in `parts`."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    clock = parts.get("clock", time.time)
    now = parts.get("now", lambda: dt.datetime.now(settings.tz))
    today = lambda: now().date()
    store = parts.get("store") or Store(settings.data_dir / "baxi.db", clock)
    ai = parts.get("ai")
    if ai is None:
        if settings.ai == "sarvam":
            ai = SarvamAI(store, settings, today)
        else:
            from baxi.practice_ai import PracticeAI
            ai = PracticeAI(today)
    assistant = Assistant(settings, store, people, Brain(ai, today, settings.session_minutes),
                          parts.get("mailer") or Mailer(settings), parts.get("calendars", None) or Calendars(people),
                          clock, now, parts.get("start_worker", True))
    assistant.caller = parts.get("caller") or (VoiceAgent.from_env() if settings.ai == "sarvam" and "ai" not in parts else None)
    display = Display(assistant.current_screen, parts.get("lcd"), clock)
    robot = parts.get("robot")
    if robot:
        robot.on_help = assistant.help_pressed
    return create_app(settings, assistant, ai, display, robot), assistant, display, ai


def watch_calendar(assistant, now, refreshed={}):
    """Keeps the list of coming events fresh, and reminds 20 and 5 minutes before each one."""
    person = assistant.person
    calendar = assistant.calendars.get(person) if person else None
    if not calendar:
        return
    if time.monotonic() - refreshed.get(person, -100) >= 60:
        refreshed[person] = time.monotonic()
        try:
            calendar.refresh(now())
            assistant.read_events(person)      # so an event added on the phone appears on Baxi's screen too
        except Exception as e:                 # no internet: keep reminding from the last list
            print("Calendar not refreshed:", type(e).__name__)
    for key, minutes, event in calendar.due_alerts(now()):
        key = f"{person}:{key}"
        if not assistant.store.claimed(key) and assistant.remind(person, event, minutes):
            assistant.store.claim(key)         # once only, even after a restart


def forever(what, job, every):
    """Runs a small job again and again. One problem must not stop it."""
    def loop():
        while True:
            try:
                job()
            except Exception as e:
                print(what, "problem:", type(e).__name__, e)
            time.sleep(every)
    threading.Thread(target=loop, daemon=True, name=what).start()


def main():
    settings = load()
    people_file = Path(os.environ.get("BAXI_PEOPLE", HERE / "people.json"))
    if not people_file.exists():
        raise SystemExit(f"Copy people.example.json to {people_file} and fill it in first")
    lcd = None
    try:
        from baxi.lcd import LCD
        lcd = LCD()
    except Exception as e:
        print("LCD not available, so the screen shows only on the laptop page:", type(e).__name__)
    from hardware.runtime import HardwareRuntime
    robot = HardwareRuntime()                  # everything in it is off until hardware_settings.json turns it on
    atexit.register(robot.close)
    app, assistant, display, _ = build(settings, load_people(people_file), lcd=lcd, robot=robot)

    def present(here):
        display.asleep = not here
        robot.set_state("idle" if here else "away")
    try:
        from baxi.presence import Presence
        Presence(present, assistant.moved)
    except Exception as e:
        print("Presence sensor not available, using only the camera:", type(e).__name__)
        display.asleep = False
    forever("Clock", assistant.tick, 1)
    forever("Calendar", lambda: watch_calendar(assistant, assistant.now), 20)
    display.start()
    print(f"Baxi is ready | AI: {settings.ai} | email: {'REAL' if settings.send_email else 'practice'}")
    host = "0.0.0.0"
    if not settings.key:
        host = "127.0.0.1"
        print("BAXI_KEY is not set, so only this computer can connect. See docs/SETUP_PI.md")
    app.run(host=host, port=int(os.environ.get("BAXI_PORT", 5000)), threaded=True)


if __name__ == "__main__":
    main()

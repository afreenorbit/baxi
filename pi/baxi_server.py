#!/usr/bin/env python3
"""Baxi's main program. Runs on the Raspberry Pi and does all the work except recognising faces.

    python baxi_server.py                 free practice mode (no key, no credits, sends nothing)
    BAXI_AI=sarvam python baxi_server.py  real Sarvam AI (spends credits, up to BAXI_CHAT_RUPEES in one conversation)

The Sarvam key is read from ../.env. Settings: baxi.env.example. Web routes: ../docs/API.md.
"""
import atexit
import datetime as dt
import hmac
import io
import logging
import os
import re
import signal
import threading
import time
from pathlib import Path
from urllib.parse import quote, unquote

from flask import Flask, Response, abort, jsonify, request

from baxi import net
from baxi.assistant import Assistant, Line
from baxi.brain import Brain
from baxi.config import load, load_people
from baxi.day import KINDS
from baxi.display import Display
from baxi.interpreter import CALLED, EXTRA, NAMES, Interpreter, wanted
from baxi.mailer import Mailer
from baxi.mic import KEEP, Mic
from baxi.phone_app import PhoneApp
from baxi.sarvam_ai import WORD, AIError, SarvamAI
from baxi.screens import touched
from baxi.sound import seconds as wav_seconds
from baxi.store import Store
from baxi.voice_agent import Phone, VoiceAgent
from baxi.words import OFTEN_SAID, calls_baxi, is_title, note_inside, tokens

HERE = Path(__file__).resolve().parent
MAX_FILE = 40 * 1024 * 1024
NOTE_SECONDS = 118                         # just under the two minutes that /talk and /pi_talk take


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


def call_words(interpreter, person, texts):
    try:
        return interpreter.from_call(person, texts)
    except AIError as e:                       # the call still counts, with the words as they are
        print("AI problem:", e)
        return texts


def create_app(settings, assistant, ai, display, robot=None):
    """robot: the optional lights, head and speaker (hardware/runtime.py), or None."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE
    voice_lock = threading.Lock()
    interpreter = Interpreter(ai, assistant.people)
    assistant.in_their_words = lambda line: interpreter.says(line, assistant.person).text
    assistant.choose_language = lambda person, lang: interpreter.choose(person, lang) if person in assistant.people and lang in NAMES else None
    assistant.call_in = lambda told, person: interpreter.call(told, person, Line)
    assistant.from_call = from_call = lambda person, texts: call_words(interpreter, person, texts)
    display.get_screen = lambda: interpreter.screen(assistant.current_screen(), assistant.person)
    app.understood = ""
    mic = app.mic = Mic()                      # the microphone on the Pi, if pi_audio.py --laptop is running
    mic.wake, mic.anyone = settings.wake, assistant.alone
    mic.on_call = lambda: assistant.mode in ("ringing", "calling") or assistant.on_phone()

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

    def voice(line):
        with voice_lock:
            try:
                wav = ai.speak(line.text, line.lang)
                return wav, wav_seconds(wav)
            except AIError as e:               # no voice, but the caption still shows
                print("AI problem:", e)
                return b"", 3

    def spoken(line, heard="", made=None):
        """Turns a Line into sound, with the words in headers for captions."""
        if not made:
            line = interpreter.says(line, assistant.person)
        wav, seconds = made or voice(line)
        mic.spoke(seconds if wav else 0, assistant.alone())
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

    def hear(wav, wake=False):
        me = assistant.person                  # their own names and task titles help Saaras hear them right
        mine = [*assistant.store.contact_names(me), *(t["title"] for t in assistant.store.open_tasks(me)[:20] if is_title(t["title"]) and len(t["title"].split()) <= 5)] if me else []
        if not wake and assistant.taking_note():
            text, lang = ai.dictate(wav, [*assistant.people, *mine, *OFTEN_SAID])
            return text, lang or assistant.ctx.get("lang")
        usual = assistant.lang() if wake else interpreter.of(me) or assistant.lang()
        text, lang = ai.transcribe(wav, ["Baxi", *assistant.people, *mine, *OFTEN_SAID], usual)
        if not wake and note_inside(text) and assistant.alone() and assistant.mode != "viva":
            tidy, _ = ai.dictate(wav, [*assistant.people, *mine, *OFTEN_SAID])      # the note came in the same breath, so Dictate hears it too
            text = tidy if note_inside(tidy) else text
        return text, lang

    def answer(text, lang=None):
        """What Baxi says to this. A note keeps their own words; anything else in one of the twenty extra languages is translated first."""
        if assistant.taking_note():
            return assistant.heard(text, lang)
        said, lang, own = interpreter.hears(assistant.person, text, lang)
        app.understood = "" if said == text else said      # shown on the Pi, so a wrong translation can be seen
        new = wanted(text) or wanted(said)
        if new and assistant.alone():
            can = new not in EXTRA or ai.spends_money
            if can:
                interpreter.choose(assistant.person, new)
            return assistant.new_language(text, CALLED[new] if new in EXTRA else NAMES[new], can)
        return assistant.heard(said, lang, own, "" if said == text else text)

    @app.post("/talk")
    def talk():
        show("thinking", 30)
        wav = request.get_data()
        try:
            if not 0.3 <= wav_seconds(wav) <= 120:
                raise ValueError
        except Exception:
            abort(400, "Send a WAV of 0.3 to 120 seconds")
        text = ""
        try:
            text, lang = hear(wav)
            return spoken(answer(text, lang), text)
        except AIError as e:
            print("AI problem:", e)
            return spoken(assistant._trouble(e, assistant.lang()), text)

    @app.post("/pi_talk")
    def pi_talk():
        """Heard by the microphone on the Pi. The laptop page collects the answer from /events and plays it."""
        wav, me, wake = request.get_data(), assistant.person, request.args.get("wake") == "1"
        try:
            if not 0.3 <= wav_seconds(wav) <= 120:
                raise ValueError
        except Exception:
            abort(400, "Send a WAV of 0.3 to 120 seconds")
        mic.thinking, app.understood = True, ""
        if not wake:
            show("thinking", 30)
        took, at = [], time.monotonic()
        def lap():
            took.append(round(time.monotonic() - at - sum(took), 1))
        try:
            try:
                text, lang = hear(wav, wake)
                lap()
                if wake:                                   # the mic was only listening for its name
                    text = calls_baxi(text)
                    if text is None:
                        mic.not_for_me()                   # not kept, shown or answered
                        return "", 204
                    show("thinking", 30)
                elif not tokens(text) and ai.spends_money:             # a door or a fan, not words: say nothing
                    show("idle", 0)
                    mic.missed()
                    return "", 204
                line = assistant.called(lang) if wake and not text else answer(text, lang)
                text = text or ("Hello Baxi" if wake else "")
                lap()
            except AIError as e:
                print("AI problem:", e)
                if wake:
                    mic.not_for_me(trouble=True)
                    return "", 204
                text, line = "", assistant._trouble(e, assistant.lang())
            line = interpreter.says(line, me)
            made = voice(line)
            lap()
            mic.waiting.append((mic.clock(), me, line, text, made))
        finally:
            mic.thinking = False
        return jsonify(heard=text, reply=line.text, seconds=took, english=app.understood)

    def tap(x, y):
        """A touch on the LCD: a button says its word, exactly like the buttons on the laptop page. Anywhere else is Talk."""
        screen = assistant.current_screen()
        if screen["kind"] in ("confirm", "why"):
            said = touched(screen, x, y)
            if said and assistant.clock() - assistant.shown_at >= 0.7 and not mic.thinking:
                me, mic.thinking = assistant.person, True
                try:
                    line = interpreter.says(assistant.heard(said), me)
                    mic.waiting.append((mic.clock(), me, line, said, voice(line)))
                finally:
                    mic.thinking = False
        elif mic.here():
            now = mic.state()
            mic.press("send" if now == "hearing" else "off" if now == "open" else "on")
    app.tap = tap

    @app.route("/mic", methods=["GET", "POST"])
    def microphone():
        """GET: the microphone program asks if it may listen. POST on, off or send: the Talk button."""
        if request.method == "GET":
            # A note may be two minutes long. Without the lock, because the microphone asks several times a second.
            return jsonify(state=mic.poll(request.args.get("hearing") == "1"), longest=NOTE_SECONDS if assistant.mode == "noting" else None)
        what = request.get_data(as_text=True).strip()
        if what not in ("on", "off", "send"):
            abort(400)
        if what == "on":
            assistant.at_the_desk()
        mic.press(what)
        if what == "on":
            show("listening", 10)
        return "", 204

    @app.post("/text")
    def text():
        show("thinking", 30)
        said = request.get_data(as_text=True).strip()[:2000]
        assistant.at_the_desk()
        try:
            return spoken(answer(said), said)
        except AIError as e:
            print("AI problem:", e)
            return spoken(assistant._trouble(e, assistant.lang()), said)

    @app.post("/language")
    def language():
        """Chosen on the page, for the person sitting there alone."""
        lang = request.get_data(as_text=True).strip()
        if lang not in NAMES or not assistant.alone():
            abort(400, "Baxi must see you, alone")
        if lang in EXTRA and not ai.spends_money:
            abort(400, "Practice mode can't translate. This language needs real Sarvam.")
        interpreter.choose(assistant.person, lang)
        return "", 204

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

    @app.post("/phone")
    def phone_me():
        why = assistant.phone_problem()
        return ("", 204) if not why and assistant.phone_me() else (why, 400, {"Content-Type": "text/plain; charset=utf-8"})

    @app.post("/call/answer")
    def answer_call():
        me, told = assistant.person, assistant.answer_call()
        told = told and assistant.call_in(told, me)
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
        lines = [(who, text.strip()[:400]) for who, text in lines[-60:] if text.strip()]
        line = assistant.end_call(list(zip([who for who, _ in lines], from_call(assistant.person, [text for _, text in lines]))), lines)
        return spoken(line) if line else ("", 204)

    @app.post("/state")
    def state():
        what = request.get_data(as_text=True).strip()
        if what == "listening":
            show("listening", 30)
        elif what == "page":
            mic.waiting.clear()
            assistant.fresh_page()
        return "", 204

    @app.get("/events")
    def events():
        """The next thing to say. With ?wait=8 it stays open that long, so an answer reaches the laptop the moment it's ready."""
        until = time.monotonic() + min(10, max(0, request.args.get("wait", 0, float)))
        while True:
            while mic.waiting:                             # answers to what the Pi's microphone heard
                at, person, line, heard, made = mic.waiting.popleft()
                if mic.clock() - at < KEEP and person == assistant.person and not assistant.company:
                    return spoken(line, heard, made)
            if not (mic.here() and mic.state() in ("hearing", "send", "thinking")):        # never talk over them
                line = assistant.next_line()
                if line:
                    return spoken(line)
            if time.monotonic() >= until:
                return "", 204
            time.sleep(0.1)

    @app.get("/status")
    def status():
        me = assistant.person if assistant.alone() else None
        lang = me and (interpreter.of(me) or assistant.lang())
        own = [EXTRA[lang][k].split()[0] for k in ("yes", "no")] if lang in EXTRA else None
        return jsonify({**assistant.status(), "language": lang, "yes_no_words": own, "mic": mic.state() if mic.here() else None, "ai": settings.ai, "sends_email": settings.send_email,
                        "spent_chat": round(assistant.store.chat_spent, 2), "spent_today": round(assistant.store.spent(assistant.today().isoformat()), 2)})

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
    assistant.phone = parts.get("phone") or (Phone.from_env() if settings.ai == "sarvam" and "ai" not in parts else None)
    display = Display(assistant.current_screen, parts.get("lcd"), clock)
    display.someone = lambda: bool(assistant.person)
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
    try:
        from baxi import touch
        pins = touch.load()
        if pins:
            touch.Touch(pins, app.tap).start()
            print("Touch is on.")
    except Exception as e:
        print("Touch not available:", type(e).__name__, e)
    forever("Clock", assistant.tick, 1)
    forever("Calendar", lambda: watch_calendar(assistant, assistant.now), 20)
    display.start()
    logging.getLogger("werkzeug").setLevel(logging.WARNING)      # not a line for every picture and question
    connected = [name for name in assistant.people if getattr(assistant.calendars, "token", lambda _: "")(name)]
    print("Google Calendar:", ", ".join(connected) or "nobody has signed in yet (docs/GOOGLE_CALENDAR.md)")
    assistant.chat_app = PhoneApp.from_env(assistant.store)
    if assistant.chat_app:
        assistant.chat_app.on_language = assistant.choose_language
        assistant.chat_app.start()
        print("Phone app: on. Chats are saved for each person's own login.")
    if assistant.caller:
        print("Calls on the laptop page: on")
    if assistant.phone:
        numbers = [name for name in assistant.people if assistant.phone.of(name)]
        print("Calls to a cell phone:", ", ".join(numbers) or "no usable number yet. Add yours after your name, like BAXI_PHONE_AKSHAY=+919876543210")
    if settings.ai == "sarvam":
        print("Spending limit:", f"₹{settings.chat_rupees:g} a conversation" if settings.chat_rupees else "none for a conversation", "|",
              f"₹{settings.daily_rupees:g} a day" if settings.daily_rupees else "no daily limit")
    print(f"Baxi is ready | AI: {settings.ai} | email: {'REAL' if settings.send_email else 'practice'}")
    host = "0.0.0.0"
    if not settings.key:
        host = "127.0.0.1"
        print("BAXI_KEY is not set, so only this computer can connect. See docs/SETUP_PI.md")
    def quit_now(*_):                          # the window was closed, or the Pi is shutting down: the same as Ctrl+C
        raise KeyboardInterrupt
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), quit_now)
    if settings.ai == "sarvam":
        net.remember("api.sarvam.ai", "chat.sarvamclaw.sarvam.ai")
    try:
        app.run(host=host, port=int(os.environ.get("BAXI_PORT", 5000)), threaded=True)
    finally:                                   # Ctrl+C: everything is already saved, so leave before the drawing and touch threads trip up
        display.stop()
        robot.close()
        print("Baxi stopped.", flush=True)
        os._exit(0)


if __name__ == "__main__":
    main()

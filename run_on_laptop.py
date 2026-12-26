#!/usr/bin/env python3
"""Runs all of Baxi on one computer: no robot or camera needed, and no email is ever sent.

    python run_on_laptop.py                 free practice answers, no credits. Pretends Afreen is at the desk
    python run_on_laptop.py --real          real Sarvam AI with the key in .env. Spends credits, up to --rupees
    python run_on_laptop.py --calendar      also uses real Google Calendars: each person's own (laptop/authorize_google.py)
    python run_on_laptop.py --face          the webcam decides who is there, so Baxi switches person and calendar by itself
    python run_on_laptop.py --activity      also notices what you do on this laptop, as one word: code, write, fun...
    python run_on_laptop.py --person Akshay

To change who is sitting there, type names in this window and press Enter:
    Akshay            Akshay sits down instead
    Afreen Akshay     both are there, so private things are hidden
    someone           a stranger          nobody            the chair is empty
    doing fun 60                          pretend: 60 seconds of one kind (code write read learn meeting fun other)
    day 2030-01-07 09:00                  jump ahead to that day, to see what Baxi does then

Opens http://localhost:8765. Timers are short (a "10 minute" session lasts 2 minutes).
Everything it saves goes in a temporary folder that is deleted when you stop it.
"""
import argparse
import datetime as dt
import logging
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "pi"), str(ROOT / "laptop")]

from baxi.config import LANGUAGES, TRANSLATED, Person, Settings, read_env_file  # noqa: E402
import link  # noqa: E402
from activity import look  # noqa: E402
from baxi.day import KINDS  # noqa: E402
from baxi_server import build, forever, watch_calendar  # noqa: E402
from talk_app import PORT, create_app  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--person", default="Afreen")
p.add_argument("--language", default="en-IN", choices=LANGUAGES + TRANSLATED, metavar="ta-IN", help="any of the 23 languages. The 20 besides English, Hindi and Kannada need --real")
p.add_argument("--real", action="store_true", help="use Sarvam; needs SARVAM_API_KEY in .env")
p.add_argument("--rupees", type=float, default=5, help="with --real: stop after about this many rupees (default 5)")
p.add_argument("--calendar", action="store_true", help="add and read real Google Calendar events")
p.add_argument("--activity", action="store_true", help="notice what kind of thing you do on this laptop (one word, stays on this computer)")
p.add_argument("--face", action="store_true", help="recognise people with the webcam; pictures stay in this program")
p.add_argument("--camera", default="0", help="with --face: webcam number (default 0)")
p.add_argument("--no-browser", action="store_true")
args = p.parse_args()
logging.getLogger("werkzeug").setLevel(logging.WARNING)
read_env_file()

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    settings = Settings(data_dir=Path(folder), key="laptop", session_minutes=2, settle=45, offer_gap=30, offer_wait=45,
                        break_minutes=1, ai="sarvam" if args.real else "practice", daily_rupees=args.rupees)
    people = {"Afreen": Person("Afreen"), "Abhishek": Person("Abhishek", "hi-IN"), "Akshay": Person("Akshay", "kn-IN")}
    extra = args.language in TRANSLATED
    people[args.person] = Person(args.person, "en-IN" if extra else args.language, speaks=args.language if extra else "")
    if args.calendar:
        for name, person in people.items():
            person.calendar_token = link.token_for(name, args.person)
            print(f"  {name}: {'their own Google Calendar' if person.calendar_token else 'no calendar yet'}", flush=True)
    ahead = [0.0]                                          # seconds jumped ahead with "day"
    app, assistant, display, _ = build(settings, people, clock=lambda: time.time() + ahead[0],
                                       now=lambda: dt.datetime.now(settings.tz) + dt.timedelta(seconds=ahead[0]))
    here = [args.person]
    camera = {"at": -1e9, "seen": ([], 0), "jumping": False, "picture": None, "asked": -1e9}      # with --face: what the webcam saw last
    display.asleep = False
    display.start()

    def sit():
        while True:
            if not args.face:
                assistant.seen([n for n in here if n in people], sum(n not in people for n in here))
            elif camera["jumping"]:
                assistant.seen([])
            elif time.monotonic() - camera["at"] < 3:      # camera stopped: never repeat an old face
                assistant.seen(*camera["seen"])
            assistant.tick()
            time.sleep(1)

    def jump(words):
        """Gets up, moves the clock forward, and sits down again on that day."""
        try:
            to = dt.datetime.fromisoformat(" ".join(words)).replace(tzinfo=settings.tz)
        except ValueError:
            return print('Type it like this: day 2030-01-07 09:00', flush=True)
        move = (to - assistant.now()).total_seconds()
        if move <= 0:
            return print("Baxi can only jump forward.", flush=True)
        before, here[:], camera["jumping"] = here[:], [], True
        time.sleep(1.2)
        ahead[0] += move
        assistant.tick()                                   # notices that the chair has been empty since then
        time.sleep(1.2)
        here[:], camera["jumping"] = before, False
        print("Baxi thinks it is", assistant.now().strftime("%A %d %B, %H:%M"), flush=True)

    def pretend(words):
        """Acts as laptop/activity.py would, so the screens can be tried without waiting."""
        kind, seconds = words[0] if words else "", float(words[1]) if len(words) > 1 and words[1].isdigit() else 60
        if kind not in KINDS:
            return print("Kinds:", ", ".join(KINDS), flush=True)
        fake[:] = [kind, time.monotonic() + seconds]
        print(f"Pretending to be busy with: {kind}, for {seconds:g} seconds", flush=True)

    def busy_with():
        if fake and time.monotonic() < fake[1]:
            assistant.activity_seen(fake[0], 0)
        elif args.activity:
            assistant.activity_seen(*look())

    fake = []

    from face_to_pi import Keeper
    keeper = Keeper()                                      # recognise once, then stay with that person

    def watch_faces():
        import face_id
        from face_to_pi import mirror, pictures
        engine, smoother, last = face_id.FaceID(det_width=480), face_id.Smoother(), None
        problem = None
        print("Starting the webcam. Knows:", ", ".join(engine.names), flush=True)
        for frame in pictures(lambda: face_id.open_source(args.camera, (1280, 720)), say=lambda text: print(text, flush=True)):
            try:
                results = smoother.update(engine.identify(frame))
            except Exception as e:                         # one bad picture must not end face recognition
                if str(e) != problem:
                    problem = str(e)
                    print("Skipped a webcam picture:", problem, flush=True)
                continue
            wanted = time.monotonic() - camera["asked"] < 5       # only while the page is open
            seen = keeper.update(results)
            camera.update(seen=seen, picture=mirror(frame) if wanted else None, at=time.monotonic())
            if camera["seen"] != last:
                last = camera["seen"]
                print("Webcam sees:", ", ".join(last[0] + ["someone"] * last[1]) or "nobody", flush=True)

    def picture():
        """The newest webcam picture for the page. Kept in memory only, and never an old one."""
        camera["asked"] = time.monotonic()
        return camera["picture"] if time.monotonic() - camera["at"] < 3 else None

    def switch():
        for typed in sys.stdin:
            names = typed.split()
            if names and names[0].lower() == "day":
                jump(names[1:])
            elif names and names[0].lower() == "doing":
                pretend(names[1:])
            elif names and args.face:
                print("The webcam decides who is here. Start without --face to type names.", flush=True)
            elif names:
                here[:] = [] if names == ["nobody"] else [next((p for p in people if p.lower() == n.lower()), n) for n in names]
                print("Baxi now sees:", ", ".join(here) or "nobody", flush=True)

    threading.Thread(target=sit, daemon=True).start()
    threading.Thread(target=switch, daemon=True).start()
    if args.face:
        threading.Thread(target=watch_faces, daemon=True).start()
    forever("Activity", busy_with, 3)
    if args.calendar:
        forever("Calendar", lambda: watch_calendar(assistant, assistant.now), 20)
    threading.Thread(target=lambda: app.run(host="127.0.0.1", port=5000, threaded=True), daemon=True).start()
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, [f"http://localhost:{PORT}"]).start()
    print(f"{'Baxi with real Sarvam' if args.real else 'Practice Baxi'}: http://localhost:{PORT}  (Ctrl+C to stop)", flush=True)
    try:
        create_app("http://127.0.0.1:5000", "laptop", camera=picture, look_again=lambda: keeper.again()).run(host="127.0.0.1", port=PORT, threaded=True)
    finally:
        assistant.store.db.close()

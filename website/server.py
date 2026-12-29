#!/usr/bin/env python3
"""Baxi's website: anyone can sign in with Google and get a Baxi of their own, in software. It runs the robot's own program.

    python website/server.py                    free practice mode on http://localhost:7870, nothing is stored
    BAXI_AI=sarvam python website/server.py     with real Sarvam. Spends credits

One person's Baxi runs in one place at a time. It is saved every few seconds, and when they leave it is put to sleep in Supabase, locked.
So it doesn't matter that Vercel stops this program whenever nobody is there. See website/README.md.
"""
import io
import json
import logging
import os
import re
import secrets
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "website"), str(ROOT / "pi"), str(ROOT / "laptop"), str(ROOT)]

from flask import Flask, Response, abort, jsonify, redirect, request, send_from_directory  # noqa: E402

from baxi import screens, words  # noqa: E402
from baxi.config import LANGUAGES, TRANSLATED, read_env_file  # noqa: E402
from cloud import Cloud, Lock, PretendCloud, today  # noqa: E402
from google_sign_in import EVENTS, Google  # noqa: E402
from one_baxi import OneBaxi, Purse, number  # noqa: E402

UI, LAPTOP = ROOT / "website" / "ui", ROOT / "laptop" / "ui"
COOKIE, TRIP = "baxi_me", "baxi_trip"                      # who you are; what we remember while you are at Google
DAYS = 30                                                  # a sign-in lasts this long
GUEST_DAYS = 365                                           # renewed whenever the guest returns
SURE = 8                                                   # seconds we may go on without asking whether this Baxi is still ours to run
COLOURS = ("#50b4ff", "#ff78be", "#ffe646", "#b996ff", "#46e1d7", "#ffa840")
PAGES = {"": "home.html", "start": "start.html", "chats": "chats.html", "guide": "guide.html", "privacy": "privacy.html"}
LASTING = {"voice_agents.js", "words.json", "baxi_font.woff2"}
MANNERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "strict-origin-when-cross-origin",
           "Permissions-Policy": "microphone=(self), camera=(self), geolocation=()"}


class Site:
    """Everything the pages share. Tests pass their own cloud, clock or Google."""

    def __init__(self, env, **parts):
        n = lambda name, usual: float(env.get(name, "").strip() or usual)
        self.env, self.ai, self.tz = env, parts.get("ai", "practice"), ZoneInfo("Asia/Kolkata")
        self.cloud, self.lock = parts["cloud"], Lock(parts["secret"])
        self.google = parts.get("google") or Google(env.get("GOOGLE_CLIENT_ID", "").strip(), env.get("GOOGLE_CLIENT_SECRET", "").strip())
        self.person_rupees, self.guest_rupees = n("BAXI_PERSON_RUPEES", 50), n("BAXI_GUEST_RUPEES", 8)
        self.calls = self.ai == "sarvam"
        self.emails_a_day = int(n("BAXI_EMAILS_A_DAY", 10))
        self.calls_a_day, self.calls_everyone = int(n("BAXI_CALLS_A_DAY", 2)), int(n("BAXI_CALLS_EVERYONE", 40))
        self.guests_a_day, self.guests_each = int(n("BAXI_GUESTS_A_DAY", 60)), int(n("BAXI_GUESTS_EACH", 15))
        self.purse = Purse(self.cloud, n("BAXI_SITE_RUPEES", 500))
        self.me = secrets.token_hex(8)                     # this copy of the website
        self.homes, self.doors, self.busy = {}, {}, threading.Lock()
        self.workers = ThreadPoolExecutor(24, thread_name_prefix="work")

    def today(self):
        return today(self.tz)

    # ---------- one Baxi at a time in one place ----------
    def home(self, me, wait=10.0):
        """This person's Baxi, awake and ours to run. None if they have no account, TimeoutError if another copy won't let go."""
        h = self.homes.get(me)
        if h and time.monotonic() - h.sure_at < SURE:
            h.seen_at = time.monotonic()
            return h
        with self.busy:
            door = self.doors.setdefault(me, threading.Lock())
        with door:
            until = time.monotonic() + wait
            while True:
                h = self.homes.get(me)
                if h and time.monotonic() - h.sure_at < SURE:
                    break
                got = self.cloud.take(me, self.me, h.version if h else -1)
                if got.get("gone"):
                    self._drop(me)
                    return None
                if not got.get("wait"):
                    if h and got["version"] != h.version:              # another copy has run it since: ours is old
                        self._drop(me)
                        h = None
                    if not h:
                        profile = self.lock.open(self.cloud.person(me))
                        if not profile:
                            return None
                        h = OneBaxi(me, profile, self.lock.open_robot(got["kept"]), self)
                        h.version = got["version"]
                        self.homes[me] = h
                    h.sure_at = time.monotonic()
                    break
                if time.monotonic() > until:
                    raise TimeoutError
                time.sleep(.5)
            h.seen_at = time.monotonic()
            return h

    def _drop(self, me):
        h = self.homes.pop(me, None)
        if h:
            h.gone = True
            h.close()

    def save(self, h, let_go=False):
        """Saves what changed and says that it's still ours. let_go: puts it to sleep here."""
        with h.saving:
            if self.homes.get(h.me) is not h:
                return
            try:
                kept, look = h.to_keep()
                got = self.cloud.keep(h.me, self.me, kept, let_go)
            except Exception as e:
                print("Saving problem:", type(e).__name__)
                return
            if got.get("lost"):
                self._drop(h.me)                           # someone else runs it now
                return
            h.version, h.saved_as, h.sure_at = got["version"], look, time.monotonic()
            spoken = h.language()
            if spoken != (h.profile.get("language") or "en-IN"):       # "speak in Tamil", said to Baxi, is remembered like a choice on the page
                h.profile["language"] = spoken
                self.cloud.save_person(h.me, self.lock.shut(h.profile), h.guest)
            if let_go:
                self._drop(h.me)
            elif got.get("wanted") and not h.busy:
                self.cloud.keep(h.me, self.me, h.to_keep()[0], True)
                self._drop(h.me)

    def close(self, me):
        h = self.homes.get(me)
        if h:
            self.save(h, let_go=True)

    def beat(self, n):
        """Once a second."""
        for me, h in list(self.homes.items()):
            idle = time.monotonic() - h.seen_at
            try:
                if idle < 20:
                    h.tick(self.workers)
                if idle > 45 and not h.busy:
                    self.workers.submit(self.save, h, True)
                elif n % 3 == 0 and not h.saving.locked():
                    self.workers.submit(self.save, h)
            except Exception as e:                         # one person's problem must not stop the others
                print("Baxi problem:", type(e).__name__)
        if n % 10 == 0 and (self.homes or self.purse.new):
            self.workers.submit(self.purse.tell, self.today().isoformat())

    def everyone_to_sleep(self):
        with ThreadPoolExecutor(16) as many:
            list(many.map(lambda h: self.save(h, True), list(self.homes.values())))
        if self.purse.new:
            self.purse.tell(self.today().isoformat())


def clean(text, most):
    return re.sub(r"[\x00-\x1f\x7f|\[\]{}<>]+", " ", str(text or "")).strip()[:most].strip()


def create_site(site, start=True):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024     # Vercel stops at 4.5 MB anyway
    app.site = site
    pictures = {}

    # ---------- who is asking ----------
    def who():
        """(id, guest) from the cookie, or (None, False)."""
        token = request.cookies.get(COOKIE, "")
        c = site.lock.open(token, GUEST_DAYS * 86400)
        if c and c.get("what") == "guest":
            return c["me"], True
        if c and c.get("what") == "me":
            guest = c.get("guest", False)
            if site.lock.open(token, (1 if guest else DAYS) * 86400):
                return c["me"], guest
        return None, False

    def secure():
        """Online it is always https, even if the header that says so is lost on the way. On your own computer it is http."""
        return request.headers.get("X-Forwarded-Proto") == "https" or request.host.split(":")[0] not in ("localhost", "127.0.0.1")

    def remember(answer, me, guest=False):
        token = site.lock.shut({"what": "guest" if guest else "me", "me": me, "guest": guest})
        answer.set_cookie(COOKIE, token, max_age=(GUEST_DAYS if guest else DAYS) * 86400, httponly=True, secure=secure(), samesite="Lax")
        return answer

    def back():
        """Google sends people here. The address must be one the owner has written down at Google, so a made-up Host gets nowhere."""
        return f"{'https' if secure() else 'http'}://{request.host}/google/back"

    def profile_of(me):
        p = site.lock.open(site.cloud.person(me))
        if not p:
            abort(401)
        return p

    @app.before_request
    def only_our_pages():
        """Other websites open in the same browser must not be able to press Baxi's YES button."""
        if request.method not in ("GET", "HEAD") and request.headers.get("X-Baxi-Page") != "1":
            abort(403)

    @app.after_request
    def manners(answer):
        if request.path in ("/me", "/baxi", "/guest") and answer.status_code == 200 and "Set-Cookie" not in answer.headers:
            c = site.lock.open(request.cookies.get(COOKIE, ""), GUEST_DAYS * 86400)
            if c and c.get("what") == "guest":
                remember(answer, c["me"], guest=True)
        for k, v in MANNERS.items():
            answer.headers.setdefault(k, v)
        if request.path.startswith(("/api/", "/me", "/my/")):
            answer.headers["Cache-Control"] = "no-store"
        return answer

    @app.errorhandler(TimeoutError)
    def elsewhere(_):
        return Response("Baxi is busy in another window. Try again in a moment.", status=503)

    @app.errorhandler(404)
    def lost(_):
        """A wrong address in the browser gets a page with a way back. Everything else gets one line."""
        if request.method != "GET" or request.path.startswith(("/api/", "/ui/", "/my/")) or "text/html" not in request.headers.get("Accept", ""):
            return Response("There is nothing here.", status=404)
        return Response((UI / "lost.html").read_text("utf-8"), status=404, mimetype="text/html")

    @app.errorhandler(500)
    def broken(_):
        return Response("Something went wrong at Baxi's end. Try again in a moment.", status=500)

    # ---------- pages ----------
    @app.get("/")
    @app.get("/<any(start,chats,guide,privacy):page>")
    def page(page=""):
        me, _ = who()
        if page in ("start", "chats") and not me:
            return redirect("/")
        answer = send_from_directory(UI, PAGES[page])
        if not page:                                       # X and WhatsApp show the picture only from a full address
            answer = Response((UI / PAGES[page]).read_text("utf-8").replace('content="/', f'content="{"https" if secure() else "http"}://{escape(request.host)}/'), mimetype="text/html")
        answer.headers["Cache-Control"] = "no-cache"
        return answer

    @app.get("/baxi")
    def baxi():
        """The laptop page itself, with the website's menu on top."""
        me, guest = who()
        if not me:
            return redirect("/")
        p = site.lock.open(site.cloud.person(me))
        if not p:
            return leave(redirect("/"))
        html = (LAPTOP / "index.html").read_text("utf-8")
        extra = (UI / "menu.html").read_text("utf-8").replace("{{settings}}", json.dumps({"guest": guest}))
        return Response(html.replace("<!--note-->", extra).replace("</head>", '<link rel="stylesheet" href="/ui/menu.css?v=3"><link rel="icon" href="/ui/icon.png"></head>'),
                        mimetype="text/html", headers={"Cache-Control": "no-store"})

    @app.get("/ui/<path:name>")
    def ui(name):
        return send_from_directory(UI, name, max_age=3600)

    @app.get("/words.json")
    def every_word():
        page, more = (json.loads((folder / "words.json").read_text("utf-8")) for folder in (LAPTOP, UI))
        return Response(json.dumps({x: {**page.get(x, {}), **more.get(x, {})} for x in {*page, *more}}, ensure_ascii=False), mimetype="application/json", headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/<any('voice_agents.js','baxi_font.woff2'):name>")
    def laptop_ui(name):
        return send_from_directory(LAPTOP, name, max_age=86400)

    @app.get("/health")
    def health():
        return jsonify(ok=True, ai=site.ai, google=bool(site.google))

    @app.get("/preview.png")
    def preview():
        """Baxi's hello on its LCD, for the setup page."""
        name, lang = clean(request.args.get("name"), 24) or "you", request.args.get("lang", "en-IN")
        colour = request.args.get("colour", "")
        if lang not in LANGUAGES + TRANSLATED:
            abort(400)
        key = (name, lang, colour)
        if key not in pictures:
            if len(pictures) > 300:
                pictures.clear()
            screen = {"kind": "greeting", "name": name, "lang": lang} | ({"colour": colour} if colour in COLOURS else {})
            out = io.BytesIO()
            screens.render(screen, "happy", "idle", 1.0, (0.0, 0.0), 0.0).save(out, "PNG")
            pictures[key] = out.getvalue()
        return Response(pictures[key], mimetype="image/png", headers={"Cache-Control": "public, max-age=3600"})

    # ---------- signing in ----------
    @app.get("/sign-in")
    def sign_in():
        return to_google(False)

    @app.get("/connect-calendar")
    def connect_calendar():
        me, guest = who()
        if not me or guest:
            return redirect("/")
        return to_google(True, profile_of(me).get("email", ""))

    def to_google(calendar, email=""):
        if not site.google:
            return redirect("/?problem=google")
        there, kept = site.google.ask(back(), calendar, email)
        answer = redirect(there)
        answer.set_cookie(TRIP, site.lock.shut({"what": "trip", **kept}), max_age=900, httponly=True, secure=secure(), samesite="Lax", path="/google")
        return answer

    @app.get("/google/back")
    def from_google():
        trip = site.lock.open(request.cookies.get(TRIP, ""), 900)
        me, guest = who()
        calendar = bool(trip and trip.get("calendar"))
        no = redirect("/start?problem=calendar" if calendar and me else "/?problem=signin")
        no.delete_cookie(TRIP, path="/google")
        if not trip or trip.get("what") != "trip" or not secrets.compare_digest(request.args.get("state", "").encode(), trip["state"].encode()) or not request.args.get("code"):
            return no
        found = site.google.back(request.args["code"], back(), trip)
        if not found:
            return no
        if calendar:
            if not me or guest or not found["refresh"] or EVENTS not in found["allowed"]:       # they left the calendar box unticked
                return no
            p = profile_of(me)
            p["calendar"] = {"refresh": found["refresh"], "allowed": found["allowed"], "email": found["email"]}
            change(me, p)
            answer = redirect("/start?calendar=on")
        else:
            me = site.lock.name_for("google", found["sub"])
            p = site.lock.open(site.cloud.person(me))
            if not p:
                p = {"name": clean(found["name"], 24) or "Friend", "email": found["email"], "language": "en-IN", "save_chats": True, "nudges": True, "minutes": 10, "ready": True}      # no form first: Profile can wait
                site.cloud.save_person(me, site.lock.shut(p), False)
                site.workers.submit(site.cloud.tidy)
            answer = remember(redirect("/baxi"), me)
        answer.delete_cookie(TRIP, path="/google")
        return answer

    @app.post("/guest")
    def look_around():
        """No sign-in: a returning guest workspace, with a pretend calendar and no calls."""
        me, _ = who()
        if me and site.cloud.person(me):
            return jsonify(go="/baxi")
        address = (request.headers.get("X-Real-Ip") or request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
        day = site.today()
        if not (site.cloud.count(f"guest:{site.lock.name_for('address', address, day)}", day, site.guests_each) and site.cloud.count("guests", day, site.guests_a_day)):
            return Response("A lot of people are trying Baxi today. Please sign in with Google instead.", status=429)
        lang = (request.get_json(silent=True) or {}).get("language")
        me = site.lock.name_for("guest", secrets.token_hex(16))
        p = {"name": "Guest", "guest": True, "ready": True, "language": lang if lang in LANGUAGES + TRANSLATED else "en-IN", "save_chats": True, "nudges": True, "minutes": 10}
        site.cloud.create_guest(me, site.lock.shut(p))
        site.workers.submit(site.cloud.tidy)
        return remember(jsonify(go="/baxi"), me, guest=True)

    def leave(answer):
        answer.delete_cookie(COOKIE)
        return answer

    @app.post("/sign-out")
    def sign_out():
        me, _ = who()
        if me:
            site.close(me)
        return leave(jsonify(go="/"))

    # ---------- their settings ----------
    def change(me, p):
        """Saves the profile. Their Baxi goes to sleep and wakes up knowing it."""
        site.close(me)
        site.cloud.save_person(me, site.lock.shut(p), bool(p.get("guest")))

    @app.route("/me", methods=["GET", "POST", "DELETE"])
    def mine():
        me, guest = who()
        if not me:
            return leave(Response("Please sign in.", status=401)) if request.method != "GET" else jsonify(signed_in=False, google=bool(site.google))
        p = site.lock.open(site.cloud.person(me))
        if not p:
            return leave(jsonify(signed_in=False, google=bool(site.google)))
        if request.method == "DELETE":
            if p.get("calendar"):
                site.google.forget(p["calendar"]["refresh"])
            site._drop(me)
            site.cloud.delete_person(me)
            return leave(jsonify(go="/"))
        if request.method == "POST":
            d = request.get_json(silent=True)
            if not isinstance(d, dict):
                abort(400)
            p = {**p}
            if "name" in d:
                p["name"] = clean(d["name"], 24)
                if len(p["name"]) < 2 or not words.tokens(p["name"]):
                    return Response("Please write a name, with 2 to 24 letters.", status=400)
            for k, most in (("what_i_do", 200), ("working_on", 500), ("about", 1000)):
                if k in d:
                    p[k] = clean(d[k], most)
            if "language" in d:
                if d["language"] not in LANGUAGES + TRANSLATED:
                    abort(400)
                p["language"] = d["language"]
            if "colour" in d:
                p["colour"] = d["colour"] if d["colour"] in COLOURS else ""
            if "minutes" in d:
                p["minutes"] = d["minutes"] if d["minutes"] in (5, 10, 25) else 10
            if "voice" in d:
                p["voice"] = "deep" if d["voice"] == "deep" else ""
            for k in ("nudges", "save_chats", "ready"):
                if k in d:
                    p[k] = d[k] is True
            if "phone" in d and not guest:
                found = number(d["phone"])
                if found is None:
                    return Response("Please write an Indian mobile number, like 98765 43210.", status=400)
                if found and found != p.get("phone") and d.get("phone_is_mine") is not True:
                    return Response("Please tick that this is your own phone.", status=400)
                p["phone"] = found
            if d.get("calendar") is False and p.get("calendar"):
                site.google.forget(p["calendar"]["refresh"])
                del p["calendar"]
            change(me, p)
        return jsonify(signed_in=True, guest=guest, google=bool(site.google), phone_calls=site.calls and not guest, calls_a_day=site.calls_a_day,
                       calendar=(p.get("calendar") or {}).get("email", "") or bool(p.get("calendar")),
                       **{k: p.get(k) for k in ("name", "email", "language", "voice", "colour", "minutes", "nudges", "save_chats", "ready", "phone", "what_i_do", "working_on", "about")})

    # ---------- their chats ----------
    @app.route("/my/chats", methods=["GET", "DELETE"])
    @app.route("/my/chats/<uuid:chat>", methods=["GET", "DELETE"])
    def my_chats(chat=None):
        me, _ = who()
        if not me:
            abort(401)
        if request.method == "DELETE":
            site.cloud.delete_chat(me, chat and str(chat))
            return "", 204
        opened = lambda text: site.lock.open(text) or "…"
        if chat:
            return jsonify([{**line, "body": opened(line["body"])} for line in site.cloud.chat(me, str(chat))])
        return jsonify([{**c, "title": opened(c["title"])} for c in site.cloud.chats(me)])

    # ---------- their Baxi ----------
    def awake():
        me, _ = who()
        h = me and site.home(me)
        if not h:
            abort(401)
        return h

    @app.get("/live")
    def live():
        """Baxi's LCD as it happens: pictures one after another, each with its length in front. Only when something moved."""
        h = awake()

        def pictures_of():
            before, until = None, time.monotonic() + 50
            while time.monotonic() < until and site.homes.get(h.me) is h:
                began = time.monotonic()
                try:
                    frame = h.picture()
                except Exception:                          # it was put to sleep in this very moment
                    return
                raw = frame.tobytes()
                if raw != before:
                    before, out = raw, io.BytesIO()
                    frame.save(out, "PNG", compress_level=1)
                    yield len(out.getvalue()).to_bytes(4, "big") + out.getvalue()
                time.sleep(max(.02, .12 - (time.monotonic() - began)))
        return Response(pictures_of(), mimetype="application/octet-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    @app.route("/page", methods=["POST"])
    @app.route("/api/<path:_>", methods=["GET", "POST"])
    def robot(_=""):
        h = awake()
        with h.lock:
            h.busy += request.method == "POST"             # don't put it to sleep in the middle of an answer
        try:
            answer = h.page.test_client().open(request.full_path if request.query_string else request.path, method=request.method, data=request.get_data(),
                                               headers={k: x for k, x in request.headers if k.lower() not in ("host", "cookie", "content-length")})
            if site.homes.get(h.me) is not h and request.method == "GET":
                return Response(status=204)
            body = answer.data
            if request.path == "/api/status" and answer.status_code == 200:
                phone = h.assistant.phone
                body = json.dumps({**answer.json, "web": {
                    "calendar": bool(h.profile.get("calendar")), "limit": site.guest_rupees if h.guest else site.person_rupees, "number": bool(phone and phone.mine), "waiting": bool(h.assistant.timers or h.assistant.phoned)}})
            return Response(body, status=answer.status_code, headers=[(k, x) for k, x in answer.headers if k.lower() not in ("content-length", "set-cookie")])
        finally:
            with h.lock:
                h.busy -= request.method == "POST"

    def loop():
        n = 0
        while True:
            n += 1
            try:
                site.beat(n)
            except Exception as e:
                print("Clock problem:", type(e).__name__)
            time.sleep(1)
    if start:
        threading.Thread(target=loop, daemon=True, name="clock").start()
    return app


def from_env(env):
    """The website with what the settings say. Without Supabase it works too, but forgets everyone when it stops."""
    ai = env.get("BAXI_AI", "practice").strip().lower()
    if ai not in ("practice", "sarvam"):
        raise SystemExit("BAXI_AI must be 'practice' or 'sarvam'")
    if ai == "sarvam" and not env.get("SARVAM_API_KEY"):
        raise SystemExit("SARVAM_API_KEY is missing")
    url, public, key = (env.get(n, "").strip() for n in ("BAXI_WEB_SUPABASE_URL", "BAXI_WEB_SUPABASE_KEY", "BAXI_WEB_KEY"))
    if url and public and key:
        cloud = Cloud(url, public, key)
    elif env.get("VERCEL"):
        raise SystemExit("The website needs BAXI_WEB_SUPABASE_URL, BAXI_WEB_SUPABASE_KEY and BAXI_WEB_KEY. See website/README.md")
    else:
        print("No Supabase settings: everyone is forgotten when this stops")
        cloud = PretendCloud()
    secret = env.get("BAXI_WEB_SECRET", "").strip() or ("" if env.get("VERCEL") else secrets.token_hex(32))
    return Site(env, cloud=cloud, secret=secret, ai=ai)


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    read_env_file()
    site = from_env(os.environ)
    app, port = create_site(site), int(os.environ.get("PORT", 7870))

    def stop(*_):                                          # Vercel is about to stop this copy: put every Baxi to sleep first
        site.everyone_to_sleep()
        os._exit(0)
    for name in ("SIGTERM", "SIGINT"):
        signal.signal(getattr(signal, name), stop)
    print(f"Baxi's website on port {port} | AI: {site.ai} | Google: {'on' if site.google else 'not set up'} | at most ₹{site.person_rupees:g} a person and ₹{site.purse.limit:g} together a day", flush=True)
    from waitress import serve
    serve(app, host="0.0.0.0", port=port, threads=128, channel_timeout=130, send_bytes=1,
          clear_untrusted_proxy_headers=False)     # Vercel's headers say who is asking, for the guest limit. Nothing else can reach this port there


if __name__ == "__main__":
    main()

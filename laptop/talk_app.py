#!/usr/bin/env python3
"""The laptop page: Baxi's microphone, speaker and a live copy of its screen.

It only passes things along; listening, thinking and speaking all happen through the Pi.
Browsers allow the microphone only on localhost, which is why this runs on the laptop.

    python talk_app.py                 opens http://localhost:8765
    python talk_app.py --face          also recognises who is there with the webcam: the one command to run on the laptop
    python talk_app.py --wait          opens its own window each time Baxi sees someone it knows
"""
import argparse
import logging
import os
import subprocess
import threading
import time
import webbrowser

import requests
from flask import Flask, Response, abort, request, send_from_directory

import link

PORT = 8765
PASS = ("X-Transcript", "X-Reply", "X-Emotion", "X-Language", "Content-Type")
GET = {"events", "status", "screen.png", "report", "voice"}
POST = {"call", "phone", "talk", "text", "notice", "contact", "state", "close", "new_chat", "mic", "language"}
URL = f"http://localhost:{PORT}"
BROWSERS = [os.path.expandvars(p) for p in (
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%LocalAppData%\Google\Chrome\Application\chrome.exe")]


def create_app(pi, key, send=link.send, camera=None, look_again=None, hosts=(f"localhost:{PORT}", f"127.0.0.1:{PORT}")):
    """camera() gives the newest webcam picture, or None. It is shown on this laptop only: never passed on, never saved.
    look_again() makes the webcam recognise who is there afresh. hosts: addresses the page may be opened at; None for public_demo.py."""
    app = Flask(__name__, static_folder=None)
    app.page, app.kept = None, None            # the page that may speak, and an answer another page was about to take
    app.last_used = 0.0                        # when the page last asked for something
    app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024

    @app.before_request
    def only_this_page():
        """Other websites open in your browser must not be able to press Baxi's YES button."""
        if hosts is not None and request.host not in hosts:
            abort(403)
        if request.method == "POST" and request.headers.get("X-Baxi-Page") != "1":
            abort(403)

    @app.get("/")
    def index():
        return send_from_directory(link.HERE / "ui", "index.html")

    @app.get("/voice_agents.js")
    def voice_agents():                        # Sarvam's own page program for calls, copied here so nothing loads from elsewhere
        return send_from_directory(link.HERE / "ui", "voice_agents.js")

    @app.get("/words.json")
    def words():                               # the page's own words in 22 languages: translate_screens.py
        return send_from_directory(link.HERE / "ui", "words.json")

    @app.get("/baxi_font.woff2")
    def font():                                # Shantell Sans, open licence beside it. Copied here for the same reason
        return send_from_directory(link.HERE / "ui", "baxi_font.woff2", mimetype="font/woff2")

    @app.post("/page")
    def newest_page():
        """The newest page is the only one that speaks, so two open pages can't talk over each other. Old answers are dropped."""
        app.page, app.kept = request.get_data(as_text=True)[:40], None
        try:
            send("POST", f"{pi}/state", data=b"page", timeout=5, headers={"X-Baxi-Key": key, "Content-Type": "text/plain"})
        except requests.RequestException:
            pass
        return Response(status=204)

    @app.get("/camera.jpg")
    def webcam():
        picture = camera() if camera else None
        if not picture:
            return Response(status=204)
        return Response(picture, mimetype="image/jpeg", headers={"Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"})

    @app.post("/camera/again")
    def change_face():
        if look_again:
            look_again()
        return Response(status=204)

    @app.route("/api/<path:path>", methods=["GET", "POST"])
    def forward(path):
        app.last_used = time.monotonic()
        first = path.split("/")[0]
        if first not in (GET if request.method == "GET" else POST) or ".." in path:
            abort(404)
        page = request.args.get("page")
        if path == "events" and page and page != app.page:
            return Response("Baxi is open in another window", status=409)
        if path == "events" and app.kept:
            kept, app.kept = app.kept, None
            return kept
        try:
            wait = "?wait=8" if path == "events" and request.args.get("wait") else ""
            r = send(request.method, f"{pi}/{path}{wait}", data=request.get_data() or None, timeout=120,
                     headers={"X-Baxi-Key": key, "Content-Type": request.content_type or "text/plain",
                              "X-File-Name": request.headers.get("X-File-Name", "")})
        except requests.RequestException:
            return Response("Can't reach Baxi", status=502)
        answer = Response(r.content, status=r.status_code,
                          headers={**{h: r.headers[h] for h in PASS if h in r.headers}, "Cache-Control": "no-store"})
        if path == "events" and page and page != app.page:     # a newer page opened while this one was waiting: the answer is for that one
            app.kept = answer if r.status_code == 200 else None
            return Response("Baxi is open in another window", status=409)
        return answer

    return app


def open_window():
    """The page in a window of its own, allowed to play Baxi's voice without a click first."""
    browser = next((b for b in BROWSERS if os.path.exists(b)), None)
    if not browser:
        return webbrowser.open(URL)
    folder = os.path.join(os.environ.get("LOCALAPPDATA", str(link.HERE)), "Baxi-window")
    subprocess.Popen([browser, f"--app={URL}", "--window-size=1240,900", "--no-first-run", f"--user-data-dir={folder}",
                      "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling",
                      "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"])


def open_when_seen(app, pi, key, get=lambda url, **how: link.send("GET", url, **how), opened=open_window, pause=time.sleep, rounds=None):
    """Opens the window when someone Baxi knows sits down, unless it's already open."""
    before = None
    while rounds is None or rounds > 0:
        rounds = rounds and rounds - 1
        try:
            person = get(f"{pi}/status", headers={"X-Baxi-Key": key}, timeout=4).json().get("person")
        except (requests.RequestException, ValueError):
            person = None
        if person and person != before and time.monotonic() - app.last_used > 8:
            opened()
        before = person
        pause(2)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pi", help="Baxi's address (default http://baxi.local:5000)")
    p.add_argument("--face", action="store_true", help="recognise people with the webcam. Only names go to the Pi")
    p.add_argument("--camera", default="0", help="with --face: webcam number (default 0)")
    p.add_argument("--no-browser", action="store_true", help="don't open the page")
    p.add_argument("--wait", action="store_true", help="open it when Baxi sees someone it knows")
    args = p.parse_args()
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    address = link.pi_address(args.pi)
    print(f"Baxi page: http://localhost:{PORT}  ->  {address}   (Ctrl+C to stop)")
    if not link.key():
        print("There is no laptop\\key.txt yet, so the Pi will refuse this laptop. See docs\\SETUP_PI.md")
    eyes = None
    if args.face:
        from face_to_pi import Eyes, Reporter
        reporter = Reporter(address, link.key())
        eyes = Eyes(reporter, args.camera)
        threading.Thread(target=reporter.run, daemon=True).start()
        threading.Thread(target=eyes.run, daemon=True).start()
    app = create_app(address, link.key(), camera=eyes and eyes.picture, look_again=eyes and eyes.again)
    if args.wait:
        threading.Thread(target=open_when_seen, args=(app, address, link.key()), daemon=True).start()
    elif not args.no_browser:
        threading.Timer(1, open_window).start()        # its own window, so Baxi can speak without a click first
    app.run(host="127.0.0.1", port=PORT, threaded=True)

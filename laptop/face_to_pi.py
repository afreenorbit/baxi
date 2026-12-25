#!/usr/bin/env python3
"""Face recognition on the laptop, because the Pi's camera isn't working.

It looks through the laptop webcam and tells the Pi only WHO is there (names and a count of
unknown faces). No pictures leave the laptop, except a notice you choose to send.

    python face_to_pi.py                      uses http://baxi.local:5000
    python face_to_pi.py --pi http://10.0.0.5:5000 --camera 1

In the window:  n = photograph a notice (then y to send it, any other key to drop it),  q = quit.
"""
import argparse
import sys
import threading
import time

import cv2
import numpy as np
import requests

import face_id
import link


def who(results):
    """What Baxi is told about a picture: names, and how many faces it doesn't know."""
    names = [r["name"] for r in results if r["name"] != face_id.UNKNOWN]
    return names, len(results) - len(names)


class Keeper:
    """Recognises someone once, then stays with them until `again` is called ("Change face" on the page), so a name can't flicker.

    An empty chair is still noticed, and so is a second face that stays: private things are hidden and a yes doesn't count."""
    SURE, STAYS = 3, 2.0                    # looks in a row before keeping someone; seconds before a second face counts

    def __init__(self):
        self.again()

    def again(self):
        self.name, self.looks, self.guess, self.crowd_since = None, 0, None, None

    def update(self, results, now=None):
        """Corrects the names in `results` for the picture, and returns what Baxi is told."""
        now = time.monotonic() if now is None else now
        if not self.name:
            names, unknown = who(results)
            alone = names[0] if len(names) == 1 and not unknown else None
            self.looks = self.looks + 1 if alone and alone == self.guess else 1 if alone else 0
            self.guess = alone
            if self.looks >= self.SURE:
                self.name = alone
            return names, unknown
        if len(results) < 2:
            self.crowd_since = None
        elif self.crowd_since is None:
            self.crowd_since = now
        if not results:
            return [], 0
        nearest = max(results, key=lambda r: (r["name"] == self.name, r["box"][2] * r["box"][3]))
        for r in results:
            r["name"] = self.name if r is nearest else face_id.UNKNOWN if r["name"] == self.name else r["name"]
        if self.crowd_since is not None and now - self.crowd_since >= self.STAYS:
            return who(results)
        return [self.name], 0


FROZEN = 4.0                                    # seconds of exactly the same picture: not a live camera


def pictures(open_camera, say=print, pause=time.sleep, tries=None, clock=time.monotonic):
    """Webcam pictures for ever. If the camera fails, stops, or another app has it, says so and opens it again.

    While another app has the webcam, Windows can hand out one black picture for ever, so a frozen picture counts as a failure too."""
    told = None
    while tries is None or tries > 0:
        tries = tries and tries - 1
        source, why = None, "another app may be using it"
        try:
            source, missed, before, changed = open_camera(), 0, None, clock()
            while missed < 2 and clock() - changed < FROZEN:
                frame = source.read(timeout=4)
                missed = missed + 1 if frame is None else 0
                if frame is None:
                    changed = clock()           # `missed` counts these
                    continue
                now = frame[::8, ::8].copy()    # a live camera always has a little noise
                if before is None or not np.array_equal(now, before):
                    changed = clock()
                    if told and before is not None:
                        say("Webcam is back.")
                        told = None
                before = now
                yield frame
            why = source.error or why
        except Exception as e:                  # GeneratorExit is not an Exception, so stopping still works
            why = str(e) or type(e).__name__
        finally:
            if source:
                source.close()
        if why != told:
            say(f"No picture from the webcam ({why}). Close other apps or tabs that use the camera. Trying again...")
            told = why
        pause(3)


def mirror(frame, width=640):
    """The webcam picture as a JPEG for the laptop page: like a mirror, with nothing drawn on your face. The page says who Baxi sees."""
    view = cv2.flip(cv2.resize(frame, (width, round(frame.shape[0] * width / frame.shape[1]))), 1)
    if frame.mean() < 25 and frame.std() < 6:
        cv2.putText(view, "No light. Is the camera covered?", (60, view.shape[0] // 2), cv2.FONT_HERSHEY_SIMPLEX, .9, (255, 255, 255), 2, cv2.LINE_AA)
    return cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()


class Eyes:
    """The webcam for the laptop page: tells the Pi who is there, and shows you a plain picture of yourself."""

    def __init__(self, reporter, camera="0", say=lambda text: print(text, flush=True)):
        self.reporter, self.camera, self.say = reporter, camera, say
        self.keeper, self.newest, self.at, self.asked = Keeper(), None, -1e9, -1e9
        self.seen, self.seen_at = ([], 0), -1e9

    def run(self):
        engine, smoother, last = face_id.FaceID(det_width=480), face_id.Smoother(), None
        self.say("Starting the webcam. Knows: " + ", ".join(engine.names))
        for frame in pictures(lambda: face_id.open_source(self.camera, (1280, 720)), say=self.say):
            last = self.look(frame, smoother.update(engine.identify(frame)), last)

    BLINK = 2.0                             # a face can be missed for a moment, when you look down or lean out of the picture

    def look(self, frame, results, last=None, now=None):
        now = time.monotonic() if now is None else now
        names, unknown = self.keeper.update(results)
        if names or unknown:
            self.seen, self.seen_at = (names, unknown), now
        elif now - self.seen_at < self.BLINK:
            names, unknown = self.seen
        self.reporter.latest, self.reporter.latest_at = {"names": names, "unknown": unknown}, time.monotonic()
        self.newest = mirror(frame) if time.monotonic() - self.asked < 5 else None      # only while the page is open
        self.at = time.monotonic()
        if (names, unknown) != last:
            self.say("Webcam sees: " + (", ".join(names + ["someone"] * unknown) or "nobody"))
        return names, unknown

    def picture(self):
        """The newest picture, kept in memory only, and never an old one."""
        self.asked = time.monotonic()
        return self.newest if time.monotonic() - self.at < 3 else None

    def again(self):
        self.keeper.again()


class Reporter:
    """Sends the newest result once a second without slowing the video down."""

    def __init__(self, pi, key, post=lambda url, **how: link.send("POST", url, **how), every=0.8):
        self.pi, self.headers, self.post, self.every = pi, {"X-Baxi-Key": key}, post, every
        self.latest, self.latest_at, self.message = None, 0.0, "connecting to Baxi..."
        self.running = True

    def update(self, results):
        names, unknown = who(results)
        self.latest, self.latest_at = {"names": names, "unknown": unknown}, time.monotonic()

    def send_once(self):
        if self.latest is None or time.monotonic() - self.latest_at > 3:
            return                          # camera stopped: never repeat an old face
        try:
            r = self.post(self.pi + "/seen", json=self.latest, headers=self.headers, timeout=4)
            if r.status_code == 401:
                self.message = "wrong key: check laptop/key.txt"
            else:
                r.raise_for_status()
                self.message = f"Baxi sees: {r.json().get('person') or 'nobody yet'}"
        except requests.RequestException:
            self.message = "can't reach Baxi"

    def run(self):
        while self.running:
            self.send_once()
            time.sleep(self.every)

    def send_notice(self, frame):
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
        try:
            r = self.post(self.pi + "/notice", data=jpg.tobytes(), timeout=30,
                          headers={**self.headers, "Content-Type": "image/jpeg"})
            print("Notice sent to Baxi" if r.ok else f"Baxi refused the photo ({r.status_code})", flush=True)
        except requests.RequestException:
            print("Can't reach Baxi, so the photo was not sent", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pi", help="Baxi's address (default http://baxi.local:5000)")
    p.add_argument("--camera", default="0", help="webcam number (default 0)")
    p.add_argument("--threshold", type=float, help="similarity needed to name a face (higher = stricter)")
    p.add_argument("--no-window", action="store_true")
    args = p.parse_args()
    try:
        engine = face_id.FaceID(det_width=480, sim_threshold=args.threshold)
    except (FileNotFoundError, RuntimeError) as e:
        sys.exit(str(e))
    reporter = Reporter(link.pi_address(args.pi), link.key())
    threading.Thread(target=reporter.run, daemon=True).start()
    smoother = face_id.Smoother()
    print("Knows:", ", ".join(engine.names), "| sending names to", reporter.pi, flush=True)
    try:
        for frame in pictures(lambda: face_id.open_source(args.camera, (1280, 720)), say=lambda text: print(text, flush=True)):
            results = smoother.update(engine.identify(frame))
            reporter.update(results)
            if args.no_window:
                continue
            view = frame.copy()
            for i, text in enumerate((reporter.message, "n = photograph a notice   q = quit")):
                for colour, thick in (((0, 0, 0), 4), ((255, 255, 0), 2)):
                    cv2.putText(view, text, (10, 28 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, .7, colour, thick, cv2.LINE_AA)
            cv2.imshow("Baxi's eyes", view)
            pressed = cv2.waitKey(1) & 0xFF
            if pressed in (ord("q"), 27):
                break
            if pressed == ord("n"):
                photo = frame.copy()
                cv2.imshow("Send this to Baxi?  y = yes, any other key = no", photo)
                if cv2.waitKey(0) & 0xFF == ord("y"):
                    threading.Thread(target=reporter.send_notice, args=(photo,), daemon=True).start()
                cv2.destroyWindow("Send this to Baxi?  y = yes, any other key = no")
    except KeyboardInterrupt:
        pass
    finally:
        reporter.running = False
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

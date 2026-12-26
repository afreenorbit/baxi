"""Sends each person's own chats to their phone app, through Supabase. Off until the four BAXI_APP_ settings are filled in.

Every message waits in Baxi's database until Supabase says it has it, so nothing is lost when the internet drops.
The robot's login can add chats and read what people wrote in their profile. It can't read chats back.
"""
import base64
import json
import os
import re
import threading
import time
import uuid

import httpx

from . import words

NAMES = ("BAXI_APP_URL", "BAXI_APP_KEY", "BAXI_APP_EMAIL", "BAXI_APP_PASSWORD")
HELD = 4                       # what Baxi said before they first answered: the hello belongs to the chat
PROFILES_EVERY = 120           # seconds
SMALL = {"hello", "hi", "hey", "baxi", "good", "morning", "afternoon", "evening", "night", "yes", "no", "ok", "okay", "yeah", "stop", "thanks",
         "नमस्ते", "हेलो", "हैलो", "बक्सी", "हाँ", "नहीं", "ನಮಸ್ತೆ", "ಹಲೋ", "ಬಾಕ್ಸಿ", "ಹೌದು", "ಇಲ್ಲ"}


def checklist(heading, tasks):
    """The "don't carry it into 2027" list as one chat message. Plain words, so every version of the phone app can show it."""
    return "\n".join([f"📋 {heading} ({sum(t['status'] != 'open' for t in tasks)}/{len(tasks)})", *(f"{'⬜' if t['status'] == 'open' else '✅'} {t['title']}" for t in tasks)])


def letter(to, draft):
    """An email draft as one chat message. The phone app and the website show it with Copy and "Open in my email app"."""
    one = lambda x: " ".join(str(x).split())
    end = [f"📮 {draft['found_to']}"] if draft.get("found_to") else []
    end += [f"🔗 {s['url']} {one(s['title'])}" for s in draft.get("sources") or []]
    return f"✉ {one(to)}\n{one(draft['subject'])}\n\n{draft['body'].strip()}" + ("\n\n" + "\n".join(end) if end else "")


def is_master_key(key):
    """A key that opens everything must never be used here."""
    if key.startswith("sb_secret_"):
        return True
    try:
        part = key.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))).get("role") == "service_role"
    except (IndexError, ValueError, AttributeError):
        return False


def title_of(text):
    """(title, good enough to keep). Fixed rules, so it costs nothing."""
    if words.wants_viva(text):
        return "Viva", True
    first = re.split(r"(?<=[.!?।])\s+", text.strip())
    first = next((x for x in first if len([w for w in words.tokens(x) if w not in SMALL]) >= 2), "")
    if not first:
        return "Hello Baxi", False
    first = re.sub(r"^((hey|hi|hello|ok|okay)[\s,]+)?(baxi\b[\s,.!]*)?", "", first, flags=re.I).strip(" .,!?।") or first
    if len(first) > 48:
        first = first[:48].rsplit(" ", 1)[0].rstrip(" ,.") + "…"
    return first[:1].upper() + first[1:], True


class PhoneApp:
    def __init__(self, store, url, key, email, password, http=None, clock=time.time):
        self.store, self.key, self.email, self.password = store, key, email, password
        self.url = re.sub(r"(/rest/v1)?/*$", "", url)
        self.http = http or httpx.Client(timeout=15)
        self.clock = clock
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.chats = {}                        # person -> the chat going on: id, title, kept, started, held
        self.profiles = {}                     # person -> what they wrote about themselves in the app
        self.token, self.token_until, self.read_at = "", 0, -1e9
        self.last_at, self.problem = 0.0, ""
        self.chosen, self.on_language = {}, lambda person, lang: None      # the language picked in the app, and who wants to know when it changes

    @classmethod
    def from_env(cls, store, env=None):
        """None until all four are filled in."""
        env = os.environ if env is None else env
        url, key, email, password = values = [env.get(n, "").strip() for n in NAMES]
        if not all(values):
            return None
        if is_master_key(key):
            print("Phone app: off. BAXI_APP_KEY is a secret key, which opens everything. Use the publishable key.")
            return None
        if not re.match(r"https://|http://(127\.0\.0\.1|localhost)[:/]", url):
            print("Phone app: off. BAXI_APP_URL must start with https://")
            return None
        return cls(store, url, key, email, password)

    # ---- called while they talk: quick, and never touches the internet ----
    def said(self, person, role, text):
        """role: you | baxi. The caller has checked that this person is here alone."""
        text = (text or "").strip()
        with self.lock:
            if not text or self.profiles.get(person, {}).get("save_chats") is False:
                return
            at = self.last_at = max(self.clock(), self.last_at + .001)          # two lines never share a moment, so they stay in order
            chat = self.chats.setdefault(person, {"id": str(uuid.uuid4()), "title": "Hello Baxi", "kept": False, "started": False, "held": []})
            if not chat["started"] and role == "baxi":
                chat["held"] = [*chat["held"], (role, text, at)][-HELD:]
                return
            if role == "you" and not chat["kept"]:
                chat["title"], chat["kept"] = title_of(text)
            for who, words_said, when in [*chat["held"], (role, text, at)]:
                self.store.queue_for_app({
                    "p_person": person, "p_session": chat["id"], "p_title": chat["title"], "p_first": not chat["started"],
                    "p_id": str(uuid.uuid4()), "p_role": who, "p_body": words_said[:8000],
                    "p_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(when)) + f".{int(when % 1 * 1e6):06d}Z"})
                chat["started"] = True
            chat["held"] = []
        self.wake.set()

    def end(self, person):
        """They left, or pressed New chat."""
        with self.lock:
            self.chats.pop(person, None)

    def about(self, person):
        """What they wrote about themselves, as one line for the AI, or nothing."""
        p = self.profiles.get(person)
        if not p:
            return ""
        parts = [f"{label}: {' '.join(str(p[k]).split())[:300]}" for k, label in (
            ("name", "they like to be called"), ("age", "age"), ("what_i_do", "what they do"), ("working_on", "working on"), ("about", "about them"))
            if p.get(k) and not (k == "name" and p[k] == person)]
        return f" They wrote this about themselves in Baxi's app ({'; '.join(parts)}). Use it only where it fits; don't recite it." if parts else ""

    # ---- the internet side, on its own thread ----
    def _trouble(self, words_said):
        if words_said != self.problem:         # said once, not every few seconds
            print("Phone app:", words_said)
        self.problem = words_said

    def _sign_in(self):
        r = self.http.post(f"{self.url}/auth/v1/token", params={"grant_type": "password"}, headers={"apikey": self.key},
                           json={"email": self.email, "password": self.password})
        if r.status_code in (400, 401, 403, 422):
            self._trouble("Supabase refused the robot's email, password or key. Check the BAXI_APP_ settings.")
            return 300
        r.raise_for_status()
        d = r.json()
        self.token, self.token_until = d["access_token"], time.monotonic() + max(60, d.get("expires_in", 3600) - 300)
        return 0

    def _ask(self, name, body):
        """(answer, 0) or (None, seconds to wait before trying again). An answer of False means it will never be accepted."""
        for _ in range(2):
            if not self.token or time.monotonic() > self.token_until:
                wait = self._sign_in()
                if wait:
                    return None, wait
            r = self.http.post(f"{self.url}/rest/v1/rpc/{name}", json=body, headers={"apikey": self.key, "Authorization": f"Bearer {self.token}"})
            if r.status_code != 401:
                break
            self.token = ""
        if r.status_code in (401, 403):
            self._trouble("this login isn't the robot. Run people.sql in Supabase.")
            return None, 120
        if r.status_code == 404:
            self._trouble("the tables aren't there yet. Run setup.sql in Supabase.")
            return None, 120
        if r.status_code in (400, 409, 413, 422):
            return False, 0
        r.raise_for_status()
        return r.json(), 0

    def step(self):
        """Sends everything waiting. Returns how many seconds to rest."""
        try:
            if time.monotonic() - self.read_at > PROFILES_EVERY:
                found, wait = self._ask("baxi_profiles", {})
                if wait:
                    return wait
                self.profiles, self.read_at = {p["baxi_name"]: p for p in found or []}, time.monotonic()
                for person, p in self.profiles.items():
                    lang = p.get("language")               # only a new choice counts, so one made at the desk isn't undone
                    if lang and lang != self.chosen.get(person):
                        self.chosen[person] = lang
                        self.on_language(person, lang)
            while row := self.store.next_for_app():
                body = json.loads(row["body"])
                answer, wait = self._ask("baxi_save", body)
                if wait:
                    return wait
                self.store.sent_to_app(row["id"])
                if answer != "saved":
                    self._not_kept(answer, body)
            if self.problem:
                print("Phone app: working again.")
                self.problem = ""
            return 30
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            self._trouble(f"can't reach Supabase, so chats wait here until it's back ({type(e).__name__}).")
            return 15

    def _not_kept(self, answer, body):
        person = body["p_person"]
        with self.lock:                        # deleted on the phone, or saving is off: what comes next is a new chat
            if self.chats.get(person, {}).get("id") == body["p_session"]:
                self.chats.pop(person)
            if answer == "off":
                self.profiles.setdefault(person, {})["save_chats"] = False
        if answer == "nobody":
            print(f"Phone app: {person} has no login yet, so this wasn't saved. See people.sql.")
        elif answer is False:
            print("Phone app: Supabase couldn't take one message, so it was skipped.")

    def start(self):
        def loop():
            while True:
                try:
                    rest = self.step()
                except Exception as e:         # one problem must not stop it
                    print("Phone app problem:", type(e).__name__)
                    rest = 30
                self.wake.wait(rest)
                self.wake.clear()
                if self.problem:
                    time.sleep(min(rest, 15))  # don't hurry when Supabase is in trouble, even if they keep talking
        threading.Thread(target=loop, daemon=True, name="phone app").start()

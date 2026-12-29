"""Where the website keeps things between visits: Supabase, through the functions in setup.sql. Everything personal is locked before it leaves."""
import base64
import datetime as dt
import hashlib
import json
import pickle
import threading
import time
import uuid
import zlib

import httpx
from cryptography.fernet import Fernet, InvalidToken

HOLD = 20                                                  # seconds one copy of the website may run a Baxi before it must say so again. Also in setup.sql


class Lock:
    """Locks and unlocks with BAXI_WEB_SECRET. What someone else changed can't be opened, so what it opens is always ours."""

    def __init__(self, secret):
        if len(secret) < 32:
            raise SystemExit("BAXI_WEB_SECRET is missing or too short. See website/README.md")
        self.secret = secret.encode()
        self.box = Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"baxi website:" + self.secret).digest()))

    def shut(self, data):
        return self.box.encrypt(json.dumps(data, ensure_ascii=False).encode()).decode()

    def open(self, text, most_seconds=None):
        """What was locked, or None if it's too old or not ours."""
        try:
            return json.loads(self.box.decrypt(text.encode(), ttl=most_seconds))
        except (InvalidToken, ValueError, AttributeError):
            return None

    def shut_robot(self, state):
        return self.box.encrypt(zlib.compress(pickle.dumps(state, protocol=5), 6)).decode()

    def open_robot(self, text):
        """A saved Baxi, or None. Unpickling is safe here only because the lock proves that we wrote it."""
        try:
            return pickle.loads(zlib.decompress(self.box.decrypt(text.encode()))) if text else None
        except Exception as e:                             # from an older version of the program: start with the tasks we can read, or none
            print("A saved Baxi couldn't be opened:", type(e).__name__)
            return None

    def name_for(self, *parts):
        """The same id for the same person every time, which says nothing about them."""
        return str(uuid.UUID(bytes=hashlib.blake2b("|".join(map(str, parts)).encode(), key=hashlib.sha256(self.secret).digest(), digest_size=16).digest(), version=4))


class Cloud:
    def __init__(self, url, public_key, web_key, http=None):
        self.url, self.web_key = url.rstrip("/"), web_key
        self.http = http or httpx.Client(timeout=15, limits=httpx.Limits(max_connections=40, max_keepalive_connections=20))
        self.headers = {"apikey": public_key}

    def _ask(self, name, **p):
        for again in (True, False):
            try:
                r = self.http.post(f"{self.url}/rest/v1/rpc/web_{name}", json={"p_key": self.web_key, **{f"p_{k}": v for k, v in p.items()}}, headers=self.headers)
                r.raise_for_status()
                return r.json() if r.content else None
            except httpx.TransportError:                   # a sleeping connection was closed. Every one of these may be asked twice, except counting
                if not again or name in ("count", "spend"):
                    raise
                time.sleep(.2)

    def person(self, me): return self._ask("person", id=me)
    def save_person(self, me, profile, guest): self._ask("person_save", id=me, profile=profile, guest=guest)
    def create_guest(self, me, profile): self._ask("guest_create", id=me, profile=profile)
    def delete_person(self, me): self._ask("person_delete", id=me)
    def tidy(self): self._ask("tidy")
    def take(self, me, holder, version): return self._ask("take", id=me, holder=holder, version=version)
    def keep(self, me, holder, kept, let_go): return self._ask("keep", id=me, holder=holder, kept=kept, let_go=let_go)
    def say(self, **line): return self._ask("say", **line)
    def chats(self, me): return self._ask("chats", id=me)
    def chat(self, me, chat): return self._ask("chat", id=me, chat=chat)
    def delete_chat(self, me, chat=None): self._ask("chat_delete", id=me, chat=chat)
    def count(self, what, day, most): return self._ask("count", what=what, day=str(day), most=most)
    def counted(self, what, day): return self._ask("counted", what=what, day=str(day))
    def spend(self, day, rupees): return float(self._ask("spend", day=str(day), rupees=round(rupees, 4)))


class PretendCloud:
    """The same, in memory: for the tests, and for trying the website on your own computer without Supabase."""

    def __init__(self, clock=time.time):
        self.clock, self.lock = clock, threading.RLock()
        self.people, self.robots, self.talks, self.lines, self.counts, self.spent = {}, {}, {}, {}, {}, {}

    def person(self, me):
        return self.people.get(me, (None,))[0]

    def save_person(self, me, profile, guest):
        with self.lock:
            self.people[me] = (profile, guest)
            self.robots.setdefault(me, {"version": 0, "kept": None, "holder": None, "until": 0, "wanted": None})

    def create_guest(self, me, profile):
        self.save_person(me, profile, True)

    def delete_person(self, me):
        with self.lock:
            self.people.pop(me, None), self.robots.pop(me, None)
            self.delete_chat(me)

    def tidy(self):
        pass

    def take(self, me, holder, version):
        with self.lock:
            r = self.robots.get(me)
            if not r:
                return {"gone": True}
            if r["holder"] not in (None, holder) and r["until"] > self.clock():
                r["wanted"] = holder
                return {"wait": True}
            r.update(holder=holder, until=self.clock() + HOLD, wanted=None)
            return {"version": r["version"], "kept": None if r["version"] == version else r["kept"]}

    def keep(self, me, holder, kept, let_go):
        with self.lock:
            r = self.robots.get(me)
            if not r or r["holder"] != holder:
                return {"lost": True}
            if kept is not None:
                r["kept"], r["version"] = kept, r["version"] + 1
            r["until"] = 0 if let_go else self.clock() + HOLD
            if let_go:
                r["holder"] = None
            return {"version": r["version"], "wanted": r["wanted"] not in (None, holder)}

    def say(self, id, chat, title, first, line, role, body, at):
        with self.lock:
            if first:
                self.talks.setdefault(chat, {"id": chat, "person": id, "title": title, "last_at": at})
            c = self.talks.get(chat)
            if not c or c["person"] != id:
                return "gone"
            c.update(title=title, last_at=at)
            self.lines.setdefault(chat, []).append({"role": role, "body": body, "said_at": at})
            return "saved"

    def chats(self, me):
        return sorted(({k: c[k] for k in ("id", "title", "last_at")} for c in self.talks.values() if c["person"] == me), key=lambda c: c["last_at"], reverse=True)

    def chat(self, me, chat):
        return list(self.lines.get(chat, [])) if self.talks.get(chat, {}).get("person") == me else []

    def delete_chat(self, me, chat=None):
        for one in [c["id"] for c in self.talks.values() if c["person"] == me and chat in (None, c["id"])]:
            self.talks.pop(one), self.lines.pop(one, None)

    def count(self, what, day, most):
        with self.lock:
            n = self.counts.get((what, str(day)), 0)
            if n < most:
                self.counts[(what, str(day))] = n + 1
            return n < most

    def counted(self, what, day):
        return self.counts.get((what, str(day)), 0)

    def spend(self, day, rupees):
        with self.lock:
            self.spent[str(day)] = self.spent.get(str(day), 0) + rupees
            return self.spent[str(day)]


def today(tz):
    return dt.datetime.now(tz).date()

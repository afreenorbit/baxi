"""Baxi's calls. When you keep putting something off, Baxi rings, and a Sarvam Voice Agent talks it through with you.

The agent lives in your Sarvam account (docs/VOICE_AGENT.md says how to make it, once). The laptop page holds the call,
straight with Sarvam. Baxi only gets it a one-time address, so the key never reaches the page.

The agent can't book, send or change anything. After the call, brain.after_call and assistant.py decide from the
person's own words, and a new time still needs their clear yes.
"""
import datetime as dt
import math
import os
import re
from urllib.parse import quote

import httpx

BASE = "https://apps.sarvam.ai/api/app-runtime"
RUPEES_A_MINUTE = 3.5              # each started minute, without GST
MINUTES = 3                        # Baxi hangs up after this
NAMES = ("SARVAM_VOICE_KEY", "SARVAM_VOICE_ORG", "SARVAM_VOICE_WORKSPACE", "SARVAM_VOICE_AGENT")
PHONE_NAMES = ("SARVAM_PHONE_CONNECTION", "SARVAM_PHONE_NUMBER")
LINE_RUPEES = 0.2                  # the phone line: each started 30 seconds, on top of the minutes
LANGUAGES = {"en-IN": "English", "hi-IN": "Hindi", "kn-IN": "Kannada"}
MORE = {"as-IN": "Assamese", "bn-IN": "Bengali", "gu-IN": "Gujarati", "ml-IN": "Malayalam", "mr-IN": "Marathi", "od-IN": "Odia", "pa-IN": "Punjabi",
        "ta-IN": "Tamil", "te-IN": "Telugu"}                       # with the three above, every language Voice Agents can speak


class VoiceAgent:
    def __init__(self, key, org, workspace, agent, base=BASE, get=httpx.get):
        self.key, self.path, self.get = key, "/".join(quote(x, safe="") for x in ("orgs", org, "workspaces", workspace, "apps", agent, "url")), get
        self.base = base

    @classmethod
    def from_env(cls, env=None):
        """None until all four are filled in."""
        values = [(os.environ if env is None else env).get(n, "").strip() for n in NAMES]
        return cls(*values) if all(values) else None

    def address(self):
        """A one-time address for one call: {"url", "reference_id"}, or None if Sarvam said no."""
        try:
            r = self.get(f"{self.base}/{self.path}", params={"interaction_type": "call"}, headers={"X-API-Key": self.key}, timeout=20)
            r.raise_for_status()
            d = r.json()
            return {"url": d["url"], "reference_id": d["reference_id"]}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            status = getattr(getattr(e, "response", None), "status_code", "")
            print("Voice agent problem:", type(e).__name__, status)      # never the address or the key
            return None


def rupees(seconds):
    """What a phone call of this length costs, without GST. One that wasn't answered is free."""
    return math.ceil(seconds / 60) * RUPEES_A_MINUTE + math.ceil(seconds / 30) * LINE_RUPEES if seconds > 0 else 0.0


class Phone:
    """Rings a real phone with the same agent, from a number rented in Voice Agents. Only people with their own number in .env."""

    def __init__(self, env, base="https://apps.sarvam.ai/api", get=httpx.get, post=httpx.post):
        key, org, workspace, agent = (env[n].strip() for n in NAMES)
        self.connection, self.number = (env[n].strip() for n in PHONE_NAMES)
        self.headers, self.agent = {"X-API-Key": key}, agent
        self.version = int(env.get("SARVAM_VOICE_VERSION", "").strip() or 1)
        org, workspace = quote(org, safe=""), quote(workspace, safe="")
        self.out = f"{base}/outbounds/v1/orgs/{org}/workspaces/{workspace}/outbounds"
        self.look = f"{base}/analytics/v1/{org}/{workspace}/{quote(agent, safe='')}"
        self.env, self.get, self.post = env, get, post

    @classmethod
    def from_env(cls, env=None):
        """None until the agent and the rented number are filled in."""
        env = os.environ if env is None else env
        return cls(env) if all(env.get(n, "").strip() for n in NAMES + PHONE_NAMES) else None

    def of(self, person):
        """Their own number, like +919876543210, or None. BAXI_PHONE_AFREEN is Afreen's."""
        number = re.sub(r"[\s()-]", "", self.env.get(f"BAXI_PHONE_{person.upper()}", ""))
        return number if re.fullmatch(r"\+[1-9]\d{9,14}", number) else None

    def ring(self, person, told):
        """Rings once, never twice. Returns Sarvam's id for the call, or None."""
        body = {"app_config": {"app_id": self.agent, "app_version": self.version, "agent_variables": told["variables"],
                               "connection_config": {"connection_id": self.connection, "agent_phone_number": self.number},
                               "app_overrides": {"initial_bot_message": told["hello"], "initial_language_name": told["language"]}},
                "user_config": {"user_phone_number": self.of(person)}}
        try:
            r = self.post(self.out, json=body, headers=self.headers, timeout=20)
            r.raise_for_status()
            return r.json()["attempt_id"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            print("Phone problem:", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))      # never the number or the key
            return None

    def outcome(self, attempt):
        """None while it's still going on. Then {"seconds", "said"}: how long they talked, and their own words."""
        now = dt.datetime.now(dt.timezone.utc)
        try:
            r = self.get(f"{self.look}/attempts", headers=self.headers, timeout=20, params={
                "start_datetime": (now - dt.timedelta(hours=1)).isoformat(timespec="seconds"),
                "end_datetime": (now + dt.timedelta(minutes=1)).isoformat(timespec="seconds"), "sort_by": "attempted_at", "sort_order": "desc", "limit": 50})
            r.raise_for_status()
            call = next((c for c in r.json()["items"] if c["attempt_id"] == attempt), None)
            if not call or (call["connectivity_status"] == "connected" and not call["end_datetime"]):
                return None
            seconds, said = float(call["duration_in_seconds"] or 0), []
            if seconds and call["interaction_id"]:
                r = self.get(f"{self.look}/transcripts/{quote(call['interaction_id'], safe='')}", headers=self.headers, timeout=20)
                r.raise_for_status()
                said = [m["content"] for m in r.json()["messages"] if m["role"] == "user"]
            return {"seconds": seconds, "said": said}
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as e:
            print("Phone problem:", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))
            return None

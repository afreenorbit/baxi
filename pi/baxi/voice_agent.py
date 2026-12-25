"""Baxi's calls. When you keep putting something off, Baxi rings, and a Sarvam Voice Agent talks it through with you.

The agent lives in your Sarvam account (docs/VOICE_AGENT.md says how to make it, once). The laptop page holds the call,
straight with Sarvam. Baxi only gets it a one-time address, so the key never reaches the page.

The agent can't book, send or change anything. After the call, brain.after_call and assistant.py decide from the
person's own words, and a new time still needs their clear yes.
"""
import os
from urllib.parse import quote

import httpx

BASE = "https://apps.sarvam.ai/api/app-runtime"
RUPEES_A_MINUTE = 3.5              # each started minute, without GST
MINUTES = 3                        # Baxi hangs up after this
NAMES = ("SARVAM_VOICE_KEY", "SARVAM_VOICE_ORG", "SARVAM_VOICE_WORKSPACE", "SARVAM_VOICE_AGENT")
LANGUAGES = {"en-IN": "English", "hi-IN": "Hindi", "kn-IN": "Kannada"}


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

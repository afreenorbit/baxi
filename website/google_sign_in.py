"""Signing in with Google, and connecting a Google Calendar. Two separate steps, so nobody has to share a calendar just to look around."""
import base64
import hashlib
import json
import secrets
from urllib.parse import urlencode

import httpx

ASK, TOKEN, REVOKE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://oauth2.googleapis.com/revoke"
WHO = "openid email profile"
EVENTS, LIST = "https://www.googleapis.com/auth/calendar.events", "https://www.googleapis.com/auth/calendar.calendarlist.readonly"


class Google:
    def __init__(self, client_id, client_secret, http=None):
        self.id, self.secret, self.http = client_id, client_secret, http or httpx.Client(timeout=15)

    def __bool__(self):
        return bool(self.id and self.secret)

    def ask(self, back, calendar=False, email=""):
        """(Google's page to send them to, what we must remember until they come back)."""
        state, proof = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        q = {"client_id": self.id, "redirect_uri": back, "response_type": "code", "state": state, "code_challenge_method": "S256",
             "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode(), "scope": WHO, "prompt": "select_account"}
        if calendar:                                       # offline: Baxi may look again later, without asking each hour
            q.update(scope=f"{WHO} {EVENTS} {LIST}", access_type="offline", prompt="consent")
            if email:
                q["login_hint"] = email
        return f"{ASK}?{urlencode(q)}", {"state": state, "proof": proof, "calendar": calendar}

    def back(self, code, back, kept):
        """Who they are and what they allowed, or None if Google said no."""
        try:
            r = self.http.post(TOKEN, data={"code": code, "client_id": self.id, "client_secret": self.secret, "redirect_uri": back,
                                            "grant_type": "authorization_code", "code_verifier": kept["proof"]})
            r.raise_for_status()
            d = r.json()
            part = d["id_token"].split(".")[1]             # it came straight from Google over https, so its signature needs no second check
            me = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
            if me["aud"] != self.id or me["iss"] not in ("https://accounts.google.com", "accounts.google.com") or not me.get("sub"):
                return None
            return {"sub": me["sub"], "email": me.get("email", ""), "name": me.get("given_name") or me.get("name", ""),
                    "refresh": d.get("refresh_token", ""), "allowed": d.get("scope", "").split()}
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
            print("Google sign-in problem:", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))      # never the code or a token
            return None

    def calendar(self, refresh, allowed):
        """Their Google Calendar, for baxi/gcal.py. Nothing is written to a file."""
        import google_auth_httplib2
        import httplib2
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        creds = Credentials(None, refresh_token=refresh, token_uri=TOKEN, client_id=self.id, client_secret=self.secret, scopes=[s for s in (EVENTS, LIST) if s in allowed])
        return build("calendar", "v3", http=google_auth_httplib2.AuthorizedHttp(creds, http=httplib2.Http(timeout=15)), cache_discovery=False)

    def forget(self, refresh):
        try:
            self.http.post(REVOKE, data={"token": refresh})
        except httpx.HTTPError as e:
            print("Google didn't answer when disconnecting:", type(e).__name__)

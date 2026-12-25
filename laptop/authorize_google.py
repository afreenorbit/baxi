"""
One-time Google sign-in for BAXI's calendar. Run this on the laptop, once for each person.

Needs google_client.json next to this file (downloaded from Google Cloud).
Install:  pip install google-auth-oauthlib
Run:      python authorize_google.py --person Akshay          they sign in here, in this browser
          python authorize_google.py --person Akshay --link   they open a link on their own phone or laptop instead
It writes google_token_Akshay.json. Copy that file to the Pi, then delete the laptop copy. See GOOGLE_CALENDAR.md.
"""
import argparse
import json
import os
from urllib.parse import parse_qs, urlsplit

import link

CLIENT = link.HERE / "google_client.json"
# Read and change events, and see which calendars there are, so Baxi knows about classes or contests kept in another one.
SCOPES = ["https://www.googleapis.com/auth/calendar.events", "https://www.googleapis.com/auth/calendar.calendarlist.readonly"]
ASK = {"access_type": "offline", "prompt": "select_account consent"}


def code_from(address, state):
    """The one-time code in the address they landed on. It must answer the link made here, for this person."""
    parts = parse_qs(urlsplit(address.strip().strip("<>\"'")).query)
    if "error" in parts:
        raise ValueError("Google says they didn't allow it: " + parts["error"][0])
    if "code" not in parts:
        raise ValueError("That isn't the whole address. It starts with http://localhost and has code= in it")
    if parts.get("state") != [state]:
        raise ValueError("That address belongs to a different link. Paste the one for this person")
    return parts["code"][0]


def by_link(flow, person, ask=input):
    """They approve on their own device. The code they send back works once, and only together with this window."""
    flow.redirect_uri = "http://localhost:8767/"
    url, state = flow.authorization_url(**ASK)
    print(f"\nSend this link to {person}. Keep this window open.\n\n{url}\n", flush=True)
    print(f"After allowing it, {person} lands on a page that can't be opened. That is expected.")
    print("They copy the whole address of that page (http://localhost:8767/...) and send it to you within a few minutes.\n")
    while True:
        try:
            code = code_from(ask(f"Paste {person}'s address here and press Enter: "), state)
        except ValueError as e:
            print(" ", e, flush=True)
            continue
        flow.fetch_token(code=code)
        return flow.credentials


def saved(creds):
    """What to save. Someone can untick a permission: without the list of calendars Baxi uses the main one, without events it can't work."""
    allowed = getattr(creds, "granted_scopes", None) or creds.scopes
    allowed = allowed.split() if isinstance(allowed, str) else list(allowed)
    if SCOPES[0] not in allowed:
        raise SystemExit("Baxi needs the permission to see and change events. Run this again and tick it.")
    if SCOPES[1] not in allowed:
        print("The list of calendars wasn't allowed, so Baxi will only see the main one. To change that, run this again and tick both.")
    return json.dumps({**json.loads(creds.to_json()), "scopes": [s for s in SCOPES if s in allowed]})


def whose(creds):
    """The name of the calendar, usually the account's email, so a wrong account is noticed."""
    try:
        from googleapiclient.discovery import build
        return build("calendar", "v3", credentials=creds, cache_discovery=False).events().list(calendarId="primary", maxResults=1).execute().get("summary", "")
    except Exception:
        return ""


def main():
    p = argparse.ArgumentParser(description="Connects one person's Google Calendar to Baxi")
    p.add_argument("--person", required=True, help="the name Baxi knows them by, such as Akshay")
    p.add_argument("--link", action="store_true", help="make a link they can open on their own phone or laptop")
    args = p.parse_args()
    try:
        token = link.token_file(args.person)
    except ValueError as e:
        raise SystemExit(e)
    if not CLIENT.exists():
        raise SystemExit(f"Put the file you downloaded from Google Cloud here first:\n  {CLIENT}")
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")   # an unticked permission is handled in saved(), not a crash
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES)
    if args.link:
        creds = by_link(flow, args.person)
    else:
        print(f"{args.person} signs in with THEIR OWN Google account. Baxi will use its calendar whenever it recognises {args.person}.")
        creds = flow.run_local_server(port=0, **ASK)
    token.write_text(saved(creds), "utf8")
    print(f"\nDone. {args.person} is connected" + (f" to this calendar: {name}" if (name := whose(creds)) else ""))
    print("Saved to:", token, "\nIt works like a password: never share or upload it.")


if __name__ == "__main__":
    main()

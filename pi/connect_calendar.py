#!/usr/bin/env python3
"""Connects one person's Google Calendar on the Pi, after laptop/authorize_google.py made their sign-in file. Stop Baxi first.

    ~/baxi-venv/bin/python ~/baxi2/connect_calendar.py Akshay

It expects the file in ~/baxi2_data/google_token_Akshay.json, tries it, and only then tells Baxi to use it.
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETTINGS = Path("~/.config/baxi/baxi2.env")


def use(person, token, people=HERE / "people.json"):
    """Puts the sign-in file next to this person's name and changes nothing else."""
    everyone = json.loads(people.read_text("utf-8"))
    if person not in everyone:
        raise SystemExit(f"{person} isn't in {people.name}. It has: {', '.join(everyone)}")
    everyone[person]["calendar_token"] = str(token)
    people.write_text(json.dumps(everyone, indent=2, ensure_ascii=False) + "\n", "utf-8")


def also_at_the_start(path=SETTINGS):
    """Reminders 20 and 5 minutes before an event, and also when it starts."""
    path = Path(path).expanduser()
    if path.is_file() and not re.search(r"^BAXI_ALERT_AT_START=", path.read_text("utf-8"), re.M):
        path.write_text(path.read_text("utf-8").rstrip("\n") + "\nBAXI_ALERT_AT_START=1\n", "utf-8")


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"\w[\w -]{0,39}", sys.argv[1]):
        sys.exit("Say whose calendar:  python connect_calendar.py Akshay")
    person = sys.argv[1]
    token = Path(f"~/baxi2_data/google_token_{person}.json").expanduser()
    if not token.is_file():
        sys.exit(f"The sign-in file isn't here yet: {token}")
    os.chmod(token, 0o600)
    from baxi.gcal import TZ, Calendar, failure_message
    try:
        events = Calendar(token_path=str(token)).find_day(dt.datetime.now(TZ).date(), everything=True)
    except Exception as e:
        sys.exit(f"Google didn't accept it, so nothing was changed. {failure_message(e)}")
    use(person, token)
    also_at_the_start()
    print(f"Connected. {person} has {len(events)} event{'' if len(events) == 1 else 's'} today. Start Baxi again.")


if __name__ == "__main__":
    main()

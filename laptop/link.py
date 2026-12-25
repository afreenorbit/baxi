"""How the laptop programs find and talk to the Pi."""
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def key():
    """The same secret as BAXI_KEY on the Pi: from the environment, or laptop/key.txt."""
    path = HERE / "key.txt"
    return os.environ.get("BAXI_KEY", "").strip() or (path.read_text("utf-8").strip() if path.exists() else "")


def pi_address(given=None):
    return (given or os.environ.get("BAXI_PI") or "http://baxi.local:5000").rstrip("/")


def token_file(person):
    """Where this person's own Google sign-in is kept: google_token_Akshay.json."""
    if not re.fullmatch(r"\w[\w -]{0,39}", person or ""):
        raise ValueError("Use a plain name, such as Akshay")
    return HERE / f"google_token_{person}.json"


def token_for(person, owner):
    """Their sign-in, or "" if they haven't signed in. The unnamed google_token.json belongs to `owner` only,
    so nobody's events can land in someone else's calendar."""
    mine, old = token_file(person), HERE / "google_token.json"
    return str(mine) if mine.exists() else str(old) if person == owner and old.exists() else ""

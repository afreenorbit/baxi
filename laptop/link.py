"""How the laptop programs find and talk to the Pi."""
import os
import re
import socket
import threading
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests

HERE = Path(__file__).resolve().parent


def key():
    """The same secret as BAXI_KEY on the Pi: from the environment, or laptop/key.txt."""
    path = HERE / "key.txt"
    return os.environ.get("BAXI_KEY", "").strip() or (path.read_text("utf-8").strip() if path.exists() else "")


def pi_address(given=None):
    return (given or os.environ.get("BAXI_PI") or "http://baxi.local:5000").rstrip("/")


_found, _lock = {}, threading.Lock()       # name -> the number address that last worked


def number_address(host, fresh=False):
    """The Pi's IPv4 address. Looking up baxi.local is slow and sometimes fails, so it's done once and remembered.
    Windows would also try the Pi's IPv6 address first, where Baxi doesn't listen, and lose two seconds on every message."""
    with _lock:
        if fresh or host not in _found:
            for _ in range(3):
                try:
                    _found[host] = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
                    break
                except OSError:
                    continue
        return _found.get(host, host)


def never_arrived(error):
    """True if there was no connection at all, so sending again can't make Baxi do something twice."""
    reason = getattr(error.args[0] if error.args else None, "reason", None)
    return isinstance(error, requests.ConnectTimeout) or type(reason).__name__ in ("NewConnectionError", "NameResolutionError", "ConnectTimeoutError")


def send(method, url, request=requests.request, **options):
    """requests.request, but quick to find the Pi. If its address has changed, looks again once."""
    parts = urlsplit(url)

    def to(host):
        return urlunsplit(parts._replace(netloc=host + (f":{parts.port}" if parts.port else "")))
    first = number_address(parts.hostname)
    try:
        return request(method, to(first), **options)
    except requests.ConnectionError as e:
        now = number_address(parts.hostname, fresh=True)
        if now == first or not never_arrived(e):
            raise
        return request(method, to(now), **options)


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

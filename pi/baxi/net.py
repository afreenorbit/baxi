"""Remembers where Sarvam is. On a phone's hotspot a name lookup sometimes gets no answer, and the Pi then waits 5 seconds before it
asks again. So the address is looked up ahead of time, and an old one is used at once while a fresh one is fetched."""
import socket
import threading
import time

FRESH = 240                                    # seconds before an address is looked up again
NAMES = ("sarvam.ai",)

_real = socket.getaddrinfo
_known, _busy = {}, set()                      # (host, port) -> (when, the IPv4 answer)


def _look_up(key):
    try:
        found = _real(key[0], key[1], socket.AF_INET, socket.SOCK_STREAM)
        if found:
            _known[key] = (time.monotonic(), found)
    except OSError:
        pass                                   # keep the old one
    finally:
        _busy.discard(key)


def getaddrinfo(host, port, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if not (isinstance(name, str) and name.endswith(NAMES)):
        return _real(host, port, *args, **kwargs)
    key = (name, port)
    when, found = _known.get(key, (0, None))
    if not found:
        _look_up(key)
        return _known[key][1] if key in _known else _real(host, port, *args, **kwargs)
    if time.monotonic() - when > FRESH and key not in _busy:
        _busy.add(key)
        threading.Thread(target=_look_up, args=(key,), daemon=True).start()
    return found


def remember(*hosts):
    """Use this from now on, and look these up straight away."""
    socket.getaddrinfo = getaddrinfo
    for host in hosts:
        threading.Thread(target=getaddrinfo, args=(host, 443), daemon=True).start()

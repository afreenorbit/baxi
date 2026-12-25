#!/usr/bin/env python3
"""Tells Baxi what kind of thing you're doing on this laptop: one word, and how long nothing was touched.

    python activity.py                     uses http://baxi.local:5000
    python activity.py --show              only prints the word here; sends nothing

It is off unless you start it. It reads the name of the window in front, turns it into one of these words
on this laptop, and forgets the name:  code, write, read, learn, meeting, fun, other
It never takes pictures of the screen, never sees what you type, and never sends window or page names.
"""
import argparse
import re
import sys
import time

import requests

import link

EVERY = 5                  # seconds between messages
# The first match wins. Each line: the word Baxi gets, programs, and words in the window's name.
RULES = [
    ("meeting", r"^(zoom|ms-teams|teams|webex\w*)$", r"\b(google meet|zoom meeting|webex)\b|^meet\s*[-–]"),
    ("learn", r"^(anki)$", r"\b(tutorial|lecture|course|nptel|swayam|coursera|udemy|edx|khan academy|geeksforgeeks|leetcode|hackerrank|"
                           r"w3schools|explained|crash course|freecodecamp|unacademy|physics wallah)\b"),
    ("fun", r"^(steam\w*|spotify|vlc|netflix|discord|whatsapp\w*|telegram|instagram|epicgames\w*|valorant\w*|roblox\w*)$",
     r"\b(youtube|netflix|instagram|reels?|facebook|reddit|prime video|hotstar|jiocinema|twitch|snapchat|tiktok|whatsapp|9gag|pinterest|myntra)\b"
     r"|/ x$|\bon x:"),
    ("code", r"^(code|cursor|pycharm\w*|idea\w*|devenv|sublime_text|notepad\+\+|windowsterminal|powershell|cmd|eclipse|androidstudio\w*|studio64|"
             r"arduino\w*|thonny|matlab)$", r"\b(github|gitlab|stack overflow|colab|jupyter|codepen|replit)\b"),
    ("write", r"^(winword|powerpnt|excel|onenote\w*|notepad|soffice\w*|obsidian|notion)$",
     r"\b(google docs|google slides|google sheets|overleaf|notion|gmail|outlook)\b"),
    ("read", r"^(acrobat|acrord32|sumatrapdf|foxit\w*|kindle|calibre\w*)$", r"\.pdf\b|\.docx?\b|\b(wikipedia|arxiv|medium|scholar|docs|documentation)\b"),
]


def word_for(program, title):
    """One word for this window. The names are used here and nowhere else."""
    program, title = program.casefold().removesuffix(".exe"), title.casefold()
    for word, programs, titles in RULES:
        if re.search(programs, program) or re.search(titles, title):
            return word
    return "other"


def look():
    """(word, seconds since a key or the mouse was touched) on Windows."""
    import ctypes
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetForegroundWindow.restype = wintypes.HWND
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    user.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))

    class LastInput(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]

    last = LastInput(ctypes.sizeof(LastInput), 0)
    user.GetLastInputInfo(ctypes.byref(last))
    still = ((kernel.GetTickCount() - last.tick) & 0xFFFFFFFF) / 1000
    window, title, path = user.GetForegroundWindow(), ctypes.create_unicode_buffer(400), ctypes.create_unicode_buffer(400)
    if not window:
        return "other", still                      # the lock screen
    user.GetWindowTextW(window, title, 400)
    pid, size = wintypes.DWORD(), wintypes.DWORD(400)
    user.GetWindowThreadProcessId(window, ctypes.byref(pid))
    process = kernel.OpenProcess(0x1000, False, pid.value)      # may only ask for the program's name
    if process:
        kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
        kernel.CloseHandle(process)
    return word_for(re.split(r"[\\/]", path.value)[-1], title.value), still


def send(pi, key, word, still, post=requests.post):
    """True if Baxi took it."""
    try:
        return post(pi + "/activity", json={"kind": word, "still": round(still)}, headers={"X-Baxi-Key": key}, timeout=4).ok
    except requests.RequestException:
        return False


def watch(pi, key, show=False, rounds=None):
    before = None
    while rounds is None or rounds > 0:
        rounds = rounds and rounds - 1
        word, still = look()
        ok = show or send(pi, key, word, still)
        now = (word, still >= 60, ok)
        if now != before:
            print(word + (" (nothing touched for a minute)" if now[1] else "") + ("" if ok else "   can't reach Baxi"), flush=True)
        before = now
        time.sleep(EVERY)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pi", help="Baxi's address (default http://baxi.local:5000)")
    p.add_argument("--show", action="store_true", help="print the word here and send nothing")
    args = p.parse_args()
    if sys.platform != "win32":
        sys.exit("This works on Windows only for now. Everything else in Baxi works without it.")
    try:
        watch(link.pi_address(args.pi), link.key(), args.show)
    except KeyboardInterrupt:
        pass

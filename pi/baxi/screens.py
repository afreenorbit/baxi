"""Draws every LCD screen as a 320x240 picture. Pure drawing: no hardware and no decisions.

A screen is a dict such as {"kind": "greeting", "name": "Afreen", "title": "...", "due": "..."}.
Preview every screen on any computer:  python -m baxi.screens some_folder
"""
import datetime as dt
import math
import os
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, features

from .day import FACES
from .face import EYE_COLOUR, H, W, draw_face
from .words import EN, HI, KN, REASONS, label

WHITE, GREY, GREEN, RED, DARK = (245, 245, 245), (165, 165, 165), (40, 170, 90), (200, 60, 55), (48, 48, 52)
NOTO, WINDOWS = "/usr/share/fonts/truetype/noto/", "C:/Windows/Fonts/"
FONTS = {   # first file that exists wins; add your own with BAXI_FONT_LATIN / _DEVA / _KNDA ...
    "latin": ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "C:/Windows/Fonts/NIRMALAB.TTF", "C:/Windows/Fonts/arialbd.ttf"],
    "deva": ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", "C:/Windows/Fonts/NIRMALAB.TTF"],
    "knda": ["/usr/share/fonts/truetype/noto/NotoSansKannada-Bold.ttf", "C:/Windows/Fonts/NIRMALAB.TTF"],
} | {name: [f"{NOTO}NotoSans{noto}-Bold.ttf", f"{NOTO}NotoSans{noto}-Regular.ttf", f"{WINDOWS}NIRMALAB.TTF"] for name, noto in (
    ("beng", "Bengali"), ("guru", "Gurmukhi"), ("gujr", "Gujarati"), ("orya", "Oriya"), ("taml", "Tamil"), ("telu", "Telugu"), ("mlym", "Malayalam"),
    ("olck", "OlChiki"), ("mtei", "MeeteiMayek"))} | {
    "arab": [f"{NOTO}NotoNaskhArabic-Bold.ttf", f"{NOTO}NotoSansArabic-Bold.ttf", f"{WINDOWS}arialbd.ttf"]}
SCRIPTS = (("deva", 0x0900, 0x097f), ("beng", 0x0980, 0x09ff), ("guru", 0x0a00, 0x0a7f), ("gujr", 0x0a80, 0x0aff), ("orya", 0x0b00, 0x0b7f),
           ("taml", 0x0b80, 0x0bff), ("telu", 0x0c00, 0x0c7f), ("knda", 0x0c80, 0x0cff), ("mlym", 0x0d00, 0x0d7f), ("olck", 0x1c50, 0x1c7f),
           ("mtei", 0xabc0, 0xabff), ("arab", 0x0600, 0x06ff))


@lru_cache(maxsize=None)
def font_path(script):
    options = [os.environ.get(f"BAXI_FONT_{script.upper()}", "")] + FONTS[script]
    return next((p for p in options if p and Path(p).is_file()), None)


@lru_cache(maxsize=None)
def font(script, size):
    path = font_path(script)
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


def script_of(ch):
    return "latin" if ch < "\u0600" else next((name for name, a, b in SCRIPTS if a <= ord(ch) <= b), "latin")


def can_draw(text):
    """Indian letters join up. Without Raqm and a proper font they come out broken."""
    scripts = {script_of(c) for c in text} - {"latin"}
    return not scripts or (features.check("raqm") and all(font_path(s) for s in scripts))


def screen_language(lang):
    return lang if can_draw(label("yes", lang)) else EN


def runs(text):
    """'DBMS ಕೆಲಸ' -> [('latin', 'DBMS '), ('knda', 'ಕೆಲಸ')], so each part gets a font that has it."""
    out = []
    for ch in text:
        if ch in "?!" and out and out[-1][0] in ("olck", "mtei"):           # these two fonts have no question mark
            out.append(["latin", ch])
            continue
        s = out[-1][0] if out and (not ch.isalnum() and script_of(ch) == "latin" or ch in "\u200c\u200d") else script_of(ch)
        if out and out[-1][0] == s:
            out[-1][1] += ch
        else:
            out.append([s, ch])
    if any(s == "arab" for s, _ in out):                   # Urdu and Kashmiri run from right to left, and any English words between them too
        for i, (s, t) in enumerate(out[:-1]):              # the gap after a word belongs on its left now
            if s != "arab" and t != t.rstrip():
                out[i][1], out[i + 1][1] = t.rstrip(), " " + out[i + 1][1]
        out.reverse()
    return out


def width(text, size):
    return sum(font(s, size).getlength(t) for s, t in runs(text))


def write(d, xy, text, size, fill=WHITE):
    """One line, centred on x, with y as the baseline."""
    x = xy[0] - width(text, size) / 2
    for s, t in runs(text):
        d.text((x, xy[1]), t, font=font(s, size), fill=fill, anchor="ls")
        x += font(s, size).getlength(t)


def left_text(d, x, y, text, size, fill):
    for s, t in runs(text):
        d.text((x, y), t, font=font(s, size), fill=fill, anchor="ls")
        x += font(s, size).getlength(t)
    return x


def day_row(d, y, clock, title, mark, colour, column):
    """One line of the day: the time, or a circle to tick, then what it is."""
    if clock:
        left_text(d, 16, y, clock, 19, colour)
    elif mark == "done":
        tick(d, column - 20, y - 7, 9)
    elif mark == "open":
        d.ellipse((column - 29, y - 16, column - 11, y + 2), outline=colour, width=3)
    text, size = fit(title if can_draw(title) else "Your event", 21, W - 12 - column, 1)
    left_text(d, column, y, text[0], size, GREY if mark == "done" else WHITE)


def activity_icon(d, what, cx, cy, c):
    if what == "code":
        for side in (-1, 1):
            d.line([(cx + side * 12, cy - 14), (cx + side * 28, cy), (cx + side * 12, cy + 14)], fill=c, width=6, joint="curve")
        d.line([(cx + 5, cy - 16), (cx - 5, cy + 16)], fill=c, width=5)
    elif what == "write":
        d.polygon([(cx - 24, cy + 18), (cx - 18, cy + 2), (cx + 12, cy - 20), (cx + 22, cy - 8), (cx - 8, cy + 14)], fill=c)
    elif what in ("read", "learn"):
        d.polygon([(cx, cy - 10), (cx - 30, cy - 18), (cx - 30, cy + 12), (cx, cy + 20)], fill=c)
        d.polygon([(cx, cy - 10), (cx + 30, cy - 18), (cx + 30, cy + 12), (cx, cy + 20)], fill=tuple(int(v * .75) for v in c))
    elif what == "meeting":
        d.rounded_rectangle((cx - 28, cy - 16, cx + 10, cy + 16), 7, fill=c)
        d.polygon([(cx + 14, cy - 4), (cx + 30, cy - 15), (cx + 30, cy + 15), (cx + 14, cy + 4)], fill=c)
    else:                                  # a cup
        d.rounded_rectangle((cx - 22, cy - 12, cx + 12, cy + 18), 7, fill=c)
        d.arc((cx + 4, cy - 6, cx + 26, cy + 12), -90, 90, fill=c, width=5)


def fit(text, size, max_width, max_lines, smallest=16):
    """Wraps text, shrinking it until it fits. Cuts with ... only at the smallest size."""
    while True:
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and width(trial, size) > max_width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
        if len(lines) <= max_lines and all(width(x, size) <= max_width for x in lines):
            return lines, size
        if size <= smallest:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and width(last + "...", size) > max_width:
                last = last[:-1]
            lines[-1] = last + "..."
            return lines, size
        size -= 2


def block(d, text, top, size, max_lines, fill=WHITE, max_width=W - 24):
    lines, size = fit(text, size, max_width, max_lines)
    y = top
    for ln in lines:
        y += round(size * 1.25)
        write(d, (W / 2, y), ln, size, fill)
    return y


def eyes(img, emotion, state, openness, look, t, centre, scale, colour):
    small = draw_face(emotion, state, openness, look, t, colour).resize((round(W * scale), round(H * scale)), Image.LANCZOS)
    # keep only the eyes, so the black around them doesn't cover the text
    part = small.crop((0, round(small.height * 0.18), small.width, round(small.height * 0.82)))
    img.paste(part, (round(centre[0] - part.width / 2), round(centre[1] - part.height / 2)))


def tick(d, cx, cy, r):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GREEN)
    d.line([(cx - r * .45, cy), (cx - r * .1, cy + r * .38), (cx + r * .5, cy - r * .35)], fill=WHITE,
           width=max(4, round(r * .2)), joint="curve")


def reason_icon(d, name, cx, cy, c):
    if name == "too_big":              # a mountain
        d.polygon([(cx - 30, cy + 18), (cx - 4, cy - 22), (cx + 22, cy + 18)], fill=c)
        d.polygon([(cx + 2, cy + 18), (cx + 18, cy - 6), (cx + 34, cy + 18)], fill=tuple(int(v * .75) for v in c))
    elif name == "confusing":
        d.text((cx, cy), "?", font=font("latin", 46), fill=c, anchor="mm")
    elif name == "tired":              # a moon and Zs
        d.ellipse((cx - 26, cy - 20, cx + 14, cy + 20), fill=c)
        d.ellipse((cx - 12, cy - 26, cx + 24, cy + 10), fill=DARK)
        d.text((cx + 18, cy - 8), "z", font=font("latin", 22), fill=c, anchor="mm")
        d.text((cx + 30, cy - 18), "z", font=font("latin", 16), fill=c, anchor="mm")
    else:                              # forgot: an empty thought bubble
        d.rounded_rectangle((cx - 28, cy - 20, cx + 28, cy + 10), 14, outline=c, width=4)
        for i in (-12, 0, 12):
            d.ellipse((cx + i - 3, cy - 8, cx + i + 3, cy - 2), fill=c)
        d.ellipse((cx - 20, cy + 12, cx - 12, cy + 20), fill=c)


def render(screen, emotion="neutral", state="idle", openness=1.0, look=(0, 0), t=0.0):
    kind = screen["kind"]
    mine = ImageColor.getrgb(screen["colour"]) if screen.get("colour") else EYE_COLOUR
    if kind == "face":
        return draw_face(screen.get("emotion") if emotion == "neutral" and screen.get("emotion") else emotion, state, openness, look, t, mine)
    lang = screen_language(screen.get("lang", EN))
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "greeting":
        eyes(img, "happy" if state != "listening" else "neutral", state, openness, look, t, (W / 2, 40), 0.36, mine)
        block(d, label("hi", lang, name=screen["name"]), 72, 34, 1, mine)
        y = 122
        if screen.get("title"):
            y = block(d, screen["title"] if can_draw(screen["title"]) else "Your next task", y, 28, 2)
        if screen.get("due"):
            block(d, label("due", lang, due=screen["due"]), y + 4, 22, 1, GREY)
    elif kind == "countdown":
        left, total = max(0, screen["left"]), max(1, screen["total"])
        box = (W / 2 - 106, H / 2 - 106, W / 2 + 106, H / 2 + 106)
        d.arc(box, 0, 360, fill=DARK, width=16)
        colour = mine if left > 60 or left > total * .2 else GREEN
        if left:
            d.arc(box, -90, -90 + 360 * left / total, fill=colour, width=16)
        eyes(img, "neutral", "idle", openness, look, t, (W / 2, 88), 0.34, mine)
        secs = math.ceil(left)
        write(d, (W / 2, 172), f"{secs // 60}:{secs % 60:02d}", 52)
    elif kind == "why":
        block(d, label("why", lang), 0, 24, 1)
        for i, name in enumerate(REASONS):
            x, y = 6 + (i % 2) * 157, 42 + (i // 2) * 99
            d.rounded_rectangle((x, y, x + 151, y + 93), 14, fill=DARK)
            reason_icon(d, name, x + 75, y + 34, mine)
            text, size = fit(label(name, lang), 20, 143, 1, 12)
            write(d, (x + 75, y + 82), text[0], size)
    elif kind == "call":                   # ringing, or talking with the Sarvam voice agent
        eyes(img, "surprised" if screen["ringing"] else "happy", "idle", openness, look, t, (W / 2, 58), 0.5, mine)
        for i in range(3):                     # waves beside the face, moving while it rings
            on = screen["ringing"] and int(t * 3) % 3 >= i
            for side, start in ((-1, 135), (1, -45)):
                r = 14 + 13 * i
                d.arc((W / 2 + side * 100 - r, 58 - r, W / 2 + side * 100 + r, 58 + r), start, start + 90, fill=mine if on else DARK, width=5)
        block(d, label("calling" if screen["ringing"] else "on_call", lang), 112, 36, 1, mine)
        block(d, screen["title"] if can_draw(screen["title"]) else "Your task", 164, 26, 2)
    elif kind == "confirm":
        y = block(d, screen["question"], 8, 32, 2 if screen.get("detail") else 3)
        if screen.get("detail"):           # for emails: the real address, so a wrong one is seen
            block(d, screen["detail"], y + 4, 20, 1, GREY)
        for i, when in enumerate(screen.get("times", [])[:2]):      # every time a yes would book
            block(d, when, y + 8 + 34 * i, 26, 1)
        for x, key, colour in ((14, "yes", GREEN), (166, "no", RED)):
            d.rounded_rectangle((x, 156, x + 140, 226), 16, fill=colour)
            word, size = fit(label(key, lang), 40, 124, 1)
            write(d, (x + 70, 192 + round(size * .35)), word[0], size)
    elif kind == "done":
        eyes(img, "happy", "idle", 1, (0, 0), t, (112, 78), 0.6, mine)
        tick(d, 262, 78, 34)
        block(d, screen.get("text") or label("count", lang, done=screen["done"], total=screen["total"]), 140, 38, 2)
    elif kind == "working":
        eyes(img, "neutral", "thinking", openness, look, t, (W / 2, 90), 0.62, mine)
        block(d, label(screen["what"], lang) + "." * (1 + int(t * 2) % 3), 160, 26, 1, GREY)
    elif kind == "clock":                  # resting: the time and what's next
        eyes(img, emotion, state, openness, look, t, (W / 2, 40), 0.36, mine)
        write(d, (W / 2, 138), screen["now"].strftime("%I:%M").lstrip("0"), 72, mine)
        if screen.get("title"):
            y = block(d, screen["title"] if can_draw(screen["title"]) else "Your next task", 150, 24, 1)
            if screen.get("due"):
                block(d, label("due", lang, due=screen["due"]), y + 2, 20, 1, GREY)
    elif kind in ("today", "year"):                  # the day's list. Its face and heading depend on the kind of day
        rows = [(*r, "event")[:3] for r in screen["items"]]
        what = screen.get("look", "plain")
        eyes(img, FACES[what], state, openness, look, t, (W / 2, 32), 0.32, mine)
        write(d, (W / 2, 86), label("not_into", lang, n=screen["next"]) if kind == "year" else screen["day"] if what == "plain" and screen.get("day") else label("look_" + what, lang), 25, mine)
        done = sum(m == "done" for _, _, m in rows)
        if done:
            write(d, (W - 28, 26), f"{done}/{len(rows)}", 18, GREY)
        if not rows:
            block(d, label("one_thing", lang), 120, 26, 2, GREY)
        column = 112 if any(c for c, _, _ in rows) else 46
        for i, (clock, title, mark) in enumerate(rows[:4 if len(rows) == 4 else 3]):
            day_row(d, 122 + i * 33, clock, title, mark, mine, column)
        if len(rows) > 4:
            write(d, (W / 2, 221), label("more", lang, n=len(rows) - 3), 16, GREY)
    elif kind == "doing":                  # what you're busy with, seen from the laptop
        eyes(img, "happy" if screen["what"] in ("learn", "fun") else "neutral", state, openness, look, t, (W / 2, 46), 0.42, mine)
        activity_icon(d, screen["what"], W / 2, 118, mine)
        block(d, label("do_" + screen["what"], lang), 140, 30, 1)
        write(d, (W / 2, 212), label("minutes", lang, n=screen["minutes"]), 20, GREY)
    elif kind in ("paused", "drift"):      # a session is waiting for you
        eyes(img, "sleepy" if kind == "paused" else "sad", "idle", openness, look, t, (W / 2, 56), 0.5, mine)
        title = screen["title"] if can_draw(screen["title"]) else "your task"
        block(d, label("paused", lang) if kind == "paused" else label("still_on", lang, title=title), 104, 30, 2)
        secs = math.ceil(max(0, screen["left"]))
        write(d, (W / 2, 220), f"{secs // 60}:{secs % 60:02d}", 26, GREY)
    elif kind == "viva":                   # the question, big enough to read from a chair
        eyes(img, "neutral", state, openness, look, t, (W / 2, 32), 0.32, mine)
        write(d, (W / 2, 82), label("question", lang, n=screen["n"], total=screen["total"]), 20, mine)
        block(d, screen["question"] if can_draw(screen["question"]) else "Listen to the question", 88, 26, 5)
    elif kind == "reminder":               # an event is about to start, with the minutes left
        minutes = max(0, math.ceil(screen["left"] / 60))
        eyes(img, "surprised", "idle", openness, look, t, (W / 2, 40), 0.36, mine)
        block(d, label("in_minutes", lang, minutes=minutes) if minutes else label("now", lang), 70, 46, 1, mine)
        block(d, screen["title"] if can_draw(screen["title"]) else "Your event", 140, 28, 2)
    else:
        raise ValueError(kind)
    if screen.get("colour"):               # a strip in the person's colour, on every screen
        d.rectangle((0, H - 5, W, H), fill=mine)
    return img


def touched(screen, x, y):
    """What touching this place on the screen says for you, or "" where there's no button. Matches what render() draws."""
    if screen["kind"] == "confirm" and y >= 150:
        return "yes" if 14 <= x <= 154 else "no" if 166 <= x <= 306 else ""
    if screen["kind"] == "why" and y >= 42:
        return {"too_big": "too big"}.get(name := REASONS[(x >= W / 2) + 2 * (y >= 141)], name)
    return ""


def samples(lang=EN):
    lang = screen_language(lang)
    task = {EN: ("DBMS assignment", "Friday", "Prof. Rao"), HI: ("DBMS असाइनमेंट", "शुक्रवार", "Prof. Rao"),
            KN: ("DBMS ಅಸೈನ್‌ಮೆಂಟ್", "ಶುಕ್ರವಾರ", "Prof. Rao")}.get(lang, ("DBMS", "5 PM", "Prof. Rao"))
    from .words import say, say_time
    return {
        "1_greeting": {"kind": "greeting", "name": "Afreen", "title": task[0], "due": task[1]},
        "2_countdown": {"kind": "countdown", "left": 443, "total": 600},
        "3_why": {"kind": "why"},
        "4_confirm": {"kind": "confirm", "question": say("ask_send", lang, to=task[2]), "detail": "rao@college.example"},
        "13_book": {"kind": "confirm", "question": label("add_events", lang, n=2),
                    "times": [say_time(x, dt.date(2030, 1, 7), lang if lang in (HI, KN) else EN) for x in (dt.datetime(2030, 1, 7, 17), dt.datetime(2030, 1, 9, 9))]},
        "5_done": {"kind": "done", "done": 2, "total": 4},
        "6_working": {"kind": "working", "what": "reading"},
        "7_clock": {"kind": "clock", "now": dt.datetime(2030, 1, 7, 16, 25), "title": task[0], "due": task[1]},
        "8_reminder": {"kind": "reminder", "title": "Project review with Prof. Rao", "left": 1190},
        "9_today": {"kind": "today", "look": "due", "items": [("10 AM", "Lab quiz", "event"), ("5 PM", task[0], "open"),
                                                             ("", "Buy a notebook", "done")]},
        "16_year": {"kind": "year", "next": 2031, "look": "plain", "items": [("", "Email to Prof. Rao", "done"), ("", "Book the dentist", "open"), ("", "Passport renewal", "open")]},
        "10_doing": {"kind": "doing", "what": "code", "minutes": 25},
        "11_paused": {"kind": "paused", "title": task[0], "left": 312},
        "12_drift": {"kind": "drift", "title": task[0], "left": 312},
        "14_call": {"kind": "call", "ringing": True, "title": task[0]},
        "15_viva": {"kind": "viva", "n": 1, "total": 3, "question": {
            EN: "Why does a B+ tree keep all its records in the leaves?", HI: "B+ tree में सारे records leaves में क्यों होते हैं?",
            KN: "B+ tree ಯಲ್ಲಿ ಎಲ್ಲಾ records leaves ನಲ್ಲಿ ಏಕೆ ಇರುತ್ತವೆ?"}.get(lang, "B+ tree?")},
    }


def every_language():
    """The same seven screens in every language Baxi speaks, to check the letters."""
    from .config import LANGUAGES, TRANSLATED
    picked = ("1_greeting", "3_why", "4_confirm", "9_today", "10_doing", "11_paused", "14_call")
    codes = [x for x in LANGUAGES + TRANSLATED if screen_language(x) == x]
    sheet = Image.new("RGB", (len(picked) * 330 + 10, len(codes) * 250 + 10), (90, 90, 90))
    for row, lang in enumerate(codes):
        shown = samples(lang)
        for col, name in enumerate(picked):
            sheet.paste(render({**shown[name], "lang": lang}, t=1.0), (10 + col * 330, 10 + row * 250))
    return sheet, codes


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "screens")
    out.mkdir(parents=True, exist_ok=True)
    languages = [x for x in (EN, HI, KN) if screen_language(x) == x]
    sheet = Image.new("RGB", (len(samples()) * 330 + 10, len(languages) * 250 + 10), (90, 90, 90))
    for row, lang in enumerate(languages):
        for col, (name, s) in enumerate(samples(lang).items()):
            picture = render({**s, "lang": lang}, t=1.0)
            sheet.paste(picture, (10 + col * 330, 10 + row * 250))
            if lang == EN:
                picture.save(out / f"{name}.png")
    sheet.save(out / "all_screens.png")
    from .config import COLOURS
    trio = [("Afreen", "DBMS assignment", "Friday"), ("Abhishek", "Internship form", "Monday"), ("Akshay", "Physics lab report", "tomorrow")]
    sheet = Image.new("RGB", (len(samples()) * 330 + 10, 3 * 250 + 10), (90, 90, 90))
    for row, (name, title, due) in enumerate(trio):
        for col, s in enumerate(samples().values()):
            own = {"name": name, "title": title, "due": due} if s["kind"] == "greeting" else {}
            sheet.paste(render({**s, **own, "colour": COLOURS[row]}, t=1.0), (10 + col * 330, 10 + row * 250))
    sheet.save(out / "each_person.png")
    sheet, codes = every_language()
    sheet.resize((sheet.width // 2, sheet.height // 2)).save(out / "every_language.png")
    print("Saved to", out, f"| {len(codes)} of 23 languages can be drawn here" + ("" if len(codes) == 23 else ". The others will show in English"))

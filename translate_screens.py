"""Translates every word Baxi shows, with real Sarvam: the LCD, the laptop page, the phone app and the website, in 22 Indian languages.

    python translate_screens.py --list          what there is to translate. Free
    python translate_screens.py                 translates what is missing, up to 60 rupees
    python translate_screens.py ta-IN ur-IN     only these

Sarvam 105B does the ten languages it knows, because it can be told that these are buttons. Sarvam Translate does the other twelve.
It writes pi/baxi/screen_words.json, laptop/ui/words.json, phone_app/src/words.json and website/ui/words.json. To correct a word, edit it there: it is never replaced.
Delete a line to have it translated again.
"""
import argparse
import datetime as dt
import json
import re
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "pi"))
from baxi import words  # noqa: E402
from baxi.config import Settings, read_env_file  # noqa: E402
from baxi.interpreter import CALLED, EXTRA, _figures  # noqa: E402
from baxi.sarvam_ai import SHOWN, AIError, SarvamAI  # noqa: E402
from baxi.store import Store  # noqa: E402

LCD, PAGE, PHONE, SITE = ROOT / "pi/baxi/screen_words.json", ROOT / "laptop/ui/words.json", ROOT / "phone_app/src/words.json", ROOT / "website/ui/words.json"
KNOWN_TO_105B = ("hi-IN", "kn-IN", "bn-IN", "gu-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN")
FIGURE = {"n": "7", "done": "3", "total": "9", "minutes": "7"}           # a gap is sent as a number, because numbers survive translation
STRING = re.compile(r"""'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)\"""")
# What screens.py draws by itself. Whole questions are translated when they are asked (Interpreter.screen).
DRAWN = ("calling on_call why too_big confusing tired forgot count question look_due look_busy look_learn look_free look_done look_plain one_thing "
         "do_code do_write do_read do_learn do_meeting do_fun minutes paused more in_minutes now reading read_page web_search save_email save_first_page "
         "save_steps suggest_times making not_into").split()


class Fixed(HTMLParser):
    """The words written straight into the laptop page."""

    def __init__(self, page):
        super().__init__()
        self.found, self.skip = [], 0
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style", "svg", "title")
        if not self.skip:
            self.found += [v for k, v in attrs if k in ("placeholder", "aria-label", "title", "data-hint") and v]

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style", "svg", "title")

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.found.append(data.strip())


def inside(code, call):
    """Every string inside call(...), with brackets matched."""
    out = []
    for m in re.finditer(rf"(?<![\w.]){call}\(", code):
        depth, i, quote = 1, m.end(), ""
        while depth and i < len(code):
            c = code[i]
            if quote:
                i += c == "\\"
                quote = "" if c == quote else quote
            elif c in "'\"`":
                quote = c
            else:
                depth += (c == "(") - (c == ")")
            i += 1
        out += [(a or b).replace("\\'", "'").replace('\\"', '"') for a, b in STRING.findall(code[m.end():i - 1])]
    return out


def tidy(found):
    return [x for x in dict.fromkeys(found) if len(re.sub(r"\{\w+\}|\W", "", x)) > 1 and re.search(r"[A-Za-z]{2}", x) and x != "Baxi"]


def page_words():
    page = (ROOT / "laptop/ui/index.html").read_text("utf-8")
    code = page[page.index("<script>"):]
    tables = [a or b for name in ("DOING", "state", "IDLE", "TODAY") for body in re.findall(rf"\b{name}=(\{{.*?\}}|'[^']*')", code) for a, b in STRING.findall(body)]
    did = [d for _, d in SHOWN.values()] + ["called your cell phone", "called you about a task"]
    skip = {"done", "private", "practice", "code", "hearing", "open", "thinking", "send", "ear", "off"}      # names inside the program
    return [x for x in tidy(Fixed(page[:page.index("<script>")]).found + inside(code, "T") + inside(code, "fail") + inside(code, "status") + tables + did)
            if x not in skip and "</" not in x and not re.search(r"[<>\\]", x)]


def phone_words():
    code = "\n".join(p.read_text("utf-8") for p in [ROOT / "phone_app/App.tsx", *sorted((ROOT / "phone_app/src").glob("*.ts*"))])
    return [x for x in tidy(inside(code, "t")) if x not in ("chats", "profile")]


def site_words():
    """The website's setup and chat pages, and what its server says when something is wrong. The first page and the guide stay in English."""
    found, server = [], (ROOT / "website/server.py").read_text("utf-8")
    for name in ("menu", "start", "chats"):
        page = (ROOT / f"website/ui/{name}.html").read_text("utf-8")
        text, _, code = page.partition("<body")
        body, _, code = (text + _ + code).partition("<script")
        found += Fixed(body[max(0, body.find("<body")):]).found + [w for call in ("T", "trouble", "say", "none") for w in inside(code, call)]
    colours = re.search(r"COLOURS=\{(.*?)\}", (ROOT / "website/ui/start.html").read_text("utf-8"))[1]
    found += [a for a, _ in STRING.findall(colours) if a[:1] != "#"]
    found += re.findall(r'Response\("([^"]{20,})", status=', server) + ["Today", "Yesterday", "Earlier", "Something went wrong. Try again in a moment.",
              "I can't reach the internet. Check your connection.", "Sarvam reads it and may keep it for up to 8 days. Up to 4 MB."]
    return [x for x in tidy(found) if len(x) > 2 and "@" not in x and not re.search(r"[<>\\]", x)]


def lcd_words():
    return {key: words.SCREEN[key][0] for key in DRAWN} | {"hi": "Hello", "still_on": "Still working on this?"}


def translate(ai, lang, texts):
    """{English: translation} for whatever came back whole."""
    sent = {t: re.sub(r"\{(\w+)\}", lambda m: FIGURE[m[1]], t) for t in texts}
    back = by_105b(ai, lang, list(sent.values())) if lang in KNOWN_TO_105B else by_translate(ai, lang, list(sent.values()))
    out = {}
    for english, plain in sent.items():
        got = (back.get(plain) or "").strip()
        if not got or _figures(got) != _figures(plain) or not any(c.isalpha() and not c.isascii() for c in got):      # English again is no translation
            continue
        if english[-1] not in ".!?":                       # buttons don't end in a full stop
            got = got.rstrip(" .।۔᱾꯫")
        for name in re.findall(r"\{(\w+)\}", english):
            got = re.sub(rf"(?<!\d){FIGURE[name]}(?!\d)", "{" + name + "}", "".join(str(int(c)) if c.isdigit() else c for c in got), count=1)
        out[english] = got
    return out


def by_105b(ai, lang, texts):
    """A dozen at a time, and again for the ones it left out or repeated in English."""
    out, good = {}, lambda t: any(c.isalpha() and not c.isascii() for c in out.get(t, ""))
    for part in (left[i:i + 12] for _ in range(4) if (left := [t for t in texts if not good(t)]) for i in range(0, len(left), 12)):
        part = {str(n): t for n, t in enumerate(part, 1)}
        try:
            reply = ai.ask("labels", f"You translate the words on the screens of Baxi, a friendly desk robot that helps people stop putting things off, into {CALLED[lang]}. "
                           "They are buttons, headings and short messages. Use the short everyday words people use on a phone, in the language's own script, speaking to the "
                           "person politely. Keep every number, and keep Baxi, Sarvam, PDF, Word and Supabase in English letters. "
                           f"For each line give its number, the English, and its {CALLED[lang]} translation written in {CALLED[lang]} letters. Never leave a translation in English.",
                           "\n".join(f"{k}. {t}" for k, t in part.items()),
                           {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
                               "number": {"type": "string"}, "english": {"type": "string"}, "translation": {"type": "string"}},
                               "required": ["number", "english", "translation"], "additionalProperties": False}}}, "required": ["lines"], "additionalProperties": False}, max_tokens=6000)
            out |= {part[x["number"].rstrip(".")]: x["translation"] for x in reply["lines"] if x["number"].rstrip(".") in part}
        except AIError as e:
            print(lang, e)
            time.sleep(8)                                  # usually "too many requests"
    left = [t for t in texts if not good(t)]
    return out | (by_translate(ai, lang, left) if left else {})


def by_translate(ai, lang, texts):
    """Many lines in one request. If the lines don't match up afterwards, they are sent one at a time."""
    out, batch = {}, []

    def send(lines):
        if not lines:
            return
        got = ai._call("translate", sum(map(len, lines)) / 1000 * 2, lambda: ai.client.text.translate(
            input="\n".join(f"{n}. {x}" for n, x in enumerate(lines, 1)) if len(lines) > 1 else lines[0], source_language_code="en-IN", target_language_code=lang, model="sarvam-translate:v1")).translated_text or ""
        back = [x.strip() for x in got.split("\n") if x.strip()]
        if len(lines) > 1:                                 # the numbers show that no line slipped into another one's place
            back = [m for x in back if (m := re.match(r"(\d+)\s*[.):।۔]\s*(.+)", x))]
            back = [m[2] for m in back] if [int(m[1]) for m in back] == list(range(1, len(lines) + 1)) else []
        if len(back) == len(lines):
            out.update(zip(lines, back))
        elif len(lines) > 1:
            send(lines[:len(lines) // 2])
            send(lines[len(lines) // 2:])

    for t in [*texts, None]:
        if t is None or sum(map(len, batch)) + len(t) > 900:
            try:
                send(batch)
            except AIError as e:
                print(lang, e)
            batch = []
        if t:
            batch.append(t)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("languages", nargs="*", help="such as ta-IN. Nothing means all 22")
    p.add_argument("--list", action="store_true", help="only show the English words")
    p.add_argument("--rupees", type=float, default=60, help="stop at this much")
    args = p.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    lcd, page, phone = lcd_words(), page_words(), phone_words()
    site = [w for w in site_words() if w not in page]
    if args.list:
        for name, found in (("LCD", lcd.values()), ("Laptop page", page), ("Phone app", phone), ("Website", site)):
            print(f"\n{name}: {len(found)}\n  " + "\n  ".join(found))
        return
    read_env_file()
    have = {f: json.loads(f.read_text("utf-8")) if f.exists() else {} for f in (LCD, PAGE, PHONE, SITE)}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = Store(Path(folder) / "words.db")
        ai = SarvamAI(store, Settings(data_dir=Path(folder), daily_rupees=args.rupees, chat_rupees=args.rupees), dt.date.today)

        def one(lang):
            need = [w for w in (page + phone + site) if w not in {**have[PAGE].get(lang, {}), **have[PHONE].get(lang, {}), **have[SITE].get(lang, {})}]
            if lang in EXTRA:
                need += [w for k, w in lcd.items() if k not in have[LCD].get(lang, {})]
            need = list(dict.fromkeys(need))
            return lang, need, translate(ai, lang, need) if need else {}

        with ThreadPoolExecutor(2) as pool:
            for lang, need, got in pool.map(one, args.languages or [*KNOWN_TO_105B, *(x for x in EXTRA if x not in KNOWN_TO_105B)]):
                for file, mine in ((PAGE, page), (PHONE, phone), (SITE, site)):
                    known = {**have[PHONE].get(lang, {}), **have[PAGE].get(lang, {}), **got, **have[file].get(lang, {})}
                    have[file][lang] = {w: known[w] for w in mine if w in known}
                if lang in EXTRA:
                    fresh = {k: got[w] for k, w in lcd.items() if w in got}
                    if "Hello" in got:
                        fresh["hi"] = got["Hello"].rstrip(" .।!") + " {name}"
                    if lcd["still_on"] in got:
                        fresh["still_on"] = got[lcd["still_on"]] + " {title}"
                    mine = [w.split()[0] for w in (EXTRA[lang]["yes"], EXTRA[lang]["no"])]
                    have[LCD][lang] = {**fresh, "yes": mine[0], "no": mine[1], "due": "{due}", **have[LCD].get(lang, {})}
                missing = [w for w in need if w not in got]
                print(f"{lang}: {len(got)} translated" + (f", still in English: {missing}" if missing else ""))
        print(f"About ₹{store.spent(dt.date.today().isoformat()):.2f}")
    for file, all_of_it in have.items():
        file.write_text(json.dumps(all_of_it, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8", newline="\n")


if __name__ == "__main__":
    main()

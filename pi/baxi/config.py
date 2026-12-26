"""All settings, read once from environment variables or a .env file. See ../baxi.env.example."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

LANGUAGES = ("en-IN", "hi-IN", "kn-IN")
TRANSLATED = ("as-IN", "bn-IN", "brx-IN", "doi-IN", "gu-IN", "kok-IN", "ks-IN", "mai-IN", "ml-IN", "mni-IN", "mr-IN", "ne-IN", "od-IN", "pa-IN",
              "sa-IN", "sat-IN", "sd-IN", "ta-IN", "te-IN", "ur-IN")       # through Sarvam Translate: interpreter.py
# One per person, in people.json order. Orange is Baxi's own colour, for when it isn't talking to anyone.
# No red or green, because those mean no and yes.
COLOURS = ("#50b4ff", "#ff78be", "#ffe646", "#b996ff", "#46e1d7")


@dataclass
class Settings:
    data_dir: Path
    key: str = ""                  # shared secret between the laptop and the Pi
    ai: str = "practice"           # "practice" (free, simple rules) or "sarvam" (spends credits)
    chat_rupees: float = 20.0      # Baxi stops calling Sarvam after this much in one conversation. 0 = no limit
    daily_rupees: float = 60.0     # the same for a whole day. 0 = no limit
    emails_a_day: int = 10         # emails for one account a day that the Sarvam agent writes, with web search. 0 = never
    send_email: bool = False       # False = practice: emails are saved to outbox/, never sent
    tz: ZoneInfo = ZoneInfo("Asia/Kolkata")
    session_minutes: float = 10    # one "start with me" session
    offer_gap: float = 20 * 60     # seconds before the same task is brought up again
    settle: float = 10 * 60        # after you sit down: hello and talk only. Tasks wait this long, unless you ask
    offer_wait: float = 90         # an offer with no answer for this long counts as a dodge
    viva_wait: float = 240         # a viva stops after this long without an answer
    confirm_wait: float = 60       # a yes/no question is cancelled after this long
    away_after: float = 120        # seconds without your face (or movement) = you left
    face_fresh: float = 60         # your face must be this recent before anything is sent
    dodges_before_why: int = 2
    break_minutes: float = 10      # "I need a break": Baxi calls you after this long
    wake: bool = False             # the Pi's microphone also listens for "hello Baxi" while someone it knows is there
    nudges: bool = True            # water, eyes, stretching, mood and bedtime reminders


def read_env_file(env=None):
    """Loads baxi_codes/.env (or pi/.env). Values already in the environment win. Nothing is printed."""
    env = os.environ if env is None else env
    pi = Path(__file__).resolve().parents[1]
    for path in (pi.parent / ".env", pi / ".env"):
        if path.is_file():
            for line in path.read_text("utf-8-sig").splitlines():
                name, sep, value = line.strip().removeprefix("export ").partition("=")
                if sep and not name.startswith("#"):
                    env.setdefault(name.strip(), value.strip().strip("\"'"))


def load(env=None) -> Settings:
    if env is None:
        read_env_file()
        env = os.environ
    s = Settings(data_dir=Path(env.get("BAXI_DATA", "~/baxi2_data")).expanduser())
    s.key = env.get("BAXI_KEY", "").strip()
    s.ai = env.get("BAXI_AI", "practice").strip().lower()
    if s.ai not in ("practice", "sarvam"):
        raise SystemExit("BAXI_AI must be 'practice' or 'sarvam'")
    s.chat_rupees = float(env.get("BAXI_CHAT_RUPEES", s.chat_rupees))
    s.daily_rupees = float(env.get("BAXI_DAILY_RUPEES", s.daily_rupees))
    s.emails_a_day = int(env.get("BAXI_EMAILS_A_DAY", s.emails_a_day))
    s.send_email = env.get("BAXI_SEND_EMAIL", "off").strip().lower() == "on"
    s.tz = ZoneInfo(env.get("BAXI_TZ", "Asia/Kolkata"))
    s.session_minutes = float(env.get("BAXI_SESSION_MINUTES", s.session_minutes))
    s.offer_gap = 60 * float(env.get("BAXI_OFFER_GAP_MINUTES", s.offer_gap / 60))
    s.settle = 60 * float(env.get("BAXI_SETTLE_MINUTES", s.settle / 60))
    s.wake = env.get("BAXI_WAKE", "on").strip().lower() != "off"
    s.nudges = env.get("BAXI_NUDGES", "on").strip().lower() != "off"
    return s


@dataclass
class Person:
    name: str                      # must match the name in the face model
    language: str = "en-IN"        # what Baxi's own rules and sentences use
    speaks: str = ""               # one of TRANSLATED, if they speak that instead
    email: str = ""                # the address their emails are sent from
    password_env: str = ""         # NAME of the variable holding their email app password
    calendar_token: str = ""       # path to their own google_token.json
    colour: str = ""               # their screen colour, like "#50b4ff"; empty = Baxi picks one


def give_colours(people) -> dict:
    """{name: "#rrggbb"}. Chosen colours first, then the unused ones in order."""
    out = {}
    for p in people.values():
        if p.colour:
            c = p.colour.lower()
            if not re.fullmatch(r"#[0-9a-f]{6}", c):
                raise SystemExit(f"{p.name}: colour must look like #50b4ff")
            r, g, b = bytes.fromhex(c[1:])
            if .299 * r + .587 * g + .114 * b < 130:
                raise SystemExit(f"{p.name}: that colour is too dark for the black screen")
            out[p.name] = c
    free = [c for c in COLOURS if c not in out.values()] or list(COLOURS)
    rest = [name for name in people if name not in out]
    return out | {name: free[i % len(free)] for i, name in enumerate(rest)}


def load_people(path) -> dict:
    """people.json -> {name: Person}. Holds no passwords, only where to find them."""
    people = {}
    for name, d in json.loads(Path(path).read_text("utf-8")).items():
        p = Person(name=name, **d)
        if p.language in TRANSLATED:
            p.language, p.speaks = "en-IN", p.language
        if p.language not in LANGUAGES:
            raise SystemExit(f"{name}: language must be one of {', '.join(LANGUAGES + TRANSLATED)}")
        people[name] = p
    return people

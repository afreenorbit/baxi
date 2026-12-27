"""You come first: a warm hello, and nothing about tasks until you have settled in, or ask."""
import pytest
from baxi import words

from conftest import Robot


@pytest.fixture
def home(tmp_path):
    """Settling in takes 10 minutes, as in real life. Two things are waiting on the list."""
    r = Robot(tmp_path)
    r.settings.settle = 600
    today = r.a.today().isoformat()
    for title in ("Revise IPL final", "DBMS report"):
        task = r.store.add_task("Afreen", title, "learn" if "IPL" in title else "work", deadline=today)
        r.a.prepare(task)
    return r


def mentions_a_task(text):
    return any(w in text.lower() for w in ("ipl", "dbms", "report", "revise", "list", "due", "task"))


def test_it_says_hello_and_nothing_about_tasks_for_ten_minutes(home):
    home.sit("Afreen", seconds=590)
    heard = home.hello + home.said()
    assert "Good morning, Afreen" in heard and "How are you feeling?" in heard and not mentions_a_task(heard)
    assert home.a.mode == "idle"


def test_the_screen_shows_no_tasks_while_you_settle_in(home):
    home.sit("Afreen", seconds=15)
    for _ in range(120):
        home.sit("Afreen", seconds=1)
        screen = home.screen()
        assert screen["kind"] in ("face", "clock", "greeting") and not screen.get("title")


def test_later_it_tells_the_day_gently(home):
    home.sit("Afreen", seconds=604)
    said = home.said()
    assert said.startswith("Whenever you're ready, Afreen") and "No rush" in said and "DBMS report" in said


def test_after_a_restart_it_still_says_hello_first(home, tmp_path):
    home.sit("Afreen")
    again = Robot(tmp_path)
    again.settings.settle = 600
    again.t = home.t + 60
    again.sit("Afreen", seconds=120)
    heard = again.hello + again.said()
    assert "Afreen" in again.hello and "?" in again.hello and "morning" not in again.hello and not mentions_a_task(heard)


def test_a_short_walk_gets_a_short_hello(home):
    home.sit("Afreen")
    home.leave()
    home.sit("Afreen", seconds=60)
    assert home.hello == "Welcome back, Afreen." and not mentions_a_task(home.said())


def test_asking_works_straight_away(home):
    home.sit("Afreen")
    assert "DBMS report" in home.say("What should I do now?") and home.a.mode == "offered"


@pytest.mark.parametrize("said", ["I'm really sad right now", "I had a long day", "I am feeling too tired man", "बहुत थक गया हूँ", "ತುಂಬಾ ಬೇಸರ ಆಗಿದೆ"])
def test_a_hard_day_means_kindness_and_no_tasks_for_half_an_hour(home, monkeypatch, said):
    home.sit("Afreen", seconds=590)
    home.said()
    seen = {}
    monkeypatch.setattr(home.ai, "chat", lambda messages, n=0: seen.update(system=messages[0]["content"]) or "[love] I'm here with you.")
    monkeypatch.setattr(home.ai, "_understand", lambda *a: dict(intent="chat", title="", kind="work", recipient="", about="", deadline="", time=""))
    assert home.say(said) == "I'm here with you." and "Do NOT mention tasks" in seen["system"]
    home.sit("Afreen", seconds=1700)
    assert not mentions_a_task(home.said())


def test_what_you_just_gave_it_is_told_as_soon_as_it_is_ready(home):
    """You asked for it, so a first page made in seconds must not lie there unseen until you've settled in."""
    home.sit("Afreen", seconds=5)
    home.said()
    home.say("I have to finish my lab report by Friday")
    home.sit("Afreen", seconds=3)
    assert home.a.mode == "idle" and not home.said()         # still being made
    home.work()
    home.sit("Afreen", seconds=3)
    said = home.said()
    assert "lab report" in said and home.a.mode == "offered" and "DBMS" not in said and "IPL" not in said      # the older ones still wait


def test_after_that_one_the_older_ones_still_wait(home):
    home.sit("Afreen", seconds=5)
    home.say("I have to finish my lab report by Friday")
    home.work()
    home.sit("Afreen", seconds=3)
    home.said()
    home.say("not now")
    home.sit("Afreen", seconds=400)
    assert not mentions_a_task(home.said())


def test_a_hard_day_is_kinder_than_a_finished_page(home, monkeypatch):
    home.sit("Afreen", seconds=5)
    home.say("I have to finish my lab report by Friday")
    monkeypatch.setattr(home.ai, "chat", lambda messages, n=0: "[love] I'm here with you.")
    monkeypatch.setattr(home.ai, "_understand", lambda *a: dict(intent="chat", title="", kind="work", recipient="", about="", deadline="", time=""))
    home.say("I'm really sad right now")
    home.work()
    home.sit("Afreen", seconds=1700)
    assert not mentions_a_task(home.said())


def test_ordinary_words_are_not_a_hard_day():
    assert not any(words.feels_low(x) for x in ("I finished the report", "Who won the final?", "add a meeting at 5", "I feel great"))


def test_a_reminder_for_an_event_still_comes(home):
    import datetime as dt
    home.sit("Afreen")
    home.said()
    assert home.a.remind("Afreen", {"title": "Lab quiz", "start": home.a.now() + dt.timedelta(minutes=5)}, 5)
    assert "Lab quiz starts in 5 minutes" in home.said()

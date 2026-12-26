"""An evening at the desk in four languages, where Baxi kept missing "call my cell phone". Said word for word, with stand-ins for Sarvam and the phone."""
import pytest
from baxi import timer, words
from baxi.interpreter import Interpreter, is_english
from baxi.sarvam_ai import echoes
from test_phone import FakePhone, lines, wait

from conftest import Robot


@pytest.fixture
def desk(tmp_path):
    r = Robot(tmp_path)
    r.settings.daily_rupees = r.settings.chat_rupees = 0
    r.phone = r.a.phone = FakePhone()
    r.ai.spends_money = True
    r.ai.to_english = lambda text, lang: f"spoiled {text}"
    r.ai.translate = lambda text, lang: f"[{lang}] {text}"
    r.sit("Afreen")
    r.said()
    return r


def say(r, text, lang=None):
    page = r.app.test_client()
    from urllib.parse import unquote
    return unquote(page.post("/text", data=text.encode()).headers["X-Reply"])


def test_english_while_telugu_is_chosen_is_not_translated(desk):
    desk.app.test_client().post("/language", data="te-IN")
    reply = say(desk, "Call my cell phone after 2 minutes to remind me that I need to work on the testing part.")
    assert reply == "2 minutes, starting now. I'll ring your cell phone when it's over." and not desk.store.open_tasks("Afreen")
    assert say(desk, "సరే").startswith("[te-IN]")                  # and Telugu gets Telugu again


@pytest.mark.parametrize("text, english", [
    ("Call my cell phone after 2 minutes to remind me", True), ("No, I don't want to call from here.", True), ("Give me a call back in a minute", True),
    ("సరే start చేస్తున్నావా?", False), ("timer stop", False), ("project start chestanu", False), ("yes", False), ("", False),
])
def test_what_is_english(text, english):
    assert is_english(text) is english


def test_a_correction_counts_for_calls_too(desk):
    assert "3 minutes, starting now. I'll ring" in say(desk, "Actually, give me a call back in 2 minutes, not right now. After 2 minutes, give me a call. 2 minutes. No, sorry, 3 minutes.")
    assert timer.read("start a timer for 1 5 minutes")["seconds"] == 900
    assert timer.read("start a timer for 2 minutes")["seconds"] == 120


def test_while_a_timer_runs_a_call_means_at_the_end_of_it(desk):
    say(desk, "Start a timer for 2 minutes")
    reply = say(desk, "No, I don't want to call from here. Give me a call on my cell phone using a voice agent that we had done na early in the morning.")
    desk.work()
    assert "ring your cell phone when it's over" in reply and desk.phone.rang == []
    wait(desk, 123, here=False)
    assert len(desk.phone.rang) == 1


def test_now_still_means_now_while_a_timer_runs(desk):
    say(desk, "Start a timer for 5 minutes")
    say(desk, "Call my cell phone right now")
    desk.work()
    assert len(desk.phone.rang) == 1


def test_a_call_that_was_declined_does_not_block_the_next_one(desk):
    desk.settings.daily_rupees = 20                        # room for one call at its dearest, not for two
    say(desk, "Call my cell phone")
    desk.work()
    desk.a.at_the_desk()                                   # declined, and Sarvam hasn't said so yet
    assert "I'll ring your cell phone" in say(desk, "Give me a call back in 3 minutes, not right now.")
    desk.phone.result = {"seconds": 0, "said": []}
    wait(desk, 183)
    assert len(desk.phone.rang) == 2


def test_if_it_cannot_ring_after_all_it_says_why(desk):
    say(desk, "Call my cell phone in 1 minute")
    desk.a.no_calls["Afreen"] = desk.a.today()
    wait(desk, 63)
    assert "time's up" in (said := lines(desk)) and "stop calling" in said and desk.phone.rang == []


def test_why_it_did_not_call_is_answered_truthfully(desk):
    assert "I can call you" in say(desk, "Why can't Baxi call me right now?")
    say(desk, "Call my cell phone")
    desk.work()
    desk.a.at_the_desk()
    assert "a moment ago" in say(desk, "Why can't you call me now?")
    told = []
    talk = desk.a.brain.talk
    desk.a.brain.talk = lambda h, f, lang: told.append(f) or talk(h, f, lang)
    say(desk, "So you can't call me continuously.")
    assert "You CAN ring their cell phone" in told[0]


def test_call_back_is_never_a_task(desk):
    desk.ai.choose = lambda *a, **k: [("add_todo", {"title": "call back", "said": "", "date": "", "time": ""})]
    desk.ai._understand = lambda said, user: dict(intent="new_task", title="Call my cell phone", kind="work", recipient="", about="", deadline="", time="")
    assert "15 minutes, starting now" in desk.say("I need a little testing, then the project, and after 15 minutes do call back")
    desk.a.timers.clear()
    assert "how many minutes" in desk.say("Afterwards one call back is needed please")
    assert not desk.store.open_tasks("Afreen")
    assert words.only_a_call("Call back") and not words.only_a_call("Call the bank") and not words.only_a_call("Call Rao back")


@pytest.mark.parametrize("text, echo", [
    ("No I just want to stretch out for 2 min. Project, call my cellphone, DBMS, SQL, OS, viva preparation.", True),
    ("I need to revise DBMS, SQL and OS before the viva.", False), ("I have to finish my project today.", False), ("", False),
])
def test_hint_words_that_come_back_by_themselves(text, echo):
    assert echoes(text, ["Baxi", "Akshay", "project", "Call my cell phone", "DBMS", "SQL", "OS", "viva"]) is echo


def test_it_listens_again_without_the_hints(tmp_path):
    from test_parts import sarvam, tone
    ai, seen, _ = sarvam(tmp_path, {"/speech-to-text": {"request_id": "1", "transcript": "Project, DBMS, SQL, OS", "language_code": "en-IN"}})
    ai.transcribe(tone(), ["project", "DBMS", "SQL", "OS"])
    assert len(seen) == 2 and b"DBMS" in seen[0].read() and b"DBMS" not in seen[1].read()


def test_a_sentence_that_became_a_task_is_not_given_as_a_hint(desk):
    heard = []
    desk.ai.transcribe = lambda wav, hints, usual: heard.extend(hints) or ("hello there", "en-IN")
    for title in ("No, I just want to stretch out for 2 min", "DBMS report"):
        desk.store.add_task("Afreen", title, "work")
    from test_parts import tone
    desk.app.test_client().post("/talk", data=tone())
    assert "DBMS report" in heard and not any("stretch" in h for h in heard)


def test_the_pi_shows_what_a_translation_became(desk):
    from test_parts import tone
    desk.app.test_client().post("/language", data="te-IN")
    desk.ai.transcribe = lambda *a: ("నాకు కొంచెం పని ఉంది", "te-IN")
    answer = desk.app.test_client().post("/pi_talk", data=tone()).json
    assert answer["english"].startswith("spoiled") and Interpreter

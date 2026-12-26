"""The filmed run on the robot: what it got wrong, said again word for word. Stand-ins for Sarvam and the phone."""
import datetime as dt

import pytest
from baxi import dates, words
from test_phone import FakePhone, wait

from conftest import Robot


@pytest.fixture
def desk(tmp_path):
    r = Robot(tmp_path)
    r.phone = r.a.phone = FakePhone()
    r.sit("Afreen")
    r.said()
    return r


def viva(r):
    r.a._set("viva", 240, lang="en-IN", questions=[{"q": f"Question about {x}?", "a": x, "topic": x} for x in ("soil", "rain", "sun")], marks=[])
    r.a._viva_ask()


@pytest.mark.parametrize("said", [
    "No, I just don't want to take viva right now. I am really in a bad mood. Please not now.", "No, stop. I don't want to answer anymore. Quit, quit, quit.",
    "Stop.", "Please stop the viva.", "I don't want to continue", "No more questions please", "Not now", "मुझे अभी viva नहीं देना", "ಈಗ viva ಬೇಡ"])
def test_a_viva_stops_when_they_say_so(desk, said):
    viva(desk)
    assert "stopped the viva" in desk.say(said) and desk.a.mode == "idle"


@pytest.mark.parametrize("said", ["The stop and wait protocol sends one frame at a time.", "Plants stop growing without rain.", "They quit the final over because of rain",
                                  "It does not want water now, it needs sun", "No, it was Sikkim", "I think it is the end of the river"])
def test_answers_that_only_sound_like_stopping(desk, said):
    viva(desk)
    desk.say(said)
    assert desk.a.mode in ("viva", "confirm_viva") and not words.stops_viva(said)


def test_a_note_in_one_breath(desk):
    said = "Take a note. I met Abhishek on Tuesday. No, sorry, it was on Friday."
    assert "It's in your notes: I met Abhishek" in desk.say(said) and not desk.store.open_tasks("Afreen")
    assert "30 seconds, starting now" in desk.say("Okay, take a note. Never mind, can you start a timer for thirty seconds?")
    assert len(desk.a.wellness.day("Afreen", desk.a.today())["notes"]) == 1


def test_dictate_tidies_a_note_said_in_one_breath(desk):
    from test_parts import tone
    desk.ai.transcribe = lambda *a: ("Take a note. I met Abhishek on Tuesday. No, sorry, it was on Friday.", "en-IN")
    desk.ai.dictate = lambda *a: ("Take a note. I met Abhishek on Friday.", "en-IN")
    desk.app.test_client().post("/talk", data=tone())
    assert [t for _, t in desk.a.wellness.day("Afreen", desk.a.today())["notes"]] == ["I met Abhishek on Friday."]


@pytest.mark.parametrize("said", ["take a note", "I have to take a note of the attendance", "Take note of this", "a note about Abhishek"])
def test_not_a_note_in_one_breath(said):
    assert words.note_inside(said) == ""


@pytest.mark.parametrize("said, hour, minute", [("tomorrow at five p.m.", 17, 0), ("at half past six pm", 18, 30), ("eleven a.m.", 11, 0), ("nine thirty p.m.", 21, 30), ("quarter past two p.m.", 14, 15)])
def test_times_written_in_letters(said, hour, minute):
    assert dates.read_time(said) == dt.time(hour, minute)


def test_letters_that_are_not_times():
    assert not dates.mentions_time("I have five problems") and not dates.mentions_time("one more thing")


def test_a_call_asked_for_during_another_question_is_really_made(desk):
    desk.a._set("confirm_move", 60, lang="en-IN", event={}, start=desk.a.now(), new=desk.a.now())
    reply = desk.say("Call my cellphone in one minute. No, sorry, two minutes. No, sorry, let it be at one minute.")
    assert "haven't changed your calendar" in reply and "1 minute, starting now. I'll ring your cell phone" in reply
    wait(desk, 63)
    assert len(desk.phone.rang) == 1


@pytest.mark.parametrize("said", ["Okay. uh Don't call me because my video video will get interrupted. Cancel the plan.", "No, delete the call plan. Don't call me."])
def test_dont_call_me_takes_the_call_off_and_nothing_else(desk, said):
    desk.a.prepare(desk.store.add_task("Afreen", "Revise WPL winner", "learn"))
    desk.say("Call my cell phone in one minute")
    assert "won't call you" in desk.say(said) and desk.a.mode == "idle"
    wait(desk, 70)
    assert desk.phone.rang == [] and len(desk.store.open_tasks("Afreen")) == 1
    assert "ring your cell phone" in desk.say("Call my cell phone in one minute")      # only that call was off, not the whole day


def test_stop_calling_me_holds_for_the_day(desk):
    desk.say("Stop calling me today")
    assert "stop calling" in desk.say("Call my cell phone in one minute")


def test_asking_about_a_call_is_answered_and_never_starts_one(desk):
    assert "no call planned" in desk.say("Are you gonna call me now or not?")
    desk.say("Call my cell phone in one minute")
    assert "ring your phone in" in desk.say("When are you going to call me?") and desk.phone.rang == []


@pytest.mark.parametrize("said, seconds, about", [
    ("Schedule a call for me in the next 20 seconds to remind me about my meetup with my friend Afreen.", 20, "your meetup with your friend Afreen"),
    ("Give me a call back in 20 minutes reminding my meet up with my friend Afreen.", 1200, "your meet up with your friend Afreen"),
    ("After 30 seconds give me a call regarding my meetup with my friend Afreen.", 30, "your meetup with your friend Afreen"),
])
def test_the_call_says_what_it_is_about(desk, said, seconds, about):
    assert "ring your cell phone" in desk.say(said)
    wait(desk, seconds + 3)
    (_, told), = desk.phone.rang
    assert f"remind you about {about}" in told["hello"] and "Backsy" in told["hello"]


def test_a_call_with_someone_else_is_an_event():
    assert not words.plans_call("Schedule a call with Rao tomorrow at 5 PM") and words.plans_call("Schedule a call for me in 20 seconds")


def test_a_promise_in_friendly_talk_becomes_the_real_thing_or_a_question(desk):
    desk.a.brain.talk = lambda *a: ("happy", "I will call your cell phone in one minute.", [])
    assert "1 minute, starting now. I'll ring" in desk.say("a buzz in 1 minute would be lovely")
    desk.a.timers.clear()
    assert "how many minutes" in desk.say("that would be lovely some day")
    assert not words.promises("I can't call you, but I will call it a day.") and words.promises("Sure, I'll call you in a minute.")

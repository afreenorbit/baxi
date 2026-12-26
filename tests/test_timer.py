"""Timers, and a conversation that really went wrong at the desk: Baxi pushed revision each time it was asked for a timer."""
import pytest
from baxi import timer, words

from conftest import Robot

# (what they said, seconds). The first six are from the real conversation.
STARTS = [
    ("uh, start a timer of 2 minutes. I'll stretch by then, I'll walk around for few minutes and I'll get back to you. Just call me when your time is up.", 120),
    ("No, I just want to stretch out for 2 minutes, start a timer for 2 minutes and then call me back again. I'm going now. Bye.", 120),
    ("Start a timer for two minutes.", 120),
    ("Start a timer of two minutes now.", 120),
    ("Start a matter of two minutes. I want to stretch out a bit.", 120),
    ("Okay, book that and start a timer of 2 minutes. I really need to stretch now. It's been a long time since I've been sitting in front of my laptop. "
     "Please, please start a timer of 2 minutes. No nonsense, nothing.", 120),
    ("set a 10 minute timer", 600), ("Timer for 90 seconds", 90), ("Can you please set a timer for twenty five minutes?", 1500),
    ("start a timer for half an hour", 1800), ("set a timer for an hour and a half", 5400), ("timer, 1 minute 30 seconds", 90),
    ("Start a timer. Five minutes.", 300), ("I've been sitting for 10 hours, start a timer for 2 minutes", 120), ("start a 2-minute timer", 120),
    ("two and a half minutes timer please", 150), ("cancel the revision and start a timer for 3 minutes", 180),
    ("I want to stretch out for a few minutes", 300), ("I need a 5 minute break", 300), ("let me walk around for ten minutes", 600),
    ("call me back in 5 minutes", 300), ("wake me up after 20 minutes", 1200), ("give me two minutes", 120), ("set 15 minutes please", 900),
    ("दो मिनट का टाइमर लगाओ", 120), ("10 मिनट का timer लगा दो", 600), ("मुझे पाँच मिनट आराम करना है", 300), ("आधा घंटा का टाइमर लगाओ", 1800),
    ("do minute ka timer lagao", 120),
    ("ಎರಡು ನಿಮಿಷದ ಟೈಮರ್ ಹಾಕು", 120), ("ಹತ್ತು ನಿಮಿಷ ಟೈಮರ್ ಇಡಿ", 600), ("eradu nimisha timer haaku", None),
]
NOT_TIMERS = [
    "What is a timer?", "How do I start a timer in Arduino?", "I have to finish my timer project by Monday", "I have to start the timer assignment",
    "I have a meeting in 20 minutes", "I walked for 10 minutes", "I've been sitting for more than 10 hours", "let's start", "start the revision",
    "add a walk tomorrow at 5 PM for 30 minutes", "remind me in 10 minutes to call mum", "start 5 minutes of revision", "book 30 minutes for DBMS",
    "the match lasted 90 minutes", "I slept for 5 hours", "hello Baxi", "don't start a timer", "find me 30 minutes to study", "", "2 minutes",
]


@pytest.mark.parametrize("said, seconds", STARTS)
def test_every_way_of_asking(said, seconds):
    got = timer.read(said)
    if seconds is None:                                    # "nimisha" in English letters: asking how long is fine, revision is not
        assert got["do"] in ("ask", "start")
    else:
        assert got and got["do"] == "start" and got["seconds"] == seconds, got


@pytest.mark.parametrize("said", NOT_TIMERS)
def test_what_is_not_a_timer(said):
    assert timer.read(said) is None


def test_after_an_offer_minutes_mean_the_work():
    assert timer.read("give me five minutes", working=True) is None
    assert timer.read("start a timer for five minutes", working=True)["seconds"] == 300


@pytest.mark.parametrize("said, do", [
    ("stop the timer", "stop"), ("cancel the timer please", "stop"), ("टाइमर बंद करो", "stop"), ("ಟೈಮರ್ ನಿಲ್ಲಿಸು", "stop"),
    ("how much time is left on the timer?", "left"), ("how much time is left?", "left"), ("two more minutes", "more"), ("End the time. End the time now.", "stop"), ("stop it", "stop"), ("The timer is still running. End the timer now.", "stop"), ("start a timer", "ask"), ("timer", "ask"),
])
def test_a_running_timer(said, do):
    assert timer.read(said, running=True)["do"] == do


@pytest.mark.parametrize("said, seconds", [("two", 120), ("5 minutes", 300), ("for ten minutes please", 600), ("दो", 120)])
def test_the_answer_to_how_long(said, seconds):
    assert timer.read(said, asked=True)["seconds"] == seconds


def test_lengths_are_said_properly():
    assert [timer.spoken(s, "en-IN") for s in (60, 120, 90, 5400)] == ["1 minute", "2 minutes", "1 minute 30 seconds", "1 hour 30 minutes"]
    assert timer.spoken(120, "hi-IN") == "2 मिनट" and timer.spoken(120, "kn-IN") == "2 ನಿಮಿಷ"


@pytest.mark.parametrize("said", ["cancel my meeting", "don't stop it", "stop, I want to tell you something", "I need to end this chapter"])
def test_a_running_timer_is_not_stopped_by_accident(said):
    assert timer.read(said, running=True) is None


def test_the_ai_is_told_about_a_running_timer_so_it_cannot_say_it_is_over(tmp_path):
    r, told = Robot(tmp_path), []
    r.sit("Afreen")
    r.say("set a timer for 30 minutes")
    talk = r.a.brain.talk
    r.a.brain.talk = lambda h, f, lang: told.append(f) or talk(h, f, lang)
    r.say("tell me something nice")
    assert "30 minutes left" in told[0] and "Never say that it is over" in told[0]
    assert "stopped the timer" in r.say("End the time. End the time now.") and not r.a.timers


@pytest.mark.parametrize("said, do", [("I have a meeting in 20 minutes. Start a timer.", "ask"), ("I've been out for 2 hours. Start a timer.", "ask"),
                                      ("I'm going out for 30 seconds. Start the timer.", "start")])
def test_a_time_from_another_sentence_only_when_it_is_about_the_timer(said, do):
    assert timer.read(said)["do"] == do

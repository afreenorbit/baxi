"""The conversation that went wrong at the desk, replayed. The stand-in AI makes the same mistakes the real one made, so the fixed rules must hold."""
import re

import pytest
from baxi import words

from conftest import Robot


@pytest.fixture
def desk(tmp_path):
    r = Robot(tmp_path)
    today = r.a.today().isoformat()
    for title in ("Revise IPL final result", "Cricket viva practice"):
        r.a.prepare(r.store.add_task("Afreen", title, "learn", deadline=today))
    r.sit("Afreen")
    r.said()

    def understand(said, user):                            # what Sarvam answered that night
        out = dict(intent="chat", title="", kind="work", recipient="", about="", deadline="", time="")
        if re.search(r"\bstart\b", said, re.I):
            out["intent"] = "start"
        elif re.search(r"need to|want to", said, re.I):
            out |= {"intent": "new_task", "title": "hackathons" if "hackathon" in said else "", "deadline": today}
        return out
    r.ai._understand = understand
    r.talked = []
    chat = r.a.brain.talk
    r.a.brain.talk = lambda h, f, lang: r.talked.append(f) or chat(h, f, lang)
    return r


def titles(r):
    return [t["title"] for t in r.store.open_tasks("Afreen")]


def pushes(text):
    return any(w in text for w in ("IPL", "Cricket", "Shall we do", "Shall I book", "making a start"))


SAID = [
    "uh, start a timer of 2 minutes. I'll stretch by then, I'll walk around for few minutes and I'll get back to you. Just call me when your time is up.",
    "No, I just want to stretch out for 2 minutes, start a timer for 2 minutes and then call me back again. I'm going now. Bye.",
    "Start a timer for two minutes.",
    "Start a timer of two minutes now.",
    "Start a matter of two minutes. I want to stretch out a bit.",
    "Okay, book that and start a timer of 2 minutes. I really need to stretch now. Please, please start a timer of 2 minutes. No nonsense, nothing.",
]


@pytest.mark.parametrize("offered_first", [False, True])
@pytest.mark.parametrize("said", SAID)
def test_a_timer_is_a_timer(desk, said, offered_first):
    if offered_first:
        assert "Shall we" in desk.say("let's start")
    before = titles(desk)
    reply = desk.say(said)
    assert "2 minutes, starting now" in reply and not pushes(reply)
    assert titles(desk) == before and desk.screen()["kind"] == "countdown" and desk.a.mode == "idle"


def test_the_whole_conversation_without_one_push(desk):
    before = titles(desk)
    for said in ["I'm feeling awesome bro. How are you?",
                 "Actually I thought of enjoying a lot today by watching movies and stuff. But kind of change of plans because I need to work on my hackathons. It's been so "
                 "tiring with the past few days that I'm sitting in front of laptop for more than 10 plus hours and it's really too exhausting for me right now. Hmm, that's it.",
                 "What did you understand from my previous sentence? I was just telling you about how I felt, but you are telling me something different.",
                 SAID[0], "Cancel the revision.", SAID[3], SAID[4], SAID[5]]:
        assert not pushes(desk.say(said)), said
    assert titles(desk) == before
    assert "Do NOT mention tasks" in desk.talked[1]


def test_it_calls_when_time_is_up_and_stays_quiet_until_then_and_after(desk):
    desk.say("start a timer for 2 minutes")
    desk.sit("Afreen", seconds=118)
    assert desk.said() == "" and desk.screen()["left"] <= 2
    desk.sit("Afreen", seconds=3)
    assert "Afreen, time's up! That was 2 minutes." == desk.said()
    desk.sit("Afreen", seconds=60)
    assert "time's up" not in desk.said() and not pushes(desk.said())      # they're here, so it isn't repeated
    desk.sit("Afreen", seconds=600)
    assert not pushes(desk.said())


def test_it_calls_someone_who_walked_away_three_times_at_most(desk):
    desk.say("I want to stretch for 5 minutes")
    desk.leave()
    assert desk.screen()["kind"] == "countdown"            # still counting for them
    heard = []
    for _ in range(400):
        desk.t += 1
        desk.a.seen([], 0)
        desk.a.tick()
        while line := desk.a.next_line():
            heard.append(line.text)
    assert heard == ["Afreen, time's up! That was 5 minutes."] * 3


def test_coming_back_stops_the_calls_and_nobody_else_sees_the_timer(desk):
    desk.say("start a timer for 4 minutes")
    desk.leave()
    desk.sit("Akshay")
    assert desk.screen()["kind"] != "countdown"
    desk.leave()
    desk.sit("Afreen")
    assert desk.a.person == "Afreen" and desk.screen()["kind"] in ("countdown", "greeting", "today")
    desk.sit("Afreen", seconds=300)
    assert desk.said().count("time's up") <= 1


def test_stop_more_left_and_how_long(desk):
    assert "For how many minutes" in desk.say("start a timer")
    assert "3 minutes, starting now" in desk.say("three")
    assert "3 minutes left" in desk.say("how much time is left?")
    assert "5 minutes left now" in desk.say("two more minutes")
    assert "stopped the timer" in desk.say("stop the timer") and desk.screen()["kind"] != "countdown"
    assert "No timer" in desk.say("stop the timer")
    desk.say("start a timer")
    assert not pushes(desk.say("no, leave it"))


@pytest.mark.parametrize("no", ["No, I just want to stretch out a bit.", "No. I'm really exhausted, let me rest.", "later", "I'll do it later, okay?", "no, not now"])
def test_no_is_no_for_every_task(desk, no):
    desk.say("let's start")
    before = titles(desk)
    assert not pushes(desk.say(no)) and titles(desk) == before
    desk.sit("Afreen", seconds=15 * 60)
    assert not pushes(desk.said())


def test_no_with_something_new_to_do_is_still_heard(desk):
    del desk.ai._understand
    desk.say("let's start")
    desk.say("No, I have to finish the DBMS report first")
    assert any("DBMS" in t for t in titles(desk))


def test_tired_talk_is_not_a_task_but_a_deadline_is(desk):
    del desk.ai._understand
    before = titles(desk)
    desk.say("I'm so exhausted, I need to work on my hackathon all night")
    assert titles(desk) == before
    desk.say("I'm tired but I have to submit the DBMS report tomorrow")
    assert len(titles(desk)) == len(before) + 1


def test_got_you_wrong_offers_to_take_it_off(desk):
    before = titles(desk)
    desk.say("I need to work on my hackathons")
    assert "hackathons" in titles(desk)
    reply = desk.say("I was just telling you about how I felt")
    assert "sorry" in reply and "hackathons" in reply and "hackathons" in titles(desk)     # nothing goes without a yes
    desk.say("yes")
    assert titles(desk) == before


def test_starting_the_one_they_name(desk):
    desk.a.prepare(desk.store.add_task("Afreen", "Lab record", "work"))
    reply = desk.say("let's start the lab record")
    assert "Lab record" in reply and "IPL" not in reply


def test_timer_during_a_question_to_send_or_book_never_counts_as_yes(desk):
    desk.a._set("confirm_add", 60, lang="en-IN", title="x", start=desk.a.now(), minutes=30)
    reply = desk.say("yes add it and start a timer for 2 minutes")
    assert "haven't changed your calendar" in reply and "2 minutes" in reply and desk.calendar.added == []


@pytest.mark.parametrize("said, talking", [
    ("I just want to stretch out a bit", True), ("I'm exhausted after ten hours", True), ("I need to rest", True), ("मैं बहुत थक गया हूँ", True), ("ನನಗೆ ತುಂಬಾ ಸುಸ್ತಾಗಿದೆ", True),
    ("I'm tired, cancel my meeting", False), ("I'm tired, what do I have today?", False), ("add gym tomorrow", False), ("I want to learn to relax", False),
    ("I'm sick, please send the email to Rao", False), ("I have to finish my report", False),
])
def test_only_talking(said, talking):
    assert words.only_talking(said) is talking


# ---- the next evening at the desk: much better, but these still went wrong ----
def give_document(r):
    r.a.documents["Afreen"] = {"name": "cricket.pdf", "text": "India won the final by 96 runs. " * 20, "summary": "Cricket.", "points": []}


def test_wanting_a_viva_is_not_a_task(desk):
    before = titles(desk)
    said = ("I was thinking, yeah, I was thinking ki I want to take a viva of 3 questions based on the PDF I'm gonna give you. You're gonna ask me questions based on the "
            "PDF only, nothing more than that. Okay, fine.")
    assert "Show me your notes" in desk.say(said) and titles(desk) == before
    give_document(desk)
    assert "Question 1" in desk.say(said) and titles(desk) == before


def test_yes_to_a_sip_of_water_does_not_start_a_viva(desk):
    give_document(desk)
    desk.ai._understand = lambda said, user: dict(intent="viva", title="", kind="work", recipient="", about="", deadline="", time="")
    desk.a._remember("assistant", "Alright, no rush at all. Would you like to sip some water before you settle in?")
    assert "Question 1" not in desk.say("Yes.") and desk.a.mode == "idle"


def test_the_task_they_name_is_the_one_that_is_finished_or_removed(desk):
    today = desk.a.today().isoformat()
    for t in ("I was thinking ki I want to take", "Revise IPL 2026 Purple Cap"):
        desk.a.prepare(desk.store.add_task("Afreen", t, "learn", deadline=today))
    reply = desk.say("I am done with I was thinking ki I want to take learn. I have finished that to-do thing. You can remove that or you can mark it as I'm done.")
    assert "is done" in reply and "Purple Cap" in " ".join(titles(desk)) and not any("thinking" in t for t in titles(desk))
    desk.ai._understand = lambda said, user: dict(intent="forget_task", title="", kind="work", recipient="", about="", deadline="", time="")
    assert "IPL final result" in desk.say("Can you delete the IPL final result?")
    assert "Revise IPL final result" in desk.say("Market has I have completed the task.") and "Revise IPL final result" not in titles(desk)
    assert "Revise IPL 2026 Purple Cap" in titles(desk) and desk.a.mode != "confirm_forget"


@pytest.mark.parametrize("said, done", [
    ("I'm done with the lab record", 0), ("mark the lab record as completed", 0), ("I finished chapter 2 but I have to do the lab record", None),
    ("I haven't finished the lab record", None), ("the lab record is hard", None), ("I have completed the lab record", 0),
])
def test_what_counts_as_finished(said, done):
    assert words.done_with(said, ["Lab record", "DBMS report"]) == done


@pytest.mark.parametrize("said, name", [
    ("I was thinking ki I want to take a walk", "take a walk"), ("So, I have to finish the DBMS report by Monday", "finish the DBMS report by Monday"), ("yeah okay", ""),
])
def test_a_name_for_a_task_from_their_words(said, name):
    assert words.title_from(said) == name


def test_the_same_name_is_not_a_correction():
    from baxi.brain import same_names
    q = "Which team won IPL 2026 and who was the Player of the Match?"
    assert same_names(q, "RCB won IPL twenty twenty six and the winner was King Virat Kohli.", "You got the team right, but the Player of the Match was Virat Kohli with 75 not out.")
    assert not same_names(q, "RCB won and it was Rajat Patidar", "You got the team right, but the Player of the Match was Virat Kohli with 75 not out.")
    assert not same_names("How many runs did Sanju Samson score?", "Did he score 88 runs?", "You said 88 runs, but the correct score is 89.")
    assert not same_names("Who won the Purple Cap and how many wickets did they take?", "Kagiso Rabada, 28 or 27", "You got the player right, but Kagiso Rabada took 29.")

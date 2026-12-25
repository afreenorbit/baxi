"""A viva: Baxi asks questions from your document, marks what you say, and offers to put the weak topic on today's list."""
import pytest
from baxi import words
from baxi.brain import Brain, made_up_numbers
from baxi.sarvam_ai import AIError

from test_companion import give

PAGE = "Sikkim became fully organic in 2016. Composting turns kitchen waste into manure."
ASKED = """Q: Which state became fully organic?
A: Sikkim, in 2016.
T: Organic farming
Q: What does composting do?
A: It turns kitchen waste into manure.
T: Composting
Q: Why sort waste at home?
A: So that wet waste can be composted.
T: Sorting waste"""


class Marks:
    """Stands in for Sarvam: writes ASKED, then gives these marks in order."""

    def __init__(self, *marks):
        self.marks, self.calls = list(marks), []

    def __call__(self, job, system, user, max_tokens=0):
        self.calls.append((job, system, user))
        reply = ASKED if job == "viva" else self.marks.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def desk(robot, monkeypatch):
    robot.sit("Afreen")
    robot.said()
    give(robot, monkeypatch)
    robot.work()
    robot.said()
    robot.a.documents["Afreen"]["text"] = PAGE
    return robot


def mark(desk, monkeypatch, *marks):
    ai = Marks(*marks)
    monkeypatch.setattr(desk.ai, "write", ai)
    return ai


def test_a_whole_viva_ends_with_a_score_and_a_small_task(desk, monkeypatch):
    ai = mark(desk, monkeypatch, "RIGHT\nSikkim it is.", "PARTLY\nYou missed manure.")
    first = desk.say("Take my viva")
    assert "Question 1. Which state became fully organic?" in first and desk.screen()["kind"] == "viva"
    assert desk.a.status()["viva"] == {"n": 1, "total": 3, "question": "Which state became fully organic?", "marks": []}
    second = desk.say("It was Sikkim")
    assert second.startswith("Correct! Sikkim it is.") and "Question 2. What does composting do?" in second
    assert "SAID: It was Sikkim" in ai.calls[-1][2] and "ANSWER: Sikkim, in 2016." in ai.calls[-1][2]
    assert "Partly right. You missed manure." in desk.say("It does something with waste")
    before = len(ai.calls)
    end = desk.say("I don't know")
    assert len(ai.calls) == before                         # nothing to mark, so no credits
    assert "The answer is: So that wet waste can be composted." in end and "1 of 3 right. 1 partly right." in end
    assert "go over Sorting waste again. Shall I put it on today's list?" in end and desk.a.status()["yes_no"]
    assert not desk.store.open_tasks("Afreen")             # not before a yes
    assert "on today's list" in desk.say("yes")
    (task,) = desk.store.open_tasks("Afreen")
    assert task["title"] == "Revise Sorting waste" and task["kind"] == "learn" and task["prep"] == "ready"
    assert len(desk.store.steps(task["id"])) == 1 and desk.a.jobs.empty()


@pytest.mark.parametrize("answer, said", [("no", "haven't added"), ("maybe", "yes or no"), ("okay fine", "yes or no")])
def test_only_a_clear_yes_adds_the_topic(desk, monkeypatch, answer, said):
    mark(desk, monkeypatch, "WRONG\nIt is Sikkim.")
    for text in ("quiz me", "Kerala", "skip", "no idea"):
        desk.say(text)
    assert desk.a.mode == "confirm_viva" and said in desk.say(answer) and not desk.store.open_tasks("Afreen")


def test_all_right_asks_for_nothing(desk, monkeypatch):
    mark(desk, monkeypatch, *["RIGHT\nYes."] * 3)
    desk.say("Take my viva")
    end = [desk.say(x) for x in ("Sikkim", "makes manure", "to compost it")][-1]
    assert "All 3 right" in end and desk.a.mode == "idle" and desk.screen()["kind"] == "done"


def test_a_second_viva_brings_new_questions_if_there_are_any(desk, monkeypatch):
    ai = mark(desk, monkeypatch)
    desk.say("Take my viva")
    assert "stopped the viva" in desk.say("stop the viva") and desk.a.mode == "idle"
    assert "Which state" in desk.say("Take my viva")       # the stand-in only knows these three, so they come again
    assert "ASKED: Which state became fully organic?" in ai.calls[-1][2]
    desk.say("stop")
    monkeypatch.setattr(desk.ai, "write", lambda *a: ASKED + "\nQ: What is manure for?\nA: Feeding soil.\nT: Manure")
    assert "What is manure for?" in desk.say("Take my viva") and desk.a.status()["viva"]["total"] == 1
    desk.say("stop")
    monkeypatch.setattr(desk.ai, "write", lambda *a: "Sorry.")
    assert "couldn't make good questions" in desk.say("Take my viva") and desk.a.mode == "idle"


def test_when_marking_fails_the_same_question_still_waits(desk, monkeypatch):
    mark(desk, monkeypatch, AIError("x", "offline"), "RIGHT\nYes.")
    desk.say("Take my viva")
    assert "Wi-Fi" in desk.say("Sikkim") and desk.a.status()["viva"]["n"] == 1
    assert "Question 1." in desk.say("say that again please")
    assert "Question 2." in desk.say("Sikkim")


def test_a_viva_can_come_before_the_question_about_the_due_date(robot):
    robot.sit("Afreen")
    robot.said()
    robot.a.notice(b"%PDF", "application/pdf", "dbms.pdf")
    robot.work()
    robot.sit("Afreen", seconds=2)
    assert robot.a.mode == "confirm_date"
    assert "Question 1" in robot.say("Take my viva") and not robot.store.open_tasks("Afreen")
    robot.say("stop the viva")
    robot.said()
    robot.sit("Afreen", seconds=8)
    assert robot.a.mode == "confirm_date" and not robot.store.open_tasks("Afreen")


def test_a_viva_needs_a_document(robot):
    robot.sit("Afreen")
    robot.said()
    assert "Show me your notes" in robot.say("Take my viva") and robot.a.mode == "idle"


def test_a_viva_is_private_and_ends_when_someone_else_comes(desk, monkeypatch):
    mark(desk, monkeypatch)
    desk.say("Take my viva")
    desk.sit("Afreen", "Akshay")
    assert desk.a.mode == "idle" and desk.screen()["kind"] == "face" and "viva" not in desk.a.status()


def test_a_forgotten_viva_stops_and_a_forgotten_document_ends_it(desk, monkeypatch):
    mark(desk, monkeypatch)
    desk.say("Take my viva")
    desk.sit("Afreen", seconds=245)
    assert desk.a.mode != "viva" and "stopped the viva" in desk.said()
    desk.a._idle()
    desk.say("Take my viva")
    assert "forgotten" in desk.say("Forget this document") and desk.a.mode == "idle" and "document" not in desk.a.status()


def test_the_viva_keeps_the_language_it_began_in(desk, monkeypatch):
    mark(desk, monkeypatch, "RIGHT\nसही बात।")
    assert "सवाल 1" in desk.a.heard("मेरा viva लो", "hi-IN").text
    line = desk.a.heard("Sikkim", "en-IN")
    assert line.lang == "hi-IN" and "बिल्कुल सही" in line.text and "सवाल 2" in line.text


def test_practice_mode_can_do_a_whole_viva(desk):
    assert "Question 1" in desk.say("Take my viva")
    assert "Correct!" in desk.say("It is about database indexing") and "Practice marking" in desk.say("a title page")
    assert "Not quite" in desk.say("bananas")


# ---- checks on what the AI wrote ----
def brain(reply):
    class AI:
        def write(self, *a):
            return reply
    return Brain(AI(), None)


def test_questions_with_invented_numbers_or_gaps_are_dropped():
    text = ASKED.replace("in 2016", "in 2009") + "\nQ: Who wrote it?\nA: [name]\nT: Author"
    got = brain(text).viva({"name": "x", "text": PAGE}, "", [], "en-IN")
    assert [x["topic"] for x in got] == ["Composting", "Sorting waste"]
    assert made_up_numbers("costs 1,200 rupees", "about 1300") and not made_up_numbers("1200, for 3 reasons", "it is 1,200")


@pytest.mark.parametrize("text", ["1. Q: Why?\n A: Because.\n T: Reason", "**Q:** Why?\n**A:** Because.\n**T:** Reason", "Q1: Why?\nA1: Because.\nT1: Reason"])
def test_small_differences_in_layout_are_read(text):
    assert Brain._questions(text) == [{"q": "Why?", "a": "Because.", "topic": "Reason"}]


def test_marking_must_be_clear_and_true_to_the_answer():
    q = {"q": "When?", "a": "In 2016."}
    assert brain("**PARTLY**\nThe year was missing.").mark(q, "a while ago", "en-IN") == ("partly", "The year was missing.")
    assert brain("WRONG\nIt was in 1999.").mark(q, "x", "en-IN") == ("wrong", "")      # a made-up year is never read out
    with pytest.raises(AIError):
        brain("Good try!").mark(q, "x", "en-IN")


# ---- understanding ----
@pytest.mark.parametrize("said", ["Take my viva", "Baxi, take my viva please", "Can you take my viva?", "start the viva", "quiz me on Sikkim", "test me",
                                  "ask me three questions", "take my viva on unit 5", "Ask me five vivas based on the PDF that I just uploaded.", "Just ask me 3 questions now.", "mera viva lo", "मेरा viva लो", "मेरा वाइवा लीजिए।", "क्या तुम मेरा viva ले सकती हो?",
                                  "मुझसे सवाल पूछो", "ನನ್ನ viva ತಗೋ", "ನನಗೆ ಪ್ರಶ್ನೆ ಕೇಳು"])
def test_asking_for_a_viva(said):
    assert words.wants_viva(said)


@pytest.mark.parametrize("said", ["I have to prepare for my viva", "My viva is on Friday at 10", "add viva to my calendar", "when does the viva start?",
                                  "viva ho gaya", "मुझे viva की तैयारी करनी है", "मेरा viva कल है", "what questions does the report ask?", "I need to take a viva"])
def test_only_talking_about_a_viva(said):
    assert not words.wants_viva(said)


@pytest.mark.parametrize("said, stops, unknown", [("stop", True, False), ("stop the viva", True, False), ("बस करो", True, False), ("ಸಾಕು", True, False),
                                                  ("stop and wait protocol", False, False), ("band gap energy", False, False),
                                                  ("I don't know", False, True), ("मुझे नहीं पता", False, True), ("ಗೊತ್ತಿಲ್ಲ", False, True), ("no", False, True),
                                                  ("I'm not sure but maybe Sikkim", False, False), ("No, it is not organic", False, False)])
def test_stopping_not_knowing_and_answering(said, stops, unknown):
    assert (words.stops_viva(said), not words.stops_viva(said) and words.dont_know(said)) == (stops, unknown)


@pytest.mark.parametrize("said, n", [("Ask me five vivas based on the PDF that I just uploaded.", 5), ("ask me 2 questions", 2), ("Take my viva", 3), ("take my viva on unit 4", 3),
                                     ("ask me ten viva questions", 5), ("मुझसे पाँच सवाल पूछो", 5), ("from chapter 2 ask me four viva questions", 4)])
def test_how_many_questions(said, n):
    assert words.how_many(said) == n


def test_a_longer_viva_can_be_asked_for(desk, monkeypatch):
    five = ASKED + "".join(f"\nQ: Extra question {w}?\nA: Manure.\nT: Extra {w}" for w in ("one", "two"))
    monkeypatch.setattr(desk.ai, "write", lambda job, system, user, n=0: five)
    assert "5 questions" in desk.say("Ask me five vivas based on the PDF that I just uploaded.") and desk.a.status()["viva"]["total"] == 5


# ---- any wording, and a different viva each time ----
@pytest.mark.parametrize("said", ["Can you ask me something from this PDF?", "Give me some questions from the document", "Start asking me questions", "Let's do a viva",
                                  "I want you to test my knowledge", "Can we do the viva now?", "viva questions please",
                                  "Let's do another viva, five questions this time"])
def test_other_ways_of_asking_are_left_to_the_ai_and_start_a_viva(desk, monkeypatch, said):
    mark(desk, monkeypatch)
    assert words.maybe_viva(said) or words.wants_viva(said)
    assert "Question 1" in desk.say(said) and desk.a.mode == "viva" and not desk.store.open_tasks("Afreen")


def test_a_question_about_the_document_is_still_answered(desk, monkeypatch):
    monkeypatch.setattr(desk.ai, "write", lambda job, *a: "It became organic in 2016." if job == "document" else ASKED)
    assert desk.say("what does the document say about Sikkim?") == "It became organic in 2016." and desk.a.mode == "idle"


def test_each_viva_looks_at_another_part_of_the_document():
    parts, prompts = [f"Fact number {w} is about a very different thing." for w in "one two three four five six seven eight".split()], []

    class AI:
        def write(self, job, system, user, n):
            prompts.append(user)
            return ASKED
    b = Brain(AI(), None)
    for _ in range(12):
        b.viva({"name": "x", "text": PAGE + "\n" + "\n".join(parts)}, "", [], "en-IN")
    assert len({p.split("ASK ABOUT THESE: ")[1] for p in prompts}) > 6 and "don't copy them" in open(__import__("baxi.brain").brain.__file__, encoding="utf-8").read()


def test_numbers_said_in_words_count_as_said():
    assert not made_up_numbers("You said 97, but it was 96.", "ninety-seven runs. 96 runs") and made_up_numbers("ninety-seven", "96")
    q = {"q": "By how much?", "a": "By 96 runs."}
    assert brain("PARTLY\nYou said 97, but it was 96 runs.").mark(q, "by ninety-seven runs", "en-IN") == ("partly", "You said 97, but it was 96 runs.")


def test_a_viva_is_filled_up_over_more_than_one_try():
    tries = [ASKED, ASKED + "\nQ: What is manure for?\nA: Feeding soil.\nT: Manure", "Q: Where is Sikkim?\nA: In India.\nT: Sikkim"]

    class AI:
        def write(self, *a):
            return tries.pop(0)
    got = Brain(AI(), None).viva({"name": "x", "text": PAGE}, "", [], "en-IN", 5)
    assert len(got) == len({x["q"] for x in got}) == 5 and not tries


def test_a_wrong_year_never_reaches_the_summary(monkeypatch):
    class AI:
        def ask(self, *a, **k):
            return dict(is_task=False, title="Notes", summary="Sikkim went organic in 2006. Composting makes manure.", points=["Organic in 2006", "Organic in 2016"],
                        deadline="", time="", deadline_words="", needs=[], is_form=False)
    import datetime as dt
    r = Brain(AI(), lambda: dt.date(2030, 1, 7)).notice(PAGE, "en-IN")
    assert r["points"] == ["Organic in 2016"] and r["summary"] == "Composting makes manure."


@pytest.mark.parametrize("said, viva", [("Which team had a great year in both men's and women's cricket?", False), ("What's the most interesting thing in it?", False),
                                        ("Who won the 2011 World Cup", False), ("Okay so was it their second title", False), ("फाइनल कौन जीता", False),
                                        ("Can you ask me something from this PDF?", True), ("Your turn, challenge me", True)])
def test_their_own_question_never_starts_a_viva(desk, monkeypatch, said, viva):
    monkeypatch.setattr(desk.ai, "write", lambda job, *a: "From the document." if job == "document" else ASKED)
    real = desk.ai._understand
    monkeypatch.setattr(desk.ai, "_understand", lambda *a: {**real(*a), "intent": "viva"})     # as if the AI had got it wrong
    reply = desk.say(said)
    assert ("Question 1" in reply) == viva == (desk.a.mode == "viva") and (viva or reply == "From the document.")

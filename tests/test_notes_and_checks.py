"""Dictated notes (Dictate), checking an email's sentences (Sarvam Prism) and finding the right part of a long document (Token Factory)."""
import json
import re

import numpy as np
import pytest
from test_parts import DAY, GOOD, TASK, SaysInTurn, sarvam, tone

from baxi import words
from baxi.brain import DOCUMENT_CHARS, PASSAGE, Brain, passages
from baxi.practice_ai import PracticeAI
from baxi.sarvam_ai import AIError


# ---- notes ----
@pytest.mark.parametrize("text", ["Take a note", "Baxi, please take a note.", "Write this down", "I want to dictate a note", "note likho",
                                  "एक नोट लिखो", "नोट लो", "ಒಂದು ನೋಟ್ ಬರೆದುಕೋ", "ನೋಟ್ ಮಾಡಿ"])
def test_asking_for_a_note(text):
    assert words.wants_note(text)


@pytest.mark.parametrize("text", ["Take a note that I slept badly", "I have to write notes for DBMS by Friday", "Read my notes", "Take my viva",
                                  "note", "मुझे नोट्स बनाने हैं", ""])
def test_not_asking_for_a_note(text):
    assert not words.wants_note(text)


def notes(robot, person="Afreen"):
    return [t for _, t in robot.a.wellness.day(person, robot.a.today())["notes"]]


def test_the_next_thing_said_is_kept_as_a_note(robot):
    robot.sit("Afreen")
    assert "Go ahead" in robot.say("Take a note") and robot.a.taking_note()
    said = "I should ask Rao about the lab by Friday at 5 PM."       # not a task or an event: they asked for a note
    assert said in robot.say(said) and notes(robot) == [said]
    assert not robot.a.taking_note() and not robot.store.open_tasks("Afreen") and not robot.calendar.added
    assert notes(robot, "Akshay") == []


def test_a_note_can_be_dropped_or_forgotten(robot):
    robot.sit("Afreen")
    robot.say("Take a note")
    assert "haven't kept" in robot.say("Never mind") and notes(robot) == []
    robot.say("Take a note")
    robot.sit("Afreen", seconds=250)
    assert not robot.a.taking_note()


def test_a_note_is_private(robot):
    robot.sit("Afreen")
    robot.say("Take a note")
    robot.sit("Afreen", "Akshay")
    assert not robot.a.taking_note()
    robot.say("my secret")
    assert notes(robot) == []


def test_a_long_note_is_kept_whole(robot):
    robot.sit("Afreen")
    robot.say("Take a note")
    long = "one more thought " * 100
    assert len(robot.say(long)) < 340 and notes(robot) == [long.strip()]


def test_only_a_note_goes_to_dictate(robot):
    used = []
    robot.ai.transcribe = lambda wav, *a: used.append("saaras") or ("Take a note", "en-IN")
    robot.ai.dictate = lambda wav, *a: used.append("dictate") or ("Meet on Wednesday.", None)
    robot.sit("Afreen")
    web = robot.app.test_client()
    for _ in range(2):
        assert web.post("/talk", data=tone()).status_code == 200
    assert used == ["saaras", "dictate"] and notes(robot) == ["Meet on Wednesday."]


def test_dictate_request(tmp_path):
    ai, seen, store = sarvam(tmp_path, {"/v2/dictate": {"request_id": "1", "model": "dictate-v1", "transcript": "um Tuesday no Wednesday", "text": "Wednesday.",
                                                        "language_code": "en-IN", "corrections": [], "usage": {"audio_duration_s": 3, "words": 1,
                                                                                                                "llm_input_tokens": 1, "llm_output_tokens": 1}}})
    assert ai.dictate(tone(), ["DBMS"]) == ("Wednesday.", "en-IN")
    sent = seen[0].read()
    assert b'"word": "DBMS"' in sent.replace(b'"word":"', b'"word": "') and b"codemix" in sent and 0 < store.spent(DAY.isoformat()) < .1
    assert ai.dictate(tone(level=0)) == ("", None) and len(seen) == 1


# ---- an email says only what you said ----
class Checked(SaysInTurn):
    """Prism is sure about these words, and only these."""
    def __init__(self, unsaid, *bodies, broken=False):
        super().__init__(*bodies)
        self.unsaid, self.broken, self.asked = unsaid, broken, []

    def decide(self, state, questions):
        if self.broken:
            raise AIError("prism: busy", "busy")
        self.asked.append(state)
        return {k: .97 if self.unsaid in q["instructions"] else .1 for k, q in questions.items()}


LIE = "I have been unwell since last week."            # no number, no day name: the fixed rules can't see it


def write(ai):
    return Brain(ai, lambda: DAY).email(TASK, "Afreen", "en-IN")["body"]


def test_prism_finds_an_excuse_nobody_gave():
    bad = GOOD.replace("Could", LIE + " Could")
    assert LIE in write(SaysInTurn(bad))                # what the rules alone let through
    ai = Checked(LIE, bad, GOOD)
    assert write(ai) == GOOD and TASK["about"] in ai.asked[0]["SAID"]
    twice = write(Checked(LIE, bad, bad))
    assert LIE not in twice and "Could you tell me when you have time?" in twice


def test_the_email_survives_without_prism_or_if_it_doubts_everything():
    assert write(Checked(LIE, GOOD, broken=True)) == GOOD
    assert write(Checked("", GOOD, GOOD)) == GOOD      # nothing would be left, and the person still hears it before a yes


def test_the_fixed_rules_still_win_over_prism():
    worse = GOOD.replace("Could", "I need 3 weeks. Could")
    assert "3 weeks" not in write(Checked("nothing at all", worse, worse))
    with pytest.raises(AIError):
        write(Checked("nothing at all", "I need 3 weeks.", "I need 3 weeks."))


def test_prism_request(tmp_path):
    ai, seen, store = sarvam(tmp_path, {"/v2/systemone": {"model": "sarvam-prism", "answers": {"s0": {"type": "noul", "noul": .93}},
                                                          "usage": {"input_tokens": 40, "output_tokens": 0}}})
    assert ai.decide({"SAID": "hello"}, {"s0": {"instructions": "Is it true?"}}) == {"s0": .93}
    sent = json.loads(seen[0].read())
    assert sent["model"] == "sarvam-prism" and sent["questions"]["s0"] == {"type": "noul", "instructions": "Is it true?"}
    assert 0 < store.spent(DAY.isoformat()) < .01


# ---- the right part of a long document ----
class Reads:
    """Vectors that only know the word "keys"."""
    def __init__(self, broken=False):
        self.broken, self.batches, self.page = broken, [], ""

    def vectors(self, texts, question=False):
        if self.broken:
            raise AIError("token-factory: busy", "busy")
        self.batches.append(len(texts))
        return [[1.0, 0.0] if "keys" in t else [0.0, 1.0] for t in texts]

    def write(self, job, system, user, max_tokens=0):
        self.page = system.split("PAGE:\n", 1)[1]
        return "Mrs Fernandes."


def long_document():
    lines = [f"Line {i} says that water boils at a lower temperature on a mountain." for i in range(2000)]
    lines[1900] = "The keys are with Mrs Fernandes."
    return {"name": "manual.pdf", "text": "\n".join(lines)}


def test_a_fact_near_the_end_of_a_long_document_is_found():
    doc, ai = long_document(), Reads()
    brain = Brain(ai, lambda: DAY)
    assert doc["text"].index("Fernandes") > DOCUMENT_CHARS
    brain.about_document(doc, "Who has the keys?", "en-IN")
    assert "Fernandes" in ai.page and ai.page.startswith("Line 0 ") and len(ai.page) < DOCUMENT_CHARS
    numbers = [int(n) for n in re.findall(r"Line (\d+)", ai.page)]
    assert numbers == sorted(numbers)                      # still in the document's own order
    brain.about_document(doc, "And the keys?", "en-IN")
    assert len(ai.batches) == 3 and ai.batches[1:] == [1, 1]      # the document is only paid for once


def test_the_opening_is_read_when_search_cannot_help():
    doc = long_document()
    for ai, question in ((Reads(broken=True), "Who has the keys?"), (Reads(), "Summarise it"), (Reads(), "सारांश बताओ")):
        Brain(ai, lambda: DAY).about_document(doc, question, "en-IN")
        assert ai.page == doc["text"][:DOCUMENT_CHARS] and not ai.batches
    short, ai = {"name": "a", "text": "The keys are here."}, Reads()
    Brain(ai, lambda: DAY).about_document(short, "Where are the keys?", "en-IN")
    assert ai.page == short["text"] and not ai.batches


def test_passages_keep_every_word():
    text = "\n".join(["a short line", "", "x" * 4000, "the end"])
    pieces = passages(text)
    assert max(map(len, pieces)) <= PASSAGE + 1 and re.sub(r"\s", "", "".join(pieces)) == re.sub(r"\s", "", text)
    assert passages("") == []


def test_vectors_request(tmp_path, monkeypatch):
    import httpx
    ai, _, store = sarvam(tmp_path, {})
    sent, status = [], [200]

    def post(url, json, **how):
        sent.append((url, json))
        rows = [{"index": i, "embedding": [float(t.split()[-1])]} for i, t in enumerate(json["input"])]
        return httpx.Response(status[0], json={"data": rows[::-1]})
    monkeypatch.setattr(httpx, "post", post)
    assert np.array(ai.vectors([str(i) for i in range(40)])).ravel().tolist() == list(range(40)) and len(sent) == 2
    assert sent[0][0] == "https://api.sarvam.ai/v2/embeddings" and sent[0][1]["model"] == "embeddinggemma-2"
    assert sent[0][1]["input"][0].startswith("title: none | text: ") and 0 < store.spent(DAY.isoformat()) < .01
    ai.vectors(["7"], question=True)
    assert sent[-1][1]["input"] == ["task: search result | query: 7"]
    status[0] = 402
    with pytest.raises(AIError) as e:
        ai.vectors(["7"])
    assert e.value.kind == "credits"


def test_practice_mode_works_without_them(robot):
    ai = PracticeAI(lambda: DAY)
    assert ai.dictate(tone()) == ("", None) and not hasattr(ai, "decide") and not hasattr(ai, "vectors")


# ---- notes in the middle of a real conversation ----
@pytest.mark.parametrize("text", ["Take a note, okay?", "So take a note", "Yeah, take a note", "Can you write down something for me?", "Baxi, take a note na"])
def test_asking_for_a_note_the_way_people_talk(text):
    assert words.wants_note(text)


@pytest.fixture
def busy(robot):
    robot.sit("Afreen")
    robot.say("I have to finish the DBMS assignment by Friday")
    robot.work()
    robot.a._idle()
    robot.said()
    return robot


def test_a_note_comes_before_an_offered_task(busy):
    assert "Shall we" in busy.say("let's start")
    assert "Go ahead" in busy.say("Take a note") and busy.a.taking_note()
    assert "It's in your notes" in busy.say("Ask Rao about the lab.") and notes(busy) == ["Ask Rao about the lab."]
    assert busy.a.mode == "idle"


def test_a_session_goes_on_after_a_note(busy):
    busy.say("let's start")
    busy.say("yes")
    ends = busy.a.ctx["ends"]
    busy.say("take a note")
    busy.say("Look up B-trees later.")
    assert busy.a.mode == "working" and busy.a.ctx["ends"] == ends and busy.screen()["kind"] == "countdown" and notes(busy) == ["Look up B-trees later."]


@pytest.mark.parametrize("ending", ["someone comes", "nothing is said"])
def test_a_session_survives_a_note_that_never_came(busy, ending):
    busy.say("let's start")
    busy.say("yes")
    busy.a.ctx["ends"] += 900
    busy.say("take a note")
    if ending == "someone comes":
        busy.sit("Afreen", "Akshay")
    else:
        busy.sit("Afreen", seconds=250)
    assert busy.a.mode == "working" and not busy.a.taking_note() and notes(busy) == []


def test_a_viva_goes_on_after_a_note(robot):
    robot.sit("Afreen")
    questions = [{"q": f"Question about {x}?", "a": x, "topic": x} for x in ("soil", "rain", "sun")]
    robot.a._set("viva", 240, lang="en-IN", questions=questions, marks=[])
    robot.a._viva_ask()
    robot.say("take a note")
    reply = robot.say("Read about soil again.")
    assert "It's in your notes" in reply and "Question about soil?" in reply and robot.a.mode == "viva" and robot.a.ctx["marks"] == []


def test_a_note_never_answers_a_question_about_sending_or_booking(robot):
    robot.sit("Afreen")
    robot.a._set("confirm_add", 60, lang="en-IN", title="x", start=robot.a.now(), minutes=30)
    assert "haven't changed your calendar" in robot.say("Yes, take a note") and robot.a.taking_note() and robot.calendar.added == []


@pytest.mark.parametrize("said, does", [("Never mind, start a timer for 2 minutes", "2 minutes, starting now"), ("Forget it. Never mind.", "haven't kept"), ("रहने दो, कुछ नहीं", "")])
def test_never_mind_is_not_a_note_and_the_rest_is_done(robot, said, does):
    robot.sit("Afreen")
    robot.say("take a note")
    assert does in robot.say(said) and notes(robot) == []


@pytest.mark.parametrize("said", ["Never mind the rain, we play on Sunday.", "Leave it to Asha, she has the keys.", "Cancel the gym on Friday."])
def test_a_note_that_only_sounds_like_never_mind(robot, said):
    robot.sit("Afreen")
    robot.say("take a note")
    robot.say(said)
    assert notes(robot) == [said]


def test_the_microphone_waits_two_minutes_for_a_note_and_one_for_talk(robot):
    import pi_audio
    robot.sit("Afreen")
    web = robot.app.test_client()
    assert web.get("/mic").json["longest"] is None
    robot.say("take a note")
    longest = web.get("/mic").json["longest"]
    assert 110 < longest < 120                             # /pi_talk takes 120 seconds at most

    def heard(limit, seconds):
        n = int(16000 * .06)
        loud, quiet = (np.sin(np.arange(n) * .08) * 3000).astype(np.int16).tobytes(), b"\1\0" * n
        turns = pi_audio.Turns(5, limit)
        for piece in [quiet] * 16 + [loud] * int(seconds / .06) + [quiet] * 150:
            if wav := turns.add(piece, "hearing" if turns.hearing else "open"):
                return (len(wav) - 44) / 32000
    assert 90 <= heard(longest, 90) < 93 and heard(longest, 200) < 120 and heard(pi_audio.USUAL, 90) < 61


# ---- a short email ----
def test_a_made_up_excuse_never_stays_in_a_short_email():
    short = f"Dear Prof. Rao,\nCould you share the internship details? {LIE}\nThank you,\nAfreen"
    assert LIE not in write(Checked(LIE, short, short)) and "Could you share the internship details?" in write(Checked(LIE, short, short))


def test_if_prism_doubts_all_of_it_the_person_is_warned(robot):
    mail = Brain(Checked("", GOOD, GOOD), lambda: DAY).email(TASK, "Afreen", "en-IN")
    assert mail["unsure"] and mail["body"] == GOOD
    assert "unsure" not in Brain(Checked("nothing at all", GOOD), lambda: DAY).email(TASK, "Afreen", "en-IN")
    robot.sit("Afreen")
    task = robot.store.add_task("Afreen", "email to Rao", "email", recipient="Rao")
    robot.store.update(task, prep="ready", draft=mail)
    assert "check this one well" in robot.a._review(robot.store.task(task), "en-IN").text
    robot.store.update(task, draft={k: v for k, v in mail.items() if k != "unsure"})
    assert "check this one well" not in robot.a._review(robot.store.task(task), "en-IN").text

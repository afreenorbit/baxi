"""Documents, breaks, quiet tasks, reminders, chat and the wellness diary."""
import pytest
from baxi.sarvam_ai import AIError

REPORT = dict(title="Solar pump report", summary="The pumps cut costs by 30 percent.", points=["Costs fell", "Farmers want service"],
              deadline="", time="", deadline_words="", needs=[], is_form=False, is_task=False)


@pytest.fixture
def desk(robot):
    robot.sit("Afreen")
    robot.said()
    return robot


def give(robot, monkeypatch, answer=REPORT, pages=1):
    monkeypatch.setattr(robot.ai, "read_document", lambda *a: ("Solar pump report. Costs fell by 30 percent.", pages))
    monkeypatch.setattr(robot.ai, "_notice", lambda *a: dict(answer))
    robot.a.notice(b"%PDF", "application/pdf", "solar.pdf")


# ---- documents ----
def test_a_report_is_read_summed_up_and_asked_about(desk, monkeypatch):
    assert "don't have a document" in desk.say("did you get my document?")
    give(desk, monkeypatch, pages=70)
    assert "still reading" in desk.say("did you get my document?")
    desk.work()
    said = desk.said()
    assert "30 percent" in said and "70 pages" in said and "first 60" in said
    assert desk.a.status()["document"]["name"] == "solar.pdf" and not desk.store.open_tasks("Afreen")
    assert "solar.pdf" in desk.say("did you receive my pdf?")
    seen = {}
    monkeypatch.setattr(desk.ai, "write", lambda job, system, user, n=0: seen.update(system=system) or "It says costs fell.")
    assert desk.say("what does the document say about cost?") == "It says costs fell."
    assert "30 percent" in seen["system"]
    assert "forgotten" in desk.say("forget this document") and "document" not in desk.a.status()


def test_a_document_belongs_to_one_person(desk, monkeypatch):
    give(desk, monkeypatch)
    desk.work()
    desk.leave()
    desk.sit("Akshay")
    desk.said()
    assert "document" not in desk.a.status()
    assert "30 percent" not in desk.say("what does the document say?")
    desk.leave()
    desk.sit("Afreen", unknown=1)
    assert "document" not in desk.a.status()


def test_a_document_is_kept_when_only_the_summary_fails(desk, monkeypatch):
    give(desk, monkeypatch)
    monkeypatch.setattr(desk.ai, "_notice", lambda *a: (_ for _ in ()).throw(AIError("x")))
    desk.work()
    assert "couldn't sum it up" in desk.said() and "solar.pdf" in desk.say("did you get my document?")


@pytest.mark.parametrize("kind,words_said", [("locked", "password"), ("offline", "Wi-Fi"), ("credits", "credits"), ("key", "key"),
                                             ("busy", "busy"), ("limit", "limit"), ("chat_limit", "New chat")])
def test_problems_are_named(desk, monkeypatch, kind, words_said):
    def fail(*a, **k):
        raise AIError("x", kind)
    monkeypatch.setattr(desk.ai, "read_document", fail)
    desk.a.notice(b"%PDF", "application/pdf")
    desk.work()
    assert words_said in desk.said() and "document" not in desk.a.status()
    monkeypatch.setattr(desk.ai, "ask", fail)
    assert words_said in desk.say("I need to write the lab report")


# ---- tasks ----
def ready(robot, said="I need to write the lab report"):
    robot.say(said)
    robot.work()
    robot.sit("Afreen")
    return robot.said()


def test_natural_answers_start_the_work(desk, monkeypatch):
    ready(desk)
    desk.say("Yes, let's do this one")
    assert desk.screen()["kind"] == "countdown"


def test_a_reason_already_given_is_not_asked_again(desk):
    ready(desk)
    desk.say("not now")
    assert "stopping" not in desk.say("I'm stuck, it's too big") and desk.a.mode == "offered"


def test_an_empty_plan_is_asked_for_again(desk, monkeypatch):
    plans = iter([dict(first_bit="", steps=[]), dict(first_bit="Outline", steps=[dict(text="Write the title..", minutes=5)])])
    real = desk.ai.write
    plan = lambda job, *a: "Outline of the lab report with five headings" if job == "opening" else "\n".join(s["text"] for s in next(plans)["steps"]) if job == "steps" else real(job, *a)
    monkeypatch.setattr(desk.ai, "write", plan)
    said = ready(desk)
    assert "Write the title." in said and ".." not in said


def test_typed_hindi_and_kannada_get_the_same_language_back(desk):
    assert "समझ गई" in desk.a.heard("मुझे report लिखनी है, I have to write it").text
    assert "ಸರಿ" in desk.a.heard("ನಾನು report ಬರೆಯಬೇಕು, I have to write it").text


def test_a_break_ends_by_itself(desk):
    assert "lab report" in ready(desk)
    assert "10 minutes" in desk.say("I need a break")
    desk.sit("Afreen", seconds=9 * 60)
    assert "lab report" not in desk.said()
    said = ""
    for _ in range(4):                                  # a mood question may come first
        desk.sit("Afreen", seconds=30)
        said += desk.said()
    assert "lab report" in said


def test_a_quiet_task_is_asked_about_once(desk):
    ready(desk)
    desk.say("start")
    desk.say("yes")
    desk.say("done")                                    # one step finished, then nothing for four days
    desk.leave()
    desk.t += 4 * 86400
    desk.sit("Afreen")
    said = desk.said()
    assert "waiting for a while" in said and desk.screen()["kind"] == "why"
    assert "minutes" in desk.say("it's too big")
    desk.leave()
    desk.t += 3600
    desk.sit("Afreen")
    assert "waiting for a while" not in desk.said()


def test_forgetting_a_task_needs_a_clear_yes(desk):
    ready(desk)
    desk.say("not now")
    assert "Delete lab report" in desk.say("forget this task")
    assert "kept" in desk.say("no") and desk.store.open_tasks("Afreen")
    desk.say("forget this task")
    desk.say("maybe")
    assert desk.store.open_tasks("Afreen")
    assert "Deleted" in desk.say("yes") and not desk.store.open_tasks("Afreen")


def test_a_time_is_kept_and_shown(desk):
    desk.say("I need to submit the lab report by Friday at 5 pm")
    [task] = desk.store.open_tasks("Afreen")
    assert (task["deadline"], task["due_time"]) == ("2030-01-11", "17:00")
    assert desk.a.status()["tasks"][0]["due"] == "Friday at 5 PM"


# ---- the resting screen ----
def test_clock_screen_shows_the_next_task_only_to_its_owner(desk):
    ready(desk)
    desk.say("not now")
    kinds = []
    for _ in range(65):
        desk.sit("Afreen", seconds=1)
        s = desk.screen()
        kinds.append(s["kind"])
        if s["kind"] == "clock":
            assert s["title"] == "lab report"
    assert 12 <= kinds.count("clock") <= 18
    for _ in range(65):
        desk.sit("Afreen", unknown=1, seconds=1)
        assert desk.screen()["kind"] != "clock"


# ---- talk and the diary ----
def test_diary_keeps_only_what_was_said(desk, monkeypatch):
    assert "noted" in desk.say("I drank 2 glasses of water")
    desk.say("my mood is 4")
    today = desk.a.status()["today"]
    assert (today["water"], today["mood"]) == (2, 4)
    monkeypatch.setattr(desk.ai, "chat", lambda *a: "[happy] Nice. {water:3} {mood:1}")
    assert desk.say("hello there") == "Nice."
    today = desk.a.status()["today"]
    assert (today["water"], today["mood"]) == (2, 4)


def test_talk_knows_the_person_and_forgets_when_they_leave(desk, monkeypatch):
    heard = []
    monkeypatch.setattr(desk.ai, "chat", lambda messages, *a: heard.append(messages) or "[neutral] Okay.")
    desk.say("hello there")
    desk.say("how are you")
    assert "Afreen" in heard[0][0]["content"] and len(heard[1]) > len(heard[0])
    desk.leave()
    desk.sit("Akshay")
    desk.say("hello there")
    assert "Afreen" not in str(heard[2]) and "how are you" not in str(heard[2])


def test_report_is_private(desk):
    web = desk.app.test_client()
    desk.say("I drank 2 glasses of water")
    assert b"2 glasses" in web.get("/report").data
    desk.sit("Afreen", unknown=1)
    assert web.get("/report").status_code == 403
    desk.leave()
    desk.sit("Akshay")
    assert b"2 glasses" not in web.get("/report").data


def test_nudges_come_one_at_a_time_and_only_in_private(desk):
    said = []
    for _ in range(55):
        desk.sit("Afreen", seconds=60)
        said.append(desk.said())
    joined = " ".join(said)
    for part in ("one to five", "water", "Eye break", "sitting for a while"):
        assert part in joined, part
    assert sum(bool(x) for x in said) <= 8
    desk.sit("Afreen", unknown=1, seconds=3600)
    assert "water" not in desk.said()


def test_nudges_can_be_turned_off(desk):
    desk.settings.nudges = False
    desk.sit("Afreen", seconds=3600)
    assert desk.said() == ""


def test_help_button_only_asks(desk):
    desk.a.help_pressed()
    assert "help button" in desk.said() and desk.mailer.sent == []


def test_new_chat(desk):
    web = desk.app.test_client()
    desk.say("hello there")
    assert web.post("/new_chat").status_code == 204 and desk.a.mode == "idle"


def test_a_feeling_during_a_timer_gets_a_real_answer(desk, monkeypatch):
    desk.say("I need to write the lab report")
    desk.work()
    desk.say("let's start")
    desk.say("yes")
    assert desk.a.mode == "working"
    seen = {}
    monkeypatch.setattr(desk.ai, "chat", lambda messages, n=0: seen.update(system=messages[0]["content"]) or "[love] I'm sorry you feel sad. Do you want to talk?")
    assert "sorry you feel sad" in desk.say("I am really sad right now") and desk.a.mode == "working"
    assert "the timer is running" in seen["system"]
    assert "stopped the timer" in desk.say("stop")

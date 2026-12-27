"""Baxi's behaviour from start to finish, with special care for sending and privacy."""
import pytest
from baxi import words
from baxi.sarvam_ai import AIError
from conftest import Robot

EMAIL = "I have to email my professor about the internship, I keep avoiding it"


def email_ready(robot):
    """Afreen asks for an email, and Baxi drafts it."""
    robot.sit("Afreen")
    robot.said()
    assert "draft of the email for professor" in robot.say(EMAIL).lower()
    robot.work()
    robot.sit("Afreen")
    return robot.said()


def to_confirm(robot):
    email_ready(robot)
    robot.a.add_contact("Professor", "rao@college.example")
    robot.say("yes")
    robot.say("send it")
    assert robot.a.mode == "confirm_send"


# ---- the five promised features ----
def test_email_is_drafted_offered_changed_and_sent(robot):
    assert "your email is ready" in email_ready(robot)
    s = robot.screen()
    assert (s["kind"], s["name"]) == ("greeting", "Afreen")
    heard = robot.say("yes")
    assert "Hello," in heard and "shall I send it" in heard
    assert "Practice change" in robot.say("make it shorter")
    assert "email address" in robot.say("send it")
    assert robot.mailer.sent == []
    line = robot.a.add_contact("professor", "rao@college.example")
    assert "Send this email to Professor?" == line.text
    assert robot.screen()["detail"] == "rao@college.example"
    assert "Sent" in robot.say("yes, send it")
    [(who, to, _, body)] = robot.mailer.sent
    assert (who, to) == ("Afreen", "rao@college.example") and "Practice change" in body
    assert robot.screen()["kind"] == "done" and not robot.store.open_tasks("Afreen")


def test_work_is_started_then_done_together(robot):
    robot.sit("Afreen")
    robot.said()
    assert "due Friday" in robot.say("I need to finish the DBMS assignment by Friday")
    assert robot.screen()["kind"] == "working"
    robot.work()
    robot.sit("Afreen")
    offer = robot.said()
    assert "already started" in offer and "10 minutes" in offer
    s = robot.screen()
    assert (s["title"], s["due"]) == ("DBMS assignment", "Friday")
    task = robot.store.open_tasks("Afreen")[0]
    assert task["draft"]["first_bit"]
    robot.say("okay let's start")
    s = robot.screen()
    assert s["kind"] == "countdown" and s["total"] == 600 and 590 < s["left"] <= 600
    robot.sit("Afreen", seconds=601)
    assert "Did you finish" in robot.said()
    assert "1 of 4" in robot.say("yes")
    assert {k: robot.screen()[k] for k in ("kind", "done", "total")} == {"kind": "done", "done": 1, "total": 4}


def test_finishing_early_and_finishing_everything(robot):
    robot.sit("Afreen")
    robot.say("I must write the lab report")
    robot.work()
    for i in range(4):
        robot.say("start")
        robot.say("yes")
        last = robot.say("done")
    assert "You finished" in last and not robot.store.open_tasks("Afreen")


@pytest.mark.parametrize("said,reason", [("it's too big", "too_big"), ("I don't understand it", "confusing"),
                                         ("I'm so tired", "tired"), ("oh I forgot", "forgot")])
def test_second_dodge_asks_why_and_offers_a_smaller_step(robot, said, reason):
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.work()
    robot.sit("Afreen")
    robot.said()
    assert "later" in robot.say("not now")
    robot.t += robot.settings.offer_gap
    robot.leave()
    robot.sit("Afreen")
    assert "lab report" in robot.said()
    assert "What's stopping you" in robot.say("later")
    assert robot.screen()["kind"] == "why"
    before = len(robot.store.steps(1))
    answer = robot.say(said)
    assert "only the title" in answer
    assert len(robot.store.steps(1)) == before + 1
    robot.say("yes")
    assert robot.screen()["total"] == (180 if reason == "tired" else 300)
    assert any(x["what"] == f"stuck:{reason}" for x in robot.store.history("Afreen"))


def test_ignoring_an_offer_counts_but_leaving_does_not(robot):
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.work()
    robot.sit("Afreen")
    robot.sit("Afreen", seconds=95)
    assert robot.store.task(1)["dodges"] == 1
    robot.t += robot.settings.offer_gap
    robot.sit("Afreen", seconds=3)
    robot.leave()
    robot.sit("Afreen")
    robot.leave()
    assert robot.store.task(1)["dodges"] == 1


def test_free_time_is_booked_only_after_yes(robot):
    robot.sit("Afreen")
    robot.say("find me time to study physics")
    robot.work()
    robot.sit("Afreen")
    assert "5 PM" in robot.said() and robot.screen()["kind"] == "confirm"
    assert "yes or no" in robot.say("hmm what about chapter two")
    assert robot.calendar.added == []
    assert "Booked" in robot.say("yes")
    assert robot.calendar.added == ["study physics|2030-01-07 17:00|30"]


def test_a_free_slot_that_has_passed_is_not_offered(robot):
    robot.sit("Afreen")
    robot.say("find me time to study physics")
    robot.work()
    robot.leave()
    robot.t += 8 * 3600
    robot.sit("Afreen")
    assert "you're free" not in robot.said() and robot.a.mode == "idle"
    assert not robot.a.jobs.empty()


def test_notice_date_is_checked_aloud(robot):
    robot.sit("Afreen")
    robot.said()
    robot.a.notice(b"photo", "image/jpeg")
    assert robot.screen()["what"] == "reading"
    robot.work()
    robot.sit("Afreen", seconds=1)
    assert "Friday, 11 January. Is that right?" in robot.said()
    assert robot.store.open_tasks("Afreen") == []
    assert "due Wednesday" in robot.say("no, it's Wednesday")
    robot.work()
    task = robot.store.open_tasks("Afreen")[0]
    assert task["deadline"] == "2030-01-09" and "references" in task["draft"]["needs"]
    robot.sit("Afreen")
    assert "listed what it needs" in robot.said()


def test_notice_is_kept_if_someone_walks_up(robot):
    robot.sit("Afreen")
    robot.a.notice(b"photo", "image/jpeg")
    robot.work()
    robot.sit("Afreen", "Akshay")
    assert "date" not in robot.said()
    robot.sit("Afreen", seconds=8)
    assert "Is that right?" in robot.said()


# ---- nothing is sent without a clear yes ----
@pytest.mark.parametrize("said", ["no", "wait", "don't send it", "okay", "hmm", "yes?", "send it tomorrow",
                                  "yes but change the date", "I said yes yesterday", "maybe", "नहीं", "ಬೇಡ", "",
                                  "yes no", "is it good", "haan ruko", "ಕಳುಹಿಸಬೇಡಿ", "मत भेजो"])
def test_anything_but_a_clear_yes_sends_nothing(robot, said):
    to_confirm(robot)
    robot.say(said)
    assert robot.mailer.sent == []


@pytest.mark.parametrize("said", ["yes", "Yes, send it.", "haan bhej do", "हाँ, भेज दो", "जी हाँ", "ಹೌದು", "ಹೌದು, ಕಳುಹಿಸಿ", "haudu kalisi"])
def test_clear_yes_sends_once(robot, said):
    to_confirm(robot)
    robot.say(said)
    robot.say(said)
    assert len(robot.mailer.sent) == 1


def test_yes_too_late_sends_nothing(robot):
    to_confirm(robot)
    robot.sit("Afreen", seconds=62)
    assert "haven't sent" in robot.said()
    robot.say("yes")
    assert robot.mailer.sent == []


@pytest.mark.parametrize("who", [dict(names=["Afreen", "Akshay"]), dict(names=["Afreen"], unknown=1), dict(names=["Akshay"])])
def test_yes_from_someone_else_sends_nothing(robot, who):
    to_confirm(robot)
    robot.sit(*who["names"], unknown=who.get("unknown", 0))
    robot.say("yes")
    robot.sit("Afreen", seconds=8)
    robot.say("yes")
    assert robot.mailer.sent == []


def test_yes_from_an_empty_chair_sends_nothing(robot):
    to_confirm(robot)
    robot.t += 59
    robot.a.face_at -= 5              # last seen just over a minute ago
    assert "who's talking" in robot.say("yes")
    assert robot.mailer.sent == []


def test_a_draft_changed_after_the_question_is_not_sent(robot):
    to_confirm(robot)
    robot.store.update(1, draft={"subject": "Other", "body": "Something else"})
    robot.say("yes")
    assert robot.mailer.sent == []


@pytest.mark.parametrize("result,words_said,prep", [("failed", "couldn't send", "ready"), ("unknown", "check your Sent", "unknown"),
                                                    ("practice", "did not send", "sent")])
def test_baxi_tells_the_truth_about_sending(tmp_path, result, words_said, prep):
    robot = Robot(tmp_path, mail=result)
    to_confirm(robot)
    assert words_said in robot.say("yes")
    assert robot.store.task(1)["prep"] == prep
    robot.t += 3600
    robot.sit("Afreen")
    if result == "unknown":
        assert "email" not in robot.said() and len(robot.mailer.sent) == 1


def test_change_request_with_the_word_tomorrow_is_a_change(robot):
    email_ready(robot)
    robot.say("yes")
    assert "Practice change" in robot.say("tell him I will submit it tomorrow")
    assert robot.a.mode == "reviewing"


def test_no_changes_still_asks_before_sending(robot):
    email_ready(robot)
    robot.a.add_contact("professor", "rao@college.example")
    robot.say("yes")
    assert "Send this email to" in robot.say("no")
    assert robot.mailer.sent == []


@pytest.mark.parametrize("address", ["rao", "rao@college", "a@b.com, c@d.com", "a@b.com\nBcc: x@y.com", "rao@college..com"])
def test_bad_addresses_are_refused(robot, address):
    robot.sit("Afreen")
    assert robot.a.add_contact("Rao", address) is None


# ---- who sees what ----
def test_tasks_belong_to_one_person(robot):
    email_ready(robot)
    robot.leave()
    robot.sit("Akshay")
    assert "ಇಮೇಲ್" not in robot.said()
    assert robot.a.status()["tasks"] == [] and robot.say("what are my tasks")
    assert not robot.a.close_task(1)


def test_nothing_private_with_company(robot):
    email_ready(robot)
    robot.sit("Afreen", unknown=1)
    assert robot.screen()["kind"] == "face" and robot.a.status()["tasks"] == []
    assert "private" in robot.say("what are my tasks")


def test_stranger_alone_gets_nothing(robot):
    email_ready(robot)
    robot.leave()
    robot.sit(unknown=1, seconds=10)
    assert robot.a.person is None and robot.said() == ""
    assert "who's talking" in robot.say("read my email")


def test_one_wrong_frame_does_not_log_anyone_in(robot):
    robot.sit("Afreen", seconds=2)
    assert robot.a.person is None


def test_a_short_unknown_flicker_is_forgiven(robot):
    email_ready(robot)
    robot.sit(unknown=1, seconds=3)
    assert robot.screen()["kind"] == "greeting"
    robot.sit(unknown=1, seconds=4)
    assert robot.screen()["kind"] == "face"


def test_timer_keeps_running_with_company_but_shows_no_task(robot):
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.work()
    robot.say("start")
    robot.say("yes")
    robot.sit("Afreen", "Akshay", seconds=5)
    s = robot.screen()
    assert s["kind"] == "countdown" and "report" not in str(s)


# ---- screens follow the person ----
def test_every_screen_uses_the_persons_colour_language_and_task(robot):
    kinds = {}
    for name in ("Afreen", "Akshay"):
        robot.sit(name)
        robot.said()
        mine = robot.a.colours[name]
        kinds[name] = [robot.screen()]
        robot.say("I need to write the history essay" if name == "Afreen" else "I need to write the lab report")
        kinds[name].append(robot.screen())                         # working
        robot.work()
        robot.say("start")
        kinds[name].append(robot.screen())                         # greeting with the task
        robot.say("yes")
        kinds[name].append(robot.screen())                         # countdown
        robot.sit(name, seconds=601)
        kinds[name].append(robot.screen())                         # confirm
        robot.say("yes")
        kinds[name].append(robot.screen())                         # done
        assert {s["kind"] for s in kinds[name]} >= {"working", "greeting", "countdown", "confirm", "done"}
        assert all(s["colour"] == mine for s in kinds[name])
    assert robot.a.colours["Afreen"] != robot.a.colours["Akshay"]
    assert (kinds["Afreen"][0]["lang"], kinds["Akshay"][0]["lang"]) == ("en-IN", "kn-IN")
    assert "history" not in str(kinds["Akshay"]).lower() and "lab" not in str(kinds["Afreen"]).lower()


@pytest.mark.parametrize("setup", ["offer", "why", "confirm", "done"])
def test_the_first_frame_of_someone_else_hides_everything(robot, setup):
    if setup == "offer":
        email_ready(robot)
    elif setup == "why":
        email_ready(robot)
        robot.a._ask_why(robot.store.task(1), "en-IN")
    else:
        to_confirm(robot)
        if setup == "done":
            robot.say("yes")
    assert robot.screen()["kind"] != "face" and robot.a.status()["mode"] != "private"
    robot.sit("Akshay", seconds=1)
    assert robot.screen() == {"kind": "face"}
    s = robot.a.status()
    assert s["tasks"] == [] and "colour" not in s and robot.said() == ""
    sent = len(robot.mailer.sent)
    robot.say("yes")
    assert len(robot.mailer.sent) == sent
    robot.sit("Akshay", seconds=3)
    assert robot.a.person == "Akshay" and robot.screen()["colour"] == robot.a.colours["Akshay"]


def test_one_wrong_frame_only_hides_for_a_moment(robot):
    to_confirm(robot)
    robot.sit("Akshay", seconds=1)
    assert robot.screen() == {"kind": "face"}
    robot.sit("Afreen", seconds=1)
    assert robot.screen()["detail"] == "rao@college.example"


def test_company_and_strangers_get_baxis_own_colour(robot):
    email_ready(robot)
    robot.sit("Afreen", "Akshay", seconds=1)
    assert "colour" not in robot.screen()
    robot.leave()
    robot.sit(unknown=1, seconds=6)
    assert "colour" not in robot.screen()


# ---- when things go wrong ----
class BrokenAI:
    def __getattr__(self, name):
        def fail(*a, **k):
            raise AIError("no internet")
        return fail


def test_ai_failure_is_admitted_and_tasks_survive(robot):
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.a.brain.ai = BrokenAI()
    robot.work()
    robot.sit("Afreen")
    assert "lab report" in robot.said()
    assert "went wrong" in robot.say("something new and long to think about please")
    robot.say("later")
    robot.t += robot.settings.offer_gap
    robot.sit("Afreen")
    robot.say("start")


def test_restart_never_resends(tmp_path):
    robot = Robot(tmp_path)
    to_confirm(robot)
    assert robot.store.claim_send(1) and not robot.store.claim_send(1)
    again = Robot(tmp_path)
    assert again.store.task(1)["prep"] == "unknown" and not again.store.claim_send(1)


def test_unfinished_preparation_continues_after_a_restart(tmp_path):
    robot = Robot(tmp_path)
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    again = Robot(tmp_path)
    again.work()
    assert again.store.task(1)["prep"] == "ready"


def test_a_line_nobody_heard_does_not_block_baxi(robot):
    robot.sit("Afreen")
    robot.a._announce("hello", name="Afreen")              # this one is never played
    robot.a.heard("I need to write the lab report")
    robot.work()
    robot.sit("Afreen", seconds=50)
    assert "lab report" in robot.said()


def test_every_phrase_works_in_every_language():
    values = dict(name="A", title="B", step="C", minutes=5.0, due="D", to="E", when="F", done=1, total=2, tip="G",
                  summary="H", n=3, pages=70, items="1: X, 2: Y", left=1, old="I", new="J", day="K", length="L", about="M", cost="1", limit="2", text="M", language="N", year=2026, next=2027, why="P.", better="Q.")
    for table, fn in ((words.PHRASES, words.say), (words.SCREEN, words.label)):
        for key, versions in table.items():
            assert len(versions) == 3, key
            for lang in (words.EN, words.HI, words.KN):
                assert "{" not in fn(key, lang, **values)


def test_later_after_the_next_task_is_read_out_is_putting_it_off(robot):
    """"Next is the lab report." "Later." twice: Baxi asks why, and never saves a task called "later"."""
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.work()
    for said in ("later", "umm, later"):
        assert "Next is" in robot.say("what are my tasks?")
        robot.say(said)
    assert robot.a.mode == "why" and robot.screen()["kind"] == "why"
    assert robot.say("later") and len(robot.store.open_tasks("Afreen")) == 1


def test_what_should_i_do_now_offers_one_thing(robot):
    robot.sit("Afreen")
    robot.say("I need to write the lab report")
    robot.work()
    for said in ("later", "umm, later"):
        assert "lab report" in robot.say("What should I do now?") and robot.a.mode == "offered"
        robot.say(said)
    assert robot.a.mode == "why"

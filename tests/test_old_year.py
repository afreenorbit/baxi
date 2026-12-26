"""Clearing what you put off all year with Baxi, so it isn't carried into the next one. No internet."""
import datetime as dt

import pytest

from baxi import words

SAID = "email my professor, renew my passport and call the dentist"


@pytest.fixture
def baxi(robot):
    robot.sit("Afreen")
    robot.t += 30
    robot.a.now = lambda: dt.datetime(2026, 12, 27, 10, 0, tzinfo=robot.settings.tz) + dt.timedelta(seconds=robot.t)
    robot.a.day_told["Afreen"] = robot.a.today()
    return robot


def tell(baxi, said=SAID):
    assert "putting off in 2026" in baxi.say("Clear my 2026 list")
    return baxi.say(said)


def titles(baxi):
    return [(t["title"], t["kind"], t["status"]) for t in baxi.store.year_tasks("Afreen", 2026)]


def test_spoken_list_recovers_actions_and_asks_only_for_the_missing_detail(baxi):
    baxi.ai._put_off = lambda said, user: pytest.fail("Clear phrases need no model call")
    reply = tell(baxi, "I kept skipping DSA, applying and also not learning a new skill like Brain Gym, like like chess or Rubik's cube.")
    assert "What are you applying for" in reply
    assert [t for t, _, _ in titles(baxi)] == ["Practice DSA", "Learn a new skill"]
    tasks = baxi.store.year_tasks("Afreen", 2026)
    assert "skipping" not in tasks[0]["about"].lower()
    assert "Brain Gym, chess or Rubik's cube" in tasks[1]["about"]
    assert "applying for" in baxi.say("yes")
    baxi.say("internships")
    assert titles(baxi)[-1][0] == "Apply for internships"
    assert not baxi.calendar.added


def test_mixed_list_corrects_model_title_without_losing_a_call(baxi):
    baxi.ai._put_off = lambda said, user: {"things": [
        dict(title="Skipping DSA", said="I kept skipping DSA", kind="work"),
        dict(title="Call Sam", said="call Sam", kind="small")]}
    tell(baxi, "I kept skipping DSA and need to call Sam")
    assert [t for t, _, _ in titles(baxi)] == ["Call Sam", "Practice DSA"]


def test_skip_only_drops_the_unspecified_application(baxi):
    tell(baxi, "I kept skipping DSA and applying")
    assert "Practice DSA" in baxi.say("skip")
    assert titles(baxi) == [("Practice DSA", "work", "open")]
    assert not baxi.calendar.added


@pytest.mark.parametrize("said, want", [
    ("I've been skipping maths practice", "Practice maths"),
    ("I kept avoiding studying physics", "Study physics"),
    ("not learning Spanish", "Learn Spanish"),
    ("I kept skipping DSA and applying for jobs", "Practice DSA"),
])
def test_avoidance_is_not_the_task(baxi, said, want):
    tell(baxi, said)
    assert titles(baxi)[0][0] == want
    if "jobs" in said:
        assert titles(baxi)[1][0] == "Apply for jobs"


def test_apply_needs_a_target_and_can_be_skipped(baxi):
    assert "applying for" in tell(baxi, "applying")
    baxi.say("later")
    assert not titles(baxi) and not baxi.calendar.added


@pytest.mark.parametrize("said, want", [
    ("Clear my 2026 list", "clear"), ("Add to my 2026 list", "add"), ("I don't want to carry this into 2027", "clear"), ("things I kept putting off all year", "clear"),
    ("मेरी 2026 की सूची", "clear"), ("what is on my list", ""), ("the exam is in 2027", ""), ("I keep putting off my report", ""), ("", "")])
def test_what_opens_the_list(said, want):
    assert words.old_year(said) == want


def test_it_takes_everything_and_begins_with_what_it_can_write(baxi):
    said = tell(baxi)
    assert "not carry it into 2027" in said and "One moment" in said
    assert sorted(k for _, k, _ in titles(baxi)) == ["email", "todo", "work"]
    assert baxi.screen()["kind"] == "year" and baxi.screen()["next"] == 2027 and len(baxi.screen()["items"]) == 3
    baxi.work()
    baxi.sit("Afreen", seconds=3)
    assert "your email is ready" in baxi.said() and baxi.a.mode == "offered"          # at once, not after the usual quiet minutes


def test_nothing_is_sent_or_booked_by_the_list_itself(baxi):
    tell(baxi)
    baxi.work()
    baxi.sit("Afreen", seconds=5)
    assert not baxi.mailer.sent and not baxi.calendar.added


def test_finishing_one_goes_on_with_the_next_until_nothing_is_left(baxi):
    said = tell(baxi, "call the dentist and buy new shoes")
    assert baxi.a.mode == "offered" and "dentist" in said
    baxi.say("yes")
    assert baxi.a.mode == "working"
    said = baxi.say("done")
    assert "not coming into 2027" in said and "shoes" in said and baxi.a.mode == "offered"
    baxi.say("yes")
    said = baxi.say("done")
    assert "last one" in said and baxi.screen()["kind"] == "year" and baxi.screen()["look"] == "done"
    assert [x["done"] for x in baxi.a.status()["year"]["items"]] == [True, True]


def test_a_sent_email_counts_only_after_the_yes(baxi):
    tell(baxi, "email my professor")
    baxi.work()
    baxi.sit("Afreen", seconds=3)
    baxi.a.add_contact("Professor", "rao@college.edu")
    baxi.say("yes")
    baxi.say("send it")
    assert titles(baxi)[0][2] == "open" and not baxi.mailer.sent
    assert "last one" in baxi.say("yes") and len(baxi.mailer.sent) == 1 and titles(baxi)[0][2] == "done"


def test_a_tick_on_the_page_counts_and_a_wrong_i_finished_can_be_undone(baxi):
    tell(baxi, "call the dentist and buy new shoes")
    first = baxi.store.year_tasks("Afreen", 2026)[0]
    baxi.said()
    assert baxi.a.close_task(first["id"]) and "not coming into 2027" in baxi.said()
    baxi.say("no")
    baxi.say("I finished buy new shoes")
    assert baxi.a.mode == "ticked"
    baxi.say("no")
    assert [t[2] for t in titles(baxi)] == ["done", "open"]


def test_later_and_questions_leave_the_list_alone(baxi):
    baxi.say("Clear my 2026 list")
    assert "Tell me one thing" in baxi.say("what do you mean?")
    baxi.say("later")
    assert baxi.a.mode == "idle" and not titles(baxi)


def test_the_button_goes_on_with_what_is_left_and_more_can_be_added(baxi):
    tell(baxi, "call the dentist and buy new shoes")
    baxi.say("no")
    baxi.a._idle()
    assert "dentist" in baxi.say("Clear my 2026 list") and baxi.a.mode == "offered"
    baxi.a._idle()
    baxi.say("Add to my 2026 list")
    baxi.say("call the dentist and pay the phone bill")
    assert len(titles(baxi)) == 3                                                     # the dentist isn't there twice


def test_it_never_interrupts_a_question_that_needs_a_yes(baxi):
    tell(baxi, "email my professor")
    baxi.work()
    baxi.sit("Afreen", seconds=3)
    baxi.a.add_contact("Professor", "rao@college.edu")
    baxi.say("yes")
    baxi.say("send it")
    baxi.say("Clear my 2026 list")
    assert not baxi.mailer.sent


def test_only_its_owner_sees_it_and_forgetting_removes_it(baxi):
    tell(baxi, "call the dentist and buy new shoes")
    baxi.a.seen(["Afreen"], 1)
    baxi.a.company = True
    assert baxi.screen()["kind"] != "year" and "year" not in baxi.a.status()
    baxi.a.company = False
    baxi.store.forget(baxi.store.year_tasks("Afreen", 2026)[0]["id"])
    assert len(titles(baxi)) == 1 and not baxi.store.year_tasks("Akshay", 2026)


def test_in_january_it_is_still_last_years_list(baxi):
    baxi.a.now = lambda: dt.datetime(2027, 1, 2, 10, 0, tzinfo=baxi.settings.tz)
    assert "in 2026" in baxi.say("Clear my 2026 list")


def test_two_things_joined_in_one_title_are_not_listed_twice(baxi):
    baxi.ai._put_off = lambda said, user: {"things": [
        {"title": "bank call and passport renewal", "kind": "small", "recipient": "", "said": "call the bank"},
        {"title": "passport renewal", "kind": "work", "recipient": "", "said": "passport renewal"}]}
    tell(baxi, "call the bank, passport renewal")
    assert [t for t, _, _ in titles(baxi)] == ["Bank call", "Passport renewal"]


def test_a_title_with_none_of_their_words_is_never_used(baxi):
    baxi.ai._put_off = lambda said, user: {"things": [{"title": "Renew passport", "kind": "work", "recipient": "", "said": "bank KYC is pending"}]}
    tell(baxi, "bank KYC is pending")
    assert "passport" not in titles(baxi)[0][0].lower() and "KYC" in titles(baxi)[0][0]


@pytest.mark.parametrize("said, want", [
    ("I sent it", True), ("Okay, I've sent the email", True), ("already sent", True), ("मैंने भेज दिया", True), ("ಕಳುಹಿಸಿದೆ", True),
    ("I haven't sent it", False), ("did you send it?", False), ("I need to send it", False), ("have you sent it?", False), ("he sent me a form", False), ("send it", False)])
def test_i_sent_it(said, want):
    assert words.sent_it(said) == want

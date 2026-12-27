"""Does the goal make sense? Baxi checks before it saves or books anything, says why not, and offers a version that works. No internet."""
import pytest

from baxi.brain import Brain
from baxi.sarvam_ai import AIError
from conftest import START, Robot

TOO_MUCH = "I want to drink 10 litres of water every day"


@pytest.fixture
def r(tmp_path):
    robot = Robot(tmp_path)
    robot.sit("Afreen")
    return robot


def tasks(r):
    return r.store.open_tasks("Afreen")


def test_too_much_water_is_questioned_and_nothing_is_saved_or_booked(r):
    line = r.say(TOO_MUCH)
    assert "far more water" in line and "About 2 litres".lower() in line.lower() and line.endswith("Shall I plan that?")
    r.work()
    assert r.a.mode == "sense" and not tasks(r) and not r.calendar.added
    assert r.a.status()["yes_no"] and r.screen()["kind"] == "confirm"


def test_yes_plans_the_sensible_version_without_half_an_hour_on_the_calendar(r):
    r.say(TOO_MUCH)
    assert "2 litres of water" in r.say("yes")
    task, = tasks(r)
    assert task["title"] == "2 litres of water" and "10" not in task["about"] and task["draft"]["spread"]
    given = []
    r.ai.run_agent = lambda job, step: given.append(job.free)      # what the Sarvam agent is told about their free times
    r.work()
    task, = tasks(r)
    assert given == [None] and not task["draft"].get("slots") and task["prep"] == "ready" and not r.calendar.added


@pytest.mark.parametrize("said, first", [(TOO_MUCH, True), ("I want to drink 2 litres of water every day", False)])
def test_no_slot_even_if_it_was_taken_as_wanting_time(r, said, first):
    """On the live website "drink 10 L every day" was read as kind "time", which looks for a free half hour by itself."""
    before = r.ai._understand
    r.ai._understand = lambda s, user: before(s, user) | {"intent": "new_task", "kind": "time"}
    r.say(said)
    if first:
        r.say("yes")
    r.work()
    r.t += 30
    r.a.tick()
    task, = tasks(r)
    assert not task["draft"].get("slot") and not task["draft"].get("slots") and r.a.mode not in ("confirm_book", "confirm_slots")


def test_asking_for_free_time_still_finds_it(r):
    r.say("find me free time to study")
    r.work()
    assert tasks(r)[0]["draft"]["slot"]


def test_no_plans_nothing(r):
    r.say(TOO_MUCH)
    assert "haven't planned anything" in r.say("no")
    assert r.a.mode == "idle" and not tasks(r)


@pytest.mark.parametrize("said", ["okay 3 litres then", "make it 3 litres"])
def test_another_amount_is_checked_again_and_not_taken_as_a_yes(r, said):
    r.say(TOO_MUCH)
    r.say(said)
    task, = tasks(r)
    assert "3 litres" in task["title"]


def test_insisting_on_something_unsafe_is_never_planned(r):
    r.say(TOO_MUCH)
    assert "Shall I plan that?" in r.say("make it 9 litres")
    assert "could hurt you" in r.say("no, 8 litres")
    assert r.a.mode == "idle" and not tasks(r)


def test_insisting_on_something_that_only_wont_fit_is_their_choice(r):
    answer = {"verdict": "impossible", "spread": "no", "why": "Ten books need about 60 hours", "better": "Read the first chapter tonight", "title": "First chapter"}
    r.ai._sense = lambda said, user: dict(answer)
    assert "60 hours" in r.say("I have to read ten books by tonight")
    r.say("make it all of them")
    assert not tasks(r)
    r.say("all of them please")
    task, = tasks(r)
    assert "books" in task["title"]


def test_a_question_about_the_offer_is_answered_and_the_offer_stands(r):
    r.say(TOO_MUCH)
    r.say("why is that too much?")
    assert r.a.mode == "sense"
    r.say("yes")
    assert tasks(r)[0]["title"] == "2 litres of water"


def test_something_else_they_have_to_do_is_a_new_task(r):
    r.say(TOO_MUCH)
    r.say("I have to finish my DBMS assignment")
    assert [t["title"] for t in tasks(r)] == ["DBMS assignment"]


def test_an_ordinary_task_is_saved_at_once_and_still_gets_a_time(r):
    r.say("I have to finish my DBMS assignment")
    task, = tasks(r)
    assert not task["draft"].get("spread") and r.a.mode == "idle"


@pytest.mark.parametrize("problem", ["no internet", "no reason", "odd answer"])
def test_if_the_check_fails_the_task_is_saved_as_before(r, problem):
    def ask(said, user):
        if problem == "no internet":
            raise AIError("offline")
        return {"verdict": "maybe" if problem == "odd answer" else "unsafe", "spread": "no", "why": "", "better": "", "title": ""}
    r.ai._sense = ask
    r.say(TOO_MUCH)
    assert len(tasks(r)) == 1


def test_an_email_isnt_checked(r):
    r.ai._sense = lambda *a: pytest.fail("an email needs no such check")
    r.say("I need to email Professor Rao about 10 litres of water")
    assert tasks(r)[0]["kind"] == "email"


@pytest.mark.parametrize("lang", ["en-IN", "hi-IN", "kn-IN"])
def test_the_answer_is_tidy_and_ends_once(lang):
    class AI:
        def ask(self, *a, **k):
            return {"verdict": "unsafe", "spread": "yes", "why": "**Too much.**", "better": "Drink\n2 litres |", "title": "2 litres of water."}

        def translate(self, text, lang):                   # only an answer that stayed in English is translated
            assert lang != "en-IN"
            return text
    got = Brain(AI(), lambda: START.date()).sense("x", lang)
    end = "।" if lang == "hi-IN" else "."
    assert got["why"] == "Too much" + end and got["better"] == "Drink 2 litres" + end and got["title"] == "2 litres of water"

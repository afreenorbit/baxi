"""The day's list, several requests in one sentence, and noticing work, drifting and leaving."""
import datetime as dt
from types import SimpleNamespace as NS

import pytest
from activity import send, word_for
from baxi import words
from baxi.brain import Brain
from baxi.day import KINDS, look
from baxi.sarvam_ai import SarvamAI
from conftest import START, Robot
from test_calendar import event

PLAN = "Today I want to learn graph algorithms, buy a notebook and call the bank"


def titles(robot):
    return [(i["title"], i["mark"]) for i in robot.a.status()["day"]["items"]]


def ready(robot, *said):
    robot.sit("Afreen")
    robot.said()
    for text in said:
        robot.say(text)
    robot.work()
    robot.sit("Afreen", seconds=1)
    robot.said()


# ------------------------------------------------------------------ the list ---
def test_a_new_day_with_nothing_on_it_is_only_a_warm_hello(robot):
    robot.sit("Afreen")
    assert robot.hello == "Good morning, Afreen! It's so good to see you. How are you feeling?" and robot.said() == ""
    assert robot.screen()["kind"] == "greeting" and "title" not in robot.screen()


def test_a_plan_becomes_a_list_on_the_screen(robot):
    robot.sit("Afreen")
    reply = robot.say(PLAN)
    assert "graph algorithms" in reply and "notebook" in reply and "bank" in reply
    screen = robot.screen()
    assert screen["kind"] == "today" and screen["look"] == "learn" and len(screen["items"]) == 3
    kinds = [t["kind"] for t in robot.store.open_tasks("Afreen")]
    assert kinds == ["learn", "todo", "todo"] and not robot.calendar.added


def test_finishing_by_name_ticks_it_off_and_no_puts_it_back(robot):
    ready(robot, PLAN)
    assert "2 left" in robot.say("I finished the notebook")
    assert ("a notebook" in str(titles(robot))) and [m for _, m in titles(robot)].count("done") == 1
    assert "back on your list" in robot.say("no")
    robot.sit("Afreen", seconds=1)
    assert [m for _, m in titles(robot)].count("done") == 0


def test_all_done_changes_the_day(robot):
    ready(robot, PLAN)
    for thing in ("graph algorithms", "notebook"):
        robot.say(f"I finished {thing}")
    assert "everything for today" in robot.say("the bank call is done")
    assert robot.screen()["look"] == "done"


def test_an_unclear_finish_is_asked_about(robot):
    ready(robot, "Today buy red paint, and buy blue paint")
    assert "Which one" in robot.say("I finished the paint")
    assert len(robot.store.open_tasks("Afreen")) == 2
    assert "1 left" in robot.say("the blue one, blue paint")


@pytest.mark.parametrize("said", ["Is the notebook done?", "I have to get the notebook done", "the notebook is not done"])
def test_these_do_not_tick_anything_off(robot, said):
    ready(robot, PLAN)
    robot.say(said)
    assert not any(t for t in robot.store.done_since("Afreen", 0))


def test_yesterdays_leftovers_stay_and_tomorrows_wait(robot):
    ready(robot, "Tomorrow buy milk, and call the bank tomorrow")
    assert titles(robot) == []
    robot.leave()
    robot.t += 86400
    robot.sit("Afreen")
    assert len(robot.screen()["items"]) == 2
    robot.leave()
    robot.t += 86400
    robot.sit("Afreen")
    assert len(robot.screen()["items"]) == 2


def test_each_day_starts_with_its_own_screen(robot):
    looks = []
    for day in range(3):
        if day == 1:
            robot.store.add_task("Afreen", "DBMS report", "work", deadline=(START.date() + dt.timedelta(days=1)).isoformat())
            robot.a.prepare(1)
        if day == 2:
            robot.store.update(1, status="done")
            robot.calendar.day = [event(str(h), f"Class {h}", h, START.date() + dt.timedelta(days=2)) for h in (11, 13, 15)]
        robot.sit("Afreen")
        line = robot.a.next_line()
        looks.append((robot.screen().get("look"), line and line.emotion))
        robot.leave()
        robot.t += 86400 - 134
    assert looks == [(None, None), ("due", "surprised"), ("busy", "neutral")]


def test_someone_still_here_after_midnight_gets_the_new_day(robot):
    robot.t = 13 * 3600                                     # 11 pm
    robot.sit("Afreen")
    robot.said()
    robot.t += 6.5 * 3600
    robot.a.seen(["Afreen"])
    robot.sit("Afreen", seconds=60)
    assert robot.a.day_told["Afreen"] == START.date() + dt.timedelta(days=1)


def test_evening_recap_once(robot):
    ready(robot, PLAN, "I finished the notebook")
    robot.t = 10.5 * 3600                                   # 8:30 pm
    robot.a.seen(["Afreen"])
    said = " ".join(do(robot, "", 10) for _ in range(12))
    assert said.count("1 of 3") == 1


def test_the_list_is_hidden_from_other_people(robot):
    ready(robot, PLAN)
    robot.sit("Afreen", unknown=1, seconds=6)
    assert robot.screen()["kind"] == "face" and "day" not in robot.a.status()


def test_what_is_due_comes_first_and_the_list_is_never_overdue(robot):
    robot.store.add_task("Afreen", "Learn graphs", "learn", deadline="2030-01-05")
    robot.store.add_task("Afreen", "DBMS report", "work", deadline="2030-01-07")
    robot.sit("Afreen")
    assert robot.screen()["items"][0] == ("Due", "DBMS report", "open")
    assert [t["due"] for t in robot.a.status()["tasks"]] == ["", "today"]


def test_look():
    item = lambda kind, mark="open", due=False: {"kind": kind, "mark": mark, "due": due}
    assert look([]) == "free" and look([item("todo", "done")]) == "done"
    assert look([item("todo"), item("work", due=True)]) == "due"
    assert look([item("learn")]) == "learn" and look([item("todo")]) == "plain" and look([item("todo")] * 5) == "busy"


def test_a_deadline_from_a_page_makes_a_deadline_day_and_comes_first(robot):
    robot.store.add_task("Afreen", "Learn graphs", "learn", deadline="2030-01-05")
    robot.store.add_task("Afreen", "DBMS report", "work", deadline="2030-01-07", due_time="17:00")
    robot.store.update(2, on_calendar=1)
    robot.a.prepare(1)
    robot.a.prepare(2)
    robot.calendar.day = [event("a", "DBMS report", 17, START.date())]
    robot.sit("Afreen")
    screen = robot.screen()
    assert screen["look"] == "due" and [i[:2] for i in screen["items"]] == [("5 PM", "DBMS report"), ("", "Learn graphs")]
    robot.said()
    assert "DBMS report" in "".join(do(robot, "", 10) for _ in range(4)) and robot.store.task(robot.a.ctx["task_id"])["title"] == "DBMS report"


# ------------------------------------------------------------------ several things at once ---
def test_events_in_a_sentence_still_need_a_clear_yes(robot):
    robot.sit("Afreen")
    reply = robot.say("Buy milk today, and team meeting tomorrow at 3 pm, and call with Priya tomorrow at 5 pm")
    assert "on your calendar?" in reply and not robot.calendar.added and robot.a.status()["yes_no"]
    robot.say("okay")
    assert not robot.calendar.added
    robot.say("yes")
    assert [x.split("|")[1] for x in robot.calendar.added] == ["2030-01-08 15:00", "2030-01-08 17:00"]
    robot.say("yes")
    assert len(robot.calendar.added) == 2


def test_no_adds_no_events(robot):
    robot.sit("Afreen")
    robot.say("Buy milk today, and team meeting tomorrow at 3 pm")
    robot.say("no")
    assert not robot.calendar.added and len(robot.store.open_tasks("Afreen")) == 1


def test_one_thing_said_with_a_comma_is_one_task(robot):
    robot.sit("Afreen")
    robot.say("I have to finish my DBMS assignment by Friday, I keep avoiding it")
    assert len(robot.store.open_tasks("Afreen")) == 1


class Picks:
    """An AI that answers with exactly these function calls."""
    def __init__(self, *calls):
        self.calls = calls

    def choose(self, *a, **k):
        return list(self.calls)


def actions(said, *calls):
    return Brain(Picks(*calls), lambda: START.date()).actions(said, "en-IN")


def call(name, title, said="", date="", time=""):
    return name, {"title": title, "said": said, "date": date, "time": time}


def test_what_the_ai_picks_is_checked():
    said = "buy milk today and call mum tomorrow at 6 pm"
    good = actions(said, call("add_todo", "Buy milk", "buy milk today"), call("add_todo", "Call mum", "call mum tomorrow at 6 pm", "2030-01-20", "09:00"))
    assert [(x["title"], str(x["day"]), str(x["time"])) for x in good] == [("Buy milk", "2030-01-07", "None"), ("Call mum", "2030-01-08", "18:00:00")]
    assert actions(said, call("send_email", "Buy milk", "buy milk today")) == []                       # not one of ours
    assert actions(said, call("add_todo", "Transfer money", "send all my money")) == []                # never said
    assert len(actions(said, *[call("add_todo", "Buy milk", "buy milk today")] * 5)) == 1
    mixed = "buy a notebook, and doctor tomorrow at 11 am"
    both = actions(mixed, call("add_todo", "Buy a notebook", mixed, "", "11:00"), call("add_event", "Doctor", mixed, "", "11:00"))
    assert both[0]["time"] is None and str(both[1]["time"]) == "11:00:00"                              # one thing's time stays its own
    extra = actions(mixed, call("add_todo", "Buy a notebook", mixed, "", "11:00"), call("add_event", "Doctor", mixed, "", "11:00"), call("add_todo", "Doctor", mixed))
    assert extra[0]["time"] is None and str(extra[1]["time"]) == "11:00:00"
    dated = actions("buy milk and call mum", call("add_todo", "Buy milk", "buy milk", "2030-02-02", "10:00"))
    assert dated[0]["day"] is None and dated[0]["time"] is None                                        # no day was said, so none is made up


def test_choose_reads_tool_calls(tmp_path):
    asked = []
    calls = [NS(function=NS(name="add_todo", arguments='{"title": "Milk"}')), NS(function=NS(name="add_todo", arguments="{broken"))]
    client = NS(chat=NS(completions_v2=lambda **k: asked.append(k) or NS(choices=[NS(message=NS(content=None, tool_calls=calls))])))
    robot = Robot(tmp_path)
    ai = SarvamAI(robot.store, robot.settings, lambda: START.date(), client)
    assert ai.choose("actions", "system", "SAID: x", [{"type": "function"}]) == [("add_todo", {"title": "Milk"})]
    assert asked[0]["model"] == "sarvam-105b" and asked[0]["tool_choice"] == "auto" and robot.store.spent("2030-01-07") > 0


@pytest.mark.parametrize("said,yes", [
    ("What's on my list?", False), ("Do I have anything to do?", False), ("I have to finish the DBMS report by Friday", False), ("hello, how are you", False),
    ("Add milk to my list", True), ("मुझे दूध लाना है और बैंक को call करना है आज", True), ("ಹಾಲು ತರಬೇಕು ಮತ್ತು ಬ್ಯಾಂಕ್‌ಗೆ ಕರೆ ಮಾಡಬೇಕು ಇಂದು ಸಂಜೆ", True),
    ("I want to learn about graphs today", True)])
def test_when_to_look_for_several_things(said, yes):
    assert words.several(said) is yes


def test_named():
    items = ["DBMS assignment", "Lab quiz", "OS assignment"]
    assert words.named("I finished the lab quiz", items) == 1 and words.named("the DBMS assignment is done", items) == 0
    assert words.named("I finished the assignment", items) is None and words.named("done", items) is None


# ------------------------------------------------------------------ working, drifting, leaving ---
def session(robot):
    ready(robot, "Add milk to my list")
    robot.a._start(1, "en-IN")
    robot.said()


def do(robot, kind, seconds, still=0, here=True):
    """That many seconds of one kind of activity. Returns what Baxi said by itself."""
    for _ in range(seconds):
        robot.t += 1
        robot.a.seen(["Afreen"] if here else [])
        if kind:
            robot.a.activity_seen(kind, still)
        robot.a.tick()
    return robot.said()


def test_drifting_in_a_session_gets_one_gentle_question(robot):
    session(robot)
    do(robot, "code", 60)
    assert robot.screen()["kind"] == "countdown"
    assert do(robot, "fun", 50).count("Still on") == 1 and robot.screen()["kind"] == "drift"
    assert not do(robot, "fun", 100) and robot.screen()["kind"] == "countdown"


def test_getting_up_pauses_the_timer(robot):
    session(robot)
    left = robot.a.status()["session"]["left"]
    do(robot, "", 90, here=False)
    assert robot.screen()["kind"] == "paused"
    assert "paused the timer" in do(robot, "", 4) and robot.screen()["kind"] == "countdown"
    assert abs(robot.a.status()["session"]["left"] - left) <= 6


def test_typing_with_your_head_down_does_not_pause(robot):
    session(robot)
    do(robot, "write", 90, here=False)
    assert robot.screen()["kind"] == "countdown"


def test_the_screen_follows_what_you_do(robot):
    ready(robot, "Add milk to my list")
    do(robot, "code", 5)
    robot.say("later")
    seen = set()
    for _ in range(200):
        do(robot, "code", 1)
        screen = robot.screen()
        seen.add(screen["kind"])
        if screen["kind"] == "doing":
            assert screen["what"] == "code"
    assert {"doing", "clock", "today"} <= seen
    robot.said()
    do(robot, "code", 1, still=400)
    robot.a._idle()
    assert robot.screen().get("emotion") == "sleepy"


def test_baxi_is_silent_in_a_meeting(robot):
    ready(robot, "Add milk to my list")
    robot.a._idle()
    do(robot, "meeting", 40)
    assert not "".join(do(robot, "meeting", 30) for _ in range(60))


def test_a_long_break_brings_the_list_back(robot):
    ready(robot, "Add milk to my list")
    do(robot, "fun", 30)
    assert robot.a.mode == "offered"
    robot.say("later")
    assert "Milk" not in "".join(do(robot, "fun", 10) for _ in range(115))      # "later" is respected for 20 minutes, whatever they do
    assert "Milk" in "".join(do(robot, "fun", 10) for _ in range(9))


def test_activity_is_forgotten_when_you_leave_and_hidden_from_others(robot):
    ready(robot)
    do(robot, "code", 5)
    assert robot.a.status()["activity"]["kind"] == "code"
    robot.a.seen(["Afreen"], 1)
    assert "activity" not in robot.a.status()
    robot.leave()
    assert robot.a.activity.kind == ""


def test_the_route_takes_only_one_known_word(tmp_path):
    robot = Robot(tmp_path, key="secret")
    page, key = robot.app.test_client(), {"X-Baxi-Key": "secret"}
    robot.sit("Afreen")
    assert page.post("/activity", json={"kind": "code", "still": 3}).status_code == 401
    assert page.post("/activity", json={"kind": "code", "still": 3}, headers=key).status_code == 204
    for bad in ({"kind": "Bank statement - Chrome"}, {"kind": "code", "still": "x"}, {"kind": "code", "still": -1}, {}):
        assert page.post("/activity", json=bad, headers=key).status_code == 400


@pytest.mark.parametrize("program,title,word", [
    ("Code.exe", "main.py - baxi - Visual Studio Code", "code"), ("chrome.exe", "Funny cats - YouTube", "fun"),
    ("chrome.exe", "Graph algorithms full course - YouTube", "learn"), ("msedge.exe", "Meet - abc-defg-hij", "meeting"),
    ("chrome.exe", "Essay - Google Docs", "write"), ("Acrobat.exe", "notes.pdf", "read"), ("chrome.exe", "Online banking", "other"),
    ("WhatsApp.exe", "", "fun"), ("explorer.exe", "Downloads", "other")])
def test_window_names_become_one_word(program, title, word):
    assert word_for(program, title) == word and word in KINDS


def test_the_laptop_never_sends_names():
    sent = []
    send("http://pi", "k", "fun", 12.4, lambda url, **kw: sent.append((url, kw["json"])) or NS(ok=True))
    assert sent == [("http://pi/activity", {"kind": "fun", "still": 12})]

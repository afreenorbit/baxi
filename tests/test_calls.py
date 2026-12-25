"""Baxi's calls: when it rings, who can answer, and that a call can never book anything by itself."""
import datetime as dt

import httpx
import pytest
from baxi.voice_agent import NAMES, VoiceAgent
from conftest import Robot


class Caller:
    def __init__(self):
        self.asked = 0

    def address(self):
        self.asked += 1
        return {"url": "wss://example.test/one-time", "reference_id": "r1"}


@pytest.fixture
def robot(tmp_path):
    r = Robot(tmp_path)
    r.a.caller = Caller()
    r.sit("Afreen")
    r.say("I have to finish the DBMS assignment by Friday")
    r.work()
    r.task = r.store.open_tasks("Afreen")[0]["id"]
    r.a._idle()
    r.said()
    return r


def talk(r, *mine):
    assert r.a.call_me(r.task) and r.a.answer_call()
    return r.a.end_call([x for t in mine for x in (("baxi", "Shall we begin with five minutes?"), ("me", t))])


def test_ignored_twice_then_baxi_calls_instead_of_asking_again(robot):
    robot.store.update(robot.task, dodges=2, offered_at=None)
    robot.sit("Afreen", seconds=3)
    assert robot.a.mode == "ringing" and robot.screen()["kind"] == "call"
    assert robot.a.status()["call"] == {"state": "ringing", "title": robot.store.task(robot.task)["title"]}
    robot.sit("Afreen", seconds=35)                        # nobody picks up
    assert robot.a.mode != "ringing" and robot.store.task(robot.task)["dodges"] == 3
    robot.store.update(robot.task, offered_at=None)
    robot.sit("Afreen", seconds=5)
    assert robot.a.mode == "why"                           # not the same call again so soon


def test_without_a_voice_agent_nothing_rings(robot):
    robot.a.caller = None
    robot.store.update(robot.task, dodges=2, offered_at=None)
    robot.sit("Afreen", seconds=3)
    assert robot.a.mode == "why" and not robot.a.call_me(robot.task) and not robot.a.status()["calls"]


def test_the_agent_hears_only_about_this_task(robot):
    robot.calendar.day = [{"summary": "Secret", "start": {"dateTime": "2030-01-07T18:00:00+05:30"}}]
    robot.a.call_me(robot.task)
    told = robot.a.answer_call()
    assert set(told["variables"]) == {"person_name", "task", "due", "next_step", "minutes", "place", "day"} and told["variables"]["day"] == "not known" and "Secret" not in str(told)
    assert told["language"] == "English" and "Backsy" in told["hello"]
    assert robot.a.answer_call() is None                   # answered once only


def test_they_say_yes_and_the_minutes_begin(robot):
    line = talk(robot, "It's too big", "Okay, let's start")
    assert robot.a.mode == "working" and line.emotion == "happy" and not robot.calendar.added


def test_a_time_named_in_a_call_still_needs_a_clear_yes(robot):
    line = talk(robot, "I will do it at 6 pm")
    assert robot.a.mode == "confirm_slots" and "6" in line.text and robot.calendar.added == []
    robot.say("hmm maybe")
    assert robot.calendar.added == []
    robot.say("yes")
    assert len(robot.calendar.added) == 1 and "18:00" in robot.calendar.added[0]


def test_a_busy_or_past_time_is_asked_again_for_the_same_task(robot):
    talk(robot, "I will do it at 1 pm")                    # the pretend calendar is busy at 1
    assert robot.a.mode == "call_time" and robot.calendar.added == []
    robot.say("yes")
    assert robot.calendar.added == []
    robot.a._idle()
    robot.a.rang.clear()
    talk(robot, "I will do it at 9 am")                    # it's 10 already
    robot.say("make it 7 pm")
    assert robot.a.mode == "confirm_slots" and robot.a.ctx["task_id"] == robot.task


def test_the_ai_alone_cannot_decide(robot, monkeypatch):
    """Whatever the AI claims, their own words must show it. Baxi's words don't count."""
    for claim in ("start", "time", "finished"):
        monkeypatch.setattr(robot.ai, "ask", lambda *a, c=claim, **k: {"decision": c, "reason": "unclear"})
        robot.a.rang.clear()
        line = talk(robot, "I don't want to talk")
        assert robot.a.mode == "idle" and "later" in line.text and not robot.calendar.added
        assert robot.store.task(robot.task)["status"] == "open"
    assert robot.a.brain.after_call([("baxi", "yes let's start at 6 pm")], "en-IN") == ("later", None)


def test_stuck_gets_a_smaller_step_and_finished_can_be_undone(robot):
    talk(robot, "I am so tired")
    assert robot.a.mode == "offered" and robot.store.next_step(robot.task)["text"].startswith("Open the file")
    robot.a.rang.clear()
    robot.a._idle()
    talk(robot, "I already finished it")
    assert robot.store.task(robot.task)["status"] == "done"
    robot.say("no")
    assert robot.store.task(robot.task)["status"] == "open"


@pytest.mark.parametrize("said", ["Stop calling me", "please don't call me again", "मुझे फोन मत करो", "ಕಾಲ್ ಮಾಡಬೇಡಿ"])
def test_stop_calling_means_stop(robot, monkeypatch, said):
    monkeypatch.setattr(robot.ai, "ask", lambda *a, **k: {"decision": "start", "reason": "unclear"})
    assert "no more calls" in talk(robot, said, "okay").text.lower() and robot.a.mode == "idle"
    robot.a.rang.clear()
    assert not robot.a.call_me(robot.task) and not robot.a.status()["calls"]
    robot.store.update(robot.task, dodges=2, offered_at=None)
    robot.sit("Afreen", seconds=3)
    assert robot.a.mode == "why"


def test_someone_else_walks_up_and_the_call_ends(robot):
    robot.a.call_me(robot.task)
    robot.a.answer_call()
    robot.sit("Afreen", unknown=1, seconds=2)
    assert "call" not in robot.a.status() and robot.a.end_call([("me", "yes")]) is None and robot.a.call_address() is None


def test_minutes_are_counted_and_the_daily_limit_holds(robot):
    day = robot.a.today().isoformat()
    robot.a.call_me(robot.task)
    robot.a.answer_call()
    assert robot.store.spent(day) == 3.5
    robot.sit("Afreen", seconds=61)
    assert robot.store.spent(day) == 7
    robot.sit("Afreen", seconds=150)                       # the page never said it ended
    assert robot.a.mode != "calling" and robot.store.spent(day) == 10.5
    robot.a.rang.clear()
    assert not robot.a.call_me(robot.task)                 # 20 a day: another could reach 21


def test_a_missed_work_time_rings_once(robot):
    robot.sit("Afreen")
    robot.store.update(robot.task, offered_at=robot.a.clock())
    title = "Work on " + robot.store.task(robot.task)["title"]
    now = robot.a.now()
    event = lambda ago: {"summary": title, "start": {"dateTime": (now - dt.timedelta(minutes=ago)).isoformat()}}
    for ago, rings in ((2, False), (90, False), (10, True), (10, False)):
        robot.a.events["Afreen"] = (robot.a.today(), [event(ago)])
        assert robot.a._missed_time() is rings, ago
        robot.a._idle()
    robot.store.update(robot.task, active=robot.a.clock())  # they did begin
    robot.a.events["Afreen"] = (robot.a.today(), [event(12)])
    assert not robot.a._missed_time()


def test_asking_for_a_call_in_words(robot):
    assert "calling" in robot.say("call me about this") and robot.a.mode == "ringing"
    assert "later" in robot.say("later").lower() and robot.a.mode == "idle"
    robot.say("remind me to call mom at 6 pm")
    assert robot.a.mode != "ringing"


def test_routes(robot):
    web = robot.app.test_client()
    assert web.post("/call/answer").status_code == 409 and web.get("/voice/orgs/x/url").status_code == 503
    assert web.post(f"/call/{robot.task}").status_code == 204
    assert web.get("/voice/orgs/x/url").status_code == 503     # ringing, not answered yet
    assert web.post("/call/answer").get_json()["variables"]["task"]
    assert web.get("/voice/orgs/x/url").get_json()["reference_id"] == "r1"
    assert web.get("/voice/orgs/x/url").status_code == 503 and robot.a.caller.asked == 1       # one address a call
    for bad in ({}, {"lines": "yes"}, {"lines": [["them", "yes"]]}, {"lines": [["me", 5]]}):
        assert web.post("/call/end", json=bad).status_code == 400
    assert web.post("/call/end", json={"lines": [["me", "yes, let's start"]]}).status_code == 200 and robot.a.mode == "working"


def test_voice_agent_address_hides_the_key(capsys):
    assert VoiceAgent.from_env({}) is None and VoiceAgent.from_env({n: "x" for n in NAMES[:3]}) is None
    agent = VoiceAgent.from_env(dict(zip(NAMES, ("top-secret", "org", "work", "app/1"))))
    seen = []

    def get(status, body):
        def send(url, params, headers, timeout):
            seen.append((url, params, headers))
            return httpx.Response(status, json=body, request=httpx.Request("GET", url))
        return send
    agent.get = get(200, {"url": "wss://a", "reference_id": "r", "more": 1})
    assert agent.address() == {"url": "wss://a", "reference_id": "r"}
    assert seen[0] == ("https://apps.sarvam.ai/api/app-runtime/orgs/org/workspaces/work/apps/app%2F1/url", {"interaction_type": "call"}, {"X-API-Key": "top-secret"})
    for status, body in ((401, {}), (200, {}), (200, [])):
        agent.get = get(status, body)
        assert agent.address() is None
    assert "top-secret" not in capsys.readouterr().out


# ------------------------------------------------- calls next to the viva, the Pi's microphone and the quiet first minutes ---
def test_a_viva_is_not_interrupted_by_a_call(robot):
    robot.a._set("viva", 240, lang="en-IN", questions=[{"q": "Why?", "a": "Because.", "topic": "Why"}], marks=[])
    assert not robot.a.call_me(robot.task) and robot.a.mode == "viva"


def test_no_call_by_itself_in_the_first_minutes(robot):
    robot.store.update(robot.task, dodges=2, offered_at=None)
    robot.a.settled_at = robot.a.clock() + 60
    robot.sit("Afreen", seconds=30)
    assert robot.a.mode == "idle"
    robot.sit("Afreen", seconds=60)
    assert robot.a.mode == "ringing"


def test_feeling_low_in_a_call_brings_quiet_afterwards(robot):
    talk(robot, "I'm so tired and sad today")
    assert robot.a.settled_at > robot.a.clock() + 1700


def test_the_pi_microphone_stays_shut_during_a_call(robot):
    from baxi.mic import Mic
    m = Mic(robot.a.clock)
    m.wake, m.anyone, m.on_call = True, lambda: True, lambda: robot.a.mode in ("ringing", "calling")
    m.press("on")
    assert m.poll(False) == "open"
    robot.a.call_me(robot.task)
    assert m.poll(True) == "off" and not m.hearing
    robot.a.answer_call()
    m.press("on")                                          # not even Talk opens it
    assert m.poll(False) == "off"
    robot.a._idle()
    assert m.poll(False) == "open"

"""Reminders on a real phone: whose phone, when, how often, what it costs, and that a call there can't change anything."""
import datetime as dt

import httpx
import pytest
from baxi import words
from baxi.voice_agent import NAMES, PHONE_NAMES, Phone, rupees
from conftest import Robot

MOST = 11.7                                                # three minutes with the phone line
ENV = dict(zip(NAMES + PHONE_NAMES, ("top-secret", "org", "work", "app/1", "line-1", "+918000000000"))) | {"BAXI_PHONE_AFREEN": "+91 90000 00000"}


class FakePhone:
    def __init__(self):
        self.rang, self.works, self.result = [], True, None

    def of(self, person):
        return "+919000000000" if person == "Afreen" else None

    def ring(self, person, told):
        self.rang.append((person, told))
        return "a1" if self.works else None

    def outcome(self, attempt):
        return self.result


@pytest.fixture
def robot(tmp_path):
    r = Robot(tmp_path)
    r.settings.daily_rupees, r.settings.chat_rupees = 100, 0
    r.phone = r.a.phone = FakePhone()
    r.sit("Afreen")
    r.say("I have to finish the DBMS assignment by Friday")
    r.work()
    r.task = r.store.open_tasks("Afreen")[0]["id"]
    r.a._idle()
    r.said()
    r.day = r.a.today().isoformat()
    return r


def test_the_button_calls_and_tells_them_their_day(robot):
    robot.a.events["Afreen"] = (robot.a.today(), [{"summary": "Dentist", "start": {"dateTime": "2030-01-07T18:00:00+05:30"}}])
    web = robot.app.test_client()
    assert robot.a.status()["phone"] and web.post("/phone").status_code == 204
    robot.work()
    (person, told), = robot.phone.rang
    assert person == "Afreen" and told["language"] == "English" and set(told["variables"]) == {"person_name", "task", "due", "next_step", "minutes", "place", "day"}
    assert told["variables"]["place"] == "phone" and "Dentist" in told["variables"]["day"]
    assert "Backsy" in told["hello"] and "Dentist" in told["hello"] and "back to the screen" in told["hello"] and "DBMS" in told["hello"]
    assert robot.a.status()["on_phone"] and web.post("/phone").status_code == 400          # pressed twice


def test_an_empty_day_still_makes_sense(robot):
    robot.a.close_task(robot.task)
    robot.a._idle()
    robot.a.events["Afreen"] = (robot.a.today(), [])
    robot.store.update(robot.task, status="done")
    for t in robot.store.open_tasks("Afreen"):
        robot.store.update(t["id"], status="done")
    assert robot.a.phone_me()
    robot.work()
    told = robot.phone.rang[0][1]
    assert "Hi Afreen" in told["hello"] and "plan something" in told["hello"] and "{" not in told["hello"]


def test_it_never_calls_by_itself(robot):
    title = "Work on " + robot.store.task(robot.task)["title"]
    robot.store.update(robot.task, dodges=3, offered_at=None)
    robot.a.events["Afreen"] = (robot.a.today(), [{"summary": title, "start": {"dateTime": (robot.a.now() - dt.timedelta(minutes=10)).isoformat()}}])
    robot.sit("Afreen", seconds=400)
    robot.leave()
    robot.sit(seconds=400)
    robot.work()
    assert robot.phone.rang == []


def test_no_number_no_call(robot):
    robot.leave()
    robot.sit("Akshay")
    assert not robot.a.status()["phone"] and not robot.a.phone_me()
    robot.a.phone = None
    assert not robot.a.status()["phone"] and not robot.a.phone_me()


def test_nobody_else_can_make_it_ring(robot):
    robot.sit("Afreen", unknown=1, seconds=6)
    assert not robot.a.phone_me()
    robot.leave()
    assert not robot.a.phone_me() and robot.a.jobs.empty()


def test_asking_in_words(robot):
    assert "calling your cell phone" in robot.say("call my cell phone")
    robot.work()
    assert len(robot.phone.rang) == 1
    assert "can't" in robot.say("call my phone") and robot.a.jobs.empty()       # it's ringing already


@pytest.mark.parametrize("text,yes", [("call my phone", True), ("call my cell phone", True), ("ring me on my mobile", True), ("mere phone par call karo", True),
                                      ("मेरे फोन पर कॉल करो", True), ("ನನ್ನ ಫೋನ್\u200cಗೆ ಕರೆ ಮಾಡು", True), ("call me", False), ("don't call my phone", False), ("my phone is dead", False)])
def test_words_for_the_phone(text, yes):
    assert words.wants_phone(text) is yes


def test_at_most_five_a_day_and_within_the_daily_rupees(robot):
    for n in range(6):
        assert robot.a.phone_me() is (n < 5)
        robot.a.phoned.clear()
        robot.a._idle()
        robot.sit("Afreen", seconds=130)
        robot.a._idle()
    robot.t += 86400
    robot.settings.daily_rupees = 5
    robot.sit("Afreen", seconds=5)
    robot.a._idle()
    refused = robot.app.test_client().post("/phone")
    assert refused.status_code == 400 and "₹11.7" in refused.text and "₹5 limit" in refused.text and robot.a.phoned == []
    robot.settings.daily_rupees = 100
    assert robot.a.phone_me()


def after_a_call(r, seconds, *said):
    r.a._idle()
    r.said()
    assert r.a.phone_me()
    r.work()
    before = r.store.spent(r.day)
    r.sit("Afreen", seconds=60)
    r.work()
    assert len(r.a.phoned) == 1 and r.said() == ""         # still talking: Baxi is quiet at the desk
    r.phone.result = {"seconds": seconds, "said": list(said)}
    r.sit("Afreen", seconds=12)
    r.work()
    assert r.a.phoned == []
    return r.store.spent(r.day) - before + MOST


def test_afterwards_they_go_on_at_the_screen(robot):
    assert after_a_call(robot, 45, "Okay, let's go") == pytest.approx(3.9)       # the real cost replaces the highest
    said = robot.said()
    assert "good talking to you, Afreen" in said and "back to work" in said and "start with?" not in said and "DBMS" in said and robot.a.mode == "offered"
    robot.say("yes")
    assert robot.a.mode == "working"


def test_afterwards_with_nothing_to_do_it_asks(robot):
    robot.store.update(robot.task, status="done")
    after_a_call(robot, 20, "Okay")
    said = robot.said()
    assert "back to work" in said and "What shall we start with?" in said


def test_a_missed_call_is_free(robot):
    assert after_a_call(robot, 0) == pytest.approx(0)
    assert "didn't pick up" in robot.said()


def test_a_phone_call_changes_nothing(robot):
    after_a_call(robot, 45, "yes book it at 6 pm", "I already finished it", "let's start")
    assert robot.calendar.added == [] and robot.a.mode == "offered" and robot.store.task(robot.task)["status"] == "open"


def test_stop_calling_said_on_the_phone_means_stop(robot):
    after_a_call(robot, 20, "please don't call me again")
    robot.sit("Afreen", seconds=130)
    robot.a._idle()
    assert not robot.a.phone_me() and not robot.a.status()["calls"]


def test_never_hears_how_it_went(robot):
    robot.a.phone_me()
    robot.work()
    for _ in range(12):
        robot.sit("Afreen", seconds=30)
        robot.work()
    assert robot.a.phoned == [] and robot.store.spent(robot.day) == pytest.approx(MOST)


def test_a_call_that_fails_is_said_and_not_tried_again(robot):
    robot.phone.works = False
    robot.a.phone_me()
    robot.work()
    assert "can't call your phone" in robot.said() and len(robot.phone.rang) == 1 and robot.a.phoned == []


@pytest.mark.parametrize("lang", words.LANGUAGES)
def test_every_language_has_its_own_words(robot, lang):
    robot.people["Afreen"].language = lang
    assert robot.a.phone_me()
    told = robot.a.jobs.get()[3]
    assert "{" not in told["hello"] and "Baxi" not in told["hello"] and told["language"] in ("English", "Hindi", "Kannada")


def test_cost():
    assert [round(rupees(s), 2) for s in (0, 1, 45, 61, 180)] == [0, 3.7, 3.9, 7.6, 11.7]


def test_only_real_numbers():
    phone = Phone.from_env(ENV)
    assert phone.of("Afreen") == "+919000000000" and phone.of("Akshay") is None
    assert Phone.from_env(ENV | {"BAXI_PHONE_AFREEN": "90000 00000"}).of("Afreen") is None      # needs the +91
    assert Phone.from_env({**ENV, "SARVAM_PHONE_NUMBER": ""}) is None and Phone.from_env({}) is None


def test_what_sarvam_is_sent_and_nothing_secret_is_printed(capsys):
    phone, seen = Phone.from_env(ENV | {"SARVAM_VOICE_VERSION": "2"}), []

    def post(status, body):
        def send(url, json, headers, timeout):
            seen.append((url, json, headers))
            return httpx.Response(status, json=body, request=httpx.Request("POST", url))
        return send
    phone.post = post(200, {"attempt_id": "a1"})
    assert phone.ring("Afreen", {"hello": "Hi", "language": "Hindi", "variables": {"task": "x"}}) == "a1"
    url, body, headers = seen[0]
    assert url == "https://apps.sarvam.ai/api/outbounds/v1/orgs/org/workspaces/work/outbounds" and headers == {"X-API-Key": "top-secret"}
    assert body == {"app_config": {"app_id": "app/1", "app_version": 2, "agent_variables": {"task": "x"},
                                   "connection_config": {"connection_id": "line-1", "agent_phone_number": "+918000000000"},
                                   "app_overrides": {"initial_bot_message": "Hi", "initial_language_name": "Hindi"}},
                    "user_config": {"user_phone_number": "+919000000000"}}
    for status, reply in ((422, {"detail": "+919000000000"}), (200, {}), (200, [])):
        phone.post = post(status, reply)
        assert phone.ring("Afreen", {"hello": "", "language": "English", "variables": {}}) is None
    out = capsys.readouterr().out
    assert "top-secret" not in out and "9000000000" not in out


def test_reading_how_the_call_went():
    phone = Phone.from_env(ENV)
    call = {"attempt_id": "a1", "connectivity_status": "connected", "end_datetime": None, "duration_in_seconds": None, "interaction_id": "20300107/x"}

    def get(url, headers, timeout, params=None):
        body = {"items": [call]} if url.endswith("/attempts") else {"messages": [{"role": "assistant", "content": "Hi"}, {"role": "user", "content": "Okay"}]}
        assert url.endswith(("/analytics/v1/org/work/app%2F1/attempts", "/transcripts/20300107%2Fx"))
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))
    phone.get = get
    assert phone.outcome("a1") is None and phone.outcome("other") is None
    call.update(end_datetime="2030-01-07T05:00:00", duration_in_seconds=42.0)
    assert phone.outcome("a1") == {"seconds": 42.0, "said": ["Okay"]}
    call.update(connectivity_status="no_answer", end_datetime=None, duration_in_seconds=0, interaction_id=None)
    assert phone.outcome("a1") == {"seconds": 0.0, "said": []}


def test_every_button_on_the_page_gets_through():
    """The page's own server passes on only the routes it knows."""
    import re
    from pathlib import Path

    from talk_app import GET, POST
    page = (Path(__file__).resolve().parents[1] / "laptop" / "ui" / "index.html").read_text("utf-8")
    used = set(re.findall(r"/api/([a-z_.]+)", page)) | set(re.findall(r"\bpost\('([a-z_]+)", page))
    assert "phone" in used and used <= GET | POST | {"camera.jpg", "look", "open", "quit"}, used - GET - POST


# ---- said at the desk, word for word, and none of it worked then ----
def lines(robot):
    out = []
    while line := robot.a.next_line():
        out.append(line.text)
    return " ".join(out)


def wait(robot, seconds, here=True):
    for _ in range(seconds):
        robot.t += 1
        robot.a.seen(["Afreen"] if here else [], 0)
        robot.a.tick()
        while not robot.a.jobs.empty():
            robot.a.run_job(robot.a.jobs.get())


@pytest.mark.parametrize("said, seconds", [
    ("Call my cell phone in next thirty seconds.", 30),
    ("I usually forget things. So, I want you to call my cell phone right now because I'm going right now. Call me back in a minute because I have forget things soon, very easily. "
     "Give me a call to my cell phone number. Bye.", 60),
    ("Okay, do one thing. I am going out for about 2 minutes. Start a timer of 2 minutes. Actually, do it for 1 minute. After 1 minute, give me a call, okay? For telling me that you need "
     "to come back, you have work pending. I am going, I'll be back in 1 minute. Give me a reminder of, reminder call.", 60),
    ("I am doing great. I want one help from you. I'm going out for 30 seconds, 30 seconds. Give me a call back to my real number, 'cause I'm gonna forget things. "
     "Start the timer and give me a. call back as soon as the clock hits 000 seconds.", 30),
    ("Call me in one minute. I'm going out.", 60),
    ("Start a timer of 2 minutes. Just call me when your time is up.", 120),
    ("give me a call after 45 seconds", 45),
])
@pytest.mark.parametrize("here", [True, False])
def test_the_phone_rings_when_the_time_is_up(robot, said, seconds, here):
    assert "ring your cell phone" in robot.say(said) and robot.phone.rang == []
    wait(robot, seconds - 2, here)
    assert robot.phone.rang == []
    wait(robot, 4, here)
    (person, told), = robot.phone.rang
    assert person == "Afreen" and "as you asked" in told["hello"] and told["variables"]["place"] == "phone"
    assert "time's up" not in lines(robot)


def test_if_the_phone_cannot_ring_it_says_so_and_calls_out_here(robot):
    robot.phone.works = False
    before = robot.store.spent(robot.day)
    robot.say("call my cell phone in 30 seconds")
    wait(robot, 33)
    assert "time's up" in lines(robot) and robot.a.phoned == [] and robot.store.spent(robot.day) == pytest.approx(before)


def test_it_says_what_is_in_the_way(robot, monkeypatch):
    monkeypatch.setattr(robot.phone, "of", lambda person: None)
    assert "don't have your phone number" in robot.say("Call my cell phone")
    reply = robot.say("call my cell phone in 1 minute")
    assert "don't have your phone number" in reply and "tell you here" in reply
    assert "haven't rung" in robot.say("Did you call my real cell phone number?")


def test_it_knows_whether_it_called(robot):
    assert "haven't rung your phone" in robot.say("Did you call my real cell phone number?")
    robot.say("call my cell phone")
    robot.work()
    robot.a.phoned.clear()
    assert robot.say("Did you call me?").startswith("Yes, I rang")


@pytest.mark.parametrize("said", ["I have to call my phone company", "did you call my phone?", "stop calling my phone", "my phone bill is due"])
def test_not_a_wish_for_a_call(said):
    from baxi import words
    assert not words.by_phone(said)


def test_the_question_is_asked_again_clearly_and_the_phone_is_not_forgotten(robot):
    assert "how many minutes" in robot.say("Start a timer and give me a call on my real number")
    assert "how long should I wait" in robot.say("What how many minutes? I did not understand.")
    assert "1 minute, starting now. I'll ring your cell phone" in robot.say("One minute. I'm going out.")
    wait(robot, 63, here=False)
    assert len(robot.phone.rang) == 1


def test_changing_where_it_calls_while_the_timer_runs(robot):
    assert "tell you here" in robot.say("start a timer for 2 minutes")
    assert "ring your cell phone when it's over" in robot.say("call my cell phone when the time is up")
    assert "not on your phone" in robot.say("no, not on my phone, just here")
    wait(robot, 123)
    assert robot.phone.rang == [] and "time's up" in lines(robot)


def test_call_me_without_a_known_number_is_said_here_without_fuss(robot, monkeypatch):
    monkeypatch.setattr(robot.phone, "of", lambda person: None)
    reply = robot.say("call me in one minute")
    assert "tell you here" in reply and "phone number" not in reply


@pytest.mark.parametrize("said", ["start a timer for 1 minute", "I want to stretch for 1 minute", "start a timer for 1 minute, just tell me here", "remind me in 1 minute"])
def test_an_ordinary_timer_does_not_spend_money_on_a_call(robot, said):
    robot.say(said)
    wait(robot, 63)
    assert robot.phone.rang == [] and "time's up" in lines(robot)


# ---- "I told it to call me in a minute, but it called me in an instant" ----
@pytest.mark.parametrize("said, seconds", [
    ("Call me in about a minute on my cell phone.", 60), ("call my cell phone, about 1 minute", 60), ("can you call my cell phone one minute from now?", 60),
    ("call my cell phone in 1min", 60), ("call my phone in 30sec", 30), ("Give me a call on my real number. In about a minute.", 60),
    ("Call me in about a minute to my cell phone number.", 60), ("I want a call on my phone. Call my cell phone, 1 minute.", 60), ("call my phone at 10:30", None),
])
def test_a_call_with_any_time_in_it_never_rings_at_once(robot, said, seconds):
    reply = robot.say(said)
    robot.work()
    assert robot.phone.rang == [] and "ring your cell phone" in reply, reply
    if seconds:
        wait(robot, seconds - 3)
        assert robot.phone.rang == []
        wait(robot, 5)
    assert len(robot.phone.rang) == (1 if seconds else 0)


@pytest.mark.parametrize("said", ["call my cell phone later", "call my phone after some time", "call my cell phone in a few hours or something like that", "call my phone tomorrow"])
def test_an_unclear_time_is_asked_about(robot, said):
    reply = robot.say(said)
    robot.work()
    assert robot.phone.rang == [] and ("how many minutes" in reply or "ring your cell phone" in reply)


@pytest.mark.parametrize("said", ["Call my cell phone.", "Call my phone right now!", "I've been working for 2 hours, call my cell phone now"])
def test_right_now_still_means_now(robot, said):
    assert "calling your cell phone" in robot.say(said)
    robot.work()
    assert len(robot.phone.rang) == 1


# ---- "I declined the call, and then it didn't take any voice input" ----
@pytest.mark.parametrize("how", ["talk", "type"])
def test_after_declining_the_microphone_opens_again_at_once(robot, how):
    page, mic = robot.app.test_client(), robot.app.mic
    robot.say("call my cell phone")
    robot.work()                                           # ringing. Sarvam won't say for a while that it was declined
    page.get("/mic")
    assert robot.a.on_phone() and mic.state() == "off"
    if how == "talk":
        assert page.post("/mic", data="on").status_code == 204
        assert mic.state() == "open"
    else:
        assert page.post("/text", data="hello, are you there?").status_code == 200
    assert not robot.a.on_phone() and mic.on_call() is False
    robot.phone.result = {"seconds": 0, "said": []}        # now Sarvam knows
    spent = robot.store.spent(robot.day)
    wait(robot, 20)
    assert robot.a.phoned == [] and robot.store.spent(robot.day) < spent and "pick up" not in lines(robot)

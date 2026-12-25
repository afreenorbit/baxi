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
    r.settings.daily_rupees = 100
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

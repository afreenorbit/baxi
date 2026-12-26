"""The phone app's side of Baxi: what is kept, for whom, and what happens when the internet is gone. No real Supabase."""
import base64
import json

import httpx
import pytest
from baxi.phone_app import PhoneApp, title_of

from conftest import Robot


class FakeSupabase:
    """Answers like Supabase. It remembers what it was given."""

    def __init__(self):
        self.saved, self.signed_in, self.down, self.answer, self.status = [], 0, False, "saved", 200
        self.profiles = [{"baxi_name": n, "name": n, "age": None, "what_i_do": "", "working_on": "", "about": "", "save_chats": True}
                         for n in ("Afreen", "Akshay")]

    def __call__(self, request):
        if self.down:
            raise httpx.ConnectError("no internet")
        body = json.loads(request.content or b"{}")
        assert request.headers["apikey"] == "sb_publishable_x"
        if request.url.path == "/auth/v1/token":
            if body["password"] != "robot pass":
                return httpx.Response(400, json={"error_code": "invalid_credentials"})
            self.signed_in += 1
            return httpx.Response(200, json={"access_token": f"t{self.signed_in}", "expires_in": 3600})
        if request.headers.get("authorization") != f"Bearer t{self.signed_in}":
            return httpx.Response(401, json={})
        if self.status != 200:
            return httpx.Response(self.status, json={})
        if request.url.path.endswith("/baxi_profiles"):
            return httpx.Response(200, json=self.profiles)
        if self.answer == "saved":
            self.saved.append(body)
        return httpx.Response(200, json=self.answer)

    def lines(self):
        return [(x["p_person"], x["p_role"], x["p_body"]) for x in self.saved]


@pytest.fixture
def desk(tmp_path):
    r = Robot(tmp_path)
    r.online = FakeSupabase()
    r.a.chat_app = r.app_link = PhoneApp(r.store, "https://x.supabase.co/", "sb_publishable_x", "robot@example.com", "robot pass",
                                         httpx.Client(transport=httpx.MockTransport(r.online)))
    return r


def waiting(r):
    return r.store._all("SELECT COUNT(*) AS n FROM to_app")[0]["n"]


def test_a_chat_is_saved_with_the_hello_first(desk):
    desk.sit("Afreen")
    desk.app_link.step()
    assert desk.online.saved == []                         # sitting down alone is not a chat
    reply = desk.say("I feel fine today, tell me something nice")
    desk.app_link.step()
    lines = desk.online.lines()
    assert lines[0] == ("Afreen", "baxi", desk.hello)
    assert lines[-2:] == [("Afreen", "you", "I feel fine today, tell me something nice"), ("Afreen", "baxi", reply)]
    assert [x["p_first"] for x in desk.online.saved] == [True] + [False] * (len(lines) - 1)
    assert len({x["p_session"] for x in desk.online.saved}) == 1 and len({x["p_id"] for x in desk.online.saved}) == len(lines)
    times = [x["p_at"] for x in desk.online.saved]
    assert times == sorted(times) and len(set(times)) == len(times)
    assert waiting(desk) == 0


def test_leaving_or_new_chat_starts_another(desk):
    desk.sit("Afreen")
    desk.say("tell me about the moon")
    desk.a.new_chat()
    desk.say("tell me about the sun")
    desk.leave()
    desk.sit("Afreen")
    desk.say("tell me about the stars")
    desk.app_link.step()
    assert len({x["p_session"] for x in desk.online.saved}) == 3


def test_two_people_never_share_a_chat(desk):
    desk.sit("Afreen")
    desk.say("this is only mine")
    desk.leave()
    desk.sit("Akshay")
    desk.say("and this is mine")
    desk.app_link.step()
    whose = {x["p_body"]: (x["p_person"], x["p_session"]) for x in desk.online.saved}
    assert whose["this is only mine"][0] == "Afreen" and whose["and this is mine"][0] == "Akshay"
    assert whose["this is only mine"][1] != whose["and this is mine"][1]


def test_nothing_is_kept_when_someone_else_is_there_or_nobody_is_known(desk):
    desk.a.heard("who is there")
    desk.sit("Afreen", "Akshay")
    desk.a.heard("a secret with company")
    desk.leave()
    desk.sit("Afreen", unknown=1)
    desk.a.heard("a secret beside a stranger")
    desk.app_link.step()
    assert not any("secret" in x["p_body"] or "who is" in x["p_body"] for x in desk.online.saved)


def test_without_internet_the_chat_waits_and_survives_a_restart(desk):
    desk.online.down = True
    desk.sit("Afreen")
    desk.say("tell me about the moon")
    assert desk.app_link.step() == 15
    n = waiting(desk)
    assert n >= 2 and desk.online.saved == []
    again = PhoneApp(desk.store, "https://x.supabase.co", "sb_publishable_x", "robot@example.com", "robot pass",
                     httpx.Client(transport=httpx.MockTransport(desk.online)))
    desk.online.down = False
    again.step()
    assert len(desk.online.saved) == n and waiting(desk) == 0


def test_an_old_sign_in_is_renewed(desk):
    desk.sit("Afreen")
    desk.app_link.step()
    desk.online.signed_in += 1                             # Supabase no longer takes the old one
    desk.say("still there")
    desk.app_link.step()
    assert waiting(desk) == 0 and desk.online.saved


@pytest.mark.parametrize("status, wait", [(403, 120), (404, 120), (500, 15), (503, 15), (429, 15)])
def test_a_setup_problem_or_outage_loses_nothing(desk, status, wait):
    desk.sit("Afreen")
    desk.say("tell me about the moon")
    n, desk.online.status = waiting(desk), status
    assert desk.app_link.step() == wait and waiting(desk) == n


def test_a_message_that_can_never_be_taken_does_not_block_the_rest(desk):
    desk.sit("Afreen")
    desk.app_link.step()
    desk.say("tell me about the moon")
    desk.online.status = 400
    desk.app_link.step()
    assert waiting(desk) == 0


def test_a_wrong_password_waits_and_never_prints_it(desk, capsys):
    desk.app_link.password = "wrong secret"
    desk.sit("Afreen")
    desk.say("hello there my friend")
    assert desk.app_link.step() == 300 and waiting(desk)
    out = capsys.readouterr().out
    assert "refused" in out and "wrong secret" not in out and "my friend" not in out


def test_saving_switched_off_in_the_app(desk):
    desk.online.profiles[0]["save_chats"] = False
    desk.sit("Afreen")
    desk.app_link.step()
    desk.say("do not keep this")
    assert waiting(desk) == 0
    desk.app_link.step()
    assert desk.online.saved == []


@pytest.mark.parametrize("answer", ["gone", "off", "nobody"])
def test_a_chat_deleted_on_the_phone_does_not_come_back(desk, answer):
    desk.sit("Afreen")
    desk.say("tell me about the moon")
    desk.app_link.step()
    first = desk.online.saved[0]["p_session"]
    desk.online.answer = answer
    desk.say("tell me about the sun")
    desk.app_link.step()
    assert waiting(desk) == 0
    desk.online.answer = "saved"
    desk.app_link.profiles = {}
    desk.online.saved.clear()
    desk.say("tell me about the stars")
    desk.app_link.step()
    assert desk.online.saved and all(x["p_session"] != first for x in desk.online.saved) and desk.online.saved[0]["p_first"]


def test_what_they_wrote_about_themselves_reaches_the_ai(desk, monkeypatch):
    desk.online.profiles[0] |= {"what_i_do": "Robotics student", "working_on": "Viva on\nMonday", "age": 20}
    desk.sit("Afreen")
    desk.app_link.step()
    facts = []
    real = desk.a.brain.talk
    monkeypatch.setattr(desk.a.brain, "talk", lambda h, f, lang: facts.append(f) or real(h, f, lang))
    desk.say("tell me something nice")
    assert "Robotics student" in facts[0] and "Viva on Monday" in facts[0] and "age: 20" in facts[0]
    assert desk.app_link.about("Akshay") == "" and desk.app_link.about("Nobody") == ""


def test_off_by_default_and_never_with_a_master_key(desk, capsys):
    good = {"BAXI_APP_URL": "https://x.supabase.co", "BAXI_APP_KEY": "sb_publishable_x", "BAXI_APP_EMAIL": "r@example.com", "BAXI_APP_PASSWORD": "p"}
    assert PhoneApp.from_env(desk.store, {}) is None
    assert PhoneApp.from_env(desk.store, good).url == "https://x.supabase.co"
    for name in good:
        assert PhoneApp.from_env(desk.store, good | {name: ""}) is None
    old = "a." + base64.urlsafe_b64encode(json.dumps({"role": "service_role"}).encode()).decode().rstrip("=") + ".b"
    for key in ("sb_secret_abc", old):
        assert PhoneApp.from_env(desk.store, good | {"BAXI_APP_KEY": key}) is None
    assert PhoneApp.from_env(desk.store, good | {"BAXI_APP_URL": "http://x.supabase.co"}) is None
    assert "sb_secret_abc" not in capsys.readouterr().out


@pytest.mark.parametrize("said, title, kept", [
    ("hello Baxi", "Hello Baxi", False),
    ("yes", "Hello Baxi", False),
    ("Hey Baxi, remind me about the robotics meeting.", "Remind me about the robotics meeting", True),
    ("Hi Baxi. What is in my physics notes?", "What is in my physics notes", True),
    ("Take a viva from my notes", "Viva", True),
    ("मुझे नींद आ रही है", "मुझे नींद आ रही है", True),
    ("ನನಗೆ ಸಹಾಯ ಮಾಡು", "ನನಗೆ ಸಹಾಯ ಮಾಡು", True),
])
def test_titles(said, title, kept):
    assert title_of(said) == (title, kept)


def test_a_long_title_is_cut_between_words():
    title, _ = title_of("I have to finish my database report before the end of this very long week")
    assert len(title) <= 50 and title.endswith("…") and " " in title


def test_baxi_speaks_the_language_picked_in_the_app(desk):
    picked = []
    desk.app_link.on_language = lambda person, lang: picked.append((person, lang))
    desk.app_link.step()
    assert picked == []                                    # an older database gives no language at all
    desk.online.profiles[0]["language"] = "ta-IN"
    for _ in range(2):                                     # read twice, told once: a change made at the desk stays
        desk.app_link.read_at = -1e9
        desk.app_link.step()
    assert picked == [("Afreen", "ta-IN")]


def test_an_email_draft_is_its_own_message_that_the_app_can_open(desk):
    desk.app_link.step()
    desk.sit("Afreen")
    desk.say("hello Baxi, how are you today")
    task = desk.store.add_task("Afreen", "Email Rao", "email", "ask for the marks", "Rao")
    desk.store.set_steps(task, [{"text": "Email Rao", "minutes": 5}])
    draft = {"subject": "Marks", "body": "Dear Rao,\n\nMay I see my marks?\n\nAfreen", "found_to": "rao@college.edu", "sources": [{"url": "https://college.edu/a", "title": "Staff page"}]}
    desk.store.update(task, prep="ready", draft=draft)
    line = desk.a._review(desk.store.task(task), "en-IN")
    desk.a._keep_line(line)
    desk.app_link.step()
    mail, after = [body for who, role, body in desk.online.lines()][-2:]
    assert mail == "✉ Rao\nMarks\n\nDear Rao,\n\nMay I see my marks?\n\nAfreen\n\n📮 rao@college.edu\n🔗 https://college.edu/a Staff page"
    assert after == "Do you want to change anything, or shall I send it?" and "Dear Rao" in line.text

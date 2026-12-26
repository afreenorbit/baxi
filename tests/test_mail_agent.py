"""The agent that writes emails: it can't send, invent or go past the daily number. No internet."""
import httpx
import pytest
from conftest import START, Robot
from test_agent import DONE, Cloud, asks

from baxi.agent import URL, SarvamAgent
from baxi.brain import blanks, invented
from baxi.config import Settings
from baxi.mail_agent import ABOUT, FUNCTIONS, INSTRUCTIONS, NAME, SETTINGS, Allowance, MailJob
from baxi.practice_ai import PracticeAI
from baxi.sarvam_ai import AIError

EMAIL = "I have to email my professor about the internship, I keep avoiding it"
SOURCE = "TO: ACT\nSAID: my internet has been bad for two weeks"
TASK = {"id": 1, "title": "Email ACT", "about": "my internet has been bad for two weeks", "recipient": "ACT", "deadline": None, "kind": "email"}
GOOD = "Dear team,\n\nMy internet has been bad for two weeks. My account number is [your account number]. Please tell me when it can be fixed.\n\nThank you,\nAfreen"


def job():
    return MailJob(TASK, "Afreen", "en-IN", SOURCE)


def save(j, body=GOOD, subject="Internet problem", **more):
    return j.call("save_email", {"subject": subject, "body": body, **more})


# ------------------------------------------------------------------ what the agent may do ---
def test_its_only_function_saves_a_draft():
    assert [f["name"] for f in FUNCTIONS] == ["save_email"]
    on = {k for k, v in SETTINGS["builtin_tools"].items() if v}
    assert on == {"web_search"} and job().call("send_email", {})[1]


def test_a_good_draft_is_kept_and_blanks_may_stay():
    j = job()
    assert save(j, GOOD.replace("Afreen", "SIGN AS: Afreen") + " [cite:328f9d9c]") == ("Saved.", False)
    assert "cite" not in j.mail["body"] and "SIGN AS" not in j.mail["body"] and blanks(j.mail) == ["your account number"]


@pytest.mark.parametrize("body", [
    "Dear team, my internet has been bad for 14 days. Please fix it soon.", "Dear team, I have already submitted a form. Please fix it soon.",
    "Dear team, please fix it by Friday because I need it.", "Dear [a], my [b] and [c] and [d] need a repair, please."])
def test_made_up_details_and_too_many_blanks_are_sent_back(body):
    answer, problem = save(job(), body)
    assert problem and answer != "Saved."


def test_it_cannot_get_stuck_and_wrong_values_are_explained():
    j, bad = job(), "Dear team, my internet has been bad for 14 days. Please fix it soon."
    assert [save(j, bad)[1] for _ in range(3)] == [True, True, False]
    for args in (None, {}, {"text": "x"}, {"subject": "", "body": ""}):
        assert job().call("save_email", args)[1]


def test_an_address_counts_only_if_a_page_really_showed_it():
    j = job()
    j.saw({"results": [{"url": "https://act.in/contact", "text": "Write to helpdesk@act.in or call us"}]})
    j.found["https://act.in/contact"] = "Contact"
    for wrong in ("support@act.in", "desk@act.in", "", None):
        save(j, address=wrong)
        assert j.address is None, wrong
    save(j, address="helpdesk@act.in", sources=["https://act.in/contact", "https://made-up.com"])
    assert j.address == "helpdesk@act.in" and j.sources == [{"title": "Contact", "url": "https://act.in/contact"}]


def test_a_blank_is_fine_only_where_it_was_already():
    assert invented("My number is [your number]", "SAID: hello") and not invented("My number is [your number]", "BODY: [your number]")


# ------------------------------------------------------------------ on Sarvam ---
def test_it_is_a_second_agent_and_leaves_the_first_one_alone():
    cloud = Cloud([asks("save_email", subject="Internet problem", body=GOOD, address="", sources=[]), DONE],
                  agents=[{"id": "a0", "name": "Baxi", "description": "x", "deployState": "live"}])
    agent = SarvamAgent("k", httpx.Client(base_url=URL, transport=httpx.MockTransport(cloud)), name=NAME, about=ABOUT, instructions=INSTRUCTIONS, settings=SETTINGS)
    j = job()
    agent.run(j)
    assert j.mail["subject"] == "Internet problem" and not [p for m, p, b in cloud.calls if "a0" in p]
    assert [b["name"] for m, p, b in cloud.calls if (m, p) == ("POST", "/v2/agents")] == ["Baxi email writer"]


# ------------------------------------------------------------------ how many a day ---
def test_the_daily_number_is_per_account_and_survives_a_restart(tmp_path):
    a = Allowance(tmp_path / "l.db")
    assert [a.take("x", "d1", 2) for _ in range(3)] == [True, True, False]
    assert not Allowance(tmp_path / "l.db").take("x", "d1", 2)
    assert a.take("y", "d1", 2) and a.take("x", "d2", 2)
    a.give_back("x", "d1")
    assert a.take("x", "d1", 2) and a.used("x", "d1") == 2


# ------------------------------------------------------------------ in Baxi ---
class MailAI(PracticeAI):
    body, fail, runs = "Dear Professor,\n\nI would like to ask about the internship. Could we talk when you have time?\n\nThank you,\nAfreen", False, 0

    def run_mail_agent(self, job, on_step):
        self.runs, self.job = self.runs + 1, job
        if self.fail:
            raise AIError("sarvam agent: took too long", "busy")
        on_step("web_search", "internship")
        job.saw("rao@college.edu")
        assert not save(job, self.body, "Internship", address="rao@college.edu")[1]
        on_step("save_email", "")


@pytest.fixture
def baxi(tmp_path):
    robot = Robot(tmp_path, ai=MailAI(lambda: START.date()))
    robot.sit("Afreen")
    robot.t += 30
    return robot


def ask(baxi):
    baxi.say(EMAIL)
    baxi.work()
    return baxi.store.open_tasks("Afreen")[-1]


def hear(baxi):
    baxi.sit("Afreen", seconds=30)
    assert "your email is ready" in baxi.said()
    return baxi.say("yes")


def test_it_writes_and_nothing_goes_without_a_yes_and_an_address(baxi):
    draft = ask(baxi)["draft"]
    assert draft["subject"] == "Internship" and draft["found_to"] == "rao@college.edu"
    assert "ask about the internship" in hear(baxi) and not baxi.mailer.sent
    assert "email address" in baxi.say("send it")                 # an address it found is only shown
    assert baxi.a.status()["found_to"] == "rao@college.edu" and baxi.store.contact("Afreen", "Professor") is None
    baxi.a.add_contact("Professor", "rao@college.edu")
    assert baxi.a.mode == "confirm_send" and not baxi.mailer.sent
    baxi.say("yes")
    assert len(baxi.mailer.sent) == 1
    assert "wrote your email" in [x["did"] for x in baxi.a.status()["sarvam"]]


def test_an_email_with_a_blank_is_never_sent(baxi):
    baxi.ai.body = "Dear Professor,\n\nI would like to ask about the internship. My roll number is [your roll number].\n\nThank you,\nAfreen"
    ask(baxi)
    baxi.a.add_contact("Professor", "rao@college.edu")
    assert "Something is still missing: your roll number" in hear(baxi)
    assert baxi.a.status()["tasks"][-1]["missing"] == ["your roll number"]
    for words in ("send it", "yes", "no changes"):
        baxi.say(words)
        assert baxi.a.mode != "confirm_send" and not baxi.mailer.sent


def test_after_today_s_number_it_still_writes_a_simpler_one(baxi):
    baxi.settings.emails_a_day = 1
    baxi.a.allowance.take("Afreen", START.date().isoformat(), 1)
    draft = ask(baxi)["draft"]
    assert draft["limit"] and draft["body"] and baxi.ai.runs == 0
    assert "today's 1 emails" in hear(baxi)


def test_a_failed_try_does_not_count_and_an_email_is_still_written(baxi):
    baxi.ai.fail = True
    draft = ask(baxi)["draft"]
    assert draft["body"] and "limit" not in draft and baxi.a.allowance.used("Afreen", START.date().isoformat()) == 0


def test_a_change_costs_none_and_keeps_the_sources(baxi):
    ask(baxi)
    hear(baxi)
    baxi.say("make it shorter")
    draft = baxi.store.open_tasks("Afreen")[-1]["draft"]
    assert draft["found_to"] == "rao@college.edu" and baxi.ai.runs == 1
    assert baxi.a.allowance.used("Afreen", START.date().isoformat()) == 1


def test_zero_turns_the_agent_off(baxi):
    baxi.settings.emails_a_day = 0
    assert ask(baxi)["draft"]["body"] and baxi.ai.runs == 0


def test_claims_only_prism_can_see_are_cut_from_its_draft(baxi):
    claim = "I have restarted the router many times."
    baxi.ai.body = f"Dear Professor,\n\nI would like to ask about the internship. {claim} Could we talk when you have time?\n\nThank you,\nAfreen"
    baxi.ai.decide = lambda about, questions: {k: float(claim in q["instructions"]) for k, q in questions.items()}
    body = ask(baxi)["draft"]["body"]
    assert "router" not in body and "ask about the internship" in body


def test_on_the_website_a_new_visit_does_not_bring_new_emails(tmp_path):
    from public_demo import Purse, Visitor
    settings, shared = Settings(data_dir=tmp_path, emails_a_day=3), Allowance(tmp_path / "limits.db")
    one, two, other = (Visitor(settings, Purse(100), shared, name) for name in ("akshay", "akshay", "judge"))
    try:
        assert all(v.assistant.s.emails_a_day == 3 for v in (one, two, other))
        assert all(one.assistant.allowance.take(one.assistant.account, "d", 3) for _ in range(3))
        assert not two.assistant.allowance.take(two.assistant.account, "d", 3) and other.assistant.allowance.take(other.assistant.account, "d", 3)
    finally:
        for v in (one, two, other):
            v.close()


@pytest.mark.parametrize("change", ["make it a little shorter", "इसे थोड़ा और विनम्र बना दो", "ಸ್ವಲ್ಪ ಚಿಕ್ಕದು ಮಾಡು", "change the subject of the email"])
def test_a_change_before_it_is_read_out_changes_the_email(baxi, change):
    ask(baxi)
    asked = []
    baxi.a.brain.revise = lambda draft, text, lang: asked.append(text) or {"subject": "New", "body": "A new body."}
    baxi.sit("Afreen", seconds=30)
    assert baxi.a.mode == "offered" and "A new body." in baxi.say(change)
    baxi.a._idle()                                                # the same when the offer is over and they look at the page
    baxi.say(change)
    assert asked == [change] * 2 and baxi.a.mode == "reviewing" and len(baxi.store.open_tasks("Afreen")) == 1 and not baxi.mailer.sent


def test_ordinary_talk_is_not_a_change_to_an_email():
    from baxi import words
    for text in ("I have to email my professor about the internship", "make the first step smaller", "add milk to my list", "is there a shorter way?",
                 "मुझे प्रोफेसर को ईमेल लिखना है", "ನಾನು ಇಮೇಲ್ ಬರೆಯಬೇಕು"):
        assert not words.changes_mail(text), text


def test_it_never_says_they_have_something_ready():
    assert invented("I have my application reference number ready if needed.", SOURCE)
    assert not invented("I have the report ready.", "SAID: tell him the report is ready")


def test_an_email_in_another_language_is_questioned_once():
    j, hindi = job(), "नमस्ते,\n\nमेरा इंटरनेट ठीक से नहीं चल रहा है। कृपया देखिए।\n\nधन्यवाद"
    answer, problem = save(j, hindi)
    assert problem and "English" in answer and save(j, hindi) == ("Saved.", False)


@pytest.mark.parametrize("setup", [{}, {"name": NAME, "about": ABOUT, "instructions": INSTRUCTIONS, "settings": SETTINGS}])
def test_sarvam_never_tells_an_agent_who_owns_the_account(setup):
    ids = []
    for _ in range(2):
        cloud = Cloud([DONE])
        SarvamAgent("k", httpx.Client(base_url=URL, transport=httpx.MockTransport(cloud)), **setup).run(job())
        ids += [b.get("endUserId") for m, p, b in cloud.calls if (m, p) == ("POST", "/v1/conversations")]
    assert len(set(ids)) == 2 and all(ids)                        # a name there keeps the owner's own out, and it is never the same twice


def test_it_is_signed_with_the_right_name():
    j, other = job(), GOOD.replace("Afreen", "Someone Else")
    answer, problem = save(j, other)
    assert problem and "Afreen" in answer and save(j) == ("Saved.", False)


def test_an_answer_fills_the_blank_and_touches_nothing_else(baxi):
    baxi.ai.body = "Dear Professor,\n\nI would like to ask about the internship. My roll number is [your roll number].\n\nThank you,\nAfreen"
    ask(baxi)
    hear(baxi)
    assert "still missing" not in baxi.say("My roll number is 40512")
    draft = baxi.store.open_tasks("Afreen")[-1]["draft"]
    assert draft["body"] == baxi.ai.body.replace("[your roll number]", "40512") and draft["found_to"] == "rao@college.edu"


@pytest.mark.parametrize("value", ["40513", "", "your roll number", "[40512]", "I don't know my roll number"])
def test_a_value_they_never_said_is_not_put_in(baxi, value):
    baxi.ai._fill = lambda said, user: {"blank0": value, "blank1": "x", "more": False}
    draft = {"subject": "Internship", "body": "My roll number is [your roll number]."}
    assert baxi.a.brain.fill(draft, "it is 40512", "en-IN")[0] is None


@pytest.mark.parametrize("said", ["make it a little shorter", "yes", "please also say that I was away"])
def test_a_request_never_becomes_the_value(baxi, said):
    baxi.ai._fill = lambda heard, user: {"blank0": said, "more": False}
    draft = {"subject": "Internship", "body": "Thank you,\n[your name]"}
    assert baxi.a.brain.fill(draft, said, "en-IN") == (None, said.startswith("make"))

"""The agent that writes emails: it can't send, invent or go past the daily number. No internet."""
import httpx
import pytest
from conftest import START, Robot
from test_agent import DONE, Cloud, asks

from baxi.agent import URL, SarvamAgent
from baxi.brain import Brain, blanks, invented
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
    assert not save(j, GOOD.replace("Afreen", "Sign As: Afreen"))[1] and "sign as" not in j.mail["body"].lower() and "Afreen" in j.mail["body"]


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
        job.task = dict(job.task, recipient="Professor Rao")      # an address counts only for a reader they named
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
    baxi.ai.decide = lambda about, questions: {k: float(k == "topic" or claim in q["instructions"]) for k, q in questions.items()}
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


def test_the_ai_gets_the_email_as_its_own_message_and_the_change_as_a_request(baxi):
    """After SAID, which it is told to treat as information, it copied the email untouched."""
    draft, got = {"subject": "Internship", "body": MailAI.body}, []
    short = {"subject": "Internship", "body": "Dear Professor,\n\nCould we talk about the internship?\n\nThank you,\nAfreen"}
    baxi.ai.ask = lambda job, system, user, schema, draft=None: got.append((job, system, user, draft)) or short
    sources = []
    baxi.a.brain._unsaid = lambda body, source: sources.append(source) or set()
    assert baxi.a.brain.revise(draft, "make it shorter", "hi-IN") == short
    (job, system, user, earlier), = got
    assert job == "revise" and earlier == draft and user.startswith("make it shorter") and "At most" in user
    assert "SAID:" not in user and "Write in Hindi" not in system             # an English email stays in English
    assert sources[0].startswith("make it shorter\n") and "BODY:" not in sources[0]


def test_it_asks_once_more_and_then_says_that_nothing_changed(baxi):
    ask(baxi)
    hear(baxi)
    before, tries = baxi.store.open_tasks("Afreen")[-1]["draft"], []
    baxi.ai.ask = lambda job, system, user, schema, draft=None: tries.append(system) or dict(draft, body=draft["body"].replace("\n\n", "\n"))
    said = baxi.say("make it shorter")
    assert len(tries) == 2 and "left the email as it was" in tries[1]
    assert "nothing to change" in said and "ask about the internship" not in said      # not the same email read out again
    assert baxi.store.open_tasks("Afreen")[-1]["draft"] == before and baxi.a.mode == "reviewing"


def test_a_longer_email_is_not_an_answer_to_shorter(baxi):
    draft = {"subject": "Internship", "body": MailAI.body}
    baxi.ai.ask = lambda job, system, user, schema, draft=None: dict(draft, body=draft["body"].replace("Thank you", "Thank you so much"))
    assert baxi.a.brain.revise(draft, "make it shorter", "en-IN") == draft
    assert "so much" in baxi.a.brain.revise(draft, "make it more polite", "en-IN")["body"]


def test_another_question_leaves_the_open_email_alone(baxi):
    """"What should I do today?" was taken as a change, and nonsense replaced the whole email."""
    ask(baxi)
    hear(baxi)
    before, changed = baxi.store.open_tasks("Afreen")[-1]["draft"], []
    baxi.a.brain.revise = lambda draft, change, lang: changed.append(change) or {"subject": change, "body": "Nonsense"}
    for asked, sure in (("What should I do today?", None), ("I have to call the dentist tomorrow", 0.03), ("thank you, that's great", 0.9)):
        baxi.a._review(next(t for t in baxi.store.open_tasks("Afreen") if t["kind"] == "email"), "en-IN")
        assert baxi.a.mode == "reviewing"
        if sure is not None:
            baxi.ai.decide = lambda state, questions: dict.fromkeys(questions, sure)
        baxi.say(asked)
        mail = next(t for t in baxi.store.open_tasks("Afreen") if t["kind"] == "email")
        assert not changed and mail["draft"] == before and not baxi.mailer.sent, asked
    baxi.a._review(mail, "en-IN")
    baxi.ai.decide = lambda state, questions: dict.fromkeys(questions, 0.9)
    baxi.say("it sounds too harsh")
    assert changed == ["it sounds too harsh"]


def test_say_that_is_about_the_open_email():
    from baxi import words
    assert all(map(words.says_what_to_write, ("say that I am free on Sunday", "please tell them I work from home", "my name is Ann", "कहो कि मैं घर पर हूँ", "ನಾನು ಮನೆಯಲ್ಲಿ ಇರುತ್ತೇನೆ ಅಂತ ಹೇಳಿ")))
    assert not any(map(words.says_what_to_write, ("tell me a joke", "say something funny", "write a poem", "write to my landlord about rent", "what is my name?", "I have to say sorry to Ravi")))


def test_a_shorter_email_keeps_how_long_it_has_been(baxi):
    draft = {"subject": "Internet", "body": "Dear Sir,\n\nMy internet has dropped every evening for the past two weeks. Please check it and call me on Friday.\n\nRegards,\nAnn"}
    lost, kept = "Dear Sir,\n\nMy internet drops every evening.\n\nRegards,\nAnn", "Dear Sir,\n\nMy internet has dropped for two weeks. Please call on Friday.\n\nRegards,\nAnn"
    asked, answers = [], [lost, kept]
    baxi.ai.ask = lambda job, system, user, schema, draft=None: asked.append(system) or {"subject": "Internet", "body": answers.pop(0)}
    assert baxi.a.brain.revise(draft, "make it shorter", "en-IN")["body"] == kept
    assert len(asked) == 2 and "friday, two weeks" in asked[1]
    answers[:] = [lost, draft["body"]]
    assert baxi.a.brain.revise(draft, "make it shorter", "en-IN")["body"] == lost       # shorter is still what they asked for


def test_an_address_is_shown_only_for_the_reader_they_named():
    """For "my internet company" it found a company abroad, and the email would have opened with that address in it."""
    for reader, address, shown in (("internet company", "support@gigabitnow.com", ""), ("Airtel customer care", "support@gigabitnow.com", ""), ("my landlord", "info@rent.com", ""),
                                   ("Airtel", "121@in.airtel.com", "121@in.airtel.com"), ("State Bank of India", "care@sbi.co.in", "care@sbi.co.in"),
                                   ("passport office", "help@passportindia.gov.in", "help@passportindia.gov.in")):
        j = MailJob(dict(TASK, recipient=reader), "Afreen", "en-IN", SOURCE)
        j.found["https://a.example/contact"] = "Contact"
        j.saw(address)
        assert not save(j, GOOD, address=address, sources=["https://a.example/contact"])[1]
        assert (j.address or "") == shown, reader
        assert bool(j.sources) == (reader not in ("internet company", "my landlord")), reader


def test_a_guest_who_says_their_name_is_not_asked_again(baxi):
    from baxi import words
    assert [words.own_name(t) for t in ("It drops. My name is Ann.", "my name is ann and I need help", "मेरा नाम प्रिया है", "what is my name", "hello")] == ["Ann", "Ann", "प्रिया", "", ""]
    baxi.a.signs = "[your name]"
    baxi.say("My name is Ann. " + EMAIL)
    assert baxi.a.signs == "Ann"


def test_what_counts_as_shorter():
    from baxi import words
    assert all(map(words.wants_shorter, ("Make it shorter", "please shorten it", "इसे छोटा कर दो", "ಇದನ್ನು ಚಿಕ್ಕದು ಮಾಡಿ")))
    assert not any(map(words.wants_shorter, ("make it more polite", "mention that I need a shorter deadline", "मेरे छोटे भाई के बारे में लिखो")))


def test_ordinary_talk_is_not_a_change_to_an_email():
    from baxi import words
    for text in ("I have to email my professor about the internship", "make the first step smaller", "add milk to my list", "is there a shorter way?",
                 "मुझे प्रोफेसर को ईमेल लिखना है", "ನಾನು ಇಮೇಲ್ ಬರೆಯಬೇಕು"):
        assert not words.changes_mail(text), text


def test_read_it_reads_the_email_that_is_ready(baxi):
    from baxi import words
    for text in ("read it", "Read the email out", "okay, read it to me", "let me hear it", "show me the email", "पढ़ो", "ईमेल पढ़कर सुनाओ", "\u092a\u095d\u094b", "ಓದಿ", "ಇಮೇಲ್ ಓದಿ"):
        assert words.reads_mail(text), text
    for text in ("read a book", "I have to read it by Friday", "read my notes", "did you read it?", "read chapter 3", "show me the calendar", "yes"):
        assert not words.reads_mail(text), text
    body = ask(baxi)["draft"]["body"]
    baxi.a._idle()
    assert body.splitlines()[2] in baxi.say("read it") and baxi.a.mode == "reviewing" and not baxi.mailer.sent


def test_with_no_topic_it_asks_instead_of_making_one_up(baxi):
    baxi.ai.decide = lambda about, questions: {k: 0.0 for k in questions}          # it never sees a topic, not even in the answer
    ask(baxi)
    baxi.sit("Afreen", seconds=30)
    said = baxi.said()
    assert "What do you want to say" in said and "[" not in said and "ready" not in said and baxi.ai.runs == 0        # none of today's emails used
    assert "What do you want to say" in baxi.say("yes")
    assert "One moment" in baxi.say("ask for my internship letter")
    baxi.work()
    task = baxi.store.open_tasks("Afreen")[-1]
    assert task["about"].endswith("ask for my internship letter") and baxi.ai.runs == 1
    baxi.sit("Afreen", seconds=3)
    assert "your email is ready" in baxi.said() and not baxi.mailer.sent


def test_a_topic_the_writer_guessed_around_its_own_blank_is_dropped():
    j = job()
    save(j, "Dear Professor,\n\nI am writing about the recent assignment. I need help with [what you want to say].\n\nThank you,\nAfreen")
    assert "assignment" not in str(j.mail) and j.mail["body"].startswith("Dear Professor,") and blanks(j.mail) == ["what you want to say"]


def test_the_prompts_labels_never_end_up_in_an_email():
    assert Brain._mail({"subject": "Hi", "body": "Dear Rao,\nHello.\nAfreen\nSAID: shorter\nPAGE: {"})["body"] == "Dear Rao,\nHello.\nAfreen"


def test_a_visitor_without_a_name_never_signs_as_guest(baxi):
    j = MailJob(TASK, "[your name]", "en-IN", SOURCE)
    assert not save(j, GOOD.replace("Afreen", "[your name]\n[your name]"))[1] and j.mail["body"].count("[your name]") == 1
    baxi.a.signs, baxi.ai.fail, signed = "[your name]", True, []
    write = baxi.a.brain.email
    baxi.a.brain.email = lambda task, person, lang: signed.append(person) or write(task, person, lang)
    assert ask(baxi)["draft"]["body"] and signed == ["[your name]"]                 # when the agent fails too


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

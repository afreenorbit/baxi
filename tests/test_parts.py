"""The separate parts: screens, web routes, email, calendar gaps, Sarvam requests, laptop programs."""
import base64
import datetime as dt
import json
import smtplib

import httpx
import numpy as np
import pytest
from baxi import screens
from baxi.brain import Brain
from baxi.config import COLOURS, Person, Settings, give_colours, load, load_people
from baxi.gcal import Calendar, first_gap
from baxi.mailer import Mailer
from baxi.practice_ai import silence
from baxi.sarvam_ai import WORD, AIError, OverBudget, SarvamAI, sentences, split_pdf
from baxi.sound import louder, pack, seconds, split
from baxi.store import Store
from conftest import ROOT, START, Robot

DAY = START.date()


# ---- screens ----
def test_all_screens_draw_and_differ():
    pictures = {n: np.asarray(screens.render(s, t=1.0)) for n, s in screens.samples().items()}
    for name, p in pictures.items():
        assert p.shape == (240, 320, 3) and p.max() > 100, name
    assert len({p.tobytes() for p in pictures.values()}) == len(pictures) == 16


@pytest.mark.parametrize("kind", ["greeting", "confirm"])
def test_long_text_stays_on_the_screen(kind):
    long = "Very long words about the Internationalisation assignment for Professor Venkatasubramanian " * 3
    img = np.asarray(screens.render({"kind": kind, "name": "Venkatasubramanian Iyer", "title": long, "due": "Friday",
                                     "question": long, "detail": "someone.with.a.very.long.address@department.college.example"}))
    assert img[:, :3].max() < 60 and img[:, -3:].max() < 60


def test_countdown_ring_shrinks():
    lit = [(np.asarray(screens.render({"kind": "countdown", "left": x, "total": 600}))[..., 0] > 200).sum() for x in (600, 300, 0)]
    assert lit[0] > lit[1] > lit[2]


def test_yes_is_green_and_no_is_red():
    img = np.asarray(screens.render(screens.samples()["4_confirm"])).astype(int)
    assert img[165, 30, 1] > img[165, 30, 0] and img[165, 180, 0] > img[165, 180, 1]


def test_every_screen_changes_with_the_persons_colour():
    for name, s in screens.samples().items():
        a, b = (np.asarray(screens.render({**s, "colour": c}, t=1.0)) for c in COLOURS[:2])
        assert (a != b).any(axis=2).sum() > 1000, name
        assert tuple(a[-1, 160]) == (0x50, 0xb4, 0xff), name


def test_yes_and_no_never_change_colour():
    for c in COLOURS:
        img = np.asarray(screens.render({**screens.samples()["4_confirm"], "colour": c}))
        assert tuple(img[165, 30]) == screens.GREEN and tuple(img[165, 180]) == screens.RED


def test_colours_are_different_and_can_be_chosen():
    people = {n: Person(n) for n in "ABCDE"}
    assert len(set(give_colours(people).values())) == 5
    people["C"].colour = COLOURS[0]
    assert give_colours(people)["C"] == COLOURS[0] and len(set(give_colours(people).values())) == 5
    for bad in ("blue", "#12", "#101040"):
        with pytest.raises(SystemExit):
            give_colours({"A": Person("A", colour=bad)})
    assert len(give_colours({str(i): Person(str(i)) for i in range(9)})) == 9


# ---- web routes ----
def test_routes_need_the_key(tmp_path):
    web = Robot(tmp_path, key="secret").app.test_client()
    assert web.get("/health").status_code == 200
    for method, path in (("get", "/status"), ("get", "/screen.png"), ("get", "/events"), ("post", "/text"), ("post", "/seen")):
        assert getattr(web, method)(path).status_code == 401
        assert getattr(web, method)(path, headers={"X-Baxi-Key": "wrong"}).status_code == 401
    assert web.get("/status", headers={"X-Baxi-Key": "secret"}).status_code == 200


def test_web_conversation(robot):
    web = robot.app.test_client()
    for _ in range(3):
        robot.t += 1
        web.post("/seen", json={"names": ["Afreen"], "unknown": 0})
    robot.work()
    assert "Good%20morning%2C%20Afreen" in web.get("/events").headers["X-Reply"]
    r = web.post("/text", data="I need to write the lab report")
    assert r.data[:4] == b"RIFF" and "lab%20report" in r.headers["X-Reply"]
    robot.work()
    s = web.get("/status").json
    assert s["person"] == "Afreen" and s["tasks"][0]["steps"] and s["ai"] == "practice"
    assert web.get("/screen.png").data[:4] == b"\x89PNG"
    assert web.post("/talk", data=silence(1)).status_code == 200
    assert web.get("/events").status_code == 204


@pytest.mark.parametrize("path,kw", [("/seen", dict(json={"names": "Afreen"})), ("/seen", dict(json={"names": [1]})),
                                     ("/talk", dict(data=b"not a wav")), ("/talk", dict(data=silence(121))),
                                     ("/notice", dict(data=b"<html>", content_type="image/png")),
                                     ("/contact", dict(json={"name": "Rao", "email": "a@b.com"})), ("/close/1", {})])
def test_bad_requests_are_refused(robot, path, kw):
    assert robot.app.test_client().post(path, **kw).status_code == 400


# ---- email ----
class FakeSMTP:
    fail_at, error, sent = None, None, []

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        if self.fail_at == "quit":
            raise self.error

    def login(self, *a):
        if self.fail_at == "login":
            raise self.error

    def send_message(self, m):
        if self.fail_at == "send":
            raise self.error
        self.sent.append(m)


ME = Person("Afreen", email="me@example.com", password_env="PW")


def mailer(tmp_path, on=True, **smtp):
    fake = type("S", (FakeSMTP,), {"sent": [], **smtp})
    return Mailer(Settings(data_dir=tmp_path, send_email=on), {"PW": "x"}, fake), fake


@pytest.mark.parametrize("at,error,result", [
    (None, None, "sent"), ("login", smtplib.SMTPAuthenticationError(535, b"no"), "failed"),
    ("send", smtplib.SMTPRecipientsRefused({}), "failed"), ("send", smtplib.SMTPServerDisconnected(), "unknown"),
    ("send", TimeoutError(), "unknown"), ("quit", smtplib.SMTPServerDisconnected(), "sent"), ("login", OSError(), "failed")])
def test_email_results(tmp_path, at, error, result):
    m, fake = mailer(tmp_path, fail_at=at, error=error)
    assert m.send(ME, "rao@college.example", "Hi", "ನಮಸ್ಕಾರ") == result
    if result == "sent":
        assert fake.sent[0]["To"] == "rao@college.example" and "ನಮಸ್ಕಾರ" in fake.sent[0].get_content()


def test_practice_mode_never_connects(tmp_path):
    def explode(*a, **k):
        raise AssertionError("connected")
    m = Mailer(Settings(data_dir=tmp_path), {"PW": "x"}, explode)
    assert m.send(ME, "rao@college.example", "Hi", "Body") == "practice"
    assert len(list((tmp_path / "outbox").glob("*.eml"))) == 1


# ---- calendar ----
def at(h, m=0, day=0):
    return (START + dt.timedelta(days=day)).replace(hour=h, minute=m)


@pytest.mark.parametrize("busy,now,before,want", [
    ([], at(10), at(21), at(10, 30)), ([(at(10), at(12))], at(10), at(21), at(12)),
    ([(at(10), at(20, 45))], at(10), at(21, 0, 1), at(9, 0, 1)), ([], at(23), at(21, 0, 1), at(9, 0, 1)),
    ([(at(9), at(21))], at(10), at(21), None), ([], at(10), at(10, 45), None)])
def test_first_gap(busy, now, before, want):
    assert first_gap(busy, 30, now, before) == want


class FakeService:
    def __init__(self, items):
        self.items, self.inserted = items, []

    def events(self):
        return self

    def list(self, **k):
        self.reply = {"items": self.items}
        return self

    def insert(self, calendarId, body):
        self.inserted.append(body)
        self.reply = body
        return self

    def execute(self):
        return self.reply


def test_calendar_reads_busy_times_and_books():
    item = {"id": "1", "summary": "Class", "start": {"dateTime": at(10).isoformat()}, "end": {"dateTime": at(13).isoformat()}}
    c = Calendar(service=FakeService([item]))
    assert c.free_slot(30, at(9, 40)) == at(13)
    ok, _ = c.add("Study|2030-01-07 13:00|30", at(9, 40))
    assert ok and c.service.inserted[0]["summary"] == "Study"


# ---- Sarvam: the official package talks to a pretend server ----
def sarvam(tmp_path, answers, limit=20.0):
    from sarvamai import SarvamAI as Client
    seen = []

    def handler(request):
        seen.append(request)
        for part, reply in answers.items():
            if part in request.url.path:
                return httpx.Response(200, json=reply) if not isinstance(reply, int) else httpx.Response(reply, json={"error": {}})
        raise AssertionError(request.url.path)
    client = Client(api_subscription_key="test", httpx_client=httpx.Client(transport=httpx.MockTransport(handler)))
    store = Store(tmp_path / "s.db")
    return SarvamAI(store, Settings(data_dir=tmp_path, daily_rupees=limit), lambda: DAY, client), seen, store


def chat(content):
    return {"id": "1", "object": "chat.completion", "created": 1, "model": "sarvam-105b", "choices": [
        {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def tone(length=3, level=8000):
    t = np.arange(int(16000 * length))
    return pack((np.sin(t / 8) * level).astype(np.int16).tobytes(), 16000)


def test_the_deep_voice_and_a_clock_said_like_people_say_it(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {"text-to-speech": {"request_id": "1", "audios": [base64.b64encode(tone()).decode()]}})
    ai.speak("It is 18 : 24 now", "en-IN")
    ai.voice = "deep"
    ai.speak("It is 18 : 24 now", "en-IN")
    ai.speak("ನಮಸ್ಕಾರ", "kn-IN"), ai.speak("നമസ്കാരം", "ml-IN")
    sent = [json.loads(r.content) for r in seen]
    assert [b["speaker"] for b in sent] == ["aparna_en_companion", "shubh_en_recovery", "chetan_kn_conversation", "anagha_ml_companion"]
    assert sent[0]["text"] == sent[1]["text"] == "It is 6:24 PM now"


def test_sarvam_speech_requests(tmp_path):
    wav = tone()
    ai, seen, store = sarvam(tmp_path, {"text-to-speech": {"request_id": "1", "audios": [base64.b64encode(wav).decode()]},
                                        "speech-to-text": {"request_id": "1", "transcript": "ನಮಸ್ಕಾರ", "language_code": "kn-IN"}})
    assert ai.transcribe(wav, ["Rao"]) == ("ನಮಸ್ಕಾರ", "kn-IN")
    assert b"saaras:v4" in seen[0].content and b"unknown" in seen[0].content and b"Rao" in seen[0].content
    assert ai.speak("ನಮಸ್ಕಾರ", "kn-IN") == wav == ai.speak("ನಮಸ್ಕಾರ", "kn-IN")
    assert len(seen) == 2                       # the second time came from the cache
    body = json.loads(seen[1].content)
    assert (body["model"], body["speaker"], body["language_code"]) == ("bulbul:v4-flash", "chaitra_kn_conversation", "kn-IN")
    assert seen[1].headers["api-subscription-key"] == "test" and 0 < store.spent(DAY.isoformat()) < .1


@pytest.mark.parametrize("lang,text,spoken", [("en-IN", "Hi, I'm Baxi.", "Hi, I'm Backsy."), ("hi-IN", "मैं Baxi हूँ।", "मैं बैक्सी हूँ।"), ("kn-IN", "ನಾನು Baxi.", "ನಾನು ಬ್ಯಾಕ್ಸಿ."), ("en-IN", "Taxi booked.", "Taxi booked.")])
def test_baxi_says_its_own_name_right(tmp_path, lang, text, spoken):
    ai, seen, _ = sarvam(tmp_path, {"text-to-speech": {"request_id": "1", "audios": [base64.b64encode(tone()).decode()]}})
    ai.speak(text, lang)
    assert json.loads(seen[0].content)["text"] == spoken


def test_sarvam_chat_request(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {"/v2/chat/completions": chat('{"reason": "tired"}')})
    assert Brain(ai, lambda: DAY).reason("I can't today", "en-IN") == "tired"
    body = json.loads(seen[0].content)
    assert body["model"] == "sarvam-105b" and body["response_format"]["json_schema"]["strict"] is True


def test_sarvam_reads_a_page(tmp_path):
    block = lambda n, t: {"block_id": f"b{n}", "text": t, "layout_tag": "paragraph", "reading_order": n}
    ai, seen, store = sarvam(tmp_path, {
        "/job/parse": {"job_id": "j", "status": "pending", "run_id": "r"},
        "/status": {"job_id": "j", "run_id": "r", "created_at": "2030-01-07T10:00:00Z", "updated_at": "2030-01-07T10:00:01Z", "status": "completed", "usage": {"pages_total": 1, "pages_processed": 1, "pages_succeeded": 1, "pages_failed": 0}},
        "/results": {"type": "digitise", "job_id": "j", "run_id": "r", "status": "completed",
                     "usage": {"pages_total": 1, "pages_processed": 1, "pages_succeeded": 1, "pages_failed": 0},
                     "documents": [{"filename": "page.jpg", "page_count": 1, "status": "completed", "partial": False, "warnings": [],
                                    "pages": [{"page_num": 1, "status": "completed", "blocks": [block(2, "due Friday"), block(1, "NOTICE")]}]}]}})
    assert ai.read_document(b"jpg", "image/jpeg", "en-IN") == ("NOTICE\ndue Friday", None)
    assert b"page.jpg" in seen[0].content and store.spent(DAY.isoformat()) == .5


def test_sarvam_errors_and_daily_limit(tmp_path):
    ai, seen, store = sarvam(tmp_path, {"text-to-speech": 402})
    with pytest.raises(AIError) as e:
        ai.speak("hello", "en-IN")
    assert e.value.kind == "credits"
    assert store.spent(DAY.isoformat()) == 0
    ai.settings.daily_rupees = 0.001
    count = len(seen)
    with pytest.raises(OverBudget):
        ai.speak("hello", "en-IN")
    assert len(seen) == count                   # blocked before calling


def test_words_are_still_heard_when_saaras_refuses_the_hints(tmp_path, capsys):
    from sarvamai import SarvamAI as Client
    seen = []

    def handler(request):
        body = request.read()
        seen.append(b"Baxi" in body)                       # the package sends an empty "null" when there are none
        if b"Odd title" in body:
            return httpx.Response(400, json={"error": {"message": "'keyterms' must be a valid JSON array of strings.", "code": "invalid_request_error"}})
        return httpx.Response(200, json={"request_id": "1", "transcript": "hello", "language_code": "en-IN"})
    client = Client(api_subscription_key="test", httpx_client=httpx.Client(transport=httpx.MockTransport(handler)))
    ai = SarvamAI(Store(tmp_path / "s.db"), Settings(data_dir=tmp_path, daily_rupees=20), lambda: DAY, client)
    assert ai.transcribe(tone(), ["Baxi", "Odd title"]) == ("hello", "en-IN") and seen == [True, False]
    assert "must be a valid JSON array" in capsys.readouterr().out
    assert ai.transcribe(tone(), ["Baxi", "Odd title"])[0] == "hello" and seen[2:] == [False]      # not tried twice
    assert ai.transcribe(tone(), ["Baxi", "Lab report"])[0] == "hello" and seen[3:] == [True]


def test_a_refusal_that_is_not_about_the_hints_is_reported(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {"/speech-to-text": 400})
    with pytest.raises(AIError) as e:
        ai.transcribe(tone(), ["Baxi"])
    assert e.value.kind == "refused" and len(seen) == 2


def test_hint_words_are_clean_and_within_the_limits():
    from baxi.sarvam_ai import hint_words
    assert hint_words(["Baxi", "baxi", "", None, "  ", "—", 'Say "yes",\nok?', "दोहराना: खेती", "Akshay's lab"]) == ["Baxi", "Say yes ok", "दोहराना खेती", "Akshay's lab"]
    many = hint_words([f"{i} " + "x" * 90 for i in range(80)])
    assert len(many) == 50 and max(map(len, many)) <= 64


def test_silence_is_free_and_never_heard_as_words(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {})
    assert ai.transcribe(silence(3)) == ("", None) and seen == []


def test_long_speech_is_cut_and_quiet_speech_made_louder():
    assert [round(seconds(x), 1) for x in split(tone(65))] == [21.7, 21.7, 21.7]
    assert min(seconds(x) for x in split(tone(28.1))) > 14          # never a scrap too short to hear
    samples = np.frombuffer(louder(tone(level=1000))[44:], np.int16)
    assert 15000 < samples.max() <= 26001
    assert louder(tone(length=.1)) is None


def test_a_wrong_neighbour_language_is_heard_again(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {"speech-to-text": {"request_id": "1", "transcript": "haan", "language_code": "mr-IN"}})
    assert ai.transcribe(tone(), usual="hi-IN") == ("haan", "hi-IN")
    assert len(seen) == 2 and b"hi-IN" in seen[1].content


def test_long_text_is_spoken_in_pieces():
    pieces = list(sentences("This is one sentence. " * 300))
    assert len(pieces) == 3 and all(len(p) <= 2400 and p.endswith(".") for p in pieces)


def test_sarvam_conversation_translation_and_second_try(tmp_path):
    ai, seen, _ = sarvam(tmp_path, {"/v2/chat/completions": chat("[happy] Hello!"),
                                    "/translate": {"request_id": "1", "translated_text": "नमस्ते", "source_language_code": "en-IN"}})
    assert ai.chat([{"role": "user", "content": "hi"}]) == "[happy] Hello!"
    assert json.loads(seen[0].content)["model"] == "sarvam-105b-conversations"
    assert ai.translate("Hello", "hi-IN") == "नमस्ते" and ai.translate("Hello", "en-IN") == "Hello"
    with pytest.raises(AIError):                        # not JSON, twice
        ai.ask("x", "s", "u", {"required": ["a"]})
    assert [json.loads(r.content).get("reasoning_effort") for r in seen[2:]] == ["low", "none"]


@pytest.mark.parametrize("code,kind", [(401, "key"), (403, "key"), (402, "credits"), (429, "busy"), (503, "busy"), (400, "bad")])
def test_errors_are_told_apart(tmp_path, code, kind):
    ai, _, _ = sarvam(tmp_path, {"/v2/chat/completions": code})
    with pytest.raises(AIError) as e:
        ai.chat([{"role": "user", "content": "private words"}])
    assert e.value.kind == kind and "private" not in str(e.value)


def pdf(pages, password=""):
    import io

    from pypdf import PdfWriter
    w, out = PdfWriter(), io.BytesIO()
    for _ in range(pages):
        w.add_blank_page(200, 200)
    if password:
        w.encrypt(password, algorithm="RC4-128")
    w.write(out)
    return out.getvalue()


def test_long_and_locked_pdfs():
    from pypdf import PdfReader
    import io
    sizes = lambda n: [len(PdfReader(io.BytesIO(x)).pages) for x in split_pdf(pdf(n))[0]]
    assert (sizes(3), sizes(45), sizes(70)) == ([3], [20, 20, 5], [20, 20, 20])
    assert split_pdf(pdf(70))[1] == 70 and split_pdf(b"%PDF broken")[1] is None
    with pytest.raises(AIError) as e:
        split_pdf(pdf(1, "secret"))
    assert e.value.kind == "locked"


def test_file_types_are_checked_by_content():
    from baxi_server import file_type
    assert file_type(b"%PDF-1.7") == "application/pdf" and file_type(b"\x89PNG\r\n") == "image/png"
    assert file_type(b"\xff\xd8\xff\xe0") == "image/jpeg" and file_type(b"PK\3\4 word/document.xml") == WORD
    assert file_type(b"PK\3\4 other.zip") is file_type(b"<html>") is None


# ---- checks on what the AI returns ----
class Says:
    def __init__(self, **reply):
        self.reply = reply

    def ask(self, *a, **k):
        return self.reply


NOTICE = dict(title="Fee form", summary="Pay the fee", needs=["ID"], is_form=True, is_task=True, points=["Pay"], time="")


@pytest.mark.parametrize("date,quote,want", [("2030-01-11", "by 11 January", dt.date(2030, 1, 11)), ("2030-01-11", "by 12 March", None),
                                             ("2030-01-11", "", None), ("2029-01-11", "by 11 January", dt.date(2030, 1, 11)), ("soon", "by 11 January", dt.date(2030, 1, 11)),
                                             ("2029-01-11", "by next month", None), ("soon", "Submit the form", None)])
def test_notice_date_must_be_on_the_page(date, quote, want):
    b = Brain(Says(**NOTICE, deadline=date, deadline_words=quote), lambda: DAY)
    assert b.notice("Submit the form by 11 January.", "en-IN")["deadline"] == want


def test_a_missing_due_date_is_asked_for_once_more():
    answers = [dict(NOTICE, deadline="", deadline_words=""), dict(NOTICE, deadline="2030-01-11", deadline_words="by 11 January")]
    ai = type("AI", (), {"ask": lambda self, *a, **k: answers.pop(0)})()
    assert Brain(ai, lambda: DAY).notice("Submit the form by 11 January.", "en-IN")["deadline"] == dt.date(2030, 1, 11)
    answers[:] = [dict(NOTICE, deadline="", deadline_words="")]                # no date on the page: asked only once
    assert Brain(ai, lambda: DAY).notice("Notes from the club.", "en-IN")["deadline"] is None and answers == []


def test_translated_date_words_still_need_the_date_on_the_page():
    page = "NOTICE\nSubmit the form by 11 January, 5:00 PM."
    b = lambda date: Brain(Says(**NOTICE, deadline=date, deadline_words="ಜನವರಿ ಹನ್ನೊಂದರೊಳಗೆ"), lambda: DAY).notice(page, "kn-IN")
    assert (b("2030-01-11")["deadline"], b("2030-01-11")["time"]) == (dt.date(2030, 1, 11), dt.time(17))
    assert b("2030-01-12")["deadline"] is None


def test_a_duty_is_never_taken_as_chat():
    said = dict(intent="chat", title="email Rao", kind="email", recipient="Rao", about="", deadline="", time="")
    assert Brain(Says(**said), lambda: DAY).understand("I need to email Rao", "en-IN")["intent"] == "new_task"
    assert Brain(Says(**{**said, "kind": "work"}), lambda: DAY).understand("I want to feel better", "en-IN")["intent"] == "chat"


def test_another_tasks_date_is_never_changed():
    said = dict(intent="change_date", title="lab report", kind="work", recipient="", about="", deadline="", time="")
    b = lambda current, text: Brain(Says(**said), lambda: DAY).understand(text, "en-IN", current)["intent"]
    assert b("physics quiz", "I have to submit the lab report by Friday") == "new_task"
    assert b("lab report", "I have to submit the lab report by Friday") == b("physics quiz", "no, on Friday") == "change_date"


def test_email_subject_cannot_smuggle_headers():
    d = Brain(Says(subject="Hi\nBcc: x@y.com", body="Hello"), lambda: DAY).email({"recipient": "R", "about": ""}, "A", "en-IN")
    assert "\n" not in d["subject"]


class SaysInTurn:
    def __init__(self, *bodies):
        self.bodies = list(bodies)

    def ask(self, *a, **k):
        return dict(subject="Internship", body=self.bodies.pop(0))


TASK = {"recipient": "Professor Rao", "about": "I have to email Professor Rao about the internship", "deadline": None}
GOOD = "Dear Professor Rao, I would like to talk to you about the internship. Could you tell me when you have time? Thank you. Afreen"


@pytest.mark.parametrize("lie", ["I have completed the initial research.", "I will submit it by Friday.", "I need 3 weeks.",
                                 "I have attached my report.", "I plan to start on 2030-01-09.",
                                 "My number is [your roll number]."])
def test_an_email_never_holds_made_up_details(lie):
    write = lambda *bodies: Brain(SaysInTurn(*bodies), lambda: DAY).email(TASK, "Afreen", "en-IN")["body"]
    bad = GOOD.replace("Could", lie + " Could")
    assert write(bad, GOOD) == GOOD                     # it is asked again
    assert lie not in write(bad, bad) and "Could you tell me" in write(bad, bad)
    with pytest.raises(AIError):                        # nothing honest is left
        write(lie, lie)


def test_an_email_keeps_what_was_really_said():
    from baxi.brain import invented
    assert not invented("I have completed 3 chapters. Can we meet on Friday?", "मैंने 3 chapters पूरे किए, completed, शुक्रवार को मिलना है")
    assert not invented(GOOD, TASK["about"])


class Writes:
    """Plain answers: write(job) gives the next text for that job."""
    def __init__(self, **texts):
        self.texts = {k: list(v) for k, v in texts.items()}

    def write(self, job, system, user, max_tokens=0):
        self.system = system
        return self.texts[job].pop(0) if len(self.texts[job]) > 1 else self.texts[job][0]


PLAN = {"title": "t", "deadline": None, "about": "lab report"}
make_plan = lambda lang="en-IN", **texts: Brain(Writes(**texts), lambda: DAY, 10).plan(PLAN, lang)


def test_plan_reads_plain_lines_and_steps_fit_the_session():
    bit, steps = make_plan(steps=["1. Open your notebook.. | 90 minutes\n- Write the title | 0\n* Draw a table\n\n| 5"],
                           opening=["**Lab report**\nWhat did you measure?\nWhat changed?"])
    assert [(s["text"], s["minutes"]) for s in steps] == [("Open your notebook.", 10), ("Write the title.", 2), ("Draw a table.", 10)]
    assert bit.startswith("Lab report\n")


def test_an_empty_plan_is_tried_again_then_admitted():
    good = "- Open your notebook | 5"
    assert len(make_plan(steps=["...\n।", good], opening=["..."])[1]) == 1
    with pytest.raises(AIError):
        make_plan(steps=["..."], opening=["x"])


def test_our_own_instructions_are_never_shown_as_work():
    echo = "Write the opening of this task for them, about exactly this topic, ready to paste into a page."
    bit, steps = make_plan(steps=["- Open the book | 5\n- Each action is one short sentence that starts with a verb | 5"], opening=[echo])
    assert bit == "" and [s["text"] for s in steps] == ["Open the book."]


# ---- settings and laptop programs ----
def test_settings_start_safe():
    s = load({})
    assert (s.ai, s.send_email, s.key) == ("practice", False, "")
    assert set(load_people(ROOT / "pi" / "people.example.json")) == {"Afreen", "Abhishek", "Akshay"}


class Reply:
    status_code, ok, content, headers = 200, True, b"ok", {}

    def json(self):
        return {"person": "Afreen"}

    def raise_for_status(self):
        pass


def test_laptop_sends_names_only():
    import time
    from face_to_pi import Reporter
    calls = []
    r = Reporter("http://pi", "k", post=lambda url, **kw: calls.append((url, kw)) or Reply())
    r.send_once()
    assert calls == []
    r.update([{"name": "Afreen", "box": [1, 2, 3, 4], "sim": .9}, {"name": "Unknown", "box": [0, 0, 1, 1]}])
    r.send_once()
    assert calls[0][1]["json"] == {"names": ["Afreen"], "unknown": 1} and calls[0][1]["headers"] == {"X-Baxi-Key": "k"}
    r.latest_at = time.monotonic() - 10
    r.send_once()
    assert len(calls) == 1                      # an old face is never repeated


def test_other_websites_cannot_press_yes():
    from talk_app import create_app
    calls = []
    web = create_app("http://pi", "k", send=lambda *a, **kw: calls.append((a, kw)) or Reply()).test_client()
    local = dict(base_url="http://localhost:8765")
    assert web.post("/api/text", data="yes", **local).status_code == 403
    assert web.post("/api/text", data="yes", base_url="http://evil.example", headers={"X-Baxi-Page": "1"}).status_code == 403
    assert web.get("/api/seen", **local).status_code == 404
    assert web.post("/api/seen", headers={"X-Baxi-Page": "1"}, **local).status_code == 404
    assert calls == []
    assert web.post("/api/text", data="yes", headers={"X-Baxi-Page": "1"}, **local).status_code == 200
    assert calls[0][1]["headers"]["X-Baxi-Key"] == "k"
    assert b"Press Talk or Space" in web.get("/", **local).data


def test_a_face_is_recognised_once_and_kept_until_change_face():
    from face_to_pi import Keeper
    from talk_app import create_app
    k, big, small = Keeper(), [0, 0, 200, 200], [400, 0, 60, 60]
    one = lambda name, box=big: {"name": name, "box": box}
    assert k.update([one("Unknown")], 0) == ([], 1)                       # nobody is kept before they are recognised
    for t in range(3):
        assert k.update([one("Afreen")], t) == (["Afreen"], 0)
    flicker = [one("Unknown")]
    assert k.update(flicker, 3) == (["Afreen"], 0) and flicker[0]["name"] == "Afreen"
    assert k.update([one("Akshay")], 4) == (["Afreen"], 0)
    assert k.update([], 5) == ([], 0)                                     # leaving still counts
    assert k.update([one("Unknown"), one("Unknown", small)], 6) == (["Afreen"], 0)       # a false second face for a moment
    assert k.update([one("Unknown"), one("Unknown", small)], 8.1) == (["Afreen"], 1)     # really two people: private again
    assert k.update([one("Afreen"), one("Akshay", small)], 8.2) == (["Afreen", "Akshay"], 0)
    web = create_app("http://pi", "k", look_again=k.again).test_client()
    local = dict(base_url="http://localhost:8765")
    assert web.post("/camera/again", **local).status_code == 403 and k.name == "Afreen"
    assert web.post("/camera/again", headers={"X-Baxi-Page": "1"}, **local).status_code == 204
    for t in range(9, 12):
        assert k.update([one("Akshay")], t) == (["Akshay"], 0)
    assert k.name == "Akshay"


def test_the_pi_is_looked_up_once_and_again_only_if_it_moved(monkeypatch):
    import link
    import pytest
    import requests
    from urllib3.exceptions import MaxRetryError, NewConnectionError
    looked, sent, answers = [], [], iter(["10.0.0.5", "10.0.0.9", "10.0.0.9", "10.0.0.9"])

    def look(host, port, family, kind):
        looked.append(host)
        assert family == link.socket.AF_INET               # never IPv6, where Baxi doesn't listen
        if len(looked) == 1:
            raise OSError("not found this time")
        return [(0, 0, 0, "", (next(answers), 0))]

    def request(method, url, **how):
        sent.append(url)
        if state["down"] and "10.0.0.5" in url:
            raise requests.ConnectionError(MaxRetryError(None, url, NewConnectionError(None, "refused")))
        if state["cut"]:
            raise requests.ConnectionError("the connection broke half way")
        return url
    state = {"down": False, "cut": False}
    monkeypatch.setattr(link.socket, "getaddrinfo", look)
    monkeypatch.setattr(link, "_found", {})
    go = lambda: link.send("POST", "http://baxi.local:5000/text", request=request)
    assert go() == go() == "http://10.0.0.5:5000/text" and len(looked) == 2
    state["down"] = True
    assert go() == "http://10.0.0.9:5000/text"             # the Pi has a new address
    state["cut"], sent[:] = True, []
    with pytest.raises(requests.ConnectionError):
        go()
    assert len(sent) == 1                                  # it may have arrived, so it is never sent twice


def test_a_face_missed_for_a_moment_is_not_an_empty_chair():
    from types import SimpleNamespace as NS

    from face_to_pi import Eyes
    said, frame = [], np.zeros((72, 128, 3), np.uint8)
    eyes, last = Eyes(NS(latest=None, latest_at=0), say=said.append), None
    me = lambda: [{"name": "Akshay", "box": [0, 0, 50, 50]}]
    for now, results in ((0, me()), (1, me()), (2, []), (3, me()), (4, []), (5.5, []), (9, me())):
        last = eyes.look(frame, results, last, now)
    assert said == ["Webcam sees: Akshay", "Webcam sees: nobody", "Webcam sees: Akshay"]
    assert eyes.reporter.latest == {"names": ["Akshay"], "unknown": 0}


def test_the_webcam_is_opened_again_after_it_fails():
    import numpy as np
    from face_to_pi import pictures

    def shot(value):
        return np.full((16, 16, 3), value, np.uint8)

    class Camera:
        error = None

        def __init__(self, frames):
            self.frames, self.closed = list(frames), False

        def read(self, timeout):
            now[0] += 1
            return self.frames.pop(0) if self.frames else None

        def close(self):
            self.closed = True

    now = [0.0]
    black = Camera([shot(0)] * 500)                        # what Windows gives while another app has the webcam
    cameras, said, opened = [Camera([shot(1), None, shot(2)]), None, black, Camera([shot(3), shot(4)])], [], []

    def open_camera():
        opened.append(1)
        if not cameras[len(opened) - 1]:
            raise RuntimeError("Cannot open camera index 0")
        return cameras[len(opened) - 1]

    seen = [int(f[0, 0, 0]) for f in pictures(open_camera, say=said.append, pause=lambda s: None, tries=4, clock=lambda: now[0])]
    assert seen == [1, 2] + [0] * 5 + [3, 4]    # it gave up on the frozen picture
    assert all(c.closed for c in cameras if c) and len(opened) == 4
    assert "another app" in said[0] and "Cannot open camera index 0" in said[1] and "another app" in said[2] and said[3] == "Webcam is back."


def test_webcam_picture_is_a_plain_mirror_and_stays_here():
    import cv2
    from face_to_pi import mirror
    from talk_app import create_app
    frame = np.zeros((720, 1280, 3), np.uint8)
    frame[:, :200] = 255                       # white on the left must be on the right in a mirror
    frame[300:, :] = 120
    jpg = mirror(frame)
    view = cv2.imdecode(np.frombuffer(jpg, np.uint8), 1).astype(int)
    assert view.shape == (360, 640, 3) and view[10, 630].min() > 200 and view[10, 10].max() < 50
    assert abs(view[170:, :] - 120).max() < 12         # no box or name is drawn over your face
    calls, pictures = [], iter([jpg, None])
    web = create_app("http://pi", "k", send=lambda *a, **kw: calls.append(a), camera=lambda: next(pictures)).test_client()
    local = dict(base_url="http://localhost:8765")
    assert web.get("/camera.jpg", base_url="http://evil.example").status_code == 403
    r = web.get("/camera.jpg", **local)
    assert r.data == jpg and r.headers["Cross-Origin-Resource-Policy"] == "same-origin" and r.headers["Cache-Control"] == "no-store"
    assert web.get("/camera.jpg", **local).status_code == 204 and calls == []
    assert create_app("http://pi", "k").test_client().get("/camera.jpg", **local).status_code == 204


def test_the_page_has_its_font_and_every_part_its_program_uses():
    import re

    from talk_app import PORT, create_app
    web = create_app("http://pi", "k").test_client()
    page = web.get("/", headers={"Host": f"localhost:{PORT}"}).get_data(as_text=True)
    ids = re.findall(r'\bid="(\w+)"', page)
    assert len(ids) == len(set(ids))
    assert set(re.findall(r"\$\('(\w+)'\)", page)) <= set(ids)
    font = web.get("/baxi_font.woff2", headers={"Host": f"localhost:{PORT}"})
    assert font.data[:4] == b"wOF2" and not re.search(r"(src|href)=\"https?:|url\(\"?https?:", page)     # nothing loads from elsewhere


def test_window_opens_when_baxi_sees_someone():
    from types import SimpleNamespace as NS

    from talk_app import open_when_seen
    names, opened = iter([None, "Afreen", "Afreen", None, "Akshay"]), []
    get = lambda *a, **k: NS(json=lambda: {"person": next(names)})
    app = NS(last_used=-100.0)
    open_when_seen(app, "http://pi", "k", get, lambda: opened.append(1), lambda s: None, rounds=5)
    assert len(opened) == 2


def test_env_file_never_overrides(tmp_path, monkeypatch):
    from baxi import config
    fake = tmp_path / "pi" / "baxi" / "config.py"
    monkeypatch.setattr(config, "__file__", str(fake))
    (tmp_path / ".env").write_text('# note\nSARVAM_API_KEY="abc"\nexport BAXI_AI=sarvam\n', "utf-8-sig")
    env = {"BAXI_AI": "practice"}
    config.read_env_file(env)
    assert env == {"BAXI_AI": "practice", "SARVAM_API_KEY": "abc"}


def test_the_limit_is_for_one_conversation_not_the_day(tmp_path):
    ai, seen, store = sarvam(tmp_path, {})
    ai.settings.chat_rupees, ai.settings.daily_rupees = 20, 0
    day = DAY.isoformat()
    store.add_spend(day, "chat", 500)                      # other conversations today
    store.new_conversation()
    assert ai._call("chat", 1, lambda: "fine") == "fine"
    store.add_spend(day, "chat", 17.5)
    with pytest.raises(OverBudget) as e:
        ai._call("chat", 1, lambda: "too much")
    assert e.value.kind == "chat_limit" and store.chat_spent <= 20
    assert ai._call("bulbul", .5, lambda: "said aloud") == "said aloud"      # so it can say why it stopped
    with pytest.raises(OverBudget):
        ai._call("bulbul", 1.5, lambda: "over 20")
    store.new_conversation()
    assert ai._call("chat", 1, lambda: "fine again") == "fine again"


def test_a_daily_limit_still_works_for_whoever_wants_one(tmp_path):
    ai, _, store = sarvam(tmp_path, {})
    ai.settings.chat_rupees, ai.settings.daily_rupees = 20, 30
    store.add_spend(DAY.isoformat(), "chat", 29.5)
    store.new_conversation()
    with pytest.raises(OverBudget) as e:
        ai._call("chat", 1, lambda: "x")
    assert e.value.kind == "limit"


def test_limits_in_the_settings():
    from baxi.config import load
    assert (load({}).chat_rupees, load({}).daily_rupees) == (20, 60)
    s = load({"BAXI_CHAT_RUPEES": "15", "BAXI_DAILY_RUPEES": "50"})
    assert (s.chat_rupees, s.daily_rupees) == (15, 50)


def test_a_new_conversation_begins_when_they_sit_down_or_press_new_chat(tmp_path):
    from conftest import Robot
    r = Robot(tmp_path)
    r.sit("Afreen")
    r.store.add_spend("2030-01-07", "chat", 9)
    r.sit("Afreen", seconds=300)
    assert r.store.chat_spent == 9
    r.a.new_chat()
    assert r.store.chat_spent == 0 and r.store.spent("2030-01-07") == 9
    r.store.add_spend("2030-01-07", "chat", 9)
    r.leave()
    r.sit("Afreen")
    assert r.store.chat_spent == 0


@pytest.mark.parametrize("said, title", [("My DBMS assignment is due Friday and I keep avoiding it", "DBMS assignment"),      # the first example a visitor taps
                                         ("my lab record is due tomorrow", "lab record"), ("I have to finish the lab report by Monday", "lab report")])
def test_practice_mode_names_a_task_properly(tmp_path, said, title):
    from baxi.practice_ai import PracticeAI
    ai = PracticeAI.__new__(PracticeAI)
    ai._date = lambda said: ""
    assert ai._understand(said, "")["title"] == title

"""The eight languages Baxi speaks through Sarvam Translate. The rule that matters most: a translation is never a yes."""
import pytest

from baxi import interpreter, words
from baxi.assistant import CONFIRMS, Line
from baxi.interpreter import EXTRA, Interpreter, own_answer
from baxi.practice_ai import PracticeAI
from conftest import Robot

YES = {"bn-IN": "হ্যাঁ", "gu-IN": "હા", "ml-IN": "അതെ", "mr-IN": "हो", "od-IN": "ହଁ", "pa-IN": "ਹਾਂ ਜੀ", "ta-IN": "ஆமாம்", "te-IN": "అవును"}
NO = {"bn-IN": "না", "gu-IN": "ના", "ml-IN": "വേണ്ട", "mr-IN": "नको", "od-IN": "ନାହିଁ", "pa-IN": "ਨਹੀਂ", "ta-IN": "வேண்டாம்", "te-IN": "వద్దు"}
OKAY = {"bn-IN": "ঠিক আছে", "gu-IN": "ઠીક છે", "ml-IN": "ശരി", "mr-IN": "ठीक आहे", "od-IN": "ଠିକ୍ ଅଛି", "pa-IN": "ਠੀਕ ਹੈ", "ta-IN": "சரி", "te-IN": "సరే"}
LATER = {"bn-IN": "পরে", "gu-IN": "પછી", "ml-IN": "പിന്നീട്", "mr-IN": "नंतर", "od-IN": "ପରେ", "pa-IN": "ਬਾਅਦ", "ta-IN": "பிறகு", "te-IN": "తర్వాత"}


class Translator(PracticeAI):
    """Practice answers, with a translator whose English we choose."""
    spends_money = True

    def __init__(self, today, english=""):
        super().__init__(today)
        self.english, self.asked, self.back = english, [], lambda text: f"<{text}>"

    def to_english(self, text, lang):
        self.asked.append((text, lang))
        return self.english

    def translate(self, text, lang):
        return self.back(text) if lang != "en-IN" else text


@pytest.fixture
def desk(tmp_path):
    import datetime as dt
    robot = Robot(tmp_path, ai=Translator(lambda: dt.date(2030, 1, 7)))
    robot.people["Afreen"].speaks = "ta-IN"
    robot.page = robot.app.test_client()
    robot.sit("Afreen")
    robot.said()
    return robot


def ready_to_send(robot):
    robot.say("I have to email Rao about the internship")
    robot.work()
    robot.store.save_contact("Afreen", "Rao", "rao@example.com")
    robot.a._ask_send(robot.store.open_tasks("Afreen")[0], "en-IN")
    assert robot.a.mode == "confirm_send"


def test_every_language_has_its_words_a_voice_and_a_name():
    from baxi.sarvam_ai import NAME_ALOUD, VOICES
    assert len(EXTRA) == 8 and set(EXTRA) == set(YES)
    for lang in EXTRA:
        assert VOICES[lang] and NAME_ALOUD[lang] and all(EXTRA[lang][k] for k in ("name", "yes", "okay", "no", "later", "tomorrow"))


@pytest.mark.parametrize("lang", EXTRA)
def test_fixed_words_in_each_language(lang):
    assert own_answer(YES[lang], lang) == "yes"
    assert own_answer(OKAY[lang], lang) == "okay"             # friendly, but not enough to send
    assert own_answer(NO[lang], lang) == "no"
    assert own_answer(LATER[lang], lang) == "later"
    assert own_answer(f"{YES[lang]} {NO[lang]}", lang) == "no"
    assert own_answer(YES[lang] + "?", lang) == ""
    assert own_answer(YES[lang] + " Rao", lang) == ""


@pytest.mark.parametrize("english", ["Yes", "Yes, send it.", "Yes please", "Send it"])
def test_a_translated_yes_never_sends(desk, english):
    ready_to_send(desk)
    desk.ai.english = english
    desk.page.post("/text", data="ஏதோ ஒன்று".encode())       # not on the fixed list, whatever the translator makes of it
    assert desk.mailer.sent == [] and desk.a.mode == "confirm_send"


def test_a_translated_add_it_never_books(desk):
    desk.say("Add project review to my calendar tomorrow at 5 pm")
    assert desk.a.mode == "confirm_add"
    for english in ("Add it to my calendar", "Yes, add it", "Add it"):
        desk.ai.english = english
        desk.page.post("/text", data="ஏதோ ஒன்று".encode())
        assert desk.calendar.added == [] and desk.a.mode == "confirm_add"


@pytest.mark.parametrize("mode", CONFIRMS)
def test_no_translation_counts_as_yes_in_any_question(desk, mode):
    desk.a.mode = mode
    for english in ("Yes", "Yes, add it", "Yes delete it", "Yes, move it", "Add it to my calendar"):
        for own in ("", "okay", "no", "later"):
            text = desk.a._checked(english, own)
            assert not any(words.answer(text, strict=True, doing=d) == "yes" for d in ("", "add", "delete", "move"))


def test_their_own_yes_sends_exactly_the_draft_once(desk):
    ready_to_send(desk)
    draft = desk.store.open_tasks("Afreen")[0]["draft"]
    desk.page.post("/text", data="ஆமாம்".encode())
    desk.page.post("/text", data="ஆமாம்".encode())
    assert desk.mailer.sent == [("Afreen", "rao@example.com", draft["subject"], draft["body"])]
    assert desk.ai.asked == []                               # a yes is read by the fixed list, so nothing is translated


def test_okay_does_not_send(desk):
    ready_to_send(desk)
    desk.page.post("/text", data="சரி".encode())
    assert desk.mailer.sent == [] and desk.a.mode == "confirm_send"


def test_a_no_lost_in_translation_is_still_a_no(desk):
    ready_to_send(desk)
    desk.ai.english = "Send that email"
    desk.page.post("/text", data="வேண்டாம், அந்த மெயில்".encode())
    assert desk.mailer.sent == [] and desk.a.mode == "idle"


def test_a_task_said_in_tamil_is_kept_and_answered_in_tamil(desk):
    from urllib.parse import unquote
    desk.ai.english = "I have to finish my lab report by Friday"
    r = desk.page.post("/text", data="வெள்ளிக்கிழமைக்குள் lab report முடிக்க வேண்டும்".encode())
    task = desk.store.open_tasks("Afreen")[0]
    assert "lab report" in task["title"] and task["deadline"] == "2030-01-11"
    assert r.headers["X-Language"] == "ta-IN" and unquote(r.headers["X-Reply"]).startswith("<")
    assert "முடிக்க" in unquote(r.headers["X-Transcript"])     # their own words, not the translation


def test_the_draft_is_read_out_as_it_will_be_sent(desk):
    line = Line("Hello.\nI am well.\nShall I send it?", exact="Hello.\nI am well.\n", person="Afreen")
    assert Interpreter(desk.ai, desk.people).says(line, "Afreen").text == "Hello.\nI am well.\n<Shall I send it?>"


def test_a_translation_that_loses_a_number_is_not_used(desk):
    desk.ai.back = lambda text: "நாளை மாலை"
    line = Interpreter(desk.ai, desk.people).says(Line("Shall I add Review tomorrow at 5:30 PM?", person="Afreen"), "Afreen")
    assert line.lang == "en-IN" and "5:30" in line.text


def test_other_people_and_other_languages_are_left_alone(desk):
    baxi = Interpreter(desk.ai, desk.people)
    assert baxi.hears("Akshay", "ನಮಸ್ಕಾರ", "kn-IN") == ("ನಮಸ್ಕಾರ", "kn-IN", None)
    assert baxi.hears("Afreen", "मुझे report लिखनी है", None) == ("मुझे report लिखनी है", None, None)      # Hindi has its own rules
    assert baxi.hears("Afreen", "I need a break", None) == ("I need a break", None, None)
    line = Line("ನಮಸ್ಕಾರ", "kn-IN", person="Akshay")
    assert baxi.says(line, "Akshay") is line and desk.ai.asked == []


def test_marathi_and_hindi_share_a_script(desk):
    baxi = Interpreter(desk.ai, desk.people)
    baxi.choose("Afreen", "mr-IN")
    desk.ai.english = "I have to write a report"
    assert baxi.hears("Afreen", "मला report लिहायचा आहे", None)[0] == "I have to write a report"


def test_choosing_a_language_on_the_page(desk):
    assert desk.page.post("/language", data="te-IN").status_code == 204
    s = desk.page.get("/status").json
    assert s["language"] == "te-IN" and s["yes_no_words"] == ["అవును", "వద్దు"]
    assert desk.page.post("/language", data="hi-IN").status_code == 204
    assert desk.people["Afreen"].language == "hi-IN" and desk.people["Afreen"].speaks == ""
    assert desk.page.post("/language", data="fr-FR").status_code == 400
    desk.leave()
    assert desk.page.post("/language", data="ta-IN").status_code == 400        # nobody is there to choose


def test_practice_mode_does_not_pretend_to_translate(robot):
    robot.sit("Afreen")
    r = robot.app.test_client().post("/language", data="ta-IN")
    assert r.status_code == 400 and "practice" in r.get_data(as_text=True).lower()


def test_bengali_and_odia_use_the_model_that_keeps_their_words(tmp_path):
    import json
    from test_parts import sarvam
    ai, seen, _ = sarvam(tmp_path, {"/translate": {"request_id": "1", "translated_text": "x", "source_language_code": "en-IN"}})
    ai.translate("Hello", "od-IN"), ai.to_english("হ্যালো", "bn-IN"), ai.translate("Hello", "ta-IN")
    sent = [json.loads(r.content) for r in seen]
    assert [b["model"] for b in sent] == ["sarvam-translate:v1", "sarvam-translate:v1", "mayura:v1"]
    assert (sent[1]["source_language_code"], sent[1]["target_language_code"]) == ("bn-IN", "en-IN")


def test_people_json_may_name_any_of_them(tmp_path):
    from baxi.config import load_people
    (tmp_path / "p.json").write_text('{"Asha": {"language": "ta-IN"}}', "utf-8")
    asha = load_people(tmp_path / "p.json")["Asha"]
    assert (asha.language, asha.speaks) == ("en-IN", "ta-IN")


def test_typing_in_a_new_script_switches_to_it(desk):
    baxi = Interpreter(desk.ai, desk.people)
    baxi.choose("Afreen", "en-IN")
    desk.ai.english = "I am tired"
    assert baxi.hears("Afreen", "నేను అలసిపోయాను", None) == ("I am tired", "en-IN", "")
    assert desk.people["Afreen"].speaks == "te-IN"
    assert interpreter.script_of("hello") is None

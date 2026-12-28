"""The twenty languages Baxi speaks through Sarvam Translate. The rule that matters most: a translation is never a yes."""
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
YES |= {"as-IN": "হয়", "brx-IN": "नंगौ", "doi-IN": "हां जी", "kok-IN": "होय", "ks-IN": "آ", "mai-IN": "हँ", "mni-IN": "ꯍꯣꯏ", "ne-IN": "हो", "sa-IN": "आम्", "sat-IN": "ᱦᱮᱸ", "sd-IN": "हा", "ur-IN": "جی ہاں"}
NO |= {"as-IN": "নাই", "brx-IN": "नङा", "doi-IN": "नेईं", "kok-IN": "नाका", "ks-IN": "نہٕ", "mai-IN": "नहि", "mni-IN": "ꯅꯠꯇꯦ", "ne-IN": "होइन", "sa-IN": "न", "sat-IN": "ᱵᱟᱝ", "sd-IN": "न", "ur-IN": "نہیں"}
OKAY |= {"as-IN": "ঠিক আছে", "brx-IN": "मोजां", "doi-IN": "ठीक ऐ", "kok-IN": "ठीक आसा", "ks-IN": "ٹھیک", "mai-IN": "ठीक अछि", "mni-IN": "ꯌꯥꯔꯦ", "ne-IN": "हुन्छ", "sa-IN": "अस्तु", "sat-IN": "ᱵᱮᱥ",
         "sd-IN": "ठीक आहे", "ur-IN": "ٹھیک ہے"}
LATER |= {"as-IN": "পিছত", "brx-IN": "उनाव", "doi-IN": "बाद", "kok-IN": "मागीर", "ks-IN": "پتہٕ", "mai-IN": "बादमे", "mni-IN": "ꯃꯇꯨꯡꯗ", "ne-IN": "पछि", "sa-IN": "पश्चात्", "sat-IN": "ᱛᱟᱭᱚᱢ", "sd-IN": "पोइ", "ur-IN": "بعد"}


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
    from baxi.config import LANGUAGES, TRANSLATED
    from baxi.letters import BORROWED
    from baxi.sarvam_ai import HEARD, NAME_ALOUD, VOICES
    assert len(EXTRA) == 20 and set(EXTRA) == set(YES) == set(TRANSLATED)
    assert set(interpreter.NAMES) == HEARD == set(LANGUAGES + TRANSLATED) == set(interpreter.CALLED) and len(HEARD) == 23
    for lang in EXTRA:
        assert VOICES[BORROWED.get(lang, lang)] and NAME_ALOUD[BORROWED.get(lang, lang)] and all(EXTRA[lang][k] for k in ("name", "yes", "okay", "no", "later", "tomorrow"))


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


def test_no_language_calls_another_ones_no_a_yes():
    for lang, w in EXTRA.items():
        yes, no = set(words.tokens(w["yes"])), set(words.tokens(w["no"]))
        assert not yes & (no | set(words.tokens(w["later"])) | set(words.tokens(w["okay"])) | words.NO | words.LATER), lang


@pytest.mark.parametrize("said, lang", [
    ("Speak in Tamil", "ta-IN"), ("Baxi, can you talk to me in Urdu please?", "ur-IN"), ("switch to English", "en-IN"), ("tamil mein baat karo", "ta-IN"),
    ("मराठी में बात करो", "mr-IN"), ("ಹಿಂದಿಯಲ್ಲಿ ಮಾತಾಡಿ", "hi-IN"), ("ಕನ್ನಡದಲ್ಲಿ ಮಾತಾಡು", "kn-IN"), ("ತಮಿಳಿನಲ್ಲಿ ಮಾತಾಡು", "ta-IN"),
    ("I want to learn Tamil", None), ("finish my Hindi homework", None), ("Tamil", None), ("don't speak Tamil", None), ("speak", None), ("say yes in Tamil", None),
    ("Speak to my Tamil teacher", None), ("speak Tamil or Telugu", None)])
def test_asking_for_a_language(said, lang):
    assert interpreter.wanted(said) == lang


def test_asking_baxi_to_change_language(desk):
    from urllib.parse import unquote
    r = desk.page.post("/text", data="Speak in Urdu please")
    assert desk.people["Afreen"].speaks == "ur-IN" and r.headers["X-Language"] == "ur-IN" and "Urdu" in unquote(r.headers["X-Reply"])
    desk.ai.english = "Speak in Hindi"                       # and from there, in their own words
    desk.page.post("/text", data="ہندی میں بات کرو".encode())
    assert (desk.people["Afreen"].language, desk.people["Afreen"].speaks) == ("hi-IN", "")
    assert not desk.store.open_tasks("Afreen")


def test_changing_language_answers_no_question(desk):
    ready_to_send(desk)
    desk.page.post("/text", data="Speak in Telugu")
    assert desk.mailer.sent == [] and desk.a.mode == "confirm_send"


def test_practice_mode_says_it_cannot_change(robot):
    from urllib.parse import unquote
    robot.sit("Afreen")
    r = robot.app.test_client().post("/text", data="Speak in Tamil")
    assert "real Sarvam" in unquote(r.headers["X-Reply"]) and robot.people["Afreen"].speaks == ""


def test_shared_scripts_stay_with_the_language_they_chose(desk):
    baxi = Interpreter(desk.ai, desk.people)
    desk.ai.english = "I have to write a report"
    for lang, text in (("ne-IN", "मलाई रिपोर्ट लेख्नु छ"), ("as-IN", "মই ৰিপ\u09cdৰ্ট লিখিব লাগে"), ("ks-IN", "مےٚ چھُ لیکھُن"), ("sd-IN", "مونکي لکڻو آهي"), ("mni-IN", "ꯑꯩ ꯏꯕ ꯄꯥꯝꯃꯤ")):
        baxi.choose("Afreen", lang)
        assert baxi.hears("Afreen", text, None)[0] == "I have to write a report"
        assert desk.ai.asked[-1][1] == lang and desk.people["Afreen"].speaks == lang


def test_a_whole_spoken_sentence_changes_the_language(desk):
    baxi = Interpreter(desk.ai, desk.people)
    baxi.choose("Afreen", "en-IN")
    baxi.hears("Afreen", "எனக்கு நாளை ஒரு வேலை இருக்கிறது", "ta-IN")
    assert desk.people["Afreen"].speaks == "ta-IN"


def test_saaras_believes_a_new_language_only_for_a_whole_sentence(tmp_path):
    from test_parts import sarvam, tone
    for text, code, usual, heard in (("எனக்கு நாளை ஒரு வேலை இருக்கிறது", "ta-IN", "en-IN", "ta-IN"), ("ஆமாம்", "ta-IN", "en-IN", "en-IN"),
                                     ("నాకు రేపు ఒక పని ఉంది", "te-IN", "kn-IN", "kn-IN"), ("मला उद्या एक काम आहे", "mr-IN", "en-IN", "en-IN")):
        folder = tmp_path / f"{code}{len(text)}"
        folder.mkdir()
        ai, _, _ = sarvam(folder, {"/speech-to-text": {"request_id": "1", "transcript": text, "language_code": code}})
        assert ai.transcribe(tone(), usual=usual)[1] == heard


@pytest.mark.parametrize("lang, theirs, spelled", [("as-IN", "মোৰ ৱেব", "মোর ওয়েব"), ("sat-IN", "ᱵᱟᱝ ᱾", "বাং ।"), ("mni-IN", "ꯑꯣꯏ꯫", "ওই।"), ("ne-IN", "हुन्छ ५", "हुन्छ 5"), ("ta-IN", "சரி", "சரி")])
def test_words_are_spelled_for_the_voice_that_reads_them(lang, theirs, spelled):
    from baxi.letters import BORROWED, for_voice
    assert for_voice(theirs, lang) == (spelled, BORROWED.get(lang, lang))


def test_bulbul_is_asked_for_a_language_it_has(tmp_path):
    import base64
    import json
    from baxi.letters import BORROWED
    from baxi.sound import pack
    from test_parts import sarvam
    ai, seen, _ = sarvam(tmp_path, {"/text-to-speech": {"request_id": "1", "audios": [base64.b64encode(pack(b"\0\0" * 100, 22050)).decode()]}})
    for lang, voice in BORROWED.items():
        ai.speak(f"5 {len(lang)} {lang[:3]}", lang)          # a new line each time, because clips are kept
        sent = json.loads(seen[-1].content)
        assert (sent.get("language_code") or sent.get("target_language_code")) == voice in ("hi-IN", "bn-IN", "mr-IN")


def test_the_lcd_is_in_their_language_and_never_waits(desk, monkeypatch):
    from baxi import screens
    monkeypatch.setattr(screens, "can_draw", lambda text: True)
    baxi, waiting = Interpreter(desk.ai, desk.people), []
    baxi.later = waiting.append
    asked = {"kind": "confirm", "question": "Add Review, tomorrow at 5 PM?", "detail": "rao@example.com"}
    assert baxi.screen(asked, "Afreen") == {**asked, "lang": "ta-IN"} and len(waiting) == 1       # English until it's ready
    baxi.screen(asked, "Afreen")
    assert len(waiting) == 1                                 # asked for once, not 15 times a second
    waiting.pop()()
    now = baxi.screen(asked, "Afreen")
    assert now["question"] == "<Add Review, tomorrow at 5 PM?>" and now["detail"] == "rao@example.com"
    desk.ai.back = lambda text: "எண் இல்லை"                  # it lost the time, so the English stays
    late = {"kind": "confirm", "question": "Book 7 PM?"}
    baxi.screen(late, "Afreen"), waiting.pop()()
    assert baxi.screen(late, "Afreen")["question"] == "Book 7 PM?" and not waiting
    assert baxi.screen({"kind": "face"}, "Afreen") == {"kind": "face"} and baxi.screen(asked, "Akshay") is asked and baxi.screen(asked, None) is asked


def test_every_language_has_every_word_of_the_lcd():
    from baxi.screens import REASONS
    for lang in EXTRA:
        for key in ("yes", "no", "hi", "why", "due", "count", "question", "minutes", "paused", "now", "look_done", "do_code", *REASONS):
            text = words.label(key, lang, name="A", due="B", done=3, total=9, n=7, title="C")
            assert "{" not in text and text, (lang, key)
        assert own_answer(words.label("yes", lang), lang) == "yes" and own_answer(words.label("no", lang), lang) == "no"
        assert words.label("count", lang, done=3, total=9).count("9") == 1


def test_calls_are_in_their_language_where_sarvam_can(desk):
    baxi = Interpreter(desk.ai, desk.people)
    told = {"hello": "Hi Afreen, it's Backsy.", "language": "English", "variables": {}}
    assert baxi.call(told, "Afreen", Line) == {"hello": "<Hi Afreen, it's Backsy.>", "language": "Tamil", "variables": {}}
    desk.ai.back = lambda text: text                         # Translate is down
    assert Interpreter(desk.ai, desk.people).call(told, "Afreen", Line) == told
    baxi.choose("Afreen", "ne-IN")
    assert baxi.call(told, "Afreen", Line) == told           # Voice Agents doesn't speak Nepali
    assert baxi.call(told, "Akshay", Line) == told


def test_what_they_said_in_a_call_reaches_the_rules_in_english(desk):
    desk.ai.english = "Stop calling me"
    baxi = Interpreter(desk.ai, desk.people)
    assert baxi.from_call("Afreen", ["என்னை கூப்பிடாதே", "okay bye"]) == ["Stop calling me", "okay bye"]
    assert baxi.from_call("Akshay", ["ಬೇಡ"]) == ["ಬೇಡ"]


def test_their_history_keeps_their_own_words(desk):
    kept = []
    desk.a.chat_app = type("App", (), {"said": lambda self, who, role, text: kept.append((role, text)), "about": lambda self, who: "", "end": lambda self, who: None})()
    desk.ai.english = "I have to finish my lab report by Friday"
    desk.page.post("/text", data="வெள்ளிக்கிழமைக்குள் lab report முடிக்க வேண்டும்".encode())
    assert kept[0] == ("you", "வெள்ளிக்கிழமைக்குள் lab report முடிக்க வேண்டும்") and kept[1][0] == "baxi" and kept[1][1].startswith("<")


def test_the_language_picked_in_the_phone_app(desk):
    desk.a.choose_language("Afreen", "sat-IN")
    assert desk.people["Afreen"].speaks == "sat-IN"
    desk.a.choose_language("Afreen", "xx-IN"), desk.a.choose_language("Nobody", "ta-IN")
    assert desk.people["Afreen"].speaks == "sat-IN"


@pytest.mark.parametrize("file", ["website/ui/words.json", "phone_app/src/words.json"])
def test_menu_words_are_short_and_each_has_its_own(file):
    """One reply from the translator was shifted by a line: "Guide" was a whole sentence in Tamil, and "Chats" said Profile in Marathi."""
    import json
    from pathlib import Path
    for lang, said in json.loads((Path(__file__).parents[1] / file).read_text("utf-8")).items():
        menu = [said[x] for x in ("Chats", "Profile", "Guide") if x in said]
        assert len(set(menu)) == len(menu) >= 2 and all(len(x) <= 14 for x in menu), (lang, menu)
        assert not [x for x in said.values() if x.startswith("°") or x != x.strip()], lang
        assert len(said.get("Google Calendar", "")) <= 24 and len(said.get("Let's set up your Baxi", "")) <= 60, lang


# "Baxi" as a person of each language would say it, and a greeting of their own.
NAMED = {"bn-IN": "ব্যাক্সি", "gu-IN": "બૅક્સી", "ml-IN": "ബാക്സി", "mr-IN": "बॅक्सी", "od-IN": "ବ୍ୟାକ୍ସି", "pa-IN": "ਬੈਕਸੀ", "ta-IN": "பேக்ஸி", "te-IN": "బ్యాక్సీ", "as-IN": "বেক্সি",
         "brx-IN": "बैक्सी", "doi-IN": "बैक्सी", "kok-IN": "बॅक्सी", "ks-IN": "بیکسی", "mai-IN": "बैक्सी", "mni-IN": "ꯕꯦꯛꯁꯤ", "ne-IN": "ब्याक्सी", "sa-IN": "बैक्सी", "sat-IN": "ᱵᱮᱠᱥᱤ", "sd-IN": "بيڪسي", "ur-IN": "بیکسی"}
GREETING = {"bn-IN": "নমস্কার", "gu-IN": "નમસ્તે", "ml-IN": "നമസ്കാരം", "mr-IN": "नमस्कार", "od-IN": "ନମସ୍କାର", "pa-IN": "ਹੈਲੋ", "ta-IN": "வணக்கம்", "te-IN": "నమస్కారం", "as-IN": "নমস্কাৰ",
            "brx-IN": "खुलुमबाय", "doi-IN": "नमस्ते", "kok-IN": "नमस्कार", "ks-IN": "سلام", "mai-IN": "प्रणाम", "mni-IN": "ꯈꯨꯔꯨꯝꯖꯔꯤ", "ne-IN": "नमस्ते", "sa-IN": "नमस्ते", "sat-IN": "ᱡᱚᱦᱟᱨ", "sd-IN": "سلام", "ur-IN": "آداب"}


@pytest.mark.parametrize("lang", EXTRA)
def test_its_name_and_a_greeting_wake_it_in_each_language(lang):
    name, hello, other = NAMED[lang], GREETING[lang], NO[lang]
    assert interpreter.calls(name, lang) == interpreter.calls(f"{hello} {name}!", lang) == interpreter.calls(hello, lang) == interpreter.calls("Hello Baxi", lang) == ""
    assert interpreter.calls(f"{hello} {name}, {other} report", lang) == f"{other} report"
    for word in (YES[lang], NO[lang], OKAY[lang], LATER[lang]):
        assert interpreter.calls(f"{word} report", lang) is None       # talk that isn't for Baxi stays dropped


def test_the_voice_spells_its_name_in_a_way_that_wakes_it():
    from baxi.sarvam_ai import NAME_ALOUD
    for lang, name in NAME_ALOUD.items():
        assert interpreter.calls(name, lang) == "", lang


def test_the_way_sarvam_translate_writes_its_name_wakes_it():
    for lang in EXTRA:                                       # some join an ending to it, as in "Baxi-ne", but nobody calls it that way
        assert any(w.startswith(name) for w in words.tokens(words.label("calling", lang)) for name in interpreter._NAMED), lang


def test_a_common_marathi_word_does_not_wake_it():
    assert interpreter.calls("हे काम उद्या करू", "mr-IN") is None       # "this work", not "hey"
    assert interpreter.calls("हे बैक्सी", "hi-IN") == interpreter.calls("हे", "hi-IN") == ""


def test_waking_it_in_tamil(desk, monkeypatch):
    from test_mic_touch import WAV
    desk.app.mic.wake, asked = True, []
    desk.page.get("/mic")

    def heard(text):
        monkeypatch.setattr(desk.ai, "transcribe", lambda wav, terms=(), usual="en-IN": (asked.append(usual), (text, "ta-IN"))[1])
        return desk.page.post("/pi_talk?wake=1", data=WAV)
    assert heard("அவன் நாளை வருவான்").status_code == 204 and desk.ai.asked == []            # not for Baxi: dropped, and never translated
    assert heard("வணக்கம் பேக்ஸி").get_json()["reply"] == "<Yes, Afreen? I'm listening.>"
    desk.ai.english = "I have to finish my lab report by Friday"
    assert heard("பேக்ஸி, lab report முடிக்க வேண்டும்").status_code == 200
    assert desk.ai.asked == [("lab report முடிக்க வேண்டும்", "ta-IN")] and "lab report" in desk.store.open_tasks("Afreen")[0]["title"]
    assert set(asked) == {"ta-IN"}                           # Saaras is told to listen for Tamil, not English


def test_waking_it_never_says_yes_for_them(desk, monkeypatch):
    from test_mic_touch import WAV
    ready_to_send(desk)
    desk.app.mic.wake, desk.ai.english = True, "Yes, send it"
    monkeypatch.setattr(desk.ai, "transcribe", lambda *a, **k: ("பேக்ஸி, ஏதோ ஒன்று", "ta-IN"))
    desk.page.post("/pi_talk?wake=1", data=WAV)
    assert desk.mailer.sent == []


def test_no_word_on_the_website_was_left_in_english():
    """Forgetting translate_screens.py leaves English words in the middle of a Tamil page."""
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    import translate_screens as t
    page, site = t.page_words(), t.site_words()
    assert {"Home", "Baxi picks", "Blue", "Deep"} <= set(site)
    laptop, website = (json.loads(f.read_text("utf-8")) for f in (t.PAGE, t.SITE))
    left = {(lang, w) for lang in website for w in page + site if w not in laptop[lang] and w not in website[lang]}
    assert len(website) == 22 and not left

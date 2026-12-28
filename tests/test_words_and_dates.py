"""Fixed rules for yes and no, reasons, dates and times in three languages. No AI is involved."""
import datetime as dt

import pytest
from baxi import dates, words

TODAY = dt.date(2030, 1, 7)          # a Monday
D = lambda m, d, y=2030: dt.date(y, m, d)


@pytest.mark.parametrize("text,day", [
    ("by Friday", D(1, 11)), ("मुझे शुक्रवार तक जमा करना है", D(1, 11)), ("ಸೋಮವಾರದೊಳಗೆ ಮುಗಿಸಬೇಕು", D(1, 14)),
    ("next Friday", D(1, 18)), ("tomorrow", D(1, 8)), ("कल तक", D(1, 8)), ("ನಾಳೆಯೊಳಗೆ", D(1, 8)), ("day after tomorrow", D(1, 9)),
    ("26th of March", D(3, 26)), ("March 26", D(3, 26)), ("5 ಫೆಬ್ರವರಿ", D(2, 5)), ("२६ मार्च", D(3, 26)), ("05/02/2030", D(2, 5)),
    ("Friday, 18 January", D(1, 18)), ("2030-04-01", D(4, 1)), ("3 January", D(1, 3, 2031)),
    ("26 तारीख को क्या है?", D(1, 26)), ("on 3rd", D(2, 3)), ("26 तारीख जनवरी", None), ("I came 2nd", None),
    ("Monday or Friday", None), ("I may finish 3 chapters", None), ("31/02/2030", None), ("no date here", None)])
def test_days(text, day):
    assert dates.find_day(text, TODAY) == day


@pytest.mark.parametrize("text,clock", [
    ("at 5 PM", dt.time(17)), ("शाम 5:30 बजे", dt.time(17, 30)), ("ಸಂಜೆ 5 ಗಂಟೆಗೆ", dt.time(17)), ("5 in the evening", dt.time(17)),
    ("17:00 hrs", dt.time(17)), ("ರಾತ್ರಿ 9 ಗಂಟೆ", dt.time(21)), ("10 am", dt.time(10)), ("by Friday", None), ("10 AM to 5 PM", dt.time(17))])
def test_times(text, clock):
    assert dates.read_time(text) == clock


@pytest.mark.parametrize("text,why", [
    ("bahut zyada thak gaya hoon", "tired"), ("बहुत नींद आ रही है", "tired"), ("मैं भूल गया", "forgot"), ("समझ नहीं आ रहा", "confusing"),
    ("I don't know how to start", "confusing"), ("बहुत बड़ा काम है", "too_big"), ("ತುಂಬಾ ದೊಡ್ಡದು", "too_big"), ("ಅರ್ಥ ಆಗುತ್ತಿಲ್ಲ", "confusing"),
    ("the weather is nice", None)])
def test_reasons(text, why):
    assert words.reason(text) == why


@pytest.mark.parametrize("text,yes", [("Summarise my report", True), ("what does the pdf say", True), ("मेरी रिपोर्ट का सारांश बताओ", True),
                                      ("I have to write the report", False), ("add the document review to my calendar", False), ("hello", False)])
def test_asking_about_a_document(text, yes):
    assert words.mentions_document(text) is yes


def test_diary_words():
    assert words.gave_mood("my mood is 4", 4) and words.gave_mood("four", 4) and words.gave_mood("चार", 4)
    assert not words.gave_mood("my mood is 4", 2) and not words.gave_mood("I have to finish 4 more chapters tonight", 4)
    assert words.mentions_water("मैंने पानी पिया") and words.mentions_water("ನೀರು ಕುಡಿದೆ") and not words.mentions_water("I finished it")


@pytest.mark.parametrize("text,yes", [
    ("Yes, let's hear it.", True), ("ಸರಿ, ಶುರು ಮಾಡೋಣ.", True), ("चलो शुरू करते हैं", True), ("okay let's do this", True), ("Let's start", True),
    ("yes but later", False), ("ok but it is too big", False), ("no", False), ("not now", False), ("हाँ, लेकिन अभी नहीं", False),
    ("start what?", False), ("I had a sandwich", False)])
def test_friendly_yes_starts_work_but_never_sends(text, yes):
    assert words.agrees(text) is yes
    if len(words.tokens(text)) > 2:
        assert words.answer(text, strict=True) != "yes"


@pytest.mark.parametrize("text,yes", [("I need to email Rao", True), ("मुझे report जमा करनी है", True), ("ನಾನು ಮೇಲ್ ಮಾಡಬೇಕು", True),
                                      ("mujhe fees bharni hai", True), ("I drank water", False), ("मैं ठीक हूँ", False)])
def test_has_to(text, yes):
    assert words.has_to(text) is yes


@pytest.mark.parametrize("text,out", [
    ("I drank 2 glasses of water and my mood is 4", [("water", 2), ("mood", 4)]), ("मैंने दो गिलास पानी पिया", [("water", 2)]),
    ("ನಾನು ನೀರು ಕುಡಿದೆ", [("water", 1)]), ("मेरा मूड आज तीन है", [("mood", 3)]), ("I had some water", [("water", 1)]),
    ("I have not had water", []), ("should I drink water?", []), ("I had a fight with my friend", []), ("my mood is bad", []), ("mood is 9", [])])
def test_clear_diary_statements(text, out):
    assert words.diary(text) == out


def test_breaks():
    assert words.wants_break("I need a break") and words.wants_break("ब्रेक चाहिए")
    assert not words.wants_break("the rest of the assignment is too big for me to do today")


def test_baxi_speaks_of_itself_one_way():
    """The Hindi voice is a woman's, so its own verbs must match."""
    import re
    hindi = " ".join(v[1] for v in words.PHRASES.values())
    assert not re.search(r"(रहा|ता|या) हूँ|ूँगा|पाया|समझ गया", hindi)


@pytest.mark.parametrize("said, day", [
    ("My DBMS assignment is due on the twenty-sixth. No wait, the twenty-ninth, and I have not opened it.", 29),
    ("due on the 26th... no wait, the 29th", 29), ("not on 26th but rather on 29th", 29), ("I told you 26th actually, not 29th", 26),
    ("submit it on the thirty-first", 31), ("on the fourth of January", 4), ("the fourth step is hard", None), ("the first thing", None),
    ("my second assignment", None), ("Sorry, I meant Tuesday", 29), ("sorry I am late, it is due on the 28th", 28)])
def test_the_day_they_settled_on(said, day):
    from baxi import dates
    found = dates.find_day(said, dt.date(2026, 12, 25))
    assert (found and found.day) == day


@pytest.mark.parametrize("said", ["yes, add it", "ಹೌದು, ಸೇರಿಸು.", "हाँ, डाल दो।", "yes add both"])
def test_yes_with_the_action_is_a_yes_only_to_that_action(said):
    assert words.answer(said, strict=True, doing="add") == "yes"
    assert words.answer(said, strict=True) is None and words.answer(said, strict=True, doing="move") is None


@pytest.mark.parametrize("said", ["yes add milk", "yes but add milk", "हाँ मत डालो", "don't add it", "add it", "yes, add it?"])
def test_the_action_alone_or_anything_more_is_not_a_yes(said):
    assert words.answer(said, strict=True, doing="add") != "yes"


@pytest.mark.parametrize("said,yes", [("What should I do now?", True), ("what's next", True), ("What do I do first?", True), ("अब क्या करूँ?", True), ("ab kya karu", True),
                                      ("ಈಗ ಏನು ಮಾಡಲಿ?", True), ("what should I do about my friend", False), ("What can I cook tonight?", False)])
def test_asking_what_to_do_now(said, yes):
    assert words.what_now(said) is yes


@pytest.mark.parametrize("text, clock", [("a meeting at 0000", "00:00"), ("at 0930", "09:30"), ("1745 hours", "17:45"), ("room 1204", None), ("in 2026", None), ("exam at 2030", "20:30")])
def test_four_digit_times(text, clock):
    from baxi.dates import read_time
    got = read_time(text)
    assert (got and f"{got:%H:%M}") == clock


@pytest.mark.parametrize("text, yes", [("26th December, 2026, 12 AM", True), ("26 may at 5", True), ("march on", False), ("in Dec", True), ("5 pm", False)])
def test_english_months_name_a_day(text, yes):
    from baxi.dates import names_a_day
    assert names_a_day(text) == yes


@pytest.mark.parametrize("text, lang, said", [
    ("Your class is at 18:24.", "en-IN", "Your class is at 6:24 PM."), ("It is 18 : 24", "en-IN", "It is 6:24 PM"), ("at 00:05", "en-IN", "at 12:05 AM"),
    ("at 6 : 24 PM", "en-IN", "at 6:24 PM"), ("at 9:30", "en-IN", "at 9:30"), ("शाम 18:24 बजे", "hi-IN", "शाम 6:24 बजे"), ("மணி 18:24", "ta-IN", "மணி 6:24"),
    ("15:30 minutes left", "en-IN", "15:30 minutes left"), ("01:15:30", "en-IN", "01:15:30"), ("a ratio of 3:2", "en-IN", "a ratio of 3:2")])
def test_the_voice_says_a_clock_like_people_do(text, lang, said):
    assert words.clock_aloud(text, lang) == said

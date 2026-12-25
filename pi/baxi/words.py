"""What Baxi says in English, Hindi and Kannada, and how it understands yes, no and "why".

Yes and no are matched with fixed word lists, never by the AI, because a wrong "yes"
could send an email nobody agreed to. Anything unclear is NOT a yes.
"""
import re
import unicodedata

LANGUAGES = EN, HI, KN = "en-IN", "hi-IN", "kn-IN"


def tokens(text):
    text = unicodedata.normalize("NFC", (text or "").casefold())
    text = re.sub("['\u2019\u200c\u200d]", "", text)   # don't -> dont; drop invisible joiners
    return "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text).split()


def typed_language(text):
    """Hindi or Kannada if it's written in that script, else None: English letters could be any of them."""
    return next((lang for lang, a, b in ((HI, "\u0900", "\u097f"), (KN, "\u0c80", "\u0cff")) if any(a <= c <= b for c in text or "")), None)


def _words(text):
    return set(unicodedata.normalize("NFC", text).split())


# Strong words may approve sending. Weak ones ("okay") are fine for "shall we start?".
STRONG_YES = _words("yes yeah yep yup haan haa haanji haudu houdu howdu send bhejo bhej bhejiye kalisi "
                 "kalisu kaluhisi kaluhisu हाँ हां जी भेजो भेज भेजिए भेजिये ಹೌದು ಕಳುಹಿಸಿ ಕಳುಹಿಸು ಕಳಿಸಿ ಕಳಿಸು")
WEAK_YES = _words("ok okay sure correct right fine theek thik sahi chalo sari aytu ठीक सही चलो ಸರಿ ಆಯ್ತು ಆಯಿತು "
               "start shuru शुरू ಶುರು")
FILLER = _words("please it baxi now do go ahead lets hai ji kar karo dijiye de दो है करो कर दीजिए ದಯವಿಟ್ಟು ಮಾಡಿ ಮಾಡು "
             "maadi madi maadu madu the email")
LATER = _words("later tomorrow baad kal amele aamele nantara naale nale बाद कल ಆಮೇಲೆ ನಂತರ ನಾಳೆ")
TOMORROW = _words("tomorrow kal naale nale कल ನಾಳೆ")
NO = _words("no nope nah not dont never stop cancel wait nahi nahin nai mat ruko beda beda illa nillisu nillisi "
         "नहीं नही मत रुको रुकिए ಬೇಡ ಇಲ್ಲ ನಿಲ್ಲಿಸು ನಿಲ್ಲಿಸಿ")


SMALL_TALK = _words("i ill will this that me ask remind maybe not today aaj main मैं मुझे आज अभी ನಾನು ಇಂದು ಈಗ yet")
SENDING = _words("send bhejo bhej bhejiye kalisi kalisu kaluhisi kaluhisu भेजो भेज भेजिए भेजिये ಕಳುಹಿಸಿ ಕಳುಹಿಸು ಕಳಿಸಿ ಕಳಿಸು")


def answer(text, strict=False):
    """'yes', 'no', 'later' or None (unclear). strict=True is for sending and booking."""
    t = tokens(text)
    if not t:
        return None
    if any(w in NO for w in t):
        return "no"
    if any(w in LATER for w in t):
        return "later"
    if strict and "?" in text:
        return None
    good = STRONG_YES if strict else STRONG_YES | WEAK_YES
    if any(w in good for w in t) and all(w in STRONG_YES | WEAK_YES | FILLER for w in t):
        return "yes"
    return None


BUT = _words("but if although lekin magar par agar aadre लेकिन मगर पर अगर ಆದರೆ")


MUST = re.compile(r"\b(have|need|want|got|ought) to\b|\b(must|should|remind me)\b|\b\w+(na|ni) (hai|hoga)\b|(ना|नी|ने) (है|हैं|होगा|होगी|चाहिए)|ಬೇಕು|ಬೇಕಾಗಿದೆ", re.I)


def has_to(text):
    """"I need to email Rao", "जमा करनी है", "ಮುಗಿಸಬೇಕು"."""
    return bool(MUST.search(unicodedata.normalize("NFC", text or "")))


def agrees(text):
    """A friendly yes to "shall we?", such as "Yes, let's hear it". Only for starting work, never for sending."""
    t = tokens(text)
    if not t or len(t) > 7 or "?" in text or any(w in NO | LATER | BUT for w in t):
        return False
    return t[0] in STRONG_YES | WEAK_YES or any(w in WEAK_YES for w in t[-3:])


def plain(text):
    """True for a bare yes/no/later. "Tell him I'll submit tomorrow" is NOT plain: it's a change."""
    t = tokens(text)
    return bool(t) and all(w in STRONG_YES | WEAK_YES | FILLER | LATER | NO | SMALL_TALK for w in t)


def mentions_sending(text):
    return any(w in SENDING for w in tokens(text))


def says_tomorrow(text):
    return any(w in TOMORROW for w in tokens(text))


REASONS = ("too_big", "confusing", "tired", "forgot")
# Checked in this order: "bahut zyada thak gaya" means tired, not too big.
REASON_HINTS = {
    "tired": "tired sleepy exhaust thak neend aalas energy sustu susthu nidde थक नींद आलस ಸುಸ್ತು ನಿದ್ದೆ ದಣಿ",
    "forgot": "forgot forget remember bhool bhul marete maretu भूल ಮರೆತ",
    "confusing": "confus understand unclear dont\u00a0know difficult hard samajh samjh mushkil kathin artha gottilla "
                 "समझ मुश्किल कठिन कन्फ्यू ಅರ್ಥ ಗೊತ್ತಿಲ್ಲ ಕಷ್ಟ ಗೊಂದಲ",
    "too_big": "big huge long much lot overwhelm bada badi bahut zyada jyada lamba dodda jaasti jasti "
               "बड़ा बड़ी बहुत ज़्यादा ज्यादा लंबा लम्बा इतना ದೊಡ್ಡ ಜಾಸ್ತಿ",
}


def reason(text):
    """Which of the four reasons this is, or None if it matches none."""
    t = tokens(text)
    joined = " ".join(t)
    for name, hints in REASON_HINTS.items():
        for hint in unicodedata.normalize("NFC", hints).split(" "):
            if "\u00a0" in hint:
                found = hint.replace("\u00a0", " ") in joined
            elif len(hint) <= 4 and hint.isascii():
                found = hint in t
            else:
                found = any(w.startswith(hint) for w in t)
            if found:
                return name
    return None


def has(text, *phrases):
    joined = f" {' '.join(tokens(text))} "
    return any(f" {' '.join(tokens(p))} " in joined for p in phrases)


def is_finished(text):
    return not any(w in NO for w in tokens(text)) and has(
        text, "done", "finished", "i finished", "ho gaya", "हो गया", "खत्म", "aytu", "mugitu",
        "ಆಯ್ತು", "ಆಯಿತು", "ಮುಗಿತು", "ಮುಗಿಯಿತು",
        "complete", "completed", "kar liya", "khatam", "कर लिया", "कर दिया", "पूरा हो गया", "ख़त्म", "ಮುಗಿಸಿದೆ", "ಮುಗೀತು", "ಮುಗಿದಿದೆ")


def is_read_again(text):
    return has(text, "again", "repeat", "read it", "phir se", "फिर से", "matte", "ಮತ್ತೆ", "ಮತ್ತೊಮ್ಮೆ")


# --------------------------------------------- documents, breaks and the wellness diary ---
_DOCUMENT = re.compile(r"\b(pdf|document|report|file|notice|page|summar\w*|saransh)\b|सारांश|फ़?ाइल|रिपोर्ट|दस्तावेज|डॉक्यूमेंट|पीडीएफ|नोटिस|"
                       r"ದಾಖಲೆ|ಫೈಲ್|ರಿಪೋರ್ಟ್|ವರದಿ|ನೋಟಿಸ್|ಸಾರಾಂಶ|ಪಿಡಿಎಫ್", re.I)
_TASK_TALK = re.compile(r"\b(add|remind|schedule|calendar|delete|have to|need to|must|submit|write|finish)\b|जोड़|याद दिला|कैलेंडर|करना है|"
                        r"लिखना|जमा|ಮಾಡಬೇಕು|ಬರೆಯಬೇಕು|ಮುಗಿಸಬೇಕು|ಸಲ್ಲಿಸ|ಕ್ಯಾಲೆಂಡರ್", re.I)
_RECEIVED = re.compile(r"\b(receive|received|got|did you get|reached|mila|mili|sikkita)\b|मिला|मिली|मिल गय|पहुँच|पहुंच|ಸಿಕ್ಕಿತಾ|ಬಂತಾ|ತಲುಪಿ", re.I)
_ASKS_MORE = re.compile(r"\b(what|why|how|summar\w*|explain|according)\b|क्यों|कैसे|समझा|बताओ|सारांश|ಏಕೆ|ಹೇಗೆ|ವಿವರಿಸ|ಸಾರಾಂಶ", re.I)


def mentions_document(text):
    """"Summarise my report" yes; "I have to write the report" no."""
    text = unicodedata.normalize("NFC", text or "")
    return bool(_DOCUMENT.search(text)) and not _TASK_TALK.search(text)


def asks_received(text):
    """"Did you get my PDF?", but not "what does it say was received?"""
    text = unicodedata.normalize("NFC", text or "")
    return bool(_RECEIVED.search(text)) and len(tokens(text)) <= 14 and not _ASKS_MORE.search(text)


def forgets_document(text):
    return has(text, "forget this document", "forget the document", "forget this file", "remove this document", "ये document भूल जाओ",
               "यह document भूल जाओ", "document हटा दो", "ಈ document ಮರೆತುಬಿಡು", "ದಾಖಲೆ ಮರೆತುಬಿಡು")


def wants_break(text):
    return len(tokens(text)) <= 6 and has(text, "break", "rest", "a break", "ब्रेक", "आराम", "aaram", "ಬ್ರೇಕ್", "ವಿರಾಮ", "ವಿಶ್ರಾಂತಿ")


_COUNT = {1: "1 one ek ondu एक ಒಂದು", 2: "2 two do eradu दो ಎರಡು", 3: "3 three teen mooru तीन ಮೂರು",
          4: "4 four char chaar naalku चार ನಾಲ್ಕು", 5: "5 five paanch panch aidu पाँच पांच ಐದು"}
_COUNT = {n: _words(w) for n, w in _COUNT.items()}
_MOOD = re.compile(r"mood|feel|मूड|लग रह|महसूस|lag rah|ಮೂಡ್|ಅನಿಸ", re.I)
_WATER = re.compile(r"\b(water|drank|drink|glass|glasses|paani|pani|neeru)\b|पानी|गिलास|ग्लास|पिया|पी लि|ನೀರು|ಲೋಟ|ಕುಡಿ", re.I)


def gave_mood(text, score):
    """True only if they said this number themselves: "my mood is 4", or just "four" as an answer."""
    t = tokens(text)
    try:
        number = _COUNT.get(int(float(score)), set())
    except (TypeError, ValueError):
        return False
    return bool(number & set(t)) and (len(t) <= 4 or bool(_MOOD.search(text)))


def mentions_water(text):
    return bool(_WATER.search(unicodedata.normalize("NFC", text or "")))


_MOOD_WORD = re.compile(r"^(mood|feeling|मूड|ಮೂಡ್)", re.I)
_DRANK = re.compile(r"\b(drank|had|finished|piya|pi liya|kudide|kudidhe)\b|पिया|पिए|पी लि|पी चुक|ಕುಡಿದೆ|ಕುಡಿದಿದ್ದೇನೆ", re.I)
_GLASS = re.compile(r"^(glass|glasses|cup|cups|गिलास|ग्लास|ಲೋಟ|ಗ್ಲಾಸ್)")


def _number(token):
    return next((n for n, names in _COUNT.items() if token in names), None)


def diary(text):
    """[(kind, number)] for water and mood they clearly stated, so it never depends on the AI remembering to note it."""
    t, out = tokens(text), []
    if "?" in (text or ""):
        return out
    if mentions_water(text) and _DRANK.search(unicodedata.normalize("NFC", text)) and not any(w in NO for w in t):
        glasses = [_number(t[i - 1]) for i, w in enumerate(t) if i and _GLASS.match(w)]
        out.append(("water", next((n for n in glasses if n), 1)))
    for i, w in enumerate(t):
        if _MOOD_WORD.match(w):
            near = [n for n in map(_number, t[i + 1:i + 4]) if n]
            if near:
                out.append(("mood", near[0]))
                break
    return out


# ------------------------------------------------------------ dates, spoken ---
DAYS = {
    EN: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    HI: ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    KN: ["ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"],
}
MONTHS = {
    EN: "January February March April May June July August September October November December".split(),
    HI: "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    KN: "ಜನವರಿ ಫೆಬ್ರವರಿ ಮಾರ್ಚ್ ಏಪ್ರಿಲ್ ಮೇ ಜೂನ್ ಜುಲೈ ಆಗಸ್ಟ್ ಸೆಪ್ಟೆಂಬರ್ ಅಕ್ಟೋಬರ್ ನವೆಂಬರ್ ಡಿಸೆಂಬರ್".split(),
}
NEAR = {EN: ("today", "tomorrow", "overdue"), HI: ("आज", "कल", "समय निकल गया"), KN: ("ಇಂದು", "ನಾಳೆ", "ಸಮಯ ಮೀರಿದೆ")}


def say_day(day, today, lang, full=False):
    """'today', 'Friday' or '14 March'. full=True always gives the date, for checking it aloud."""
    left = (day - today).days
    date = f"{day.day} {MONTHS[lang][day.month - 1]}"
    if full:
        return f"{DAYS[lang][day.weekday()]}, {date}"
    if left < 0:
        return NEAR[lang][2]
    if left < 2:
        return NEAR[lang][left]
    return DAYS[lang][day.weekday()] if left < 7 else date


PART = {HI: ("सुबह", "दोपहर", "शाम", "रात"), KN: ("ಬೆಳಿಗ್ಗೆ", "ಮಧ್ಯಾಹ್ನ", "ಸಂಜೆ", "ರಾತ್ರಿ")}


def say_clock(when, lang):
    """"5 PM", "शाम 5 बजे" or "ಸಂಜೆ 5 ಗಂಟೆ"."""
    if lang == EN:
        return when.strftime("%I:%M %p").lstrip("0").replace(":00", "")
    part = PART[lang][0 if 4 <= when.hour < 12 else 1 if 12 <= when.hour < 16 else 2 if 16 <= when.hour < 20 else 3]
    minutes = f":{when.minute:02d}" if when.minute else ""
    return f"{part} {when.hour % 12 or 12}{minutes} {'बजे' if lang == HI else 'ಗಂಟೆ'}"


def say_time(when, today, lang, full=False):
    return ("{} at {}" if lang == EN else "{}, {}").format(say_day(when.date(), today, lang, full), say_clock(when, lang))



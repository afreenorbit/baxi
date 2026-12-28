"""What Baxi says in English, Hindi and Kannada, and how it understands yes, no and "why".

Yes and no are matched with fixed word lists, never by the AI, because a wrong "yes"
could send an email nobody agreed to. Anything unclear is NOT a yes.
"""
import json
import re
import unicodedata
from pathlib import Path

LANGUAGES = EN, HI, KN = "en-IN", "hi-IN", "kn-IN"


# Short names Saaras can mishear. It listens for these, and for the person's own tasks and contacts.
OFTEN_SAID = ("DBMS", "SQL", "OS", "viva", "lab record", "assignment", "internship", "scholarship")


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
             "maadi madi maadu madu the email both all them those these दोनों ಎರಡೂ")
# "Yes, add it" is a clear yes to "Shall I add it?", but not to "Shall I delete it?"
DOING = {"add": _words("add put book daal dal daalo dalo jod jodo डाल डालो जोड़ जोड़ो बुक serisu serisi haaku haaki ಸೇರಿಸು ಸೇರಿಸಿ ಹಾಕು ಹಾಕಿ ಬುಕ್"),
         "move": _words("move change badal badlo बदल बदलो badalisu ಬದಲಿಸು ಬದಲಿಸಿ")}
LATER = _words("later tomorrow baad kal amele aamele nantara naale nale बाद कल ಆಮೇಲೆ ನಂತರ ನಾಳೆ")
TOMORROW = _words("tomorrow kal naale nale कल ನಾಳೆ")
NO = _words("no nope nah not dont never stop cancel wait nahi nahin nai mat ruko beda beda illa nillisu nillisi "
         "नहीं नही मत रुको रुकिए ಬೇಡ ಇಲ್ಲ ನಿಲ್ಲಿಸು ನಿಲ್ಲಿಸಿ")


SMALL_TALK = _words("i ill will this that me ask remind maybe not today aaj main मैं मुझे आज अभी ನಾನು ಇಂದು ಈಗ yet")
SENDING = _words("send bhejo bhej bhejiye kalisi kalisu kaluhisi kaluhisu भेजो भेज भेजिए भेजिये ಕಳುಹಿಸಿ ಕಳುಹಿಸು ಕಳಿಸಿ ಕಳಿಸು")


_ADD_IT = re.compile(r"^(?:(?:yes|please|ok|okay|just) )*(?:add|put|save) (?:it|this|that) (?:to|in|on|into) (?:my |the )?(?:google )?calendar(?: please| now)?$")


def answer(text, strict=False, doing=""):
    """'yes', 'no', 'later' or None (unclear). strict=True is for sending and booking."""
    t = tokens(text)
    if not t:
        return None
    if doing == "add" and "?" not in text and _ADD_IT.match(" ".join(t)):
        return "yes"                                       # "Add it to my calendar" is as clear as yes to "Shall I add it?"
    if any(w in NO for w in t):
        return "no"
    if any(w in LATER for w in t):
        return None if asks_something(text) else "later"   # "What's on my calendar tomorrow?" doesn't put anything off
    if strict and "?" in text:
        return None
    good = STRONG_YES if strict else STRONG_YES | WEAK_YES
    if any(w in good for w in t) and all(w in STRONG_YES | WEAK_YES | FILLER | DOING.get(doing, frozenset()) for w in t):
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


_SENT = re.compile(r"^(?:(?:ok|okay|yes|done|baxi)\W+)*(?:i|ive|i've|i have|have|just|already|\s)*\b(?:sent|emailed|mailed)\b|\b(?:bhej diya|kaliside|kaluhiside)\b|भेज दिया|भेज दी|ಕಳುಹಿಸಿದೆ|ಕಳಿಸಿದೆ", re.I)


def sent_it(text):
    """"I sent it", after sending an email from their own email app."""
    return bool(_SENT.search((text or "").strip())) and "?" not in text and not any(w in NO for w in tokens(text)) and not _NOT_DONE.search(text) and not has_to(text)


_SAYS_DONE = re.compile(r"\b(?:done with|(?:ive|have|i|already|just) (?:\w+ )?(?:finished|completed)|mark(?:et)?\b.*\b(?:done|complete[d]?|finished))\b|(?:हो गया|कर लिया|कर दिया|पूरा हो)|(?:ಮುಗಿಸಿದೆ|ಮುಗಿದಿದೆ|ಆಯ್ತು)", re.I)
_NOT_DONE = re.compile(r"\b(?:not|never|havent|hasnt|isnt|didnt|yet)\b|नहीं|ಇಲ್ಲ", re.I)
_NO_TITLE = _words("i im ive ill id you we it its so yeah yes no okay ok actually because and but that this can could would please hmm um uh well baxi maxy")


def says_done(text):
    """"I'm done with that", "mark it as completed": it belongs under finished, not deleted."""
    joined = " ".join(tokens(text))
    return bool(_SAYS_DONE.search(joined)) and not _NOT_DONE.search(joined)


def done_with(text, titles):
    """Which of these they say is finished, by its whole name. Work they still have to do in the same breath doesn't count."""
    if not says_done(text):
        return None
    joined = f" {' '.join(tokens(text))} "
    for i, title in enumerate(titles):
        name = f" {' '.join(tokens(title))} "
        if name.strip() and name in joined and not has_to(joined.replace(name, " ")):
            return i
    return None


def title_from(text):
    """A short name for something they have to do, from their own words, or "". "I was thinking I want to take a walk" is "take a walk"."""
    text = re.split(r"[.!?;,।]", text or "")
    for part in text:
        last = None
        for last in re.finditer(r"\b(?:have|need|want|got|ought) to\b|\b(?:must|should|wanna|gotta)\b", part, re.I):
            pass
        part = part[last.end():] if last else part
        t = tokens(part)
        if t and t[0] not in _NO_TITLE:
            return " ".join(part.split()[:6])
    return ""


def is_title(text):
    """"DBMS assignment" is a name for a task. "I was thinking I want to" isn't."""
    t = tokens(text)
    return bool(t) and t[0] not in _NO_TITLE


_MAIL_CHANGE = re.compile(
    r"\b(shorter|shorten|longer|politer|more polite|(?:more|less) (?:formal|polite|friendly|direct)|friendlier|simpler|rewrite|reword|rephrase)\b"
    r"|\b(add|change|remove|replace|mention|fix)\b.*\b(e-?mail|mail|subject|draft|letter|greeting|sign-?off)\b"
    r"|(छोटा|छोटी|लंबा|लंबी|विनम्र|औपचारिक|सरल).*(कर|बना|लिख)|(ईमेल|मेल|विषय).*(बदल|जोड़|हटा)"
    r"|(ಚಿಕ್ಕ|ಉದ್ದ|ವಿನಯ|ವಿನಮ್ರ|ಔಪಚಾರಿಕ|ಸರಳ).*(ಮಾಡ|ಬರೆ)|(ಇಮೇಲ್|ಮೇಲ್|ವಿಷಯ).*(ಬದಲ|ಸೇರಿಸ|ತೆಗೆ)", re.I)


def changes_mail(text):
    """"Make it shorter" about an email that is written but not read out yet: they can already see it on the page."""
    return len(tokens(text)) <= 14 and bool(_MAIL_CHANGE.search(text)) and not is_question(text)


_FOR_MAIL = re.compile(
    r"^(?:(?:please|also|and|okay|ok|yes|no|just|can you|could you)\W+)*(?:say|write|mention|include|tell (?:them|him|her|the)|my name is)\b(?! (?:an?|to|something|it)\b)"
    r"|(बोलो|बोलिए|कहो|कहिए|लिखो|लिखिए|लिख दो|बता दो) कि|मेरा नाम|(ಅಂತ|ಎಂದು) (ಹೇಳ|ಬರೆ|ಸೇರಿಸ)|ನನ್ನ ಹೆಸರು", re.I)


_HOW_LONG = re.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|few|several)\s+(?:minute|hour|day|night|week|month|year|time)s?\b"
    r"|\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|(?:एक|दो|तीन|चार|पाँच|पांच|छह|सात)\s+(?:मिनट|घंटे|दिन|हफ़्ते|हफ्ते|महीने|साल)"
    r"|(?:ಒಂದು|ಎರಡು|ಮೂರು|ನಾಲ್ಕು|ಐದು)\s+(?:ನಿಮಿಷ|ಗಂಟೆ|ದಿನ|ವಾರ|ತಿಂಗಳು|ವರ್ಷ)", re.I)


def says_what_to_write(text):
    """"Say that I'm free on Sunday" while an email is open. "Write a poem" or "write to my landlord" isn't about it."""
    return bool(_FOR_MAIL.search((text or "").strip())) and not is_question(text)


def only_thanks(text):
    return len(tokens(text)) <= 5 and bool(re.match(r"\W*(thank you|thanks|धन्यवाद|शुक्रिया|ಧನ್ಯವಾದ)", text or "", re.I))


def numbers(text):
    """"two weeks", "Friday" and "4432": what a shorter email must not lose."""
    return {w for w in tokens(text) if any(c.isdigit() for c in w)} | {" ".join(m.group(0).lower().split()) for m in _HOW_LONG.finditer(text or "")}


def wants_shorter(text):
    """The whole email shorter, and nothing added. "Mention my छोटा भाई" isn't that."""
    return bool(re.search(r"\b(shorter|shorten)\b|(छोटा|छोटी).*(कर|बना)|ಚಿಕ್ಕ.*(ಮಾಡ|ಬರೆ)", text, re.I)) and not has(text, "add", "mention", "say", "include", "जोड़", "ಸೇರಿಸ")


_READ_MAIL = re.compile(
    r"^(?:(?:ok|okay|yes|yeah|please|baxi|can you|could you|now|just)\W+)*(?:read|hear|show|see|open|let me (?:hear|see)|i want to (?:hear|see))\b(?: me)?(?: out)?"
    r"(?: (?:it|that|this|(?:the|my|this|that) (?:e-?mail|mail|draft|letter)))(?: (?:out|aloud|loud|again|to me|now|please|baxi))*\W*$"
    r"|^(?:(?:हाँ|हां|ठीक है|इसे|उसे|ईमेल|मेल|ड्राफ़्ट|ड्राफ्ट|मुझे|ज़रा|को)\W+)*(?:पढ़ो|पढ़िए|पढ़कर|पढ़ के|सुनाओ|सुनाइए|दिखाओ|दिखाइए)(?:\W+(?:सुनाओ|सुनाइए|दो|दीजिए))*\W*$"
    r"|^(?:(?:ಹೌದು|ಸರಿ|ಅದನ್ನು|ಇದನ್ನು|ಇಮೇಲ್|ಮೇಲ್|ನನಗೆ)\W+)*(?:ಓದು|ಓದಿ|ಓದಿ ಹೇಳಿ|ಓದಿ ಹೇಳು|ತೋರಿಸಿ|ತೋರಿಸು)\W*$", re.I)


def reads_mail(text):
    """"Read it" about an email that is ready. "Read my notes" or "read a book" isn't."""
    return bool(_READ_MAIL.search((text or "").strip().replace("\u095d", "\u0922\u093c")))


def is_read_again(text):
    return has(text, "again", "repeat", "read it", "phir se", "फिर से", "matte", "ಮತ್ತೆ", "ಮತ್ತೊಮ್ಮೆ")


# --------------------------------------------- documents, breaks and the wellness diary ---
_DOCUMENT = re.compile(r"\b(pdf|document|report|file|notes|notice|page|summar\w*|saransh)\b|सारांश|फ़?ाइल|रिपोर्ट|दस्तावेज|डॉक्यूमेंट|पीडीएफ|नोटिस|"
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


# ------------------------------------------------------------------ a viva ---
_VIVA = re.compile(r" (?:take|start|begin|practi[sc]e|give me) (?:\w+ ){0,3}(?:viva|quiz) | (?:quiz|test) me | ask (?:me )?(?:\w+ ){0,3}(?:questions?|vivas?) "
                   r"| (?:viva|vaiva|वाइवा|वायवा|वाईवा|वैवा|ವೈವಾ|ವೈವ)(?: \S+){0,2} (?:start|lo|le|lijiye|loge|logi|shuru|tago|tagolli|लो|ले|लीजिए|लीजिये|लोगे|लोगी|शुरू|ತಗೋ|ತಗೊಳ್ಳಿ|ತೆಗೆದುಕೋ|ತೆಗೆದುಕೊಳ್ಳಿ|ಶುರು) "
                   r"| (?:mujhse|mujh se|मुझसे|मुझ से)(?: \S+){0,4} (?:puch\w*|pooch\w*|पूछ\S*) | (?:nanage|nanna|ನನಗೆ|ನನ್ನ)(?: \S+){0,3} (?:prashne|ಪ್ರಶ್ನೆ\S*)(?: \S+){0,2} (?:kelu|keli|ಕೇಳು|ಕೇಳಿ) ")
_VIVA_NEWS = re.compile(r"^ (?:when|what|which|how|is|are|did|was) | (?:liya|hua|लिया|हुआ|over|went) ")
_VIVA_WISH = re.compile(r" (?:want|like|love|ready|going|gonna) (?:you )?(?:to )?(?:take|do|start|begin|give|practi[sc]e|have) (?:\w+ ){0,3}(?:viva|quiz) ")
# Its name as speech to text may write it, and the greetings that wake it.
BAXI = _words("baxi maxy maxi baksi bakshi backsy boxy baxy bexi baxie buxi boxi bagsy बैक्सी बक्सी बाक्सी बॉक्सी बैक्सि ಬ್ಯಾಕ್ಸಿ ಬಕ್ಸಿ ಬಾಕ್ಸಿ")
HELLO = _words("hello helo hallo hi hey namaste namaskar namaskara हेलो हैलो हाय हे नमस्ते नमस्कार ಹಲೋ ಹಾಯ್ ನಮಸ್ಕಾರ ನಮಸ್ತೆ")


def calls_baxi(text, names=BAXI, hellos=HELLO):
    """What's left after "hello" or "Baxi", which may be nothing. None if they weren't talking to Baxi."""
    parts = [(m.start(), m.end(), tokens(m[0])) for m in re.finditer(r"\S+", text or "")]
    parts = [p for p in parts if p[2]]
    found = [i for i, p in enumerate(parts) if p[2][0] in names]
    if found and found[0] < 4:
        rest = text[parts[found[0]][1]:]                   # "hey Baxi, who won?"
    elif found and found[-1] == len(parts) - 1:
        rest = text[:parts[-1][0]]                         # "who won the final, Baxi?"
    elif parts and parts[0][2][0] in hellos:
        rest = text[parts[0][1]:]
    else:
        return None
    rest = rest.strip(" ,.!?।-") if not tokens(rest) else rest.lstrip(" ,.!?।-").strip()
    return "" if all(w in hellos | {"there"} for w in tokens(rest)) else rest


_MAYBE_VIVA = re.compile(r" (?:vivas?|vaiva|quiz\w*|questions?|sawal\w*|prashn\w*|(?:ask|asking|test|testing|examine) (?:me|my)|वाइवा|वायवा|सवाल\S*|प्रश्न\S*|ವೈವಾ|ಪ್ರಶ್ನೆ\S*) ")
STOP = _words("stop cancel quit exit end enough over bas band ruko later saaku nillisu nillisi बस बंद रुको रुकिए ಸಾಕು ನಿಲ್ಲಿಸು ನಿಲ್ಲಿಸಿ")
_AROUND_STOP = _words("the this my viva quiz test questions more no lets i want to वाइवा ವೈವಾ")
_NO_MORE = re.compile(r"\b(?:i )?(?:really |just )*(?:dont|do not|didnt) (?:really |just )*(?:want|wanna|feel like)(?: to)? (?:\w+ ){0,3}(?:viva|quiz|test|questions?|answer(?:ing)?|continue|any ?more|now)\b"
                      r"|^(?:no )?(?:please )?not (?:right )?now(?: please)?$|\b(?:please )?not now$|\bno more (?:viva|quiz|questions)\b|\b(?:end|stop|quit|leave) (?:the |this |my )?(?:viva|quiz)\b"
                      r"|(?:viva|वाइवा|सवाल|अब|अभी)(?: \S+){0,3} नहीं (?:करना|देना|चाहिए)|(?:ವೈವಾ|viva|ಪ್ರಶ್ನೆ\S*|ಈಗ)(?: \S+){0,2} ಬೇಡ")


def wants_viva(text):
    """"Take my viva", "quiz me", "मेरा viva लो". Not "I have to prepare for my viva" or "when does the viva start?"."""
    said = f" {' '.join(tokens(text))} "
    return bool(_VIVA.search(said)) and not _VIVA_NEWS.search(said) and (bool(_VIVA_WISH.search(said)) or not has_to(text))


_ASKED_FOR = re.compile(r"^(questions?|vivas?|sawal\w*|prashn\w*|सवाल\S*|प्रश्न\S*|वाइवा|ಪ್ರಶ್ನೆ\S*|ವೈವಾ)$")


def maybe_viva(text):
    """Could they want to be asked questions? Then the AI decides, so any wording works, not only the ones above."""
    return bool(_MAYBE_VIVA.search(f" {' '.join(tokens(text))} "))


_QUESTION = re.compile(r"^\W*(?:(?:and|so|okay|ok|baxi|hey|then)\W+)*(what|whats|which|who|whos|whom|whose|when|where|why|how|was|were|is|are|did|does|do|has|have|"
                       r"kya|kaun|kab|kahan|kitn\w*|क्या|कौन|कब|कहाँ|कहां|कितन\S*|किस\S*|ಯಾರು|ಯಾವ|ಏನು|ಎಷ್ಟು|ಎಲ್ಲಿ)(?!\w)", re.I)


# In Hindi and Kannada the question word can come anywhere: "फाइनल कौन जीता".
_QUESTION_WORDS = _words("kaun kab kahan kitne kitna kitni क्या कौन कब कहाँ कहां कितने कितना कितनी किसने किसका किसकी ಯಾರು ಯಾವ ಯಾವಾಗ ಏನು ಎಷ್ಟು ಎಲ್ಲಿ")


def is_question(text):
    """They are asking something themselves."""
    return any(w in _QUESTION_WORDS for w in tokens(text)) or bool(_QUESTION.search(re.sub("['\u2019]", "", text or ""))) or (text or "").strip().endswith("?")


_ASKS = re.compile(r"^\W*(?:(?:and|so|okay|ok|baxi|hey|then|tomorrow|today)\W+)*(?:what(?! (?:about|if)\b)|whats|which|who|whos|when(?= (?:is|are|was|do|does|did|will)\b)|where|"
                   r"how(?! about\b)|(?:do|did|have) i\b|(?:is|are) there\b)(?!\w)|\b(?:what|which) .*\b(?:is|are|do i have)\b", re.I)
_ON_CALENDAR = re.compile(r"\bcalendar\b|कैलेंडर|कैलेण्डर|ಕ್ಯಾಲೆಂಡರ್", re.I)


def asks_something(text):
    """A question of their own, such as "what do I have tomorrow?". "Can we do it tomorrow?" and "क्या कल करें?" are an answer: later."""
    t, plain_text = tokens(text), re.sub("['\u2019]", "", text or "")
    inside = any(w in _QUESTION_WORDS or w.startswith("ಏನಿ") for w in t[1:-1]) or any(w in _QUESTION_WORDS - {"क्या"} or w.startswith("ಏನಿ") for w in t)
    return bool(_ASKS.search(plain_text)) or inside or bool(_ON_CALENDAR.search(plain_text)) and is_question(text)


_NAMED = re.compile(r"\bmy name is ([a-z][\w'-]*(?: [A-Z][\w'-]*)?)|मेरा नाम ([\w\u0900-\u0963]+) है|ನನ್ನ ಹೆಸರು ([\w\u0C80-\u0CE3]+)", re.I)


def own_name(text):
    """"My name is Ann" gives Ann."""
    m = _NAMED.search(text or "")
    name = next((x for x in m.groups() if x), "") if m else ""
    first, *more = name.split()[:2] or [""]
    return " ".join([first[:1].upper() + first[1:], *(x for x in more if x[:1].isupper())])[:40]


def how_many(text, usual=3, most=5):
    """"Ask me five viva questions" is 5. The number must belong to the questions, so "unit 4" doesn't count."""
    t = tokens(text)
    for i, w in enumerate(t):
        n = _number(w) or (int(w) if w.isdecimal() and len(w) < 3 else {"six": 6, "seven": 7, "eight": 8, "ten": 10}.get(w))
        if n and any(_ASKED_FOR.match(x) for x in t[i + 1:i + 4]) and (not i or t[i - 1] not in ("unit", "chapter", "module", "page", "part")):
            return max(1, min(most, n))
    return usual


def stops_viva(text):
    """"Stop the viva", but not the answer "stop and wait protocol"."""
    for part in [text, *re.split(r"[.!?;\n।]", text or "")]:           # one clear sentence is enough: "No, stop. I don't want to answer anymore."
        t = tokens(part)
        if any(w in STOP for w in t) and all(w in STOP | FILLER | _AROUND_STOP for w in t):
            return True
    return bool(_NO_MORE.search(" ".join(tokens(text))))


def dont_know(text):
    """They have no answer to a viva question, so there's nothing to ask the AI about."""
    t = tokens(text)
    return len(t) <= 7 and not any(w in BUT for w in t) and (plain(text) and answer(text) == "no" or has(
        text, "i dont know", "dont know", "do not know", "no idea", "not sure", "idk", "skip", "next question", "pata nahi", "nahi pata", "maloom nahi",
        "पता नहीं", "नहीं पता", "मालूम नहीं", "नहीं मालूम", "याद नहीं", "नहीं आता", "अगला सवाल", "gottilla", "ಗೊತ್ತಿಲ್ಲ", "ನೆನಪಿಲ್ಲ", "ಮುಂದಿನ ಪ್ರಶ್ನೆ"))


def asks_again(text):
    return len(tokens(text)) <= 6 and has(text, "repeat", "say that again", "say it again", "again please", "what was the question", "phir se", "dobara",
                                          "फिर से", "दोबारा", "matte heli", "ಮತ್ತೆ ಹೇಳಿ", "ಮತ್ತೊಮ್ಮೆ")


_SPLIT = re.compile(r"[,;]|\b(?:and|also|then|plus|aur|phir|mattu|amele)\b|(?<!\S)(?:और|फिर|साथ ही|ಮತ್ತು|ಆಮೇಲೆ|ಹಾಗೂ)(?!\S)", re.I)
_ASKING = re.compile(r"^\W*(what|which|how|when|show|read|tell|do i|am i|have i|is there|are there|kya|क्या|कौन|ಏನು|ಯಾವ)\b", re.I)
_PLANS = re.compile(r"\bto-?\s?dos?\b|\bmy (list|goals?|plan)\b|\b(want|like|plan|going|have|need) to (learn|study|revise|practi[sc]e)\b|\blearn\b|\b(seekh|sikh)|"
                    r"सीखना|सीखूँ|सूची|लिस्ट|ಕಲಿಯ|ಕಲಿತ|ಪಟ್ಟಿ", re.I)


def several(text):
    """True if this may hold more than one thing to do, or is a plan for the day: worth asking the AI to split it."""
    text = unicodedata.normalize("NFC", text or "")
    return not _ASKING.search(text) and (bool(_PLANS.search(text)) or (len(pieces(text)) >= 2 and len(tokens(text)) >= 6))


_OLD_YEAR = re.compile(r"\b20\d\d\b.*\blist\b|\bcarry\b.*\binto\b.*\b(20\d\d|new year|next year)\b|\b(put|putting) off (all|this|the whole) year\b|"
                       r"\bbefore the (new year|year ends)\b.*\b(clear|finish)|\b(clear|finish)\b.*\bbefore the (new year|year ends)\b|20\d\d.*(सूची|लिस्ट|ಪಟ್ಟಿ)|"
                       r"साल भर.*टाल|ವರ್ಷವಿಡೀ.*ಮುಂದೂಡ", re.I)


def old_year(text):
    """They want to clear what they put off all year: "clear my 2026 list". "add" if they have more for it."""
    if not _OLD_YEAR.search(text or "") or len(tokens(text)) > 14:
        return ""
    return "add" if has(text, "add", "more", "जोड़", "ಸೇರಿಸ") else "clear"


_SAME_THING = re.compile(r"\b(it|that|this|them)\W*$|\b(avoid\w*|putting)\b|टाल|ಮುಂದೂಡ", re.I)      # "..., I keep avoiding it"


def pieces(text):
    """The parts of a sentence that could each be a separate thing to do."""
    parts = [p.strip() for p in _SPLIT.split(text) if len(tokens(p)) >= 2]
    return parts[:1] + [p for p in parts[1:] if not _SAME_THING.search(p)]


_SMALL = _words("a an the my to of on in at by for and or is it do up with")


def named(text, titles, whole=True):
    """Which one of these titles they mean, or None if it's none of them or more than one fits as well.
    whole: at least half of the title must be there. Otherwise half of `text` is enough."""
    said, best = tokens(text), []
    for i, title in enumerate(titles):
        mine = [w for w in tokens(title) if w not in _SMALL]
        hit = sum(any(w == s or (len(w) > 4 and len(s) > 4 and w[:5] == s[:5]) for s in said) for w in mine)
        size = len(mine) if whole else len([w for w in said if w not in _SMALL])
        if size and hit * 2 >= size:
            best.append((hit / size, hit, i))
    best.sort(reverse=True)
    return best[0][2] if best and (len(best) == 1 or best[0][:2] > best[1][:2]) else None


def asks(text):
    """"Is the report done?" is a question, not news."""
    return bool(re.match(r"\W*(is|are|did|was|have i|when|what|how|kya|क्या)\b", text or "", re.I))


_LOW = re.compile(r"\b(tired|exhausted|drained|sad|unhappy|upset|crying|stressed|anxious|depressed|lonely|overwhelmed|burnt? out|unwell|sick|heartbroken|hopeless|"
                  r"tiring|exhausting|not (?:feeling )?(?:good|well|okay|ok|great)|(?:bad|rough|hard|tough|long|terrible) day|thak\w*|udaas|dukhi|pareshan|susthu|besara)\b"
                  r"|थक|उदास|दुखी|परेशान|तनाव|अकेल|रोना|ಸುಸ್ತ|ಬೇಸರ|ದುಃಖ|ದಣಿ|ಒಂಟಿ", re.I)


def feels_low(text):
    """They're tired, sad or worn out: a moment for kindness, not for tasks."""
    return bool(_LOW.search(unicodedata.normalize("NFC", text or "")))


_EVENT = re.compile(r"\b(meeting|class|lecture|exam|quiz|interview|appointment|event|webinar|seminar|workshop|presentation|party|call|match|practice|session|hackathon)\b"
                    r"|मीटिंग|क्लास|परीक्षा|इंटरव्यू|ಮೀಟಿಂಗ್|ತರಗತಿ|ಪರೀಕ್ಷೆ", re.I)
_HAVE = re.compile(r"\b(i have|ive|ive got|i got|weve|we have|there is|theres|have got|hai|ide)\b|है|ಇದೆ", re.I)
_FILLER_START = re.compile(r"^\W*(?:(?:do one thing|you know what|actually|listen|okay|ok|so|baxi|hey|hello|also|and|please|ek kaam karo|suno|एक काम करो|सुनो)\W+)+", re.I)


def event_word(text):
    """"Meeting" in "I have a meeting at 5", for an event with no other name."""
    m = _EVENT.search(text or "")
    return m[0][:1].upper() + m[0][1:].lower() if m else ""


def tells_event(text):
    """"I have a meeting at 5 PM": one thing that belongs on the calendar. A list of several things is not for here."""
    said = _FILLER_START.sub("", unicodedata.normalize("NFC", text or "")).replace("'", "").replace("\u2019", "")
    return bool(_EVENT.search(said) and _HAVE.search(said)) and len(_EVENT.findall(said)) == 1 and len(pieces(said)) <= 1 and not is_question(said) and not has_to(said)


_BACK = re.compile(r"\b(?:add|put|save|book|schedule|set)\b.{0,20}\b(?:it|that|this|them)\b|\b(?:isko|usko|ise|use|idanna|adanna)\b.{0,30}\b(?:add|daal\w*|jod\w*|serisu)\b"
                   r"|(?:इसे|उसे|इसको|उसको).{0,30}(?:जोड़|डाल|add)|(?:ಇದನ್ನು|ಅದನ್ನು).{0,30}(?:ಸೇರಿಸ|add)", re.I)


def refers_back(text):
    """"Add it to my calendar": "it" is something they said a moment ago."""
    return bool(_BACK.search(unicodedata.normalize("NFC", text or "")))


_ADDED = re.compile(r"\b(?:did|have|has) (?:you|it|that|baxi)\b.{0,20}\b(?:add|added|save|saved|put|book|booked|schedule|scheduled)\b|\bis (?:it|that|this|my \w+) (?:added|saved|booked|(?:on|in) (?:my|the) (?:google )?calendar)\b"
                    r"|\b(?:add|save|book) (?:kiya|kar diya|ho gaya|hua)\b|(?:जोड़|डाल|add|सेव) ?(?:किया|कर दिया|दिया|हो गया|हुआ)", re.I)


def asks_if_added(text):
    """"Did you add that into my calendar?": Baxi knows, so it must not guess."""
    return bool(_ADDED.search(unicodedata.normalize("NFC", text or "")))


_CORRECTS = re.compile(r"\b(told you|i (said|meant|mean)|not (on|today|tomorrow|that)|instead|rather|wrong|change|move|shift|update|supposed|should (be|have)|actually|make (it|the|that)|"
                       r"galat|badal|maine (kaha|bola)|badlisi|tappu)\b|बदल|ग़?लत|(कहा|बोला) था|के बजाय|अपडेट|ಬದಲ|ತಪ್ಪು|ಹೇಳಿದ್ದ|ಅಪ್‌ಡೇಟ್", re.I)


def corrects(text):
    """"I told you the 26th, not today": they want something Baxi just did changed."""
    return bool(_CORRECTS.search(unicodedata.normalize("NFC", text or "")))


_CLAIMS = re.compile(r"\b(moved|booked|scheduled|rescheduled|updated|is now (at|on)|added|saved|deleted|removed|stays at)\b|कर दिया|जोड़ दिया|बदल दिया|हटा दिया|"
                     r"ಸೇರಿಸಿದ್ದೇನೆ|ಬದಲಿಸಿದ್ದೇನೆ|ಬದಲಾಯಿಸಿದ್ದೇನೆ|ಮಾಡಿದ್ದೇನೆ", re.I)
_CANNOT = re.compile(r"\b(can.?t|cannot|not|n.t|unable)\b|नहीं|ಆಗುವುದಿಲ್ಲ|ಇಲ್ಲ", re.I)


def claims_a_change(reply):
    """A friendly reply that says something was booked, moved or saved, though ordinary talk can't do any of those."""
    return any(_CLAIMS.search(s) and not _CANNOT.search(s) for s in re.split(r"[.!?।]", unicodedata.normalize("NFC", reply)))


_WHAT_NOW = re.compile(r"\bwhat (?:should|do|can|shall|must) (?:i|we) (?:do|work on|start(?: with)?|begin(?: with)?)(?: (?:now|next|first|today))?\W*$|\bwhat(?:'s| is) next\b"
                       r"|\b(?:ab|abhi) (?:main |mai )?kya kar(?:u|oon|un|na)\w*|\biga (?:nanu )?enu madali"
                       r"|(?:अब|अभी) (?:मैं |मुझे )?क्या कर(?:ूँ|ूं|ना)|ಈಗ (?:ನಾನು )?ಏನು ಮಾಡಲಿ", re.I)


def what_now(text):
    """"What should I do now?": they want the next thing to start on."""
    return bool(_WHAT_NOW.search(unicodedata.normalize("NFC", text or "")))


_NEVER_MIND = re.compile(r"\b(never ?mind|forget (it|that)|leave it|drop it|no need|rehne do|chhodo|chodo|beda bidu)\b|रहने दो|छोड़ो|जाने दो|ಬಿಡು|ಬೇಡ", re.I)


_DUE = re.compile(r"\b(due|deadline|last date|submission|submit)\b|जमा|अंतिम तारीख|आखिरी तारीख|ಸಲ್ಲಿಸ|ಕೊನೆಯ ದಿನ", re.I)


def is_due(text):
    """They mention work with a deadline."""
    return bool(_DUE.search(unicodedata.normalize("NFC", text or "")))


def never_mind(text):
    """They want Baxi to drop the question it just asked."""
    return bool(_NEVER_MIND.search(unicodedata.normalize("NFC", text or ""))) or (plain(text) and answer(text) in ("no", "later"))


_CALL_ME = re.compile(r"\b(call|ring|phone) me\b|\b(mujhe|muje) (call|phone) kar|मुझे (कॉल|फ़ोन|फोन) कर|(ನನಗೆ|ನಂಗೆ) (ಕಾಲ್|ಕರೆ|ಫೋನ್) ಮಾಡ", re.I)
_MY_PHONE = re.compile(r"\b(call|ring) (me on )?my (phone|mobile|cell)\b|\b(call|ring|phone) me on (the|my) (phone|mobile)\b|\b(mere|mera) (phone|mobile) (par|pe) call|"
                       r"मेरे (फ़ोन|फोन|मोबाइल) (पर|पे) (कॉल|call)|ನನ್ನ (ಫೋನ್|ಮೊಬೈಲ್)[\s\u200c]?ಗೆ (ಕಾಲ್|ಕರೆ|call)", re.I)
_START_NOW = re.compile(r"\b(start|begin|do it) (it |this )?(right )?now\b|\blet.?s (start|begin|go|do it)\b|\bi.?(ll| will) (start|begin)\b|"
                        r"\bshuru (kar|kart)|शुरू कर|ಶುರು ಮಾಡ|ಈಗಲೇ ಮಾಡ", re.I)


_NO_CALLS = re.compile(r"\b(stop|don.?t|do not|never|no more) (call|ring|phon)(ing|e|s)?\b|\b(call|phone) (mat|nahi) kar|(कॉल|फ़ोन|फोन) (मत|नहीं|ना|न) कर|(ಕಾಲ್|ಕರೆ|ಫೋನ್) ಮಾಡ(ಬೇಡ|ಬೇಡಿ)", re.I)
_ALREADY_DONE = re.compile(r"\b(it.?s|its|already) (done|finished|submitted|over)\b|\bi.?(ve| have)? ?(already )?(submitted|finished|completed) (it|that)\b|(हो गया|हो चुका|जमा कर दिया|ಮುಗಿದಿದೆ|ಮುಗಿಸಿದೆ|ಮುಗೀತು)", re.I)


def no_calls(text):
    return bool(_NO_CALLS.search(text))


def already_done(text):
    """In a call: "No, it's done, I submitted it". is_finished() reads any "no" as not finished."""
    return is_finished(text) or bool(_ALREADY_DONE.search(text)) and "?" not in text


def wants_call(text):
    """"Call me about this", but not "remind me to call me back" or a longer request."""
    return not asks_if_it_will_call(text) and bool(_CALL_ME.search(text)) and not no_calls(text) and len(tokens(text)) <= 8 and not has_to(text)


def wants_phone(text):
    """"Call my phone": the real one, not Baxi's own ringing on the page."""
    return bool(_MY_PHONE.search(text)) and not no_calls(text) and len(tokens(text)) <= 12


_PHONE = r"(?:(?:cell|mobile|real|own|actual) )*(?:cell-?phone|phone|mobile|cell|number)\b"
_ON_PHONE = re.compile(r"\b(?:call|ring|phone|dial)(?: me)?(?: back)?(?: on| to| at)? (?:my|the) " + _PHONE + r"|\bgive (?:me )?(?:a|my) (?:\w+ )?(?:call|ring)\b|\breminder call\b|\b(?:call|ring)(?: me)?(?: back)? (?:on|to|at) (?:cell |mobile )?(?:phone|mobile)\b|"
                       r"\b(?:mere|mera) (?:phone|mobile) (?:par|pe) call|मेरे (?:फ़ोन|फोन|मोबाइल) (?:पर|पे)|ನನ್ನ (?:ಫೋನ್|ಮೊಬೈಲ್)", re.I)
_CALL_THEN_PHONE = re.compile(r"\b(?:call|ring) me\b.{1,60}\b(?:on|to|at) (?:my|the) " + _PHONE, re.I)      # "call me in a minute on my cell phone"
_DID_CALL = re.compile(r"^\W*(?:did|have|had) you (?:just |really |already |ever )?(?:call|ring|rung|phone|dial)", re.I)


def by_phone(text):
    """They want their real phone to ring, now or in a while. Not "I have to call my phone company"."""
    text = _plain_letters(text)
    return bool(_ON_PHONE.search(text) or _CALL_THEN_PHONE.search(text)) and not no_calls(text) and not _DID_CALL.search(text) and not re.search(
        r"\bi (?:have|need|want|got) to (?:call|ring|give)\b|\bphone (?:company|shop|bill|store)\b", text, re.I)


_CALLS_ME = re.compile(r"\b(?:call|ring|phone) me\b|\bgive me (?:a|my) (?:\w+ )?(?:call|ring)\b|\b(?:mujhe|muje) (?:call|phone)\b|मुझे (?:कॉल|फ़ोन|फोन|call)|(?:ನನಗೆ|ನಂಗೆ) (?:ಕಾಲ್|ಕರೆ|ಫೋನ್|call)", re.I)
_JUST_HERE = re.compile(r"\b(?:not|dont|no need to)\b.{0,20}\b(?:phone|cell|mobile)\b|\b(?:just|only) (?:tell me |call me )?here\b|\bon the (?:laptop|screen|desk)\b", re.I)
_WHEN_OVER = re.compile(r"\b(?:when|once|after|as soon as)\b.*\b(?:over|up|done|finish\w*|ends?|zero|0+|complete\w*)\b", re.I)


_WHY_NO_CALL = re.compile(r"\bwhy (?:cant|cannot|can not|couldnt|didnt|did not|dont|wont|are|arent)\b.{0,30}\b(?:call|ring|phon)", re.I)
_NOW = re.compile(r"\b(?:right now|now|immediately|at once|abhi)\b|अभी|ಈಗ", re.I)
_NOT_NOW = re.compile(r"\bnot (?:right )?now\b", re.I)
_CALL_WORDS = _words("call calling back me my cell cellphone phone mobile number ring give a again to on at the reminder return make")


def asks_why_no_call(text):
    """"Why can't you call me?": Baxi knows the reason, so it must not guess."""
    return bool(_WHY_NO_CALL.search(_plain_letters(text)))


def right_now(text):
    return bool(_NOW.search(_NOT_NOW.sub(" ", text or "")))


def only_a_call(title):
    """"Call back" or "call my cell phone" is a request to Baxi, never a task."""
    t = tokens(title)
    return bool(t) and any(w in ("call", "calling", "ring") for w in t) and all(w in _CALL_WORDS for w in t)


_PLANS_CALL = re.compile(r"\b(?:schedule|set|arrange|plan|book|make)(?: up)? (?:me )?a (?:\w+ )?call\b(?! with)", re.I)
_WILL_CALL = re.compile(r"\b(?:are you|were you)\b.{0,12}\b(?:going to |gonna )?call(?:ing)? me\b|\bwhen (?:are|will) you\b.{0,20}\bcall", re.I)
_PROMISES = re.compile(r"\bi(?: wi|\W?)ll (?:now |also |definitely )?(?:call|ring|phone) (?:you|your)\b|\bi(?: wi|\W?)ll (?:set|start) (?:a|the|your) timer\b", re.I)
_ABOUT_WHAT = re.compile(r"\b(?:(?:to )?remind(?:ing)? me (?:about |of |that |to )|reminding (?:me )?(?:about |of )?|regarding |about (?!a |an |one |two |\d))(.{3,90}?)(?:[.!?]|$)", re.I)
_YOURS = {"my": "your", "i": "you", "me": "you", "mine": "yours", "am": "are", "im": "you're", "our": "your", "myself": "yourself"}


def plans_call(text):
    """"Schedule a call for me in 20 seconds": their phone, if a length of time is in it. "Schedule a call with Rao" is an event."""
    return bool(_PLANS_CALL.search(_plain_letters(text)))


def asks_if_it_will_call(text):
    """"Are you going to call me now or not?" asks about the plan. It isn't a wish for a call."""
    return bool(_WILL_CALL.search(_plain_letters(text)))


def promises(reply):
    """A friendly reply that promises a call or a timer, though ordinary talk can't start either."""
    return any(_PROMISES.search(s) and not _CANNOT.search(s) for s in re.split(r"[.!?।]", reply or ""))


def reminder_about(text):
    """What a call should remind them of: "about my meetup with Afreen" gives "your meetup with Afreen". Or ""."""
    m = _ABOUT_WHAT.search(text or "")
    if not m or has(m[1], "come back", "time", "it", "that"):
        return ""
    return " ".join(_YOURS.get(w.casefold().replace("'", ""), w) for w in m[1].strip(" ,").split())


def calls_me(text):
    """"Call me in one minute": with a time, and their number known, that means their phone."""
    return bool(_CALLS_ME.search(_plain_letters(text))) and not no_calls(text) and not only_here(text)


def only_here(text):
    """"Not on my phone, just here"."""
    return bool(_JUST_HERE.search(_plain_letters(text)))


def when_over(text):
    """"...when the time is up"."""
    return bool(_WHEN_OVER.search(_plain_letters(text)))


def asks_if_called(text):
    """"Did you call my phone?": Baxi knows, so it must not guess."""
    return bool(_DID_CALL.search(text or ""))


def starts_now(text):
    return bool(_START_NOW.search(text)) and answer(text) not in ("no", "later")


_REST = re.compile(r"\b(?:want|need|going|gonna|let me|ill|i will|id like|have) (?:to |a |an |some |just |really |go |out |and |take |get |have |lie |sit |little |quick |short |long )*"
                   r"(?:stretch|walk|break|rest|nap|relax|breather|sleep|down|movies?|chill|fresh air)\b|\b(?:aaram|araam) kar|(?:आराम|ब्रेक) (?:कर|चाह|ले)|(?:ವಿಶ್ರಾಂತಿ|ಬ್ರೇಕ್) (?:ಬೇಕು|ತಗೋ|ತೆಗೆದು)", re.I)
_ORDER = re.compile(r"(?:^|[.,;!?।]|\b(?:and|but|so|then|also)\b)\W*(?:(?:please|baxi|can you|could you|will you|just|now|okay|ok|yes|no)\W+)*(?:add|remind|put|save|note|book|schedule|cancel|"
                    r"delete|remove|move|change|show|read|tell|start|set|send|write|email|find|call|ask|take my|quiz|open|help|give)\b"
                    r"|जोड़|डाल|याद दिला|बुक|हटा|भेज|लिख|बताओ|दिखाओ|ಸೇರಿಸ|ನೆನಪಿಸ|ಬುಕ್|ತೆಗೆದುಹಾಕ|ಕಳಿಸ|ಬರೆ|ಹೇಳಿ|ತೋರಿಸ", re.I)
_STUDY = re.compile(r"\b(learn|study|revise|practi[sc]e)\b", re.I)
_GOT_WRONG = re.compile(r"\b(?:i was|im|i am) (?:just|only) (?:telling|saying|sharing|talking|kidding|joking)\b|\b(?:didnt|did not|never) (?:ask|tell|say|want|mean)\b|\bnot (?:a|my) task\b|"
                        r"\bnot what i (?:said|meant|asked|wanted)\b|\b(?:got (?:me|it|that) wrong|misunderst\w*|telling me something (?:different|else))\b|\bwhy did you (?:add|save|make|put)\b|"
                        r"मैं तो (?:बस|सिर्फ़|सिर्फ) बता|गलत समझ|नहीं कहा था|ತಪ್ಪಾಗಿ ಅರ್ಥ|ಸುಮ್ಮನೆ ಹೇಳ", re.I)
_STARTS_WORK = re.compile(r"\b(start\w*|begin|ready|go|shuru|chalo)\b|\blets\b|शुरू|शुरु|चलो|तैयार|ಶುರು|ಆರಂಭ|ಸಿದ್ಧ|ರೆಡಿ", re.I)
_LEADING_NO = re.compile(r"^\W*(?:(?:no|nope|nah|not now|nahi|nahin|नहीं|नही|ಬೇಡ|ಇಲ್ಲ)[\s,.!-]+)+", re.I)


def _plain_letters(text):
    return re.sub("['\u2019\u200c\u200d]", "", unicodedata.normalize("NFC", text or ""))


def wants_rest(text):
    """"I just want to stretch out a bit": good for them, and never a task."""
    return bool(_REST.search(_plain_letters(text))) and not _STUDY.search(text) and not is_due(text)


def orders(text):
    """They are asking Baxi to do something, not only telling how they are."""
    return bool(_ORDER.search(_plain_letters(text)))


def only_talking(text):
    """They are tired or want to rest, and asked for nothing. It mustn't become a task, even when some work is mentioned."""
    return (feels_low(text) or wants_rest(text)) and not orders(text) and not is_due(text) and not is_question(text) and not _STUDY.search(text)


def got_wrong(text):
    """"I was just telling you how I felt": Baxi misunderstood."""
    return bool(_GOT_WRONG.search(_plain_letters(text)))


def starts_work(text):
    """They really mean beginning, so a task may be offered."""
    return bool(_STARTS_WORK.search(_plain_letters(text)))


def after_no(text):
    """What follows "No, ..." or None if it doesn't begin like that."""
    text = unicodedata.normalize("NFC", text or "")
    m = _LEADING_NO.match(text)
    return text[m.end():].strip() if m and tokens(text[m.end():]) else None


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


_TAKE_NOTE = re.compile(
    r"(?:(?:hey|hi|ok|okay|so|yeah|yes|and|now|then|just|um|uh|actually|wait|baxi|please|can you|could you|i want to|i want you to|i need to|let me|lets) )*"
    r"(?:(?:take|make|write|start|record) (?:down )?(?:a |another |my )?(?:quick |voice )?notes?|dictate(?: a note| something)?|"
    r"(?:note|write|take) (?:this|it|something) down|(?:note|write|take) down (?:this|it|something)|start dictation|"
    r"(?:(?:ek|mera) )?note (?:likho|lo|likh lo|kar lo|likhiye)|(?:(?:एक|मेरा) )?(?:नोट|note) (?:लिखो|लो|लिख लो|कर लो|लिखिए|लीजिए)|"
    r"(?:(?:ಒಂದು|ನನ್ನ) )?(?:ನೋಟ್|note) (?:ಬರೆ|ಬರೆದುಕೋ|ಬರೆದುಕೊ|ಬರೆದುಕೊಳ್ಳಿ|ಬರೆಯಿರಿ|ಮಾಡು|ಮಾಡಿ|ಮಾಡಿಕೋ|ಮಾಡಿಕೊಳ್ಳಿ))"
    r"(?: (?:please|for me|now|baxi|ok|okay|alright|thanks|na|right))*")


def wants_note(text):
    """"Take a note" and nothing else: what they say next is the note. "Take a note that I slept badly" already has it, so that isn't this."""
    return bool(_TAKE_NOTE.fullmatch(" ".join(tokens(text))))


_DROP_NOTE = re.compile(r"^\W*(?:(?:oh|no|actually|sorry|wait)\W+)*(?:never ?mind|forget (?:it|that|the note)|leave it|drop it|cancel (?:it|that|the note)|rehne do|रहने दो|जाने दो|छोड़ो|ಬಿಡು|ಬೇಡ)"
                        r"\s*[,.!;।-]+\s*(.*)$", re.I | re.S)


def drops_note(text):
    """What follows "Never mind, ..." when they no longer want the note, which may be nothing. None if this is the note itself, like "never mind the rain"."""
    m = _DROP_NOTE.match(unicodedata.normalize("NFC", text or ""))
    return m[1].strip() if m else None


_NOTE_INSIDE = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|so|yeah|yes|and|now|baxi|please|can you|could you|i want you to|um|uh)\W+)*(?:take|make|write) (?:down )?a (?:quick |voice )?note"
                          r"(?:\W+(?:please|okay|ok|that|saying|for me|down))*\s*[.,:;!\u2014-]*\s+(.{6,})$", re.I | re.S)


def note_inside(text):
    """"Take a note. I met Abhishek on Friday." in one breath: the note itself, or ""."""
    m = _NOTE_INSIDE.match(text or "")
    return m[1].strip() if m and len(tokens(m[1])) >= 3 and not wants_note(text) else ""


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


_CLOCK = re.compile(r"(?<![\d:.])([01]?\d|2[0-3]) ?: ?([0-5]\d)(?! ?:|\d|\.\d)(\s*(?:[ap]\.?m\b\.?|min(?:ute)?s?\b))?", re.I)


def clock_aloud(text, lang):
    """For the voice: "18:24" and "18 : 24" become "6:24 PM", or "6:24" in the other languages."""
    def fix(m):
        hour, minute, after = int(m[1]), f"{int(m[2]):02d}", m[3] or ""
        if after.strip().lower().startswith("min"):
            return m[0]                                    # 15:30 minutes is how long, not when
        if 0 < hour < 13:
            return f"{hour}:{minute}{after}"
        return f"{hour % 12 or 12}:{minute}" + (after or (f" {'PM' if hour > 11 else 'AM'}" if lang == EN else ""))
    return _CLOCK.sub(fix, text)


def say_time(when, today, lang, full=False):
    return ("{} at {}" if lang == EN else "{}, {}").format(say_day(when.date(), today, lang, full), say_clock(when, lang))


# ----------------------------------------------------------------- phrases ---
# Hindi and Kannada lines still need a check by a fluent speaker (see docs/STATUS.md).
PHRASES = {
    "new_language": ("Okay, let's talk in {language}.", "ठीक है, अब {language} में बात करते हैं।", "ಸರಿ, ಇನ್ನು {language} ಮಾತಾಡೋಣ."),
    "cant_language": ("I can't speak {language} in practice mode. It needs real Sarvam.", "Practice mode में मैं {language} नहीं बोल सकती। उसके लिए असली Sarvam चाहिए।",
                      "Practice mode ನಲ್ಲಿ ನಾನು {language} ಮಾತಾಡಲಾರೆ. ಅದಕ್ಕೆ ನಿಜವಾದ Sarvam ಬೇಕು."),
    "welcome_morning": ("Good morning, {name}! It's so good to see you. How are you feeling?", "सुप्रभात {name}! आपको देखकर अच्छा लगा। कैसा लग रहा है?", "ಶುಭೋದಯ {name}! ನಿಮ್ಮನ್ನು ನೋಡಿ ಖುಷಿಯಾಯಿತು. ಹೇಗಿದ್ದೀರಿ?"),
    "welcome_day": ("Hello, {name}! It's good to see you. How's your day going?", "नमस्ते {name}! आपको देखकर अच्छा लगा। दिन कैसा जा रहा है?", "ನಮಸ್ಕಾರ {name}! ನಿಮ್ಮನ್ನು ನೋಡಿ ಖುಷಿಯಾಯಿತು. ದಿನ ಹೇಗೆ ಹೋಗುತ್ತಿದೆ?"),
    "welcome_evening": ("Good evening, {name}! I'm glad you're here. How was your day?", "शुभ संध्या {name}! अच्छा लगा कि आप आए। दिन कैसा रहा?", "ಶುಭ ಸಂಜೆ {name}! ನೀವು ಬಂದಿದ್ದು ಖುಷಿ. ದಿನ ಹೇಗಿತ್ತು?"),
    "welcome_late": ("Hello, {name}. It's late. How are you doing?", "नमस्ते {name}। रात काफ़ी हो गई है। आप कैसे हैं?", "ನಮಸ್ಕಾರ {name}. ತಡವಾಗಿದೆ. ಹೇಗಿದ್ದೀರಿ?"),
    "welcome_back": ("Hello, {name}! Welcome back. How are you?", "नमस्ते {name}! फिर से स्वागत है। कैसे हैं?", "ನಮಸ್ಕಾರ {name}! ಮತ್ತೆ ಸ್ವಾಗತ. ಹೇಗಿದ್ದೀರಿ?"),
    "welcome_back2": ("Hey {name}, there you are! How's it going?", "अरे {name}, आ गए! सब कैसा चल रहा है?", "ಹೇ {name}, ಬಂದಿರಾ! ಹೇಗೆ ನಡೆಯುತ್ತಿದೆ?"),
    "welcome_back3": ("Hi {name}, it's nice to see you again. How are you feeling?", "नमस्ते {name}, आपको फिर देखकर अच्छा लगा। कैसा लग रहा है?", "ನಮಸ್ಕಾರ {name}, ಮತ್ತೆ ನೋಡಿ ಖುಷಿಯಾಯಿತು. ಹೇಗನಿಸುತ್ತಿದೆ?"),
    "welcome_soon": ("Welcome back, {name}.", "फिर से स्वागत है, {name}।", "ಮತ್ತೆ ಸ್ವಾಗತ, {name}."),
    "hello": ("Hi {name}!", "नमस्ते {name}!", "ನಮಸ್ಕಾರ {name}!"),
    "offer_email": ("{name}, your email is ready. Want to hear it?",
                    "{name}, आपका ईमेल तैयार है। सुनेंगे?",
                    "{name}, ನಿಮ್ಮ ಇಮೇಲ್ ಸಿದ್ಧವಾಗಿದೆ. ಕೇಳುತ್ತೀರಾ?"),
    "offer_form": ("{name}, I read {title} and listed what it needs. First: {step} Shall we do {minutes} minutes together?",
                   "{name}, मैंने {title} पढ़कर ज़रूरी चीज़ों की सूची बना दी है। पहला काम: {step} साथ में {minutes} मिनट करें?",
                   "{name}, ನಾನು {title} ಓದಿ ಬೇಕಾದ ವಿಷಯಗಳ ಪಟ್ಟಿ ಮಾಡಿದ್ದೇನೆ. ಮೊದಲು: {step} ಒಟ್ಟಿಗೆ {minutes} ನಿಮಿಷ ಮಾಡೋಣವೇ?"),
    "offer_work": ("{name}, no rush, but I've already started {title} for you, so it's easier now. First: {step} Shall we do {minutes} minutes together?",
        "{name}, कोई जल्दी नहीं, पर मैंने {title} की शुरुआत कर दी है, अब आसान है। पहला काम: {step} साथ में {minutes} मिनट करें?",
        "{name}, ಆತುರವಿಲ್ಲ, ಆದರೆ ನಾನು {title} ಶುರು ಮಾಡಿದ್ದೇನೆ, ಈಗ ಸುಲಭ. ಮೊದಲು: {step} ಒಟ್ಟಿಗೆ {minutes} ನಿಮಿಷ ಮಾಡೋಣವೇ?"),
    "offer_next": ("{name}, whenever you're ready, next for {title}: {step} Shall we do {minutes} minutes together?",
        "{name}, जब मन हो, {title} का अगला काम: {step} साथ में {minutes} मिनट करें?",
        "{name}, ನಿಮಗೆ ಸಿದ್ಧವಾದಾಗ, {title} ಮುಂದಿನ ಕೆಲಸ: {step} ಒಟ್ಟಿಗೆ {minutes} ನಿಮಿಷ ಮಾಡೋಣವೇ?"),
    "offer_time": ("{name}, you're free {when}. Shall I book {minutes} minutes for {title}?",
                   "{name}, आप {when} खाली हैं। {title} के लिए {minutes} मिनट बुक कर दूँ?",
                   "{name}, ನೀವು {when} ಬಿಡುವಾಗಿದ್ದೀರಿ. {title} ಗಾಗಿ {minutes} ನಿಮಿಷ ಬುಕ್ ಮಾಡಲೇ?"),
    "offer_slots": ("{name}, I've started {title} for you: a first page and {n} small steps. Shall I book {when}, for {minutes} minutes?",
                    "{name}, मैंने {title} शुरू कर दिया है: पहला पन्ना और {n} छोटे कदम। {when}, {minutes} मिनट के लिए बुक कर दूँ?",
                    "{name}, ನಿಮಗಾಗಿ {title} ಶುರು ಮಾಡಿದ್ದೇನೆ: ಮೊದಲ ಪುಟ ಮತ್ತು {n} ಸಣ್ಣ ಹೆಜ್ಜೆಗಳು. {when}, {minutes} ನಿಮಿಷಕ್ಕೆ ಬುಕ್ ಮಾಡಲೇ?"),
    "offer_slots_steps": ("{name}, I've split {title} into {n} small steps. Shall I book {when}, for {minutes} minutes?",
                          "{name}, मैंने {title} को {n} छोटे कदमों में बाँट दिया है। {when}, {minutes} मिनट के लिए बुक कर दूँ?",
                          "{name}, {title} ಅನ್ನು {n} ಸಣ್ಣ ಹೆಜ್ಜೆಗಳಾಗಿ ಮಾಡಿದ್ದೇನೆ. {when}, {minutes} ನಿಮಿಷಕ್ಕೆ ಬುಕ್ ಮಾಡಲೇ?"),
    "and": ("and", "और", "ಮತ್ತು"),
    "busy_then": ("You already have something then. Which other time suits you?", "उस समय आपका कुछ और है। कौन सा और समय ठीक रहेगा?",
                  "ಆ ಸಮಯಕ್ಕೆ ನಿಮಗೆ ಬೇರೆ ಏನೋ ಇದೆ. ಬೇರೆ ಯಾವ ಸಮಯ ಆಗುತ್ತದೆ?"),
    "saved": ("Got it: {title}. I'm making a start on it now.",
              "समझ गई: {title}। मैं अभी शुरुआत कर रही हूँ।",
              "ಸರಿ: {title}. ನಾನು ಈಗಲೇ ಶುರು ಮಾಡುತ್ತಿದ್ದೇನೆ."),
    # "Got it: email to Rao" can turn into "I have sent Rao an email" when it is translated, so emails have their own words
    "saved_mail": ("Okay. I'm writing a draft of the email for {to} now. I will not send it by myself.",
                   "ठीक है। मैं अभी {to} के लिए ईमेल का मसौदा लिख रही हूँ। मैं इसे अपने आप नहीं भेजूँगी।",
                   "ಸರಿ. {to} ಅವರಿಗೆ ಇಮೇಲ್ ಕರಡನ್ನು ಈಗ ಬರೆಯುತ್ತಿದ್ದೇನೆ. ನಾನಾಗಿಯೇ ಕಳುಹಿಸುವುದಿಲ್ಲ."),
    "saved_mail_due": ("Okay. I'm writing a draft of the email for {to} now. It's due {due}. I will not send it by myself.",
                       "ठीक है। मैं अभी {to} के लिए ईमेल का मसौदा लिख रही हूँ। यह {due} तक है। मैं इसे अपने आप नहीं भेजूँगी।",
                       "ಸರಿ. {to} ಅವರಿಗೆ ಇಮೇಲ್ ಕರಡನ್ನು ಈಗ ಬರೆಯುತ್ತಿದ್ದೇನೆ. ಇದು {due} ಒಳಗೆ. ನಾನಾಗಿಯೇ ಕಳುಹಿಸುವುದಿಲ್ಲ."),
    "saved_due": ("Got it: {title}, due {due}. I'm making a start on it now.",
                  "समझ गई: {title}, {due} तक। मैं अभी शुरुआत कर रही हूँ।",
                  "ಸರಿ: {title}, {due} ಒಳಗೆ. ನಾನು ಈಗಲೇ ಶುರು ಮಾಡುತ್ತಿದ್ದೇನೆ."),
    "date_changed": ("Okay, {title} is now due {due}.", "ठीक है, {title} अब {due} तक है।", "ಸರಿ, {title} ಈಗ {due} ಒಳಗೆ."),
    "year_apply": ("What are you applying for? Say the name or say “skip”.", "आप किस लिए आवेदन कर रहे हैं? नाम बताइए या ‘छोड़ दो’ कहिए।",
                   "ನೀವು ಯಾವುದಕ್ಕೆ ಅರ್ಜಿ ಹಾಕುತ್ತಿದ್ದೀರಿ? ಹೆಸರು ಹೇಳಿ ಅಥವಾ ‘ಬಿಡಿ’ ಎಂದು ಹೇಳಿ."),
    "year_ask": ("What did you keep putting off in {year}? Tell me everything, big or small.", "{year} में आप क्या टालते रहे? सब बताइए, छोटा हो या बड़ा।",
                 "{year} ರಲ್ಲಿ ನೀವು ಏನನ್ನು ಮುಂದೂಡುತ್ತಾ ಬಂದಿರಿ? ಸಣ್ಣದು, ದೊಡ್ಡದು, ಎಲ್ಲಾ ಹೇಳಿ."),
    "year_none": ("Tell me one thing you kept putting off, like an email, a form or a phone call.", "कोई एक काम बताइए जो आप टालते रहे, जैसे ईमेल, फ़ॉर्म या फ़ोन कॉल।",
                  "ನೀವು ಮುಂದೂಡುತ್ತಾ ಬಂದ ಒಂದು ಕೆಲಸ ಹೇಳಿ, ಇಮೇಲ್, ಫಾರ್ಮ್ ಅಥವಾ ಫೋನ್ ಕರೆಯಂತಹದ್ದು."),
    "year_listed": ("Your list: {items}. Let's not carry it into {next}. The easiest one first: {title}.", "आपकी सूची: {items}। इसे {next} में नहीं ले जाएँगे। सबसे आसान पहले: {title}।",
                    "ನಿಮ್ಮ ಪಟ್ಟಿ: {items}. ಇದನ್ನು {next} ಕ್ಕೆ ಒಯ್ಯುವುದು ಬೇಡ. ಸುಲಭವಾದದ್ದು ಮೊದಲು: {title}."),
    "year_wait": ("I'm getting it ready. One moment.", "मैं इसे तैयार कर रही हूँ। एक पल।", "ನಾನು ಸಿದ್ಧ ಮಾಡುತ್ತಿದ್ದೇನೆ. ಒಂದು ಕ್ಷಣ."),
    "year_done": ("{title}: done, and it's not coming into {next}! Still on your list: {left}.", "{title}: हो गया, अब यह {next} में नहीं जाएगा! सूची में बाकी: {left}।",
                  "{title}: ಮುಗಿಯಿತು, ಇದು {next} ಕ್ಕೆ ಬರುವುದಿಲ್ಲ! ಪಟ್ಟಿಯಲ್ಲಿ ಉಳಿದಿದೆ: {left}."),
    "year_all": ("{title}: done, and that was the last one. Nothing on your list is coming into {next}!", "{title}: हो गया, और यही आखिरी था। आपकी सूची का कुछ भी {next} में नहीं जाएगा!",
                 "{title}: ಮುಗಿಯಿತು, ಇದೇ ಕೊನೆಯದು. ನಿಮ್ಮ ಪಟ್ಟಿಯ ಏನೂ {next} ಕ್ಕೆ ಬರುವುದಿಲ್ಲ!"),
    "mail_topic": ("What do you want to say in this email? One sentence is enough, and I'll write the rest.", "इस ईमेल में आप क्या कहना चाहते हैं? एक वाक्य काफ़ी है, बाकी मैं लिख दूँगी।",
                   "ಈ ಇಮೇಲ್‌ನಲ್ಲಿ ಏನು ಹೇಳಬೇಕು? ಒಂದು ವಾಕ್ಯ ಸಾಕು, ಉಳಿದದ್ದನ್ನು ನಾನು ಬರೆಯುತ್ತೇನೆ."),
    "mail_blanks": ("Something is still missing: {items}. Tell me, and I'll fill it in.", "अभी यह बाकी है: {items}। बताइए, मैं भर दूँगी।",
                    "ಇನ್ನೂ ಇದು ಬೇಕು: {items}. ಹೇಳಿ, ನಾನು ತುಂಬುತ್ತೇನೆ."),
    "mail_limit": ("You've used today's {n} emails with web search, so I wrote this one without it. They're back tomorrow.",
                   "आज के वेब खोज वाले {n} ईमेल पूरे हो गए, इसलिए यह मैंने बिना खोज के लिखा है। कल फिर मिलेंगे।",
                   "ಇಂದಿನ ವೆಬ್ ಹುಡುಕಾಟದ {n} ಇಮೇಲ್‌ಗಳು ಮುಗಿದಿವೆ, ಹಾಗಾಗಿ ಇದನ್ನು ಹುಡುಕದೆ ಬರೆದಿದ್ದೇನೆ. ನಾಳೆ ಮತ್ತೆ ಸಿಗುತ್ತವೆ."),
    "review_unsure": ("Please check this one well. Some of it may be something you never told me.", "इसे ध्यान से देखिए। इसमें शायद कुछ ऐसा है जो आपने मुझे नहीं बताया।",
                      "ಇದನ್ನು ಸರಿಯಾಗಿ ನೋಡಿ. ನೀವು ಹೇಳದ ವಿಷಯ ಇದರಲ್ಲಿ ಇರಬಹುದು."),
    "mail_same": ("I found nothing to change there. Tell me what to add or take out.", "मुझे इसमें बदलने लायक कुछ नहीं मिला। बताइए, क्या जोड़ूँ या हटाऊँ।",
                  "ಇದರಲ್ಲಿ ಬದಲಿಸಲು ಏನೂ ಸಿಗಲಿಲ್ಲ. ಏನು ಸೇರಿಸಬೇಕು ಅಥವಾ ತೆಗೆಯಬೇಕು ಹೇಳಿ."),
    "review": ("Do you want to change anything, or shall I send it?",
               "कुछ बदलना है, या भेज दूँ?", "ಏನಾದರೂ ಬದಲಿಸಬೇಕೇ, ಅಥವಾ ಕಳುಹಿಸಲೇ?"),
    "review_own": ("Do you want to change anything, or is it ready?", "कुछ बदलना है, या यह ठीक है?", "ಏನಾದರೂ ಬದಲಿಸಬೇಕೇ, ಅಥವಾ ಇದು ಸರಿಯಾಗಿದೆಯೇ?"),
    "mail_ready": ("It's ready. I can't send emails from here, so copy it or open it in your email app, and send it yourself.",
                   "ईमेल तैयार है। मैं यहाँ से भेज नहीं सकती, इसलिए इसे कॉपी कीजिए या अपने ईमेल ऐप में खोलकर खुद भेजिए।",
                   "ಇಮೇಲ್ ಸಿದ್ಧವಾಗಿದೆ. ನಾನು ಇಲ್ಲಿಂದ ಕಳುಹಿಸಲು ಆಗುವುದಿಲ್ಲ, ಹಾಗಾಗಿ ಕಾಪಿ ಮಾಡಿ ಅಥವಾ ನಿಮ್ಮ ಇಮೇಲ್ ಆ್ಯಪ್‌ನಲ್ಲಿ ತೆರೆದು ನೀವೇ ಕಳುಹಿಸಿ."),
    "ask_send": ("Send this email to {to}?", "यह ईमेल {to} को भेजूँ?", "ಈ ಇಮೇಲ್ {to} ಅವರಿಗೆ ಕಳುಹಿಸಲೇ?"),
    "say_yes_no": ("Please say yes or no.", "कृपया हाँ या नहीं कहिए।", "ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಬೇಡ ಎಂದು ಹೇಳಿ."),
    "need_address": ("I don't have an email address for {to}. Please type it on the laptop page.",
                     "मेरे पास {to} का ईमेल पता नहीं है। कृपया लैपटॉप पेज पर लिखिए।",
                     "ನನ್ನ ಬಳಿ {to} ಅವರ ಇಮೇಲ್ ವಿಳಾಸವಿಲ್ಲ. ದಯವಿಟ್ಟು ಲ್ಯಾಪ್‌ಟಾಪ್ ಪುಟದಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ."),
    "sent": ("Sent. That's one less thing to carry!", "भेज दिया। एक काम कम हुआ!", "ಕಳುಹಿಸಿದೆ. ಒಂದು ಕೆಲಸ ಮುಗಿಯಿತು!"),
    "practice_sent": ("This is practice mode, so I saved the email and did not send it.",
                      "यह अभ्यास मोड है, इसलिए मैंने ईमेल सेव किया है, भेजा नहीं।",
                      "ಇದು ಅಭ್ಯಾಸ ಮೋಡ್, ಆದ್ದರಿಂದ ಇಮೇಲ್ ಉಳಿಸಿದ್ದೇನೆ, ಕಳುಹಿಸಿಲ್ಲ."),
    "send_failed": ("I couldn't send it. Nothing went out, and your email is still saved.",
                    "मैं भेज नहीं पाई। कुछ नहीं गया, और आपका ईमेल सेव है।",
                    "ಕಳುಹಿಸಲು ಆಗಲಿಲ್ಲ. ಏನೂ ಹೋಗಿಲ್ಲ, ನಿಮ್ಮ ಇಮೇಲ್ ಉಳಿದಿದೆ."),
    "send_unknown": ("The connection dropped, so I'm not sure it was sent. Please check your Sent folder.",
                     "कनेक्शन टूट गया, इसलिए पक्का नहीं कि ईमेल गया या नहीं। कृपया Sent फ़ोल्डर देखिए।",
                     "ಸಂಪರ್ಕ ಕಡಿತವಾಯಿತು, ಕಳುಹಿಸಿತೇ ಎಂದು ಖಚಿತವಿಲ್ಲ. ದಯವಿಟ್ಟು Sent ಫೋಲ್ಡರ್ ನೋಡಿ."),
    "not_sent": ("Okay, I haven't sent it. It's saved.", "ठीक है, मैंने नहीं भेजा। सेव है।", "ಸರಿ, ಕಳುಹಿಸಿಲ್ಲ. ಉಳಿಸಿದ್ದೇನೆ."),
    "booked": ("Booked: {title}, {when}.", "बुक हो गया: {title}, {when}।", "ಬುಕ್ ಆಯಿತು: {title}, {when}."),
    "not_booked": ("I couldn't add it to your calendar. Please check your calendar before trying again.",
                   "मैं इसे कैलेंडर में नहीं जोड़ पाई। दोबारा कोशिश से पहले कैलेंडर देखिए।",
                   "ಕ್ಯಾಲೆಂಡರ್‌ಗೆ ಸೇರಿಸಲು ಆಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸುವ ಮೊದಲು ಕ್ಯಾಲೆಂಡರ್ ನೋಡಿ."),
    "sense_ask": ("{why} How about this instead? {better} Shall I plan that?", "{why} इसकी जगह यह कैसा रहेगा? {better} यही प्लान करूँ?",
                  "{why} ಇದರ ಬದಲು ಹೀಗೆ ಮಾಡೋಣವೇ? {better} ಇದನ್ನೇ ಪ್ಲಾನ್ ಮಾಡಲೇ?"),
    "sense_no": ("Okay, I haven't planned anything. Tell me if you'd like to try it another way.", "ठीक है, मैंने कुछ प्लान नहीं किया। किसी और तरह से करना हो तो बताइए।",
                 "ಸರಿ, ನಾನು ಏನನ್ನೂ ಪ್ಲಾನ್ ಮಾಡಿಲ್ಲ. ಬೇರೆ ರೀತಿ ಮಾಡಬೇಕಿದ್ದರೆ ಹೇಳಿ."),
    "sense_unsafe": ("I won't plan that one, because it could hurt you. A doctor can tell you what is right for you.", "यह मैं प्लान नहीं करूँगी, इससे आपको नुकसान हो सकता है। आपके लिए क्या सही है, यह डॉक्टर बता सकते हैं।",
                     "ಇದನ್ನು ನಾನು ಪ್ಲಾನ್ ಮಾಡುವುದಿಲ್ಲ, ಇದರಿಂದ ನಿಮಗೆ ತೊಂದರೆ ಆಗಬಹುದು. ನಿಮಗೆ ಯಾವುದು ಸರಿ ಎಂದು ವೈದ್ಯರು ಹೇಳಬಹುದು."),
    "later_ok": ("Okay, I'll bring it up later.", "ठीक है, बाद में याद दिलाऊँगी।", "ಸರಿ, ಆಮೇಲೆ ಕೇಳುತ್ತೇನೆ."),
    "tomorrow_ok": ("Okay, I'll bring it up tomorrow.", "ठीक है, कल पूछूँगी।", "ಸರಿ, ನಾಳೆ ಕೇಳುತ್ತೇನೆ."),
    "why": ("No problem. What's stopping you with {title}? Is it too big, confusing, are you tired, or did you forget?",
            "कोई बात नहीं। {title} में क्या रोक रहा है? बहुत बड़ा है, समझ नहीं आ रहा, थके हैं, या भूल गए?",
            "ಪರವಾಗಿಲ್ಲ. {title} ಮಾಡಲು ಏನು ತಡೆಯುತ್ತಿದೆ? ತುಂಬಾ ದೊಡ್ಡದೇ, ಗೊಂದಲವೇ, ಸುಸ್ತಾಗಿದೆಯೇ, ಅಥವಾ ಮರೆತಿರಾ?"),
    "call_hi": ("Hi {name}, it's Baxi. {title} is still waiting. What's making it hard to start?",
                "नमस्ते {name}, मैं बैक्सी। {title} अभी बाकी है। शुरू करने में क्या मुश्किल आ रही है?",
                "ಹಾಯ್ {name}, ನಾನು ಬ್ಯಾಕ್ಸಿ. {title} ಇನ್ನೂ ಬಾಕಿ ಇದೆ. ಶುರು ಮಾಡಲು ಏನು ಕಷ್ಟ ಆಗ್ತಿದೆ?"),
    "phone_hi": ("Hi {name}, it's Baxi. {day} Shall we head back to the screen and start with {title}?",
                 "नमस्ते {name}, मैं बैक्सी। {day} चलिए, screen पर वापस चलते हैं और {title} से शुरू करते हैं?",
                 "ಹಾಯ್ {name}, ನಾನು ಬ್ಯಾಕ್ಸಿ. {day} ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗಿ {title} ಶುರು ಮಾಡೋಣವೇ?"),
    "phone_hi_free": ("Hi {name}, it's Baxi. {day} Shall we head back to the screen and plan something?",
                      "नमस्ते {name}, मैं बैक्सी। {day} चलिए, screen पर वापस चलकर कुछ plan करते हैं?",
                      "ಹಾಯ್ {name}, ನಾನು ಬ್ಯಾಕ್ಸಿ. {day} ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗಿ ಏನಾದರೂ ಯೋಜಿಸೋಣವೇ?"),
    "phone_day": ("Here's your day: {items}.", "आज ये है: {items}।", "ಇಂದು ಇವು ಇವೆ: {items}."),
    "phone_day_free": ("You have nothing planned for today.", "आज कुछ तय नहीं है।", "ಇಂದು ಏನೂ ನಿಗದಿಯಾಗಿಲ್ಲ."),
    "phoning": ("Okay, I'm calling your cell phone.", "ठीक है, आपके phone पर call कर रही हूँ।", "ಸರಿ, ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ."),
    "phone_back": ("It was good talking to you, {name}. Okay, back to work!", "आपसे बात करके अच्छा लगा, {name}। चलिए, अब काम पर वापस!",
                   "ನಿಮ್ಮ ಜೊತೆ ಮಾತಾಡಿ ಖುಷಿಯಾಯ್ತು, {name}. ಸರಿ, ಈಗ ಕೆಲಸಕ್ಕೆ ಹಿಂತಿರುಗೋಣ!"),
    "phone_back_free": ("What shall we start with?", "किससे शुरू करें?", "ಯಾವುದರಿಂದ ಶುರು ಮಾಡೋಣ?"),
    "phone_missed": ("You didn't pick up, {name}. I'm here when you're ready.", "आपने phone नहीं उठाया, {name}। जब मन हो, मैं यहीं हूँ।",
                     "ನೀವು ಫೋನ್ ತೆಗೆಯಲಿಲ್ಲ, {name}. ನೀವು ಸಿದ್ಧವಾದಾಗ ನಾನು ಇಲ್ಲೇ ಇರುತ್ತೇನೆ."),
    "no_phone": ("I can't call your phone right now.", "अभी आपके phone पर call नहीं कर सकती।", "ಈಗ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡಲು ಆಗುತ್ತಿಲ್ಲ."),
    "phone_busy": ("I can't call your phone right now.", "अभी आपके phone पर call नहीं कर सकती।", "ಈಗ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡಲು ಆಗುತ್ತಿಲ್ಲ."),
    "phone_no_number": ("I can't call, because I don't have your phone number. Please add it to my settings on the Pi, starting with plus 91.",
                        "call नहीं कर सकती, मेरे पास आपका phone number नहीं है। Pi की settings में +91 के साथ जोड़ दीजिए।",
                        "ಕರೆ ಮಾಡಲು ಆಗುತ್ತಿಲ್ಲ, ನಿಮ್ಮ ಫೋನ್ ನಂಬರ್ ನನ್ನ ಬಳಿ ಇಲ್ಲ. Pi settings ನಲ್ಲಿ +91 ಜೊತೆ ಸೇರಿಸಿ."),
    "phone_stopped": ("You asked Baxi to stop calling today.", "आपने आज call न करने को कहा था।", "ಇವತ್ತು ಕರೆ ಮಾಡಬೇಡ ಎಂದು ನೀವು ಹೇಳಿದ್ದಿರಿ."),
    "phone_max": ("Baxi has called your phone {n} times today. That's the most it will.", "आज {n} बार call कर चुकी हूँ। इससे ज़्यादा नहीं करूँगी।",
                  "ಇವತ್ತು {n} ಬಾರಿ ಕರೆ ಮಾಡಿದ್ದೇನೆ. ಇದಕ್ಕಿಂತ ಹೆಚ್ಚು ಮಾಡಲ್ಲ."),
    "phone_soon": ("I called you a moment ago. Try again in two minutes.", "अभी-अभी call किया था। दो मिनट बाद फिर कहिए।", "ಈಗಷ್ಟೇ ಕರೆ ಮಾಡಿದ್ದೆ. ಎರಡು ನಿಮಿಷ ಬಿಟ್ಟು ಹೇಳಿ."),
    "phone_chat_limit": ("A call could cost ₹{cost}, which is more than what's left of this chat's ₹{limit} limit. Press New chat and ask again.",
                         "एक call में ₹{cost} तक लग सकते हैं, जो इस बातचीत की ₹{limit} की सीमा से ज़्यादा है। New chat दबाकर फिर कहिए।",
                         "ಒಂದು ಕರೆಗೆ ₹{cost} ವರೆಗೆ ಆಗಬಹುದು, ಅದು ಈ ಮಾತುಕತೆಯ ₹{limit} ಮಿತಿಗಿಂತ ಹೆಚ್ಚು. New chat ಒತ್ತಿ ಮತ್ತೆ ಹೇಳಿ."),
    "phone_day_limit": ("A call could cost ₹{cost}, which is more than what's left of today's ₹{limit} limit.",
                        "एक call में ₹{cost} तक लग सकते हैं, जो आज की ₹{limit} की सीमा से ज़्यादा है।", "ಒಂದು ಕರೆಗೆ ₹{cost} ವರೆಗೆ ಆಗಬಹುದು, ಅದು ಇಂದಿನ ₹{limit} ಮಿತಿಗಿಂತ ಹೆಚ್ಚು."),
    "timer_phone": ("{length}, starting now. I'll ring your cell phone when it's over.", "{length}, अभी से। समय पूरा होते ही आपके phone पर call करूँगी।",
                    "{length}, ಈಗಿನಿಂದ. ಸಮಯ ಮುಗಿದಾಗ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ."),
    "phone_timer_hi": ("Hi {name}, it's Baxi. Time's up! That was {length}, as you asked. Let's head back to the screen!", "नमस्ते {name}, मैं बैक्सी। आपके {length} पूरे हो गए। चलिए, screen पर वापस चलते हैं!",
                       "ಹಾಯ್ {name}, ನಾನು ಬ್ಯಾಕ್ಸಿ. ನೀವು ಹೇಳಿದ {length} ಮುಗಿಯಿತು. ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗೋಣ!"),
    "phone_about_hi": ("Hi {name}, it's Baxi. You asked me to remind you about {about}. Let's head back to the screen when you're ready!",
                       "नमस्ते {name}, मैं बैक्सी। आपने याद दिलाने को कहा था: {about}। जब तैयार हों, screen पर वापस चलते हैं!",
                       "ಹಾಯ್ {name}, ನಾನು ಬ್ಯಾಕ್ಸಿ. ನೆನಪಿಸಲು ಹೇಳಿದ್ದಿರಿ: {about}. ಸಿದ್ಧವಾದಾಗ ಸ್ಕ್ರೀನ್‌ಗೆ ಹಿಂತಿರುಗೋಣ!"),
    "call_off": ("Okay, I won't call you.", "ठीक है, call नहीं करूँगी।", "ಸರಿ, ಕರೆ ಮಾಡಲ್ಲ."),
    "call_planned": ("Yes, I'll ring your phone in {length}.", "हाँ, {length} में आपके phone पर call करूँगी।", "ಹೌದು, {length} ನಲ್ಲಿ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ."),
    "call_not_planned": ("No, there's no call planned.", "नहीं, अभी कोई call तय नहीं है।", "ಇಲ್ಲ, ಯಾವ ಕರೆಯೂ ನಿಗದಿಯಾಗಿಲ್ಲ."),
    "phone_can": ("I can call you. Just say: call my cell phone in one minute.", "मैं call कर सकती हूँ। बस कहिए: एक मिनट में मेरे phone पर call करो।",
                  "ನಾನು ಕರೆ ಮಾಡಬಲ್ಲೆ. ಒಂದು ನಿಮಿಷದಲ್ಲಿ ನನ್ನ ಫೋನ್‌ಗೆ call ಮಾಡು ಎಂದು ಹೇಳಿ."),
    "phone_did": ("Yes, I rang your phone a little while ago.", "हाँ, थोड़ी देर पहले आपके phone पर call किया था।", "ಹೌದು, ಸ್ವಲ್ಪ ಹೊತ್ತಿನ ಹಿಂದೆ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡಿದ್ದೆ."),
    "phone_didnt": ("No, I haven't rung your phone.", "नहीं, मैंने आपके phone पर call नहीं किया।", "ಇಲ್ಲ, ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡಿಲ್ಲ."),
    "ringing": ("I'm calling you about {title}.", "{title} के लिए आपको call कर रही हूँ।", "{title} ಬಗ್ಗೆ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ."),
    "no_calls": ("Okay, no more calls today. {title} stays on your list.", "ठीक है, आज और call नहीं करूँगी। {title} लिस्ट में रहेगा।",
                 "ಸರಿ, ಇವತ್ತು ಇನ್ನು ಕರೆ ಮಾಡಲ್ಲ. {title} ಪಟ್ಟಿಯಲ್ಲಿ ಇರುತ್ತದೆ."),
    "call_over": ("Thanks for talking. I'll bring up {title} again later.", "बात करने के लिए धन्यवाद। {title} की याद बाद में दिलाऊँगी।",
                  "ಮಾತಾಡಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದ. {title} ಬಗ್ಗೆ ಆಮೇಲೆ ನೆನಪಿಸುತ್ತೇನೆ."),
    "why_again": ("Is it too big, confusing, are you tired, or did you forget?",
                  "बहुत बड़ा है, समझ नहीं आ रहा, थके हैं, या भूल गए?",
                  "ತುಂಬಾ ದೊಡ್ಡದೇ, ಗೊಂದಲವೇ, ಸುಸ್ತಾಗಿದೆಯೇ, ಅಥವಾ ಮರೆತಿರಾ?"),
    "help_too_big": ("Then let's make it smaller. {step} Just {minutes} minutes?",
                     "तो इसे छोटा करते हैं। {step} बस {minutes} मिनट?",
                     "ಹಾಗಾದರೆ ಚಿಕ್ಕದು ಮಾಡೋಣ. {step} ಕೇವಲ {minutes} ನಿಮಿಷ?"),
    "help_confusing": ("Let me make it clearer. {tip} Try this first: {step} Just {minutes} minutes?",
                       "आसान करके बताती हूँ। {tip} पहले यह करते हैं: {step} बस {minutes} मिनट?",
                       "ಸರಳವಾಗಿ ಹೇಳುತ್ತೇನೆ. {tip} ಮೊದಲು ಇದು: {step} ಕೇವಲ {minutes} ನಿಮಿಷ?"),
    "help_tired": ("That's okay. Just {minutes} easy minutes: {step} Or say break, or tomorrow.",
                   "कोई बात नहीं। बस {minutes} आसान मिनट: {step} या ब्रेक कहिए, या कल।",
                   "ಪರವಾಗಿಲ್ಲ. ಕೇವಲ {minutes} ಸುಲಭ ನಿಮಿಷ: {step} ಅಥವಾ ಬ್ರೇಕ್ ಅಥವಾ ನಾಳೆ ಎನ್ನಿ."),
    "help_forgot": ("It happens! Let's start now: {step} Just {minutes} minutes?",
                    "ऐसा होता है! अभी शुरू करें: {step} बस {minutes} मिनट?",
                    "ಆಗುತ್ತದೆ! ಈಗಲೇ ಶುರು ಮಾಡೋಣ: {step} ಕೇವಲ {minutes} ನಿಮಿಷ?"),
    "session": ("Great. {minutes} minutes: {step} I'm right here with you.",
                "बढ़िया। {minutes} मिनट: {step} मैं यहीं हूँ।",
                "ಚೆನ್ನಾಗಿದೆ. {minutes} ನಿಮಿಷ: {step} ನಾನು ಇಲ್ಲೇ ಇದ್ದೇನೆ."),
    "time_up": ("Time's up. Did you finish this step?", "समय पूरा हुआ। क्या यह काम हो गया?", "ಸಮಯ ಮುಗಿಯಿತು. ಈ ಕೆಲಸ ಆಯಿತೇ?"),
    "step_done": ("Well done! {done} of {total} done.", "शाबाश! {total} में से {done} हो गए।", "ಶಭಾಷ್! {total} ರಲ್ಲಿ {done} ಆಯಿತು."),
    "task_done": ("You finished {title}! Well done.", "आपने {title} पूरा कर लिया! शाबाश।", "ನೀವು {title} ಮುಗಿಸಿದಿರಿ! ಶಭಾಷ್."),
    "more": ("That's fine, you started. {minutes} more minutes?",
             "कोई बात नहीं, शुरुआत हो गई। {minutes} मिनट और?",
             "ಪರವಾಗಿಲ್ಲ, ಶುರು ಮಾಡಿದಿರಿ. ಇನ್ನೂ {minutes} ನಿಮಿಷ?"),
    "timer_on": ("{length}, starting now. I'll tell you here when it's over.", "{length}, अभी से। समय पूरा होते ही मैं यहीं से बुलाऊँगी।",
                 "{length}, ಈಗಿನಿಂದ. ಸಮಯ ಮುಗಿದಾಗ ಇಲ್ಲಿಂದಲೇ ಹೇಳುತ್ತೇನೆ."),
    "timer_rest": ("Yes, go! You've earned it. {length}, starting now. I'll call out from here when it's over.", "हाँ, ज़रूर जाइए! {length}, अभी से। समय पूरा होते ही मैं यहीं से बुलाऊँगी।",
                   "ಖಂಡಿತ, ಹೋಗಿ ಬನ್ನಿ! {length}, ಈಗಿನಿಂದ. ಸಮಯ ಮುಗಿದಾಗ ಇಲ್ಲಿಂದಲೇ ಕರೆಯುತ್ತೇನೆ."),
    "timer_more": ("Okay, {length} left now.", "ठीक है, अब {length} बाकी हैं।", "ಸರಿ, ಈಗ {length} ಬಾಕಿ."),
    "timer_left": ("{length} left.", "{length} बाकी हैं।", "{length} ಬಾಕಿ."),
    "timer_none": ("No timer is running right now.", "अभी कोई टाइमर नहीं चल रहा।", "ಈಗ ಯಾವ ಟೈಮರ್ ಕೂಡ ಓಡುತ್ತಿಲ್ಲ."),
    "timer_ask": ("Sure. For how many minutes?", "ज़रूर। कितने मिनट के लिए?", "ಸರಿ. ಎಷ್ಟು ನಿಮಿಷ?"),
    "timer_ask_again": ("Sorry, I mean: how long should I wait? You can say 30 seconds, or 2 minutes.", "माफ़ कीजिए, मतलब कितनी देर बाद? जैसे 30 सेकंड, या 2 मिनट।",
                        "ಕ್ಷಮಿಸಿ, ಎಷ್ಟು ಹೊತ್ತು ಕಾಯಲಿ? 30 ಸೆಕೆಂಡ್ ಅಥವಾ 2 ನಿಮಿಷ ಎಂದು ಹೇಳಿ."),
    "timer_to_phone": ("Okay, I'll ring your cell phone when it's over. {length} left.", "ठीक है, समय पूरा होने पर आपके phone पर call करूँगी। {length} बाकी हैं।",
                       "ಸರಿ, ಸಮಯ ಮುಗಿದಾಗ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ. {length} ಬಾಕಿ."),
    "timer_to_here": ("Okay, I'll tell you here, not on your phone. {length} left.", "ठीक है, phone पर नहीं, यहीं बताऊँगी। {length} बाकी हैं।",
                      "ಸರಿ, ಫೋನ್‌ನಲ್ಲಿ ಅಲ್ಲ, ಇಲ್ಲೇ ಹೇಳುತ್ತೇನೆ. {length} ಬಾಕಿ."),
    "timer_up": ("{name}, time's up! That was {length}.", "{name}, समय पूरा हुआ! {length} हो गए।", "{name}, ಸಮಯ ಮುಗಿಯಿತು! {length} ಆಯ್ತು."),
    "misheard": ("I'm sorry, I got you wrong. Shall I take {title} off your list?", "माफ़ कीजिए, मैंने गलत समझा। क्या मैं {title} को सूची से हटा दूँ?",
                 "ಕ್ಷಮಿಸಿ, ನಾನು ತಪ್ಪಾಗಿ ಅರ್ಥಮಾಡಿಕೊಂಡೆ. {title} ಅನ್ನು ಪಟ್ಟಿಯಿಂದ ತೆಗೆಯಲೇ?"),
    "stopped": ("Okay, I stopped the timer.", "ठीक है, टाइमर रोक दिया।", "ಸರಿ, ಟೈಮರ್ ನಿಲ್ಲಿಸಿದೆ."),
    "who": ("I can't tell who's talking. Please look at the laptop camera and say it again.",
            "मैं पहचान नहीं पाई। कृपया लैपटॉप कैमरे की ओर देखकर फिर कहिए।",
            "ಯಾರು ಮಾತನಾಡುತ್ತಿದ್ದಾರೆ ಗೊತ್ತಾಗುತ್ತಿಲ್ಲ. ಲ್ಯಾಪ್‌ಟಾಪ್ ಕ್ಯಾಮೆರಾ ನೋಡಿ ಮತ್ತೆ ಹೇಳಿ."),
    "company": ("Someone else is here, so I'll keep your tasks private for now.",
                "यहाँ कोई और भी है, इसलिए आपके काम अभी निजी रखूँगी।",
                "ಇಲ್ಲಿ ಬೇರೆಯವರಿದ್ದಾರೆ, ನಿಮ್ಮ ಕೆಲಸಗಳನ್ನು ಈಗ ಖಾಸಗಿಯಾಗಿ ಇಡುತ್ತೇನೆ."),
    "notice_wait": ("Thanks. I'm reading it now.", "धन्यवाद। मैं इसे पढ़ रही हूँ।", "ಧನ್ಯವಾದ. ಈಗ ಓದುತ್ತಿದ್ದೇನೆ."),
    "notice_date": ("{summary} The date I read is {due}. Is that right?",
                    "{summary} मुझे यह तारीख मिली: {due}। क्या यह सही है?",
                    "{summary} ನನಗೆ ಸಿಕ್ಕ ದಿನಾಂಕ {due}. ಇದು ಸರಿಯೇ?"),
    "notice_no_date": ("{summary} I couldn't find a clear date. When is it due?",
                       "{summary} मुझे साफ़ तारीख नहीं मिली। यह कब तक करना है?",
                       "{summary} ಸ್ಪಷ್ಟ ದಿನಾಂಕ ಸಿಗಲಿಲ್ಲ. ಯಾವಾಗ ಮುಗಿಸಬೇಕು?"),
    "notice_failed": ("I couldn't read that. Please try a clearer, closer photo.",
                      "मैं इसे पढ़ नहीं पाई। कृपया पास से साफ़ फ़ोटो लीजिए।",
                      "ಓದಲು ಆಗಲಿಲ್ಲ. ಹತ್ತಿರದಿಂದ ಸ್ಪಷ್ಟ ಫೋಟೋ ತೆಗೆಯಿರಿ."),
    "which_date": ("What's the right date?", "सही तारीख क्या है?", "ಸರಿಯಾದ ದಿನಾಂಕ ಯಾವುದು?"),
    "tasks": ("You have {n} open. Next is {title}.", "आपके {n} काम बाकी हैं। अगला है {title}।", "ನಿಮಗೆ {n} ಕೆಲಸ ಬಾಕಿ. ಮುಂದಿನದು {title}."),
    "no_tasks": ("You have nothing waiting. Nice!", "आपका कोई काम बाकी नहीं है। बढ़िया!", "ನಿಮಗೆ ಯಾವ ಕೆಲಸವೂ ಬಾಕಿ ಇಲ್ಲ. ಚೆನ್ನಾಗಿದೆ!"),
    "preparing": ("I'm still getting it ready.", "मैं अभी तैयार कर रही हूँ।", "ಇನ್ನೂ ಸಿದ್ಧಪಡಿಸುತ್ತಿದ್ದೇನೆ."),
    "not_heard": ("Sorry, I didn't catch that.", "माफ़ कीजिए, मैं सुन नहीं पाई।", "ಕ್ಷಮಿಸಿ, ನನಗೆ ಕೇಳಿಸಲಿಲ್ಲ."),
    "day_plan": ("Whenever you're ready, {name}, here's what's on today: {items}. No rush.",
        "{name}, जब मन हो, आज ये है: {items}। कोई जल्दी नहीं।",
        "{name}, ನಿಮಗೆ ಸಿದ್ಧವಾದಾಗ, ಇಂದು ಇವು ಇವೆ: {items}. ಆತುರವಿಲ್ಲ."),
    "due_item": ("{title}, due", "{title}, देना है", "{title}, ಕೊಡಬೇಕು"),
    "day_due": ("{title} is due today. I'm here to start it with you whenever you like.",
        "{title} आज देना है। जब कहें, साथ में शुरू करेंगे।",
        "{title} ಇಂದು ಕೊಡಬೇಕು. ನೀವು ಹೇಳಿದಾಗ ಒಟ್ಟಿಗೆ ಶುರು ಮಾಡೋಣ."),
    "day_busy": ("It's a full day, so we'll take it one small thing at a time.",
        "आज काफ़ी कुछ है, तो आराम से एक-एक करके करेंगे।",
        "ಇಂದು ತುಂಬಾ ಇದೆ, ನಿಧಾನವಾಗಿ ಒಂದೊಂದಾಗಿ ಮಾಡೋಣ."),
    "listed": ("Got it. On your list: {items}.", "ठीक है। सूची में डाल दिया: {items}।", "ಸರಿ. ಪಟ್ಟಿಗೆ ಸೇರಿಸಿದೆ: {items}."),
    "ask_events": ("Shall I put {items} on your calendar?", "{items} कैलेंडर में डाल दूँ?", "{items} ಕ್ಯಾಲೆಂಡರ್‌ಗೆ ಸೇರಿಸಲೇ?"),
    "events_added": ("Done. I've added {items}.", "हो गया। {items} जोड़ दिया।", "ಆಯಿತು. {items} ಸೇರಿಸಿದೆ."),
    "ticked": ("Nice, {title} is done. {left} left today.", "बढ़िया, {title} हो गया। आज {left} बाकी हैं।",
               "ಚೆನ್ನಾಗಿದೆ, {title} ಮುಗಿಯಿತು. ಇಂದು {left} ಬಾಕಿ."),
    "all_done": ("{title} is done, and that's everything for today. Well done!", "{title} हो गया, और आज का सब काम पूरा। शाबाश!",
                 "{title} ಮುಗಿಯಿತು, ಇಂದಿನ ಎಲ್ಲಾ ಕೆಲಸ ಆಯಿತು. ಶಭಾಷ್!"),
    "which_done": ("Which one did you finish?", "कौन सा काम पूरा हुआ?", "ಯಾವ ಕೆಲಸ ಮುಗಿಯಿತು?"),
    "offer_todo": ("{name}, if you feel like it, we could do this together: {title}. Would you like to?",
        "{name}, अगर मन हो, तो साथ में ये करें: {title}। करना चाहेंगे?",
        "{name}, ಮನಸ್ಸಿದ್ದರೆ ಇದನ್ನು ಒಟ್ಟಿಗೆ ಮಾಡಬಹುದು: {title}. ಮಾಡೋಣವೇ?"),
    "drift": ("Still on {title}? Come back when you're ready, or say you need a break.",
              "अभी भी {title} पर हैं? जब तैयार हों लौट आइए, या कहिए कि आराम चाहिए।",
              "ಇನ್ನೂ {title} ಮಾಡುತ್ತಿದ್ದೀರಾ? ಸಿದ್ಧವಾದಾಗ ಬನ್ನಿ, ಅಥವಾ ವಿರಾಮ ಬೇಕು ಎಂದು ಹೇಳಿ."),
    "back": ("Welcome back. I paused the timer: {minutes} minutes left.", "फिर से स्वागत है। मैंने टाइमर रोक दिया था: {minutes} मिनट बाकी।",
             "ಮತ್ತೆ ಸ್ವಾಗತ. ಟೈಮರ್ ನಿಲ್ಲಿಸಿದ್ದೆ: {minutes} ನಿಮಿಷ ಬಾಕಿ."),
    "recap": ("You finished {done} of {n} things today. The rest can wait for tomorrow.", "आज आपने {n} में से {done} काम पूरे किए। बाकी कल देखेंगे।",
              "ಇಂದು {n} ರಲ್ಲಿ {done} ಕೆಲಸ ಮುಗಿಸಿದ್ದೀರಿ. ಉಳಿದದ್ದು ನಾಳೆ ನೋಡೋಣ."),
    "reopened": ("Okay, {title} is back on your list.", "ठीक है, {title} फिर से सूची में है।", "ಸರಿ, {title} ಮತ್ತೆ ಪಟ್ಟಿಯಲ್ಲಿದೆ."),
    "ask_dates": ("I read it and found {n} dates. {items}. Shall I put them all on your calendar?",
                  "मैंने पढ़ लिया। इसमें {n} तारीखें हैं। {items}। सब कैलेंडर में डाल दूँ?",
                  "ಓದಿದೆ. ಇದರಲ್ಲಿ {n} ದಿನಾಂಕಗಳಿವೆ. {items}. ಎಲ್ಲವನ್ನೂ ಕ್ಯಾಲೆಂಡರ್‌ಗೆ ಸೇರಿಸಲೇ?"),
    "dates_added": ("Done. All {n} are on your calendar, and I'm making a start on {title}.",
                    "हो गया। सभी {n} कैलेंडर में हैं, और मैं {title} की शुरुआत कर रही हूँ।",
                    "ಆಯಿತು. ಎಲ್ಲಾ {n} ಕ್ಯಾಲೆಂಡರ್‌ನಲ್ಲಿವೆ, {title} ಶುರು ಮಾಡುತ್ತಿದ್ದೇನೆ."),
    "dates_some": ("Only {done} of {n} went onto your calendar. Please check it before trying again.",
                   "{n} में से सिर्फ़ {done} कैलेंडर में गए। फिर कोशिश से पहले एक बार देख लीजिए।",
                   "{n} ರಲ್ಲಿ {done} ಮಾತ್ರ ಸೇರಿದವು. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸುವ ಮೊದಲು ಒಮ್ಮೆ ನೋಡಿ."),
    "trouble": ("Something went wrong on my side. Please try again.", "मुझसे कुछ गड़बड़ हुई। फिर कोशिश कीजिए।",
                "ನನ್ನಲ್ಲಿ ಏನೋ ತಪ್ಪಾಯಿತು. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ."),
    "break_ok": ("Take {minutes} minutes. I'll call you after that.", "{minutes} मिनट आराम कीजिए। उसके बाद मैं बुलाऊँगी।",
                 "{minutes} ನಿಮಿಷ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ. ಆಮೇಲೆ ನಾನು ಕರೆಯುತ್ತೇನೆ."),
    "quiet": ("{title} has been waiting for a while.", "{title} कुछ समय से रुका हुआ है।", "{title} ಸ್ವಲ್ಪ ಸಮಯದಿಂದ ನಿಂತಿದೆ."),
    "ask_forget": ("Delete {title} and what I made for it?", "{title} और उसका ड्राफ़्ट हटा दूँ?", "{title} ಮತ್ತು ಅದಕ್ಕೆ ಮಾಡಿದ್ದನ್ನು ಅಳಿಸಲೇ?"),
    "forgotten": ("Deleted.", "हटा दिया।", "ಅಳಿಸಿದೆ."),
    "event_stays": ("Its calendar event is still there.", "कैलेंडर में उसका event अभी भी है।", "ಕ್ಯಾಲೆಂಡರ್‌ನಲ್ಲಿ ಅದು ಇನ್ನೂ ಇದೆ."),
    "kept": ("Okay, I've kept it.", "ठीक है, रहने दिया।", "ಸರಿ, ಹಾಗೆಯೇ ಇಟ್ಟಿದ್ದೇನೆ."),
    "also_calendar": ("If you say yes, I'll put it on your calendar too.", "हाँ कहेंगे तो कैलेंडर में भी डाल दूँगी।",
                      "ಹೌದು ಎಂದರೆ ಕ್ಯಾಲೆಂಡರ್‌ಗೂ ಸೇರಿಸುತ್ತೇನೆ."),
    "on_calendar": ("It's on your calendar too.", "कैलेंडर में भी डाल दिया।", "ಕ್ಯಾಲೆಂಡರ್‌ಗೂ ಸೇರಿಸಿದೆ."),
    "doc_read": ("I've read it. {summary} Ask me anything about it.", "मैंने पढ़ लिया। {summary} इसके बारे में कुछ भी पूछिए।",
                 "ಓದಿದೆ. {summary} ಇದರ ಬಗ್ಗೆ ಏನು ಬೇಕಾದರೂ ಕೇಳಿ."),
    "doc_long": ("It has {pages} pages and I read the first {n}.", "इसमें {pages} पेज हैं, मैंने पहले {n} पढ़े।",
                 "ಇದರಲ್ಲಿ {pages} ಪುಟಗಳಿವೆ, ಮೊದಲ {n} ಓದಿದೆ."),
    "doc_kept": ("I read it, but I couldn't sum it up just now. You can ask me about it.",
                 "मैंने पढ़ लिया, पर अभी सारांश नहीं बना पाई। आप इसके बारे में पूछ सकते हैं।",
                 "ಓದಿದೆ, ಆದರೆ ಈಗ ಸಾರಾಂಶ ಮಾಡಲು ಆಗಲಿಲ್ಲ. ಇದರ ಬಗ್ಗೆ ನೀವು ಕೇಳಬಹುದು."),
    "doc_have": ("Yes, I have {title} and I've read it. Shall I sum it up?", "हाँ, {title} मिल गया और मैंने पढ़ लिया। सारांश बताऊँ?",
                 "ಹೌದು, {title} ಸಿಕ್ಕಿದೆ, ಓದಿದ್ದೇನೆ. ಸಾರಾಂಶ ಹೇಳಲೇ?"),
    "doc_name": ("your document", "आपका document", "ನಿಮ್ಮ ದಾಖಲೆ"),
    "doc_none": ("I don't have a document yet. Show me one on the laptop page.", "अभी मेरे पास कोई document नहीं है। लैपटॉप पेज पर दिखाइए।",
                 "ನನ್ನ ಬಳಿ ಇನ್ನೂ ಯಾವ ದಾಖಲೆಯೂ ಇಲ್ಲ. ಲ್ಯಾಪ್‌ಟಾಪ್ ಪುಟದಲ್ಲಿ ತೋರಿಸಿ."),
    "doc_reading": ("I'm still reading it. Just a few seconds.", "मैं अभी पढ़ रही हूँ। बस कुछ सेकंड।", "ಇನ್ನೂ ಓದುತ್ತಿದ್ದೇನೆ. ಕೆಲವೇ ಸೆಕೆಂಡು."),
    "doc_forgot": ("Okay, I've forgotten that document.", "ठीक है, मैंने वह document भुला दिया।", "ಸರಿ, ಆ ದಾಖಲೆಯನ್ನು ಮರೆತಿದ್ದೇನೆ."),
    "called": ("Yes, {name}? I'm listening.", "हाँ {name}, बोलिए।", "ಹೇಳಿ {name}, ಕೇಳುತ್ತಿದ್ದೇನೆ."),
    "viva_start": ("Okay, viva time! I'll ask {n} questions from your document.", "ठीक है, viva शुरू! आपके document से {n} सवाल पूछूँगी।",
                   "ಸರಿ, viva ಶುರು! ನಿಮ್ಮ ದಾಖಲೆಯಿಂದ {n} ಪ್ರಶ್ನೆ ಕೇಳುತ್ತೇನೆ."),
    "viva_question": ("Question {n}. {items}", "सवाल {n}। {items}", "ಪ್ರಶ್ನೆ {n}. {items}"),
    "viva_right": ("Correct!", "बिल्कुल सही!", "ಸರಿಯಾದ ಉತ್ತರ!"),
    "viva_partly": ("Partly right.", "थोड़ा सही है।", "ಸ್ವಲ್ಪ ಸರಿ."),
    "viva_wrong": ("Not quite.", "ये सही नहीं है।", "ಇದು ಸರಿಯಲ್ಲ."),
    "viva_skip": ("No problem.", "कोई बात नहीं।", "ಪರವಾಗಿಲ್ಲ."),
    "viva_answer": ("The answer is: {summary}", "जवाब है: {summary}", "ಉತ್ತರ: {summary}"),
    "viva_score": ("That's the end. {done} of {total} right.", "viva पूरा हुआ। {total} में से {done} सही।", "viva ಮುಗಿಯಿತು. {total} ರಲ್ಲಿ {done} ಸರಿ."),
    "viva_half": ("{n} partly right.", "{n} थोड़ा सही।", "{n} ಸ್ವಲ್ಪ ಸರಿ."),
    "viva_perfect": ("That's the end. All {n} right! Well done.", "viva पूरा हुआ। सभी {n} सही! शाबाश।", "viva ಮುಗಿಯಿತು. ಎಲ್ಲಾ {n} ಸರಿ! ಶಭಾಷ್."),
    "viva_ask_add": ("Let's go over {title} again. Shall I put it on today's list?", "{title} एक बार और देख लेते हैं। आज की सूची में जोड़ दूँ?",
                     "{title} ಮತ್ತೊಮ್ಮೆ ನೋಡೋಣ. ಇಂದಿನ ಪಟ್ಟಿಗೆ ಸೇರಿಸಲೇ?"),
    "viva_added": ("Done. {title} is on today's list.", "जोड़ दिया। {title} आज की सूची में है।", "ಸೇರಿಸಿದೆ. {title} ಇಂದಿನ ಪಟ್ಟಿಯಲ್ಲಿದೆ."),
    "note_go": ("Go ahead, I'm listening. I'll keep it in your notes.", "बोलिए, मैं सुन रही हूँ। मैं इसे आपके notes में रखूँगी।",
                "ಹೇಳಿ, ಕೇಳುತ್ತಿದ್ದೇನೆ. ಅದನ್ನು ನಿಮ್ಮ notes ನಲ್ಲಿ ಇಡುತ್ತೇನೆ."),
    "note_saved": ("It's in your notes: {text}", "आपके notes में रख दिया: {text}", "ನಿಮ್ಮ notes ನಲ್ಲಿ ಇಟ್ಟಿದ್ದೇನೆ: {text}"),
    "note_dropped": ("Okay, I haven't kept a note.", "ठीक है, कोई note नहीं रखा।", "ಸರಿ, ಯಾವ note ಕೂಡ ಇಟ್ಟಿಲ್ಲ."),
    "viva_not_added": ("Okay, I haven't added it.", "ठीक है, नहीं जोड़ा।", "ಸರಿ, ಸೇರಿಸಿಲ್ಲ."),
    "viva_step": ("Read about {title} once more, then explain it aloud.", "{title} एक बार फिर पढ़िए, फिर ज़ोर से समझाइए।",
                  "{title} ಬಗ್ಗೆ ಮತ್ತೊಮ್ಮೆ ಓದಿ, ನಂತರ ಜೋರಾಗಿ ವಿವರಿಸಿ."),
    "viva_stopped": ("Okay, I've stopped the viva.", "ठीक है, viva रोक दिया।", "ಸರಿ, viva ನಿಲ್ಲಿಸಿದೆ."),
    "viva_no_doc": ("Show me your notes or report on the laptop page first. Then I'll take your viva.",
                    "पहले लैपटॉप पेज पर अपने notes या report दिखाइए। फिर मैं आपका viva लूँगी।",
                    "ಮೊದಲು ಲ್ಯಾಪ್‌ಟಾಪ್ ಪುಟದಲ್ಲಿ ನಿಮ್ಮ notes ಅಥವಾ report ತೋರಿಸಿ. ನಂತರ viva ಮಾಡುತ್ತೇನೆ."),
    "viva_failed": ("I couldn't make good questions from that document.", "उस document से अच्छे सवाल नहीं बना पाई।", "ಆ ದಾಖಲೆಯಿಂದ ಒಳ್ಳೆಯ ಪ್ರಶ್ನೆ ಮಾಡಲು ಆಗಲಿಲ್ಲ."),
    "no_calendar": ("Your Google Calendar isn't connected yet.", "आपका Google Calendar अभी जुड़ा नहीं है।", "ನಿಮ್ಮ Google Calendar ಇನ್ನೂ ಸಂಪರ್ಕವಾಗಿಲ್ಲ."),
    "ask_add": ("Add {title}, {when}, for {minutes} minutes?", "{title}, {when}, {minutes} मिनट के लिए जोड़ दूँ?",
                "{title}, {when}, {minutes} ನಿಮಿಷಕ್ಕೆ ಸೇರಿಸಲೇ?"),
    "ask_move": ("Move {items}?", "{items} पर कर दूँ?", "{items} ಗೆ ಬದಲಿಸಲೇ?"),
    "move_item": ("{title} from {old} to {new}", "{title} को {old} से {new}", "{title}, {old} ರಿಂದ {new}"),
    "moved": ("Done. I moved {items}.", "हो गया। {items} पर कर दिया।", "ಆಯಿತು. {items} ಗೆ ಬದಲಿಸಿದ್ದೇನೆ."),
    "move_which": ("Nothing is changed yet. Which event should I move, and to what day or time?", "अभी कुछ नहीं बदला है। कौन सा event बदलूँ, और किस दिन या समय पर?",
                   "ಇನ್ನೂ ಏನೂ ಬದಲಾಗಿಲ್ಲ. ಯಾವ event ಬದಲಿಸಲಿ, ಮತ್ತು ಯಾವ ದಿನ ಅಥವಾ ಸಮಯಕ್ಕೆ?"),
    "move_part": ("I couldn't move everything. Please check your calendar.", "सब कुछ नहीं बदल पाई। अपना कैलेंडर देख लीजिए।",
                  "ಎಲ್ಲವನ್ನೂ ಬದಲಿಸಲು ಆಗಲಿಲ್ಲ. ನಿಮ್ಮ ಕ್ಯಾಲೆಂಡರ್ ನೋಡಿ."),
    "ask_delete": ("Delete {title}, {when}?", "{title}, {when}, हटा दूँ?", "{title}, {when}, ಅಳಿಸಲೇ?"),
    "which_event": ("I found {n}: {items}. Which number?", "मुझे {n} मिले: {items}। कौन सा नंबर?", "{n} ಸಿಕ್ಕಿವೆ: {items}. ಯಾವ ಸಂಖ್ಯೆ?"),
    "many_events": ("There are too many like that. Please tell me the exact name, day and time.",
                    "ऐसे बहुत सारे हैं। कृपया पूरा नाम, दिन और समय बताइए।", "ಅಂಥವು ತುಂಬಾ ಇವೆ. ಸರಿಯಾದ ಹೆಸರು, ದಿನ, ಸಮಯ ಹೇಳಿ."),
    "events_on": ("{when}: {items}.", "{when}: {items}।", "{when}: {items}."),
    "no_events": ("I found nothing for {when}.", "{when} के लिए कुछ नहीं मिला।", "{when} ಏನೂ ಸಿಗಲಿಲ್ಲ."),
    "is_added": ("Yes, it's on your calendar: {items}.", "हाँ, कैलेंडर में है: {items}।", "ಹೌದು, ಕ್ಯಾಲೆಂಡರ್‌ನಲ್ಲಿದೆ: {items}."),
    "not_added_yet": ("No, I haven't added anything yet. Tell me what it is, the day and the time.", "नहीं, अभी कुछ नहीं जोड़ा। क्या है, किस दिन और कितने बजे, बताइए।",
                      "ಇಲ್ಲ, ಇನ್ನೂ ಏನೂ ಸೇರಿಸಿಲ್ಲ. ಏನು, ಯಾವ ದಿನ, ಎಷ್ಟು ಗಂಟೆ ಎಂದು ಹೇಳಿ."),
    "not_yet": ("Not yet.", "अभी नहीं।", "ಇನ್ನೂ ಇಲ್ಲ."),
    "need_title": ("What is the event called?", "event का नाम क्या है?", "ಕಾರ್ಯಕ್ರಮದ ಹೆಸರೇನು?"),
    "need_day": ("Which day?", "किस दिन?", "ಯಾವ ದಿನ?"),
    "need_time": ("What time? Please say morning or evening too.", "कितने बजे? सुबह या शाम भी बताइए।", "ಎಷ್ಟು ಗಂಟೆಗೆ? ಬೆಳಿಗ್ಗೆ ಅಥವಾ ಸಂಜೆ ಎಂದೂ ಹೇಳಿ."),
    "past_time": ("That time has already passed. What time did you mean?", "वह समय निकल चुका है। कौन सा समय?", "ಆ ಸಮಯ ಮುಗಿದಿದೆ. ಯಾವ ಸಮಯ?"),
    "event_deleted": ("I removed {title} from your calendar.", "मैंने {title} कैलेंडर से हटा दिया।", "{title} ಅನ್ನು ಕ್ಯಾಲೆಂಡರ್‌ನಿಂದ ತೆಗೆದಿದ್ದೇನೆ."),
    "not_changed": ("Okay, I haven't changed your calendar.", "ठीक है, कैलेंडर में कुछ नहीं बदला।", "ಸರಿ, ಕ್ಯಾಲೆಂಡರ್ ಬದಲಿಸಿಲ್ಲ."),
    "remind": ("{title} starts in {minutes} minutes.", "{title} {minutes} मिनट में शुरू है।", "{title} {minutes} ನಿಮಿಷದಲ್ಲಿ ಶುರು."),
    "remind_now": ("{title} starts now.", "{title} अभी शुरू हो रहा है।", "{title} ಈಗ ಶುರು."),
    "nudge_sit": ("You've been sitting for a while. Stand up and stretch for a minute.", "काफ़ी देर से बैठे हैं। एक मिनट खड़े होकर stretch कीजिए।",
                  "ತುಂಬಾ ಹೊತ್ತು ಕೂತಿದ್ದೀರಿ. ಒಂದು ನಿಮಿಷ ಎದ್ದು ಮೈ ಚಾಚಿ."),
    "nudge_eyes": ("Eye break: look at something far away for twenty seconds.", "आँखों को आराम दीजिए। बीस सेकंड दूर देखिए।",
                   "ಕಣ್ಣಿಗೆ ವಿಶ್ರಾಂತಿ: ಇಪ್ಪತ್ತು ಸೆಕೆಂಡು ದೂರ ನೋಡಿ."),
    "nudge_water": ("Time for some water. Tell me when you've had a glass.", "थोड़ा पानी पी लीजिए, फिर मुझे बता दीजिए।", "ಸ್ವಲ್ಪ ನೀರು ಕುಡಿಯಿರಿ, ಆಮೇಲೆ ನನಗೆ ಹೇಳಿ."),
    "nudge_mood": ("How are you feeling today, from one to five?", "आज कैसा लग रहा है, एक से पाँच में?", "ಇಂದು ಹೇಗನಿಸುತ್ತಿದೆ, ಒಂದರಿಂದ ಐದರಲ್ಲಿ?"),
    "nudge_late": ("It's getting late. How about some rest?", "रात काफ़ी हो गई है। अब आराम कर लीजिए।", "ತಡವಾಗಿದೆ. ಈಗ ವಿಶ್ರಾಂತಿ ತೆಗೆದುಕೊಳ್ಳಿ."),
    "help_button": ("You pressed the help button. What do you need?", "आपने help बटन दबाया। क्या चाहिए?", "ನೀವು ಸಹಾಯ ಬಟನ್ ಒತ್ತಿದಿರಿ. ಏನು ಬೇಕು?"),
    "err_key": ("My Sarvam key isn't working. Please check it.", "मेरी Sarvam key काम नहीं कर रही। कृपया देखिए।", "ನನ್ನ Sarvam key ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ನೋಡಿ."),
    "err_credits": ("My Sarvam credits have run out.", "मेरे Sarvam credits ख़त्म हो गए हैं।", "ನನ್ನ Sarvam credits ಮುಗಿದಿವೆ."),
    "err_busy": ("I'm a bit busy. Please try again in a minute.", "अभी थोड़ी व्यस्त हूँ। एक मिनट बाद फिर बोलिए।", "ಸ್ವಲ್ಪ ಬ್ಯುಸಿ ಇದ್ದೇನೆ. ಒಂದು ನಿಮಿಷ ಬಿಟ್ಟು ಹೇಳಿ."),
    "err_offline": ("I can't reach the internet. Please check the Wi-Fi.", "इंटरनेट नहीं मिल रहा। कृपया Wi-Fi देखिए।", "ಇಂಟರ್ನೆಟ್ ಸಿಗುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು Wi-Fi ನೋಡಿ."),
    "err_limit": ("I've reached today's spending limit.", "आज की ख़र्च की सीमा पूरी हो गई है।", "ಇಂದಿನ ಖರ್ಚಿನ ಮಿತಿ ಮುಗಿದಿದೆ."),
    "err_chat_limit": ("This chat has reached its spending limit. Press New chat on the laptop, and we can go on.",
                       "इस बातचीत की ख़र्च की सीमा पूरी हो गई है। laptop पर New chat दबाइए, फिर आगे बात करते हैं।",
                       "ಈ ಮಾತುಕತೆಯ ಖರ್ಚಿನ ಮಿತಿ ಮುಗಿದಿದೆ. laptop ನಲ್ಲಿ New chat ಒತ್ತಿ, ಆಮೇಲೆ ಮುಂದುವರಿಸೋಣ."),
    "err_locked": ("That file has a password. Please send one without a password.", "इस फ़ाइल पर password है। बिना password वाली भेजिए।",
                   "ಆ ಫೈಲ್‌ಗೆ password ಇದೆ. password ಇಲ್ಲದ ಫೈಲ್ ಕಳುಹಿಸಿ."),
}
_MORE = Path(__file__).with_name("screen_words.json")
MORE_SCREEN = json.loads(_MORE.read_text("utf-8")) if _MORE.exists() else {}
SCREEN = {   # short words drawn on the LCD
    "hi": ("Hi {name}", "नमस्ते {name}", "ನಮಸ್ಕಾರ {name}"),
    "due": ("due {due}", "{due} तक", "{due} ಒಳಗೆ"),
    "yes": ("YES", "हाँ", "ಹೌದು"), "no": ("NO", "नहीं", "ಬೇಡ"),
    "calling": ("Baxi is calling", "Baxi का call", "Baxi ಕರೆ ಮಾಡುತ್ತಿದೆ"), "on_call": ("On a call", "Call चल रहा है", "ಕರೆಯಲ್ಲಿದೆ"),
    "why": ("What's stopping you?", "क्या रोक रहा है?", "ಏನು ತಡೆಯುತ್ತಿದೆ?"),
    "too_big": ("too big", "बहुत बड़ा", "ತುಂಬಾ ದೊಡ್ಡದು"), "confusing": ("confusing", "समझ नहीं आया", "ಗೊಂದಲ"),
    "tired": ("tired", "थकान", "ಸುಸ್ತು"), "forgot": ("forgot", "भूल गया", "ಮರೆತೆ"),
    "count": ("{done} of {total} done", "{total} में से {done} पूरे", "{total} ರಲ್ಲಿ {done} ಆಯಿತು"),
    "question": ("Question {n} of {total}", "सवाल {n} / {total}", "ಪ್ರಶ್ನೆ {n} / {total}"),
    "score": ("{done} of {total} right", "{total} में से {done} सही", "{total} ರಲ್ಲಿ {done} ಸರಿ"),
    "revise": ("Revise {title}", "दोहराना: {title}", "ಪುನರಾವರ್ತನೆ: {title}"),
    "revise_today": ("Revise {title} today?", "आज {title} दोहराएँ?", "ಇಂದು {title} ಮತ್ತೆ ನೋಡೋಣವೇ?"),
    "date_ok": ("Due {due}?", "{due} तक?", "{due} ಒಳಗೆ?"),
    "due_short": ("Due", "आज", "ಇಂದು"),
    "look_due": ("Deadline day", "आज जमा करना है", "ಇಂದು ಕೊನೆಯ ದಿನ"), "look_busy": ("Busy day", "व्यस्त दिन", "ಬಿಡುವಿಲ್ಲದ ದಿನ"),
    "look_learn": ("Learning day", "सीखने का दिन", "ಕಲಿಕೆಯ ದಿನ"), "look_free": ("Free day", "खाली दिन", "ಬಿಡುವಿನ ದಿನ"),
    "look_done": ("All done!", "सब हो गया!", "ಎಲ್ಲಾ ಆಯಿತು!"), "look_plain": ("Today", "आज", "ಇಂದು"),
    "one_thing": ("One small thing?", "एक छोटा काम?", "ಒಂದು ಸಣ್ಣ ಕೆಲಸ?"),
    "do_code": ("coding", "कोडिंग", "ಕೋಡಿಂಗ್"), "do_write": ("writing", "लिखना", "ಬರವಣಿಗೆ"), "do_read": ("reading", "पढ़ना", "ಓದು"),
    "do_learn": ("learning", "सीखना", "ಕಲಿಕೆ"), "do_meeting": ("in a meeting", "मीटिंग में", "ಮೀಟಿಂಗ್‌ನಲ್ಲಿ"),
    "do_fun": ("taking it easy", "आराम", "ವಿಶ್ರಾಂತಿ"), "minutes": ("{n} min", "{n} मिनट", "{n} ನಿಮಿಷ"),
    "paused": ("Paused", "रुका हुआ", "ನಿಲ್ಲಿಸಿದೆ"), "still_on": ("Still on {title}?", "{title} चल रहा है?", "{title} ಮಾಡುತ್ತಿದ್ದೀರಾ?"),
    "add_events": ("Add {n} events?", "{n} event जोड़ूँ?", "{n} event ಸೇರಿಸಲೇ?"),
    "all_dates": ("Add all {n} dates?", "सभी {n} तारीखें जोड़ूँ?", "ಎಲ್ಲಾ {n} ದಿನಾಂಕ ಸೇರಿಸಲೇ?"),
    "dates_done": ("{n} dates added", "{n} तारीखें जोड़ीं", "{n} ದಿನಾಂಕ ಸೇರಿಸಿದೆ"),
    "more": ("+{n} more", "+{n} और", "+{n} ಇನ್ನೂ"),
    "finished": ("Did you finish?", "हो गया?", "ಆಯಿತೇ?"),
    "book": ("Book {when}?", "{when} बुक करूँ?", "{when} ಬುಕ್ ಮಾಡಲೇ?"),
    "move_event": ("Move {title}?", "{title} बदलूँ?", "{title} ಬದಲಿಸಲೇ?"),
    "move_events": ("Move {n} events?", "{n} event बदलूँ?", "{n} event ಬದಲಿಸಲೇ?"),
    "moved": ("Moved", "बदल दिया", "ಬದಲಿಸಿದೆ"),
    "add_event": ("Add {title}, {when}?", "{title}, {when} जोड़ूँ?", "{title}, {when} ಸೇರಿಸಲೇ?"),
    "delete_event": ("Delete {title}, {when}?", "{title}, {when} हटाऊँ?", "{title}, {when} ಅಳಿಸಲೇ?"),
    "forget": ("Delete {title}?", "{title} हटाऊँ?", "{title} ಅಳಿಸಲೇ?"),
    "in_minutes": ("in {minutes} min", "{minutes} मिनट में", "{minutes} ನಿಮಿಷದಲ್ಲಿ"), "now": ("NOW", "अभी", "ಈಗ"),
    "reading": ("reading your page", "पढ़ रही हूँ", "ಓದುತ್ತಿದ್ದೇನೆ"),
    "work_on": ("Work on {title}", "काम: {title}", "ಕೆಲಸ: {title}"),
    "read_page": ("reading the assignment", "काम पढ़ रही हूँ", "ಕೆಲಸ ಓದುತ್ತಿದ್ದೇನೆ"),
    "web_search": ("looking for sources", "जानकारी खोज रही हूँ", "ಮಾಹಿತಿ ಹುಡುಕುತ್ತಿದ್ದೇನೆ"),
    "not_into": ("Not into {n}", "{n} में नहीं", "{n} ಕ್ಕೆ ಬೇಡ"),
    "save_email": ("writing your email", "ईमेल लिख रही हूँ", "ಇಮೇಲ್ ಬರೆಯುತ್ತಿದ್ದೇನೆ"),
    "save_first_page": ("writing the first page", "पहला पन्ना लिख रही हूँ", "ಮೊದಲ ಪುಟ ಬರೆಯುತ್ತಿದ್ದೇನೆ"),
    "save_steps": ("making small steps", "छोटे कदम बना रही हूँ", "ಸಣ್ಣ ಹೆಜ್ಜೆ ಮಾಡುತ್ತಿದ್ದೇನೆ"),
    "suggest_times": ("finding you a free time", "खाली समय ढूँढ रही हूँ", "ಬಿಡುವಿನ ಸಮಯ ಹುಡುಕುತ್ತಿದ್ದೇನೆ"),
    "making": ("making a start", "शुरुआत कर रही हूँ", "ಶುರು ಮಾಡುತ್ತಿದ್ದೇನೆ"),
}
_INDEX = {EN: 0, HI: 1, KN: 2}


def _fill(table, key, lang, values):
    # Step text ends its own sentence, so "{step} Shall we" reads naturally.
    values = {k: (re.sub(r"[.।!?\s]*$", "।" if lang == HI else ".", v) if k in ("step", "tip", "summary") and v else v)
              for k, v in values.items()}
    for k in ("minutes",):
        if k in values:
            values[k] = f"{values[k]:g}"
    text = re.sub(r"\s+", " ", table[key][_INDEX.get(lang, 0)].format(**values)).strip()
    text = re.sub(r"([.।!?])\s*[.।]+", r"\1", text)       # a step may bring its own full stop
    return re.sub(r"\b1( more| easy)? minutes", r"1\1 minute", text)


def say(key, lang, **values):
    return _fill(PHRASES, key, lang, values)


def label(key, lang, **values):
    more = MORE_SCREEN.get(lang, {}).get(key)              # translated by Sarvam: translate_screens.py
    return more.format(**values) if more else _fill(SCREEN, key, lang, values)

"""Eight more languages, through Sarvam Translate: Baxi's rules work in English, and this sits in between.

What the person said becomes English for the rules, and Baxi's answer becomes their language again.
English, Hindi and Kannada don't pass through here: words.py has their own sentences.

A yes is still matched with the fixed words below, in the language it was really said in, never in a translation.
Assistant._checked makes sure that a translation which happens to say "yes" counts as unclear.
"""
import re
import unicodedata
from dataclasses import replace

from . import words
from .words import EN, tokens

# yes: may approve sending. okay: only friendly, for "shall we start?". filler: may stand beside a yes.
# These need a check by a fluent speaker of each. When in doubt, leave a word out: then Baxi asks again.
EXTRA = {
    "bn-IN": dict(name="বাংলা", script="\u0980\u09ff", yes="হ্যাঁ হ্যা হাঁ", okay="ঠিক আচ্ছা চলো চলুন শুরু", filler="আছে জি করো করুন দাও দিন",
                  no="না নাহ নয় নেই থামো থামুন বাতিল", later="পরে", tomorrow="কাল কালকে আগামীকাল"),
    "gu-IN": dict(name="ગુજરાતી", script="\u0a80\u0aff", yes="હા હાજી", okay="ઠીક સારું બરાબર ચાલો શરૂ", filler="છે જી કરો કર",
                  no="ના નહીં નહિ નથી રોકો રદ", later="પછી", tomorrow="કાલે આવતીકાલે"),
    "ml-IN": dict(name="മലയാളം", script="\u0d00\u0d7f", yes="അതെ അതേ ഉവ്വ്", okay="ശരി തുടങ്ങാം തുടങ്ങൂ", filler="ദയവായി ചെയ്യൂ ചെയ്യുക",
                  no="വേണ്ട ഇല്ല അല്ല അരുത് നിർത്തൂ നിർത്തുക", later="പിന്നീട് പിന്നെ", tomorrow="നാളെ"),
    "mr-IN": dict(name="मराठी", script="\u0900\u097f", yes="हो होय", okay="ठीक चालेल बरोबर चला सुरू", filler="आहे जी करा कर कृपया",
                  no="नको नाही नका थांबा थांब रद्द", later="नंतर", tomorrow="उद्या"),
    "od-IN": dict(name="ଓଡ଼ିଆ", script="\u0b00\u0b7f", yes="ହଁ", okay="ଠିକ୍ ଠିକ ଆରମ୍ଭ", filler="ଅଛି କରନ୍ତୁ ଦୟାକରି",
                  no="ନାହିଁ ନା ନାହି ନୁହେଁ ବନ୍ଦ ବାତିଲ", later="ପରେ", tomorrow="କାଲି ଆସନ୍ତାକାଲି"),
    "pa-IN": dict(name="ਪੰਜਾਬੀ", script="\u0a00\u0a7f", yes="ਹਾਂ ਹਾਂਜੀ", okay="ਠੀਕ ਚਲੋ ਸਹੀ ਸ਼ੁਰੂ", filler="ਜੀ ਹੈ ਕਰੋ ਕਰ",
                  no="ਨਹੀਂ ਨਹੀ ਨਾ ਨਾਂਹ ਰੁਕੋ ਰੱਦ", later="ਬਾਅਦ", tomorrow="ਕੱਲ੍ਹ ਕੱਲ ਭਲਕੇ"),
    "ta-IN": dict(name="தமிழ்", script="\u0b80\u0bff", yes="ஆமாம் ஆம் ஆமா", okay="சரி தொடங்கு தொடங்கலாம்", filler="தயவுசெய்து செய் செய்யுங்கள்",
                  no="வேண்டாம் இல்லை இல்ல வேணாம் நிறுத்து நிறுத்துங்கள்", later="பிறகு அப்புறம்", tomorrow="நாளை நாளைக்கு"),
    "te-IN": dict(name="తెలుగు", script="\u0c00\u0c7f", yes="అవును ఔను", okay="సరే ప్రారంభించు", filler="దయచేసి చేయి చేయండి అండి",
                  no="వద్దు కాదు లేదు ఆపు ఆపండి", later="తర్వాత తరువాత", tomorrow="రేపు"),
}
NAMES = {EN: "English", "hi-IN": "हिंदी", "kn-IN": "ಕನ್ನಡ"} | {lang: w["name"] for lang, w in EXTRA.items()}
_SETS = {lang: {k: frozenset(tokens(w[k])) for k in ("yes", "okay", "filler", "no", "later", "tomorrow")} for lang, w in EXTRA.items()}
_FIGURES = re.compile(r"\d+")


def script_of(text):
    """The language of a script only one of them uses, or None. Devanagari is left to Hindi unless they chose Marathi."""
    return next((lang for lang, w in EXTRA.items() if lang != "mr-IN" and any(w["script"][0] <= c <= w["script"][1] for c in text or "")), None)


def own_answer(text, lang):
    """'yes', 'okay', 'no', 'later' or '' for unclear, by the fixed words of the language they spoke (and English ones mixed in)."""
    t, mine = tokens(text), _SETS[lang]
    if any(w in mine["no"] or w in words.NO for w in t):
        return "no"
    if any(w in mine["later"] or w in mine["tomorrow"] or w in words.LATER for w in t):
        return "later"
    if "?" in text or not all(w in mine["yes"] | mine["okay"] | mine["filler"] | words.STRONG_YES | words.WEAK_YES | words.FILLER for w in t):
        return ""
    if any(w in mine["yes"] or w in words.STRONG_YES for w in t):
        return "yes"
    return "okay" if any(w in mine["okay"] or w in words.WEAK_YES for w in t) else ""


def _bare(text, lang):
    """Only yes, no or later words, so there is nothing to translate. "Tomorrow" alone is a day, so it is translated."""
    mine = _SETS[lang]
    known = mine["yes"] | mine["okay"] | mine["filler"] | mine["no"] | mine["later"] | words.STRONG_YES | words.WEAK_YES | words.FILLER | words.NO
    return all(w in known for w in tokens(text))


def _figures(text):
    return sorted(str(int(n)) for n in _FIGURES.findall("".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)))


_ENGLISH = frozenset("the a an my me you your i im to is it in after for not dont what can and of on that this want need have with from at please will was are we do did "
                     "right now just give".split())


def is_english(text):
    """A whole English sentence, not a language that borrows some English words."""
    t = tokens(text)
    return len(t) >= 3 and all(w.isascii() for w in t) and sum(w in _ENGLISH for w in t) >= max(2, len(t) * .25)


class Interpreter:
    def __init__(self, ai, people):
        self.ai, self.people = ai, people
        self.english = set()                               # people whose last words were plain English, though they chose another language

    def of(self, person):
        """The extra language this person speaks, or ""."""
        return self.people[person].speaks if person in self.people else ""

    def choose(self, person, lang):
        me = self.people[person]
        me.language, me.speaks = (EN, lang) if lang in EXTRA else (lang, "")

    def _spoken(self, person, text, lang):
        """Which extra language this is, or None if Baxi's own rules can read it."""
        if person not in self.people or lang in words.LANGUAGES and lang != EN:
            return None
        if lang in EXTRA:
            return lang
        mine, script = self.of(person), script_of(text)
        if script:
            if script != mine and self.ai.spends_money:
                self.choose(person, script)                # they typed Telugu, so they get Telugu
            return script
        return mine if mine == "mr-IN" and any("\u0900" <= c <= "\u097f" for c in text) else None

    def hears(self, person, text, lang):
        """(words for Baxi's rules, language, their own fixed answer). The last is None when nothing was translated."""
        self.english.discard(person)
        if self.of(person) and is_english(text):           # translating English "from Telugu" only spoils it. Answer in English, this once
            self.english.add(person)
            return text, EN if lang in EXTRA else lang, None
        mine = self._spoken(person, text, lang)
        if not mine or not self.ai.spends_money:
            return text, lang, None
        said = own_answer(text, mine)
        if said and _bare(text, mine):
            return said, EN, said
        return self.ai.to_english(text, mine), EN, said

    def says(self, line, person):
        """The same line in their language. An email draft stays exactly as it will be sent, and a figure must never change."""
        lang = self.of(person)
        if not lang or person in self.english or line.lang != EN or not tokens(line.text):
            return line
        before, exact, after = line.text.partition(line.exact) if line.exact else ("", "", line.text)
        parts = [self.ai.translate(p.strip(), lang) if tokens(p) else p for p in (before, after)]
        text = f"{parts[0]}{exact}{parts[1]}"
        if text == line.text or _figures(text) != _figures(line.text):
            return line
        return replace(line, text=text, lang=lang)

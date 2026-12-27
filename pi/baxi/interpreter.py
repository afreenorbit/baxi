"""Twenty more languages, through Sarvam Translate: Baxi's rules work in English, and this sits in between.

What the person said becomes English for the rules, and Baxi's answer becomes their language again.
English, Hindi and Kannada don't pass through here: words.py has their own sentences.

A yes is still matched with the fixed words below, in the language it was really said in, never in a translation.
Assistant._checked makes sure that a translation which happens to say "yes" counts as unclear.
"""
import re
import threading
import time
import unicodedata
from dataclasses import replace

from . import screens, voice_agent, words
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
    # Heard, translated and shown by Sarvam like the others, but spoken with the nearest language's voice (letters.py).
    "as-IN": dict(name="অসমীয়া", script="\u0980\u09ff", yes="হয়", okay="ঠিক বাৰু আৰম্ভ", filler="আছে কৰক কৰা অনুগ্ৰহ কৰি",
                  no="নাই নহয় নালাগে নকৰিব বন্ধ বাতিল", later="পিছত পাছত", tomorrow="কাইলৈ"),
    "brx-IN": dict(name="बड़ो", script="\u0900\u097f", yes="नंगौ", okay="मोजां थार जागाय", filler="अन्नानै",
                   no="नङा नंगा नाङा दा दोन", later="उनाव", tomorrow="गाबोन"),
    "doi-IN": dict(name="डोगरी", script="\u0900\u097f", yes="हां हाँ", okay="ठीक चलो शुरू", filler="ऐ जी करो कर",
                   no="नेईं नेई नां ना नहीं रुको रद्द", later="बाद", tomorrow="कल्ल कल"),
    "kok-IN": dict(name="कोंकणी", script="\u0900\u097f", yes="हय होय व्हय", okay="ठीक बरें सुरू", filler="आसा उपकार करून कर करात",
                   no="ना नाका न्हय थांब रावय रद्द", later="उपरांत मागीर", tomorrow="फाल्यां फाल्या"),
    "ks-IN": dict(name="کٲشُر", script="\u0600\u06ff", yes="آ اَوا آوا ہاں", okay="ٹھیک اچھا شروع", filler="چھُ چھ جی",
                  no="نہٕ نہ مہٕ مت رُکِو رکیو", later="پتہٕ پتہ", tomorrow="پگاہ کل"),
    "mai-IN": dict(name="मैथिली", script="\u0900\u097f", yes="हँ हाँ हं", okay="ठीक चलू शुरू", filler="अछि छै जी करू कृपया",
                   no="नहि नै नहिं नहीं रुकु रुकू रद्द", later="बाद बादमे", tomorrow="काल्हि"),
    "mni-IN": dict(name="ꯃꯤꯇꯩꯂꯣꯟ", script="\uabc0\uabff\u0980\u09ff", yes="ꯍꯣꯏ ꯑꯣꯏ হোই ওই", okay="ꯌꯥꯔꯦ ꯑꯆꯨꯝꯃꯛ ꯍꯧꯔꯁꯤ য়ারে", filler="ꯆꯥꯟꯕꯤꯗꯨꯅ",
                   no="ꯅꯠꯇꯦ ꯌꯥꯔꯣꯏ ꯂꯩꯇꯦ ꯂꯦꯞꯄꯨ ꯇꯧꯔꯨꯅꯨ নত্তে য়ারোই", later="ꯃꯇꯨꯡꯗ মতুংদা", tomorrow="ꯍꯌꯦꯡ হয়েং"),
    "ne-IN": dict(name="नेपाली", script="\u0900\u097f", yes="हो हजुर", okay="हुन्छ ठीक ल सुरु गरौं", filler="छ जी गर गर्नुहोस् कृपया",
                  no="होइन छैन नाइँ नाई हुँदैन पर्दैन नगर नगर्नुहोस् रोक रोक्नुहोस् रद्द", later="पछि", tomorrow="भोलि"),
    "sa-IN": dict(name="संस्कृतम्", script="\u0900\u097f", yes="आम् आम", okay="अस्तु सम्यक् ठीकम् आरभामहे", filler="कृपया कुरु करोतु",
                  no="न मा नहि नास्ति मास्तु विरमतु विरामं", later="पश्चात् अनन्तरम्", tomorrow="श्वः"),
    "sat-IN": dict(name="ᱥᱟᱱᱛᱟᱲᱤ", script="\u1c50\u1c7f", yes="ᱦᱮᱸ ᱦᱮᱸᱭ", okay="ᱵᱮᱥ ᱴᱷᱤᱠ ᱮᱛᱚᱦᱚᱵ", filler="ᱫᱟᱭᱟᱠᱟᱛᱮ ᱢᱮ",
                   no="ᱵᱟᱝ ᱵᱟᱸ ᱵᱟᱹᱱᱩᱜ ᱟᱞᱚ ᱵᱚᱸᱫᱚ ᱛᱷᱩᱢ", later="ᱛᱟᱭᱚᱢ ᱛᱟᱭᱚᱢᱛᱮ", tomorrow="ᱜᱟᱯᱟ"),
    "sd-IN": dict(name="सिन्धी", script="\u0900\u097f\u0600\u06ff", yes="हा हां हाओ ها هائو", okay="ठीक शुरू ٺيڪ", filler="आहे जी करियो मेहरबानी करे",
                  no="न ना नाहे नाहि रोकियो रोकि बंदि نه ناهي", later="पोइ पोए پوءِ", tomorrow="सुभाणे سڀاڻي"),
    "ur-IN": dict(name="اردو", script="\u0600\u06ff", yes="ہاں", okay="ٹھیک اچھا چلو چلیں شروع", filler="جی ہے کرو کریں کر دو دیں براہ کرم",
                  no="نہیں نہ مت رکو روکو رکیں منسوخ", later="بعد", tomorrow="کل"),
}
# In a script they share with a bigger language. Typing it means the bigger one, unless they chose theirs.
SHARES = {"mr-IN", "as-IN", "brx-IN", "doi-IN", "kok-IN", "ks-IN", "mai-IN", "ne-IN", "sa-IN", "sd-IN"}
NAMES = {EN: "English", "hi-IN": "हिंदी", "kn-IN": "ಕನ್ನಡ"} | {lang: w["name"] for lang, w in EXTRA.items()}
_SETS = {lang: {k: frozenset(tokens(w[k])) for k in ("yes", "okay", "filler", "no", "later", "tomorrow")} for lang, w in EXTRA.items()}
_FIGURES = re.compile(r"\d+")

# "Baxi" as speech to text may write it, and the greetings that wake it. Greetings are kept for each language: in Marathi "हे" means "this".
_NAMED = words.BAXI | frozenset(tokens(
    "ব্যাক্সি ব্যাক্সী বাক্সি বাক্সী বেক্সি বেক্সী বক্সি ব্যাকসি বাকসি বেকসি বেক্সি બૅક્સી બેક્સી બૅક્સિ બેક્સિ બાક્સી બક્સી બોક્સી બેકસી ബാക്സി ബാക്സീ ബക്സി ബേക്സി ബെക്സി ബോക്സി "
    "बॅक्सी बॅक्सि बेक्सी बेक्सि बाक्सि बक्सि ब्याक्सी ब्याक्सि बैकसी बॅकसी ବ୍ୟାକ୍ସି ବ୍ୟାକ୍ସୀ ବାକ୍ସି ବାକ୍ସୀ ବେକ୍ସି ବକ୍ସି ବ୍ୟାକସି ਬੈਕਸੀ ਬੈਕਸਿ ਬੈਕ੍ਸੀ ਬੇਕਸੀ ਬਾਕਸੀ ਬਕਸੀ "
    "பேக்ஸி பேக்ஸீ பெக்ஸி பாக்ஸி பக்ஸி பேக்சி பெக்சி பாக்சி బ్యాక్సీ బ్యాక్సి బాక్సీ బాక్సి బక్సీ బక్సి బెక్సీ బెక్సి بیکسی باکسی بکسی بَکسی بيڪسي باڪسي بڪسي "
    "ꯕꯦꯛꯁꯤ ꯕꯥꯛꯁꯤ ꯕꯛꯁꯤ ᱵᱮᱠᱥᱤ ᱵᱟᱠᱥᱤ ᱵᱚᱠᱥᱤ"))
_GREETINGS = {lang: frozenset(tokens(w)) | {h for h in words.HELLO if h.isascii()} for lang, w in {
    "bn-IN": "হ্যালো হেলো হাই নমস্কার নমস্তে", "gu-IN": "હેલો હૅલો હલો હાય નમસ્તે નમસ્કાર", "ml-IN": "ഹലോ ഹായ് നമസ്കാരം നമസ്തേ", "mr-IN": "हॅलो हेलो हैलो हाय नमस्कार नमस्ते",
    "od-IN": "ହେଲୋ ହାଲୋ ହାଏ ନମସ୍କାର ନମସ୍ତେ", "pa-IN": "ਹੈਲੋ ਹੇਲੋ ਹਾਇ ਨਮਸਤੇ ਨਮਸਕਾਰ", "ta-IN": "ஹலோ ஹாய் வணக்கம்", "te-IN": "హలో హాయ్ నమస్కారం నమస్తే",
    "as-IN": "হেল্লো হেলো হ্যালো হাই নমস্কাৰ নমস্কার", "brx-IN": "हेलो हैलो खुलुमबाय नमस्कार", "doi-IN": "हैलो हेलो नमस्ते नमस्कार", "kok-IN": "हॅलो हेलो हैलो नमस्कार नमस्ते",
    "ks-IN": "ہیلو سلام السلام آداب", "mai-IN": "हेलो हैलो प्रणाम नमस्कार नमस्ते", "mni-IN": "ꯍꯦꯂꯣ ꯈꯨꯔꯨꯝꯖꯔꯤ হেলো খুরুমজরি", "ne-IN": "हेलो हैलो नमस्ते नमस्कार",
    "sa-IN": "नमस्ते नमस्कारः नमस्कार हेलो हैलो", "sat-IN": "ᱡᱚᱦᱟᱨ ᱦᱮᱞᱚ", "sd-IN": "हेलो नमस्ते سلام هيلو", "ur-IN": "ہیلو سلام السلام آداب نمستے"}.items()}


def calls(text, lang):
    """words.calls_baxi, for someone who chose this language ("" for English, Hindi or Kannada)."""
    return words.calls_baxi(text, _NAMED, _GREETINGS.get(lang, words.HELLO))


# The word people use for each language when they ask for it: "speak in Tamil", "तमिल में बात करो".
ASKED_FOR = {
    EN: "english angrezi अंग्रेज़ी अंग्रेजी इंग्लिश ಇಂಗ್ಲಿಷ್ ಇಂಗ್ಲೀಷ್", "hi-IN": "hindi हिंदी हिन्दी ಹಿಂದಿ", "kn-IN": "kannada kannad कन्नड़ कन्नड ಕನ್ನಡ",
    "as-IN": "assamese asamiya असमिया ಅಸ್ಸಾಮಿ", "bn-IN": "bengali bangla बंगाली बांग्ला ಬಂಗಾಳಿ", "brx-IN": "bodo boro बोडो बोड़ो ಬೋಡೋ", "doi-IN": "dogri डोगरी ಡೋಗ್ರಿ",
    "gu-IN": "gujarati गुजराती ಗುಜರಾತಿ", "kok-IN": "konkani कोंकणी ಕೊಂಕಣಿ", "ks-IN": "kashmiri कश्मीरी ಕಾಶ್ಮೀರಿ", "mai-IN": "maithili मैथिली ಮೈಥಿಲಿ",
    "ml-IN": "malayalam मलयालम ಮಲಯಾಳಂ", "mni-IN": "manipuri meitei meiteilon मणिपुरी ಮಣಿಪುರಿ", "mr-IN": "marathi मराठी ಮರಾಠಿ", "ne-IN": "nepali नेपाली ನೇಪಾಳಿ",
    "od-IN": "odia oriya उड़िया ओड़िया ಒಡಿಯಾ", "pa-IN": "punjabi panjabi पंजाबी ಪಂಜಾಬಿ", "sa-IN": "sanskrit संस्कृत ಸಂಸ್ಕೃತ", "sat-IN": "santali santhali संथाली ಸಂತಾಲಿ",
    "sd-IN": "sindhi सिंधी ಸಿಂಧಿ", "ta-IN": "tamil तमिल ತಮಿಳು", "te-IN": "telugu तेलुगु तेलुगू ತೆಲುಗು", "ur-IN": "urdu उर्दू ಉರ್ದು"}
CALLED = {lang: w.split()[0].title() for lang, w in ASKED_FOR.items()}                    # Tamil, Urdu ... in English letters
_ASKED = {word: lang for lang, w in ASKED_FOR.items() for word in tokens(f"{w} {NAMES[lang]}")}
_TALK = frozenset(tokens("speak talk reply answer respond switch change use bolo boliye baat bol बोलो बोलिए बोल बात ಮಾತಾಡು ಮಾತಾಡಿ ಮಾತನಾಡು ಮಾತನಾಡಿ"))
_AROUND = _TALK | _NAMED | frozenset(tokens("baxi hey hi hello ok okay please can could you will would lets let us to in with me my the language now i want we from on "
                                   "mein me se karo kar mujhse में से करो कीजिए मुझसे अब भाषा ದಯವಿಟ್ಟು ನನ್ನ ಜೊತೆ ಈಗ ಭಾಷೆ"))
_STEMS = {w[:-1] if w[-1] >= "\u0cbe" else w: lang for w, lang in _ASKED.items() if len(w) > 3 and "\u0c80" <= w[0] <= "\u0cff"}      # Kannada joins "in" to the name: ತಮಿಳಿನಲ್ಲಿ


def _asked_for(word):
    return _ASKED.get(word) or (next((lang for stem, lang in _STEMS.items() if word.startswith(stem)), None) if word.endswith("ಲ್ಲಿ") else None)


def wanted(text):
    """The language they ask Baxi to speak, or None. Only when nothing else is said: "I want to learn Tamil" is a task."""
    found, talk = set(), False
    for w in tokens(text):
        lang = _asked_for(w)
        if lang:
            found.add(lang)
        elif w not in _AROUND:
            return None
        talk = talk or w in _TALK
    return found.pop() if talk and len(found) == 1 else None


def _written(text, lang):
    ranges = EXTRA[lang]["script"]
    return any(a <= c <= b for a, b in zip(ranges[::2], ranges[1::2]) for c in text or "")


def script_of(text):
    """The language whose script this is, or None. Devanagari is left to Hindi, and see SHARES."""
    if any(c in "ৰৱ" for c in text or ""):                 # only Assamese has these two
        return "as-IN"
    return next((lang for lang in EXTRA if lang not in SHARES and _written(text, lang)), None)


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
        self.said = {}                                     # what Baxi said lately, already translated: the voice, the page and the phone app all need it
        self.drawn, self.asked = {}, set()                 # the same for the LCD: words -> (translation, when to try again)
        self.later = lambda job: threading.Thread(target=job, daemon=True, name="screen words").start()

    def of(self, person):
        """The extra language this person speaks, or ""."""
        return self.people[person].speaks if person in self.people else ""

    def choose(self, person, lang):
        me = self.people[person]
        me.language, me.speaks = (EN, lang) if lang in EXTRA else (lang, "")
        self.english.discard(person)

    def _spoken(self, person, text, lang):
        """Which extra language this is, or None if Baxi's own rules can read it."""
        if person not in self.people or lang in words.LANGUAGES and lang != EN:
            return None
        mine = self.of(person)
        if mine and lang not in EXTRA and _written(text, mine):
            return mine
        found = lang if lang in EXTRA else script_of(text)
        if found and found != mine and self.ai.spends_money:
            self.choose(person, found)                     # they typed or spoke Telugu, so they get Telugu
        return found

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
        key = (lang, line.text, line.exact)
        if key not in self.said:
            while len(self.said) >= 60:
                self.said.pop(next(iter(self.said)))
            self.said[key] = self._in(lang, line)
        text = self.said[key]
        return replace(line, text=text, lang=lang) if text else line

    def _in(self, lang, line):
        """The words in their language, or "" to stay in English."""
        before, exact, after = line.text.partition(line.exact) if line.exact else ("", "", line.text)
        parts = [self.ai.translate(p.strip(), lang) if tokens(p) else p for p in (before, after)]
        text = f"{parts[0]}{exact}{parts[1]}"
        return "" if text == line.text or _figures(text) != _figures(line.text) else text

    # ------------------------------------------------------------- calls ---
    def call(self, told, person, line):
        """What the voice agent is told, in their language if Voice Agents speaks it. line makes a Line of its hello."""
        lang = self.of(person)
        if lang not in voice_agent.MORE:
            return told
        hello = self.says(line(told["hello"]), person)
        return {**told, "hello": hello.text, "language": voice_agent.MORE[lang]} if hello.lang == lang else told

    def from_call(self, person, texts):
        """What was said in a call, in English for the rules. A new time is still asked again, and needs their own yes."""
        lang = self.of(person)
        return [self.ai.to_english(t, lang) or t if lang and _written(t, lang) else t for t in texts]

    # ------------------------------------------------------------- the LCD ---
    def screen(self, screen, person):
        """The same screen in their language. Drawn many times a second, so it never waits: words still being translated show in English."""
        lang = self.of(person) if person else ""
        if not lang or person in self.english or "lang" not in screen and screen["kind"] not in ("confirm", "done") or screens.screen_language(lang) != lang:
            return screen
        out = {**screen, "lang": lang}
        for key in ("title", "question", "text", "day"):
            if out.get(key):
                out[key] = self._short(out[key], lang)
        if out.get("due"):
            out["due"] = self._short(words.label("due", EN, due=out["due"]), lang)
        if out.get("times"):
            out["times"] = [self._short(x, lang) for x in out["times"]]
        if out.get("items"):
            out["items"] = [(self._short(i[0], lang) if i[0] and not any(c.isdigit() for c in i[0]) else i[0], self._short(i[1], lang), *i[2:]) for i in out["items"]]
        return out

    def _short(self, text, lang, again=300):
        done, retry = self.drawn.get((lang, text), ("", 0))
        if done or time.monotonic() < retry:
            return done or text
        if (lang, text) not in self.asked:
            self.asked.add((lang, text))
            self.later(lambda: self._draw(text, lang, again))
            return self.drawn.get((lang, text), ("", 0))[0] or text
        return text

    def _draw(self, text, lang, again):
        try:
            found = self.ai.translate(text, lang)
            if found == text or _figures(found) != _figures(text):         # refused, or it lost a time: stay in English for now
                found = ""
            while len(self.drawn) >= 200:
                self.drawn.pop(next(iter(self.drawn)))
            self.drawn[(lang, text)] = (found, time.monotonic() + again)
        finally:
            self.asked.discard((lang, text))

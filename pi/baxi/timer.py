"""Understands "start a timer for 2 minutes" in three languages, by fixed rules. The AI is never asked, because it took "start" to mean work.

Also "I want to stretch for 2 minutes", "call me back in 5 minutes", "how much time is left?" and "stop the timer".
"""
import re

from . import dates


def _set(text):
    return set(dates._clean(text).split())


_NUMBERS = {
    1: "one a an ek एक ondu ಒಂದು", 2: "two couple do दो eradu ಎರಡು", 3: "three teen तीन mooru muru ಮೂರು", 4: "four char chaar चार nalku naalku ನಾಲ್ಕು",
    5: "five few paanch panch पांच पाँच aidu ಐದು", 6: "six che chhe छह छः aaru ಆರು", 7: "seven saat सात elu ಏಳು", 8: "eight aath आठ entu ಎಂಟು",
    9: "nine nau नौ ombattu ಒಂಬತ್ತು", 10: "ten das दस hattu ಹತ್ತು", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
    15: "fifteen pandrah पंद्रह पन्द्रह hadinaidu ಹದಿನೈದು", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen",
    20: "twenty bees बीस ippattu ಇಪ್ಪತ್ತು", 30: "thirty tees तीस muvattu mooavattu ಮೂವತ್ತು", 40: "forty chalis चालीस nalavattu ನಲವತ್ತು",
    45: "paintalis पैंतालीस", 50: "fifty pachas पचास aivattu ಐವತ್ತು", 60: "sixty saath साठ aravattu ಅರವತ್ತು", 90: "ninety nabbe नब्बे"}
_NUMBERS = {w: n for n, names in _NUMBERS.items() for w in _set(names)}
_HALF = _set("half aadha aadhe adha आधा आधे ardha ಅರ್ಧ")
_UNIT = ((1, re.compile(r"^(sec|secs|seconds?|सेकंड|सेकेंड|सेकण्ड|ಸೆಕೆಂಡ್\S*)$")), (60, re.compile(r"^(min|mins|minutes?|minit|minut|मिनट|मिनिट|ನಿಮಿಷ\S*)$")),
         (3600, re.compile(r"^(hr|hrs|hours?|ghanta|ghante|घंटा|घंटे|घण्टा|घण्टे|gante|ganta|ಗಂಟೆ\S*)$")))
_LINK = {"of", "a", "an"}                                  # "a couple of minutes", "half an hour"

_TIMER = re.compile(r"^(timers?|taimer|timmer|tymer|countdown|टाइमर|टायमर|ಟೈಮರ್\S*)$")
_MISHEARD = _set("matter tamer meter time timing tiger")   # "Start a matter of two minutes": what speech to text once wrote
_START = _set("start set put begin run keep give want need make another lagao laga lagaao lagado lagana shuru chalu haaku haku haaki idu madi maadi maadu "
              "लगाओ लगा लगाना लगाइए लगादो शुरू चालू रखो सेट ಹಾಕು ಹಾಕಿ ಇಡು ಇಡಿ ಶುರು ಮಾಡಿ ಮಾಡು ಸೆಟ್ ಸ್ಟಾರ್ಟ್")
_STOP = _set("stop cancel end off quit remove delete band hatao nillisu nillisi बंद बन्द रोको रोक रोकना हटाओ हटा ನಿಲ್ಲಿಸು ನಿಲ್ಲಿಸಿ ಬೇಡ")
_AWAY = _set("going leaving out outside away back call ring stretch walk rest break बाहर जा ಹೊರಗೆ ಹೋಗ್ತಿದ್ದೇನೆ")
_STOP_WORDS = _set("the it that this now please baxi okay ok just right my अब इसे ಈಗ")
_NOT = _set("dont not never mat nahi मत नहीं beda ಬೇಡ")
_LEFT = _set("left remaining bacha baki baaki बचा बाकी बचे ulidide ಉಳಿದಿದೆ ಬಾಕಿ")
_ASKS = _set("how what why which who when where does is was explain")
_ABOUT = re.compile(r"^(assignment|project|circuit|code|program|chapter|unit|lab|notes|report|chip|ic|interrupts?|registers?|experiment|question)$")
_REST = re.compile(r"^(stretch(ing|es)?|walk(ing)?|break|rest(ing)?|nap|relax(ing)?|breathe?|breathing|meditat\w+|sleep|doze|washroom|bathroom|fresh|freshen|snack|"
                   r"aaram|aram|tehal\w*|ghoom\w*|आराम|ब्रेक|टहल\S*|घूम\S*|सोना|सो|ಬ್ರೇಕ್|ವಿರಾಮ\S*|ವಿಶ್ರಾಂತಿ\S*|ನಡೆದು|ನಿದ್ದೆ)$")
_PAST = _set("been was were had did walked rested slept took last past ago already since")
_CALL = re.compile(r"\b(?:call|ring|wake|remind|tell|ping|alert) me (?:up |back |again |once )*(?:in|after|when)\b|"
                   r"(?:बाद|के बाद) (?:मुझे )?(?:बुला|जगा|बता|याद दिला)|(?:baad|ke baad) (?:mujhe )?(?:bula|jaga|bata)|(?:ಆದ ಮೇಲೆ|ನಂತರ|ಬಿಟ್ಟು) (?:ನನ್ನನ್ನು |ನನಗೆ )?(?:ಕರೆ|ಎಬ್ಬಿಸ|ಹೇಳ)")
_MORE = _set("more extra और aur ಇನ್ನೂ")
_LONGEST = 12 * 3600


def _words(text):
    text = re.sub(r"(?<!\d)(\d) (\d)(?= *(?:sec|min|hr|hour|सेक|मिन|ನಿಮಿ|ಸೆಕೆ))", r"\1\2", text or "", flags=re.I)      # "1 5 minutes"
    text = re.sub(r"(\d)(?=(?:sec|min|hr|hour)[a-z]*\b)", r"\1 ", text or "", flags=re.I)      # "1min"
    return re.sub(r"[^\w\u0900-\u097f\u0c80-\u0cff.]+", " ", re.sub("['\u2019\u200c\u200d]", "", dates._clean(text)).replace("-", " ")).replace(". ", " ").strip(" .").split()


def _number(w):
    if re.fullmatch(r"\d+(\.\d+)?", w):
        return float(w)
    return _NUMBERS.get(w)


def lengths(t):
    """[(first word, word after the last, seconds)] for every length of time in these words."""
    out = []
    for i, w in enumerate(t):
        unit = next((n for n, names in _UNIT if names.match(w)), None)
        if not unit:
            continue
        j = i - 1
        if j > 0 and t[j] in _MORE:
            j -= 1                                         # "two more minutes"
        while j >= 0 and t[j] in _LINK and j > 0 and (t[j - 1] in _HALF or t[j - 1] in ("couple", "few")):
            j -= 1
        if j >= 0 and t[j] in _HALF:
            whole = _number(t[j - 3]) if j >= 3 and t[j - 2:j] == ["and", "a"] else 0      # "two and a half minutes"
            out.append((j - 3 if whole else j, i + 1, (whole + .5) * unit))
            continue
        n = _number(t[j]) if j >= 0 else None
        if n is None:
            continue
        first, tens = j, _number(t[j - 1]) if j else None
        if n < 10 and tens in (20, 30, 40, 50) and not t[j - 1].isdigit():
            n, first = n + tens, j - 1                     # "twenty five"
        if t[i + 1:i + 4] == ["and", "a", "half"]:
            n += .5                                        # "an hour and a half"
        if out and out[-1][1] >= first - 1 and out[-1][2] >= 60 > unit:       # "1 minute 30 seconds" is one length
            begun, _, before = out.pop()
            out.append((begun, i + 1, before + n * unit))
        else:
            out.append((first, i + 1, n * unit))
    return [x for x in out if 1 <= x[2] <= _LONGEST]


def _timer_at(t):
    for i, w in enumerate(t):
        if _TIMER.match(w):
            return i
        if w in _MISHEARD and i and any(x in _START for x in t[max(0, i - 2):i]) and t[i + 1:i + 2] and t[i + 1] in ("of", "for") and any(a == i + 2 for a, _, _ in lengths(t)):
            return i
    return None


def read(text, running=False, asked=False, working=False, phone=False):
    """phone: they want their phone rung, so "in 30 seconds" is enough.
    What they want with a timer: {"do": start | stop | left | more | ask, "seconds", "rest", "sure"}, or None if it's about something else.
    running: their timer is on. asked: Baxi has just asked how long. working: Baxi has just offered some minutes of work, so "start 5 minutes" means that."""
    parts = [t for p in re.split(r"[?!।;\n]|(?<!\d)\.|\.(?!\d)", text or "") if (t := _words(p))]
    if not parts:
        return None
    every = [x for t in parts for x in lengths(t)]
    for n, t in enumerate(parts):
        at = _timer_at(t)
        if at is None:
            continue
        found, starts = lengths(t), any(w in _START for w in t)
        if t[at + 1:at + 2] and _ABOUT.match(t[at + 1]):
            continue
        if any(w in _LEFT for w in t) or t[:2] == ["how", "long"]:
            return {"do": "left", "sure": True}
        if t[0] in _ASKS or any(w in _NOT for w in t[max(0, at - 4):at]) and not found:
            continue                                       # "what is a timer?", "don't start the timer"
        if any(w in _STOP for w in t) and not found and not any(w in _START for w in t[:at]):
            return {"do": "stop", "sure": True}
        if not found:                                      # "Start a timer. Two minutes.", "I'm going out for 30 seconds. Start the timer."
            found = [x for p in parts if (len(p) <= 4 or any(w in _AWAY for w in p)) and not any(w in _PAST for w in p) for x in lengths(p)][:1]
            if found:
                return {"do": "start", "seconds": _changed([], parts) or found[0][2], "rest": _rests(parts), "sure": True}
        if found:
            # The one after the word "timer", else the nearest before it. Never "I've been sitting for 10 hours".
            now = [x for x in found if not any(w in _PAST for w in t[max(0, x[0] - 4):x[0]])] or found
            near = min(now, key=lambda x: (x[0] < at, abs(x[0] - at)))
            return {"do": "start", "seconds": _changed(t[near[1]:], parts[n + 1:]) or near[2], "rest": _rests(parts), "sure": True}
        if starts or len(t) <= 3:
            return {"do": "ask", "rest": _rests(parts), "sure": True}
    if asked and sum(len(t) for t in parts) <= 14:
        n = every[0][2] if every else next((_number(w) * 60 for t in parts if len(t) <= 6 for w in t if w not in ("a", "an", "one") and _number(w)), None)
        n = n or (60 if parts[0][0] == "one" else None)
        if n and 1 <= n <= _LONGEST:
            return {"do": "start", "seconds": n, "rest": False, "sure": True}
    joined = " ".join(" ".join(t) for t in parts)
    if running and not every:
        for t in parts:                                    # "End the time now", which is how speech to text wrote "timer"; or only "stop it"
            if any(w in _STOP for w in t) and not any(w in _NOT for w in t) and len(t) <= 6 and all(w in _STOP | _MISHEARD | _STOP_WORDS for w in t):
                return {"do": "stop", "sure": True}
    if running and re.search(r"\bhow (much|long|many)\b.*\b(left|time|more|remaining)\b|कितना (समय|टाइम|वक्त)|ಎಷ್ಟು (ಸಮಯ|ಹೊತ್ತು)", joined):
        return {"do": "left", "sure": True}
    if running and every and len(joined.split()) <= 8 and re.search(r"\b(more|extra|add|aur)\b|और|ಇನ್ನೂ", joined):
        return {"do": "more", "seconds": every[0][2], "sure": True}
    if phone and every:
        for t in parts:                                    # "call my phone in the next thirty seconds"
            for a, b, seconds in lengths(t):
                if any(w in ("in", "after", "within", "next") for w in t[max(0, a - 3):a]) or t[b:b + 1] in (["later"], ["baad"], ["बाद"], ["ನಂತರ"]):
                    return {"do": "start", "seconds": _changed([], parts) or seconds, "rest": False, "sure": True}
    if not every or dates.names_a_day(text) or dates.find_times(text):
        return None                                        # "a walk tomorrow at 5 for 30 minutes" belongs on the calendar
    for t in parts:
        found = lengths(t)
        if not found or any(w in _PAST for w in t) or t[0] in _ASKS:
            continue
        a, b, seconds = found[0]
        if any(_REST.match(w) for w in t):
            return {"do": "start", "seconds": seconds, "rest": True, "sure": False}
        call = _CALL.search(" ".join(t))
        if call and "to" not in t[b:]:                     # "remind me in 10 minutes to call mum" is something to do
            return {"do": "start", "seconds": seconds, "rest": _rests(parts), "sure": False}
        before = t[max(0, a - 3):a]
        if not working and any(w in _START for w in before) and all(w in _START | {"a", "an", "the", "me", "for", "new", "please", "just", "about"} for w in before) \
                and t[b:b + 1] not in (["of"], ["with"], ["to"]) and len(t) - b <= 3:
            return {"do": "start", "seconds": seconds, "rest": False, "sure": False}
    return None


_CHANGES = _set("actually sorry instead rather wait make change no nahi नहीं ಅಲ್ಲ")


def _changed(rest, later):
    """"2 minutes. Actually, do it for 1 minute": the last length they settled on, or None."""
    out = None
    for t in [rest, *later]:
        for a, _, seconds in lengths(t):
            if any(w in _CHANGES for w in t[max(0, a - 6):a]):
                out = seconds
    return out


_LATER = re.compile(r"\b(?:later|in a (?:while|bit|moment|few)|after (?:some|a) (?:time|while)|soon|(?:a |some |few )?(?:seconds?|minutes?|mins?|hours?))\b|बाद में|थोड़ी देर|मिनट|ಆಮೇಲೆ|ಸ್ವಲ್ಪ ಹೊತ್ತು|ನಿಮಿಷ", re.I)


def before_calling(text, now):
    """They want their phone rung. How long to wait first: seconds, 0 for right now, or None if they named a time that isn't clear.
    Any time at all means it must never ring straight away."""
    parts = [t for p in re.split(r"[?!।;\n]|(?<!\d)\.|\.(?!\d)", text or "") if (t := _words(p))]
    found = [x[2] for t in parts for x in lengths(t) if not any(w in _PAST for w in t[max(0, x[0] - 5):x[0]])]
    if found:
        return _changed([], parts) or found[0]
    if any(lengths(t) for t in parts):
        return 0                                           # only "I've been working for 2 hours"
    clock = dates.read_time(text) if dates.mentions_time(text) else None
    if clock:
        wait = (now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0) - now).total_seconds()
        return wait if 0 < wait <= _LONGEST and not dates.names_a_day(re.sub(r"\btoday\b", "", text, flags=re.I)) else None
    if _LATER.search(text or "") or dates.names_a_day(text):
        return None
    m = re.search(r"\bat (\d{1,2})(?:[:.](\d\d))?\b", text or "", re.I)
    if not m:
        return 0
    hour, minute = int(m[1]), int(m[2] or 0)               # "at 10:30": whichever 10:30 comes next
    waits = [(now.replace(hour=h, minute=minute, second=0, microsecond=0) - now).total_seconds() for h in (hour, hour + 12) if h < 24 and minute < 60]
    return min((w for w in waits if 0 < w <= _LONGEST), default=None)


def _rests(parts):
    return any(_REST.match(w) for t in parts for w in t)


_NAMES = {"en-IN": ("hour", "minute", "second"), "hi-IN": ("घंटा", "मिनट", "सेकंड"), "kn-IN": ("ಗಂಟೆ", "ನಿಮಿಷ", "ಸೆಕೆಂಡ್")}


def spoken(seconds, lang):
    """2 minutes, or 1 hour 30 minutes."""
    seconds, out = max(1, round(seconds)), []
    names = _NAMES.get(lang, _NAMES["en-IN"])
    for n, name in zip((seconds // 3600, seconds % 3600 // 60, seconds % 60), names):
        if n:
            if names is _NAMES["en-IN"] and n > 1:
                name += "s"
            out.append(f"{n} {'घंटे' if name == 'घंटा' and n > 1 else name}")
    return " ".join(out)

"""Reads days and times from English, Hindi and Kannada words with fixed rules.

The AI is good at finding the sentence with a deadline but gets weekdays and hours wrong
("Monday" became a Tuesday, "5 PM" became 15:00), so whatever these rules find wins over the AI.
"""
import datetime as dt
import re
import unicodedata

_DAYS = ("monday somvar somavara सोमवार ಸೋಮವಾರ", "tuesday mangalvar mangalavara मंगलवार ಮಂಗಳವಾರ",
         "wednesday budhvar budhavara बुधवार ಬುಧವಾರ", "thursday guruvar guruvara गुरुवार गुरूवार बृहस्पतिवार ಗುರುವಾರ",
         "friday shukravar shukravara शुक्रवार ಶುಕ್ರವಾರ", "saturday shanivar shanivara शनिवार ಶನಿವಾರ",
         "sunday ravivar bhanuvara रविवार इतवार ಭಾನುವಾರ ರವಿವಾರ")
_MONTHS = ("jan जनवरी ಜನವರಿ", "feb फरवरी ಫೆಬ್ರವರಿ", "mar मार्च ಮಾರ್ಚ್", "apr अप्रैल ಏಪ್ರಿಲ್", "may मई ಮೇ", "jun जून ಜೂನ್",
           "jul जुलाई ಜುಲೈ", "aug अगस्त ಆಗಸ್ಟ್", "sep सितंबर सितम्बर ಸೆಪ್ಟೆಂಬರ್", "oct अक्टूबर अक्तूबर ಅಕ್ಟೋಬರ್",
           "nov नवंबर नवम्बर ನವೆಂಬರ್", "dec दिसंबर दिसम्बर ಡಿಸೆಂಬರ್")
_NEAR = {0: "today aaj ivattu indu आज ಇಂದು ಇವತ್ತು", 1: "tomorrow kal naale nale कल ನಾಳೆ", 2: "parso parson naadiddu परसों ನಾಡಿದ್ದು"}
_NEXT = "next agle अगले अगली ಮುಂದಿನ"


_ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split()
_SPOKEN = {w: i for i, w in enumerate(_ORDINALS, 1)} | {"twentieth": 20, "thirtieth": 30, "thirty first": 31} | {f"twenty {w}": 20 + i for i, w in enumerate(_ORDINALS[:9], 1)}
_SPOKEN_DAY = re.compile(r"\b(?:(twenty[ -](?:%s)|thirty[ -]first)|(?<=the )(%s)(?! (?:thing|one|part|step|time|page|draft|unit|chapter)))\b" % (
    "|".join(_ORDINALS[:9]), "|".join(_ORDINALS[3:] + ["twentieth", "thirtieth"])))


_HOURS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
_MINUTES = {"fifteen": 15, "thirty": 30, "forty five": 45, "forty-five": 45}
_SPOKEN_HOUR = re.compile(r"\b(?:(half|quarter) past )?(%s)(?: (%s))?(?=\s*(?:a\.?\s?m\b|p\.?\s?m\b|o'?\s?clock))" % ("|".join(_HOURS), "|".join(_MINUTES)))


def _hour(m):
    """Speech to text also writes "five p.m." and "half past six pm"."""
    minute = {"half": 30, "quarter": 15}.get(m[1]) or _MINUTES.get(m[3], 0)
    return f"{_HOURS[m[2]]}:{minute:02d}" if minute else str(_HOURS[m[2]])


def _figures(text):
    """Speech to text sometimes writes "the twenty-ninth"."""
    def number(m):
        n = _SPOKEN[(m[1] or m[2]).replace("-", " ")]
        return f"{n}{'th' if 10 < n < 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
    return _SPOKEN_HOUR.sub(_hour, _SPOKEN_DAY.sub(number, text))


def _clean(text):
    # Compose, drop the dot under Hindi letters (फ़ and फ are both common), and turn Hindi and Kannada digits into 0-9.
    text = unicodedata.normalize("NFD", (text or "").casefold()).replace("\u093c", "")
    text = unicodedata.normalize("NFC", text)
    return _figures("".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text))


def _list(words):
    return tuple(_clean(words).split())


_DAYS, _MONTHS = [_list(d) for d in _DAYS], [_list(m) for m in _MONTHS]
_NEAR, _NEXT = {n: _list(w) for n, w in _NEAR.items()}, _list(_NEXT)
_NUMERIC = re.compile(r"(?<![\d/.-])(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4}|\d{2})(?!\d)")
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")


_ON_THE = re.compile(r"\bon (?:the )?(\d{1,2})(?:st|nd|rd|th)\b|(?<!\d)(\d{1,2})\s*(?:वीं|ನೇ|th)?\s*(?:तारीख|तारिख|tareekh|tarikh|taarikh|ತಾರೀಖ|ತಾರೀಕ)")


def _next_date(number, today):
    """"On the 26th", with no month: the next 26th there is."""
    days = (today + dt.timedelta(days=n) for n in range(62))
    return next((d for d in days if d.day == number), None)


def _date(y, m, d):
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def _starts(word, names):
    """Kannada and Hindi join endings on ("ಸೋಮವಾರದೊಳಗೆ"), so the beginning is enough for them."""
    return any(word.startswith(n) if not n.isascii() else word in (n, n + "s") for n in names)


_ENGLISH_MONTHS = {m[:n] for m in ("january february march april may june july august september october november december").split()
                   for n in (3, len(m))} | {"sept"}


_EACH = re.compile(r"(?<![\d:./-])(\d{1,2})(?:st|nd|rd|th)\b")                                    # "26th and 29th", "26 और 29 तारीख"
_PAIR = re.compile(r"(?<!\d)(\d{1,2})\s*(?:,|and|aur|mattu|और|ಮತ್ತು)\s*\d{1,2}\s*(?:वीं|ನೇ|th)?\s*(?:तारीख|तारिख|tareekh|tarikh|ತಾರೀಖ|ತಾರೀಕ)")


def find_day(text, today):
    """The one day this text names, or None if it names none or several. A date wins over a weekday."""
    whole, text = text, _meant(text)
    dates, near = _named(text, today)
    found = dates or near
    if not found and text != _clean(whole):                 # "no wait, the 29th"
        found = {_next_date(int(n), today) for n in _EACH.findall(text)} - {None}
    return next(iter(found)) if len(found) == 1 else None


def find_days(text, today):
    """Every day this text names, soonest first: "on the 26th and 29th"."""
    clean = _meant(text)
    dates, near = _named(clean, today)
    return sorted(dates | near | {_next_date(int(n), today) for n in _EACH.findall(clean) + _PAIR.findall(clean)
                                  if not any(d.day == int(n) for d in dates)} - {None})


_NOT_THAT = re.compile(r"\bnot (?:on )?(?:the )?\d{1,2}(?:st|nd|rd|th)?\b")
_NO_WAIT = re.compile(r"\b(?:no,? wait|wait,? no|no,? sorry|sorry|i mean|i meant|rather|make that|scratch that)\b|नहीं,? नहीं|मतलब|ಅಲ್ಲ,? ಅಲ್ಲ")


def _meant(text):
    """"On the 26th... no wait, the 29th": only the day they settled on."""
    text = _NOT_THAT.sub(" ", _clean(text))
    after = _NO_WAIT.split(text)[-1]
    return after if names_a_day(after) or _EACH.search(after) or _ON_THE.search(after) else text


def _named(text, today):
    text, dates, near = _clean(text), set(), set()
    dates |= {_date(int(y), int(m), int(d)) for y, m, d in _ISO.findall(text)}
    text = _ISO.sub(" ", text)
    dates |= {_date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d)) for d, m, y in _NUMERIC.findall(text)}  # Indian order
    rest = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in _NUMERIC.sub(" ", text))
    rest = " ".join(re.sub(r"\b(\d{1,2})(?:\s*(?:st|nd|rd|th))?(?:\s+of)?\b", r"\1", rest).split())
    if not any(_starts(w, names) for w in rest.split() for names in _MONTHS):
        near |= {_next_date(int(a or b), today) for a, b in _ON_THE.findall(text)} - {None}
    if "day after tomorrow" in rest:
        near.add(today + dt.timedelta(days=2))
        rest = rest.replace("day after tomorrow", "")
    t = rest.split()
    for i, w in enumerate(t):
        for n, names in _NEAR.items():
            if w in names or any(len(x) > 2 and not x.isascii() and w.startswith(x) for x in names):
                near.add(today + dt.timedelta(days=n))
        for n, names in enumerate(_DAYS):
            if _starts(w, names):                                # "next Friday" is in the week that starts next Monday
                near.add(today + dt.timedelta(days=7 - today.weekday() + n if i and t[i - 1] in _NEXT
                                              else (n - today.weekday()) % 7 or 7))
        for n, names in enumerate(_MONTHS, 1):
            if (w in _ENGLISH_MONTHS if w.isascii() else True) and any(w.startswith(x) for x in names):
                number = next((int(x) for x in (t[i - 1] if i else "", t[i + 1] if i + 1 < len(t) else "")
                               if re.fullmatch(r"\d{1,2}", x)), None)
                if number is None:
                    continue
                year = next((int(x) for x in t[i + 1:i + 3] if re.fullmatch(r"20\d\d", x)), None)
                day = _date(year or today.year, n, number)
                dates.add(_date(today.year + 1, n, number) if day and not year and day < today else day)
    dates.discard(None)
    return dates, near


def names_a_day(text):
    """True if any day, weekday or month is mentioned, in any of the three languages."""
    t = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in _clean(text)).split()
    names = [*_NEAR.values(), *_DAYS, *_MONTHS]
    numbered = any(w[:1].isdigit() for w in t)             # "may" and "march" are months only next to a number
    return any(_starts(w, n) for w in t for n in names) or any(w in _ENGLISH_MONTHS and (numbered or w not in ("may", "mar", "march")) for w in t)


def next_time_round(day, today):
    """The same date in the coming year, for a year that was misheard: "26th December 2023"."""
    for year in (today.year, today.year + 1):
        found = _date(year, day.month, day.day)
        if found and found >= today:
            return found
    return None


def names_a_part(text):
    """"In the morning", with no hour."""
    return any(w in _PARTS for w in _clean(text).replace(".", " ").replace(",", " ").split())


_PARTS = {"सुबह": "am", "subah": "am", "morning": "am", "दोपहर": "noon", "dopahar": "noon", "afternoon": "noon",
          "शाम": "pm", "shaam": "pm", "sham": "pm", "evening": "pm", "रात": "night", "raat": "night", "night": "night",
          "ಬೆಳಿಗ್ಗೆ": "am", "ಬೆಳಗ್ಗೆ": "am", "beligge": "am", "ಮಧ್ಯಾಹ್ನ": "noon", "madhyahna": "noon",
          "ಸಂಜೆ": "pm", "sanje": "pm", "ರಾತ್ರಿ": "night", "ratri": "night"}
_AMPM = re.compile(r"(?<![\d:.])(\d{1,2})(?:\s*[:.]\s*(\d{2}))?\s*([ap])\.?\s?m\b", re.I)
_CLOCK24 = re.compile(r"(?<![\d:./-])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])\s*(hrs?|hours)?", re.I)
# "at 0930", "0000 hours"
_FOUR_DIGITS = re.compile(r"\b(?:at|by|from|around) ([01]\d|2[0-3])([0-5]\d)(?![\d:])|(?<![\d:./-])([01]\d|2[0-3])([0-5]\d)(?= ?(?:hrs?|hours)\b)", re.I)
_PART = "|".join(_PARTS)
_PART_FIRST = re.compile(rf"({_PART})\s*(?:को|ko|के|ke|at|around)?\s*(\d{{1,2}})(?:\s*[:.]\s*(\d{{2}}))?(?!\s*[/\d])", re.I)
_PART_LAST = re.compile(rf"(?<![\d:./-])(\d{{1,2}})(?:\s*[:.]\s*(\d{{2}}))?\s*(?:o'?clock)?\s*(?:in the|at)\s*({_PART})", re.I)


def find_times(text):
    """Every clear time in the text, as a set. "5 baje" alone could be morning or evening, so it isn't included."""
    text, found = _NUMERIC.sub(" ", _clean(text)), set()

    def add(hour, minute):
        if 0 <= hour < 24 and 0 <= minute < 60:
            found.add(dt.time(hour, minute))

    def am_pm(m):
        hour = int(m[1])
        if 1 <= hour <= 12:
            add(hour % 12 + (12 if m[3].lower() == "p" else 0), int(m[2] or 0))
        return " "

    def part(which, hour, minute):
        hour, minute = int(hour), int(minute or 0)
        if not 1 <= hour <= 12:
            add(hour, minute)
        elif which == "am":
            add(hour % 12, minute)
        elif which == "noon":
            add(hour if hour >= 11 else hour + 12, minute)
        elif which == "pm":
            add(hour % 12 + 12, minute)
        elif hour >= 7 and hour != 12:                           # "raat 9 baje" is 21:00; "raat 2 baje" is unclear
            add(hour + 12, minute)
        return " "

    text = _FOUR_DIGITS.sub(lambda m: add(int(m[1] or m[3]), int(m[2] or m[4])) or " ", text)
    text = _AMPM.sub(am_pm, text)
    text = _PART_LAST.sub(lambda m: part(_PARTS[m[3].lower()], m[1], m[2]), text)
    text = _PART_FIRST.sub(lambda m: part(_PARTS[m[1].lower()], m[2], m[3]), text)
    for hour, minute, hrs in _CLOCK24.findall(text):
        if hrs or int(hour) >= 13 or hour == "00":               # a bare 5:00 could be morning or evening
            add(int(hour), int(minute))
    said = text.split()
    if "noon" in said:
        add(12, 0)
    if "midnight" in said:
        add(23, 59)
    return found


def mentions_time(text):
    """True if there is a time at all, even an unclear one like "5 baje" or "5:00"."""
    text = _NUMERIC.sub(" ", _clean(text))
    return bool(find_times(text) or re.search(r"\d{1,2}:\d{2}|\d\s*(?:बजे|baje|ಗಂಟೆ|gante|o'?clock)", text))


def read_time(text, guess=""):
    """The time in this text, or None. The AI's guess counts only if some time was really mentioned."""
    times = find_times(text)
    if len(times) == 1:
        return next(iter(times))
    try:
        guess = dt.datetime.strptime(str(guess or ""), "%H:%M").time()
    except ValueError:
        guess = None
    if times:                                                    # "10 AM to 5 PM"
        return guess if guess in times else max(times)
    return guess if guess and mentions_time(text) else None

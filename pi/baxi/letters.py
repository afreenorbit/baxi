"""Bulbul has voices for 11 languages. For the other 12 Baxi borrows the nearest voice, and this spells their words in letters that voice reads best.

Only the sound uses this. The page, the phone app and the LCD show the words in their own script.
"""
import re
import unicodedata

BORROWED = {"as-IN": "bn-IN", "brx-IN": "hi-IN", "doi-IN": "hi-IN", "kok-IN": "mr-IN", "ks-IN": "hi-IN", "mai-IN": "hi-IN", "mni-IN": "bn-IN",
            "ne-IN": "hi-IN", "sa-IN": "hi-IN", "sat-IN": "bn-IN", "sd-IN": "hi-IN", "ur-IN": "hi-IN"}

# Santali: Ol Chiki to Bengali. A consonant with no vowel after it is joined to the next one.
_OL = dict(zip("ᱛᱜᱞᱠᱡᱢᱣᱥᱦᱧᱨᱪᱫᱬᱭᱯᱰᱱᱲᱴᱵᱶ", "ত গ ল ক জ ম ওয় স হ ঞ র চ দ ণ য় প ড ন ড় ট ব ওয়".split()))
_OL_VOWEL = {"ᱚ": ("অ", ""), "ᱟ": ("আ", "া"), "ᱤ": ("ই", "ি"), "ᱩ": ("উ", "ু"), "ᱮ": ("এ", "ে"), "ᱳ": ("ও", "ো")}
_BREATH = dict(zip("ত গ ক জ চ দ প ড ট ব ড়".split(), "থ ঘ খ ঝ ছ ধ ফ ঢ ঠ ভ ঢ়".split()))

# Manipuri: Meetei Mayek to Bengali.
_MM = dict(zip("ꯀꯁꯂꯃꯄꯅꯆꯇꯈꯉꯊꯋꯌꯍꯎꯏꯐꯑꯒꯓꯔꯕꯖꯗꯘꯙꯚꯡꯢꯣꯤꯥꯦꯧꯨꯩꯪ꯫꯭ꯛꯜꯝꯞꯟꯠ",
               "ক স ল ম প ন চ ত খ ঙ থ ওয় য় হ উ ই ফ অ গ ঝ র ব জ দ ঘ ধ ভ ং ই ো ি া ে ৌ ু ৈ ং । ্ ক্ ল্ ম্ প্ ন্ ৎ".split())) | {"꯬": ""}
_ALONE = {"অা": "আ", "অি": "ই", "অু": "উ", "অে": "এ", "অৈ": "ঐ", "অো": "ও", "অৌ": "ঔ"}


def _santali(text):
    out, bare = [], False                                  # bare: the last letter is a consonant still waiting for its vowel
    for c in text:
        if c in _OL:
            out += ["্"] * bare + [_OL[c]]
            bare = True
        elif c in _OL_VOWEL:
            out.append(_OL_VOWEL[c][bare])
            bare = False
        elif c == "ᱷ" and out and out[-1] in _BREATH:
            out[-1] = _BREATH[out[-1]]
        elif c in "ᱝᱸ":
            out.append("ং")
            bare = False
        elif "\u1c77" <= c <= "\u1c7d":                    # marks that colour a vowel: the voice has nothing for them
            continue
        else:                                              # the end of a word
            out.append("।" if c in "᱾᱿" else c)
            bare = False
    return "".join(out)


def _manipuri(text):
    out = "".join(_MM.get(c, c) for c in text)
    for pair, one in _ALONE.items():
        out = out.replace(pair, one)
    return re.sub(r"্(?=[\s।,.?!]|$)", "", out)


def for_voice(text, lang):
    """(the words as the voice should read them, the language of that voice)."""
    if lang not in BORROWED:
        return text, lang
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text)
    if lang == "as-IN":
        text = text.replace("ৰ", "র").replace("ৱ", "ওয়")
    elif lang == "mni-IN":
        text = _manipuri(text)
    elif lang == "sat-IN":
        text = _santali(text)
    return text, BORROWED[lang]

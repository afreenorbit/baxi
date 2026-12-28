"""Every call to Sarvam AI lives here.

  transcribe   Saaras v4                 speech -> text, in whichever language was spoken
  ask          Sarvam 105B               plans, emails, dates: answers as checked JSON
  choose       Sarvam 105B tool calling  several requests in one sentence: which of Baxi's functions to use
  run_agent    Managed Agents on 105B    starts a whole task by itself, in several steps (agent.py)
  run_mail_agent  the same               searches the web and writes an email. It can't send (mail_agent.py)
  chat         Sarvam 105B Conversations quick, friendly replies
  speak        Bulbul v4 Flash           text -> voice
  read_document  Document AI (Parse)     photo, PDF or Word file -> text
  translate    Translate                 Baxi's answers into twenty more languages, and to_english back again (interpreter.py)
  dictate      Dictate                   a spoken note -> tidy text, without the "um"s
  decide       Sarvam Prism              yes-or-no questions, answered with how likely yes is
  vectors      Token Factory, EmbeddingGemma 2   finds the parts of a long document that a question is about

Every call costs money. Costs are estimated from the published pay-as-you-go prices and saved;
Baxi stops calling when the daily limit is reached. Before changing a call, read
https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
"""
import base64
import hashlib
import io
import json
import os
import re
import unicodedata
import time
from concurrent.futures import ThreadPoolExecutor

from . import sound, words
from .letters import BORROWED, for_voice

STT_MODEL, THINK_MODEL, CHAT_MODEL, TTS_MODEL = "saaras:v4", "sarvam-105b", "sarvam-105b-conversations", "bulbul:v4-flash"
# Its name has the "a" of "cat". Written as "Baxi", the voices say "Boxy", so only the voice gets these spellings.
NAME_ALOUD = {"en-IN": "Backsy", "hi-IN": "बैक्सी", "kn-IN": "ಬ್ಯಾಕ್ಸಿ", "bn-IN": "ব্যাক্সি", "gu-IN": "બૅક્સી", "ml-IN": "ബാക്സി", "mr-IN": "बॅक्सी",
              "od-IN": "ବ୍ୟାକ୍ସି", "pa-IN": "ਬੈਕਸੀ", "ta-IN": "பேக்ஸி", "te-IN": "బ్యాక్సీ"}
VOICES = {"en-IN": "aparna_en_companion", "hi-IN": "suman_hi_companion", "kn-IN": "chaitra_kn_conversation",
          "bn-IN": "roopa_bn_conversational", "gu-IN": "pooja_gu_conversational", "ml-IN": "anagha_ml_companion", "mr-IN": "ishita_mr_conversational",
          "od-IN": "rashmita_or_companion", "pa-IN": "anand_pa_conversation", "ta-IN": "nila_ta_customer", "te-IN": "sravani_te_companion"}
DEEP = {"en-IN": "shubh_en_recovery", "hi-IN": "kabir_hi_conversational", "kn-IN": "chetan_kn_conversation", "bn-IN": "bimal_bn_suspense",
        "gu-IN": "bhavik_gu_conversation", "mr-IN": "nilesh_mr_conversation", "ta-IN": "gokul_ta_narration", "te-IN": "tarun_te_narration"}      # the other choice in Profile
OWN = {"en-IN", "hi-IN", "kn-IN"}                               # heard without choosing them first. The rest: interpreter.py
HEARD = set(VOICES) | set(BORROWED)                            # Saaras and Translate know all 23
SWITCH_WORDS = 5                                               # speaking this many words of a new language is enough to change to it
STT_PER_MINUTE, TTS_PER_1000, PAGE = 0.49, 2.00, 0.50          # rupees
CHAT_IN_PER_MILLION, CHAT_CACHED_PER_MILLION, CHAT_OUT_PER_MILLION, TRANSLATE_PER_1000 = 10, 0.25, 25, 2.00
TRANSLATE_MODEL = "mayura:v1"
# In real calls Mayura put stray words into Odia and lost words from Bengali. This one kept them.
# It is also the only one that knows the twelve languages with a borrowed voice.
TRANSLATE_BETTER = {lang: "sarvam-translate:v1" for lang in ("bn-IN", "od-IN", *BORROWED)}
DECIDE_MODEL, SEARCH_MODEL, SEARCH_URL = "sarvam-prism", "embeddinggemma-2", "https://api.sarvam.ai/v2/embeddings"
DICTATE_PER_MINUTE, DECIDE_PER_MILLION, SEARCH_PER_MILLION = 0.50, 4, 2
FINISHED = {"completed", "partially_completed", "failed", "rejected"}
PAGES_PER_JOB, MAX_PAGES = 20, 60                              # Document AI takes 20 pages at a time
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOCUMENTS = {"image/jpeg": "page.jpg", "image/png": "page.png", "application/pdf": "page.pdf", WORD: "page.docx"}


# What the laptop page shows while Sarvam works: product, what it did.
SHOWN = {"saaras": ("Saaras v4", "heard you"), "bulbul": ("Bulbul v4", "spoke"), "document-ai": ("Document AI", "read your page"),
         "sarvam-105b": ("Sarvam 105B", "worked out what to do"), "105b-conversations": ("Sarvam 105B", "talked with you"),
         "translate": ("Sarvam Translate", "translated a message"), "dictate": ("Dictate", "wrote down your note"),
         "prism": ("Sarvam Prism", "checked the email against your words"), "token-factory": ("Token Factory", "found the right part of your file")}
DECISIONS = {"put_off", "after_call", "fill", "understand", "calendar", "reason", "notice", "sense"}      # the same words should get the same answer


STEADY = {"document": 0, "viva_mark": 0, "viva": 0.6}           # facts and marks must not wander; viva questions should


class AIError(Exception):
    """Something Baxi can apologise for and carry on. kind: key, credits, busy, offline, limit, locked or bad."""

    def __init__(self, message, kind="bad"):
        super().__init__(message)
        self.kind = kind


class OverBudget(AIError):
    pass


def kind_of(error):
    code = getattr(error, "status_code", None)
    if code is None:
        return "offline" if "Timeout" in type(error).__name__ or "Connect" in type(error).__name__ or isinstance(error, OSError) else "bad"
    return "key" if code in (401, 403) else "credits" if code == 402 else "busy" if code == 429 or code >= 500 else "bad"


def refusal(error):
    """Sarvam's own reason for a 400, such as "Audio duration exceeds the maximum limit". It never repeats what was said."""
    body = getattr(error, "body", None)
    reason = body.get("error") or body.get("detail") if isinstance(body, dict) else None
    reason = reason.get("message") if isinstance(reason, dict) else reason
    return " ".join(str(reason or "no reason given").split())[:160]


def hint_words(terms):
    """Names and titles that help Saaras: letters, digits and simple marks only, each once, within Sarvam's limits (50 of 64 letters)."""
    out = {}
    for term in terms:
        kept = "".join(c if unicodedata.category(c)[0] in "LMN" or c in ".+#&'-" else " " for c in str(term or ""))
        kept = " ".join(kept.split())[:64].strip()
        if any(c.isalnum() for c in kept):
            out.setdefault(kept.casefold(), kept)
    return list(out.values())[:50]


def echoes(text, hints):
    """True if Saaras seems to have written down the hints instead of the speech: "Project, DBMS, SQL, OS, viva" from someone who said none of them."""
    plain = lambda t: "".join(c for c in str(t or "").casefold() if c.isalnum())
    known = {plain(h) for h in hints} - {""}
    pieces = [plain(p) for p in re.split(r"[,.;\n]", text or "")]
    return sum(p in known or any(len(h) > 3 and p.startswith(h) and len(p) < len(h) * 4 for h in known) for p in pieces if p) >= 3


def split_pdf(data):
    """(pieces Document AI accepts, pages in the file or None if unknown)."""
    try:
        from pypdf import PdfReader, PdfWriter
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise AIError("document: it has a password", "locked")
        total = len(reader.pages)
        if total <= PAGES_PER_JOB:
            return [data], total
        pieces = []
        for start in range(0, min(total, MAX_PAGES), PAGES_PER_JOB):
            writer, out = PdfWriter(), io.BytesIO()
            for page in reader.pages[start:min(start + PAGES_PER_JOB, MAX_PAGES)]:
                writer.add_page(page)
            writer.write(out)
            pieces.append(out.getvalue())
        return pieces, total
    except AIError:
        raise
    except Exception as e:                                     # an unusual PDF: let Sarvam try the whole file
        print("Couldn't count the pages:", type(e).__name__)
        return [data], None


def plain_block(text):
    """Tables arrive as HTML: keep the words, one row per line."""
    text = re.sub(r"</t[dh]>", " | ", text or "")
    text = re.sub(r"</tr>|<br\s*/?>", "\n", text)
    return re.sub(r"<[^>]+>", " ", text).strip()


def sentences(text, longest=2400):
    """Pieces short enough for Bulbul, cut between sentences."""
    piece = ""
    for part in re.split(r"(?<=[.!?।\n])\s+", text.strip()):
        while len(part) > longest:
            if piece:
                yield piece
                piece = ""
            yield part[:longest]
            part = part[longest:]
        if piece and len(piece) + len(part) + 1 > longest:
            yield piece
            piece = ""
        piece = f"{piece} {part}".strip()
    if piece:
        yield piece


class SarvamAI:
    spends_money = True

    def __init__(self, store, settings, today, client=None):
        self.store, self.settings, self.today = store, settings, today
        self.cache = settings.data_dir / "voice_cache"
        self.cache.mkdir(parents=True, exist_ok=True)
        if client is None:
            from sarvamai import SarvamAI as Client
            if not os.environ.get("SARVAM_API_KEY"):
                raise SystemExit("There is no SARVAM_API_KEY. Put it in baxi_codes/.env (see pi/baxi.env.example)")
            client = Client(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)
        self.client = client
        self.agent = self.mail_agent = None
        self.voice = ""                                        # "deep" for the second voice
        self.bad_hints = None                                  # hint words that Saaras refused
        self.on_use = lambda product: None                     # the assistant listens, to show Sarvam at work

    def _call(self, product, estimate, fn, cost=None):
        """Checks the limits, makes the call, then records what it cost. The package retries busy errors twice."""
        day = self.today().isoformat()
        over = self.store.over_limit(day, estimate, self.settings, 0 if product.startswith("bulbul") else min(1.0, self.settings.chat_rupees * .05))
        if over:
            which, rupees = ("this conversation's", self.settings.chat_rupees) if over == "chat_limit" else ("daily", self.settings.daily_rupees)
            raise OverBudget(f"{which} limit of ₹{rupees:g} reached", over)
        try:
            result = fn()
        except AIError:
            raise
        except Exception as e:
            # Never print the request: it can hold private words. The type and code are enough.
            code = getattr(e, "status_code", "")
            refused = product == "saaras" and code == 400
            raise AIError(f"{product}: {type(e).__name__} {code}{': ' + refusal(e) if refused else ''}".strip(), "refused" if refused else kind_of(e)) from e
        self.store.add_spend(day, product, cost(result) if cost else estimate)
        if product in SHOWN:
            self.on_use(product)
        return result

    # ------------------------------------------------------------- hearing and speaking ---
    def transcribe(self, wav, keyterms=(), usual="en-IN"):
        """Returns (text, language). Saaras works out the language itself.

        codemix keeps English words in English letters, so "DBMS assignment" stays readable.
        A short clip can be mistaken for a neighbouring language; then it's heard again in the usual one.
        """
        wav = sound.louder(wav)
        if wav is None:
            return "", None
        if usual in HEARD and usual not in OWN:                # they chose Tamil: don't guess between neighbours
            return self._hear(wav, keyterms, usual)[0], usual
        text, langs = self._hear(wav, keyterms, "unknown")
        if usual == "en-IN" and len(langs) == 1 and len(text.split()) >= SWITCH_WORDS:
            from .interpreter import script_of                 # a whole sentence, written in a script only that language uses: it's no mistake
            if script_of(text) in langs:
                return text, script_of(text)
        if langs and not langs & OWN:
            text, langs = self._hear(wav, keyterms, usual)
        known = [x for x in ("kn-IN", "hi-IN", "en-IN") if x in langs]
        return text, known[0] if known else usual

    def _hear(self, wav, keyterms, lang):
        hints = hint_words(keyterms)
        words, langs = [], set()
        for clip in sound.split(wav):
            def ask(**extra):
                return self._call("saaras", sound.seconds(clip) / 60 * STT_PER_MINUTE,
                                  lambda: self.client.speech_to_text.transcribe(
                                      file=("speech.wav", clip, "audio/wav"), model=STT_MODEL, mode="codemix", language_code=lang, **extra))
            try:
                r = ask(**({"keyterms": hints} if hints and hints != self.bad_hints else {}))
            except AIError as e:
                if e.kind != "refused" or not hints or hints == self.bad_hints:
                    raise
                print("Sarvam refused", e, "- trying without the hint words")
                r = ask()                                  # the hints only help; hearing them matters more
                self.bad_hints = hints                     # that was the reason, so don't send these again
            if hints != self.bad_hints and echoes(r.transcript, hints):
                r = ask()                                  # unclear speech came back as Baxi's own list of hint words: listen again without them
            words.append((r.transcript or "").strip())
            if getattr(r, "language_code", None):
                langs.add(r.language_code)
        return " ".join(w for w in words if w), langs

    def dictate(self, wav, keyterms=()):
        """A spoken note as (tidy text, language): no "um"s, and "Tuesday, no, Wednesday" becomes Wednesday."""
        wav = sound.louder(wav)
        if wav is None:
            return "", None
        names, parts, lang = hint_words(keyterms), [], None
        for clip in sound.split(wav):
            r = self._call("dictate", sound.seconds(clip) / 60 * DICTATE_PER_MINUTE, lambda: self.client.dictate.transcribe(
                file=("note.wav", clip, "audio/wav"), language_code="auto", mode="codemix", **({"vocabulary": [{"word": w} for w in names]} if names else {})))
            parts.append((r.text or "").strip())
            lang = lang or (r.language_code if r.language_code in OWN else None)
        return " ".join(p for p in parts if p), lang

    def speak(self, text, lang):
        """Returns WAV bytes. Short repeated phrases come from a cache on the Pi, for free."""
        return sound.join([self._say(piece, lang) for piece in sentences(text)] or [sound.pack(b"\0\0" * 2000, 22050)])

    def _say(self, text, lang):
        text, lang = for_voice(words.clock_aloud(text, lang), lang)
        voice = (DEEP if self.voice == "deep" else {}).get(lang) or VOICES.get(lang, VOICES["en-IN"])
        text = re.sub(r"\bBaxi\b|बैक्सी|बक्सी|ಬ್ಯಾಕ್ಸಿ|ಬಕ್ಸಿ", NAME_ALOUD.get(lang, NAME_ALOUD["en-IN"]), text)
        path = self.cache / (hashlib.sha256(f"{TTS_MODEL}|{voice}|{lang}|{text}".encode()).hexdigest() + ".wav")
        if path.exists():
            return path.read_bytes()
        r = self._call("bulbul", len(text) / 1000 * TTS_PER_1000,
                       lambda: self.client.text_to_speech.convert(
                           text=text, language_code=lang, speaker=voice, model=TTS_MODEL,
                           output_audio_codec="wav", speech_sample_rate=22050))
        wav = base64.b64decode(r.audios[0])
        if len(text) <= 160:                 # short lines repeat; long emails are private, so not kept
            path.write_bytes(wav)
        return wav

    # ------------------------------------------------------------- thinking ---
    def _message(self, product, messages, max_tokens, **options):
        size = sum(len(m["content"]) for m in messages) + len(json.dumps(options.get("tools", "")))
        estimate = size / 2 * CHAT_IN_PER_MILLION / 1e6 + max_tokens * CHAT_OUT_PER_MILLION / 1e6
        r = self._call(product, estimate, lambda: self.client.chat.completions_v2(messages=messages, max_tokens=max_tokens, **options))
        return r.choices[0].message if r.choices else None

    def _think(self, product, messages, max_tokens, **options):
        message = self._message(product, messages, max_tokens, **options)
        return (message.content or "").strip() if message else ""

    def choose(self, job, system, user, tools, max_tokens=1200):
        """Which of our functions Sarvam 105B would call for this, in order: [(name, arguments)].
        Nothing runs here: brain.py checks every answer, and the assistant decides what happens."""
        message = self._message("sarvam-105b", [{"role": "system", "content": system}, {"role": "user", "content": user}], max_tokens,
                                model=THINK_MODEL, tools=tools, tool_choice="auto", reasoning_effort="none", temperature=0)
        out = []
        for call in (message and message.tool_calls) or []:
            try:
                args = json.loads(call.function.arguments or "{}")
            except ValueError:
                continue
            if isinstance(args, dict):
                out.append((call.function.name, args))
        return out

    def run_agent(self, job, on_step):
        """Lets the Sarvam agent start a task. The cost is worked out from the tokens it used, at 105B prices."""
        if self.agent is None:
            from .agent import SarvamAgent
            self.agent = SarvamAgent(os.environ.get("SARVAM_API_KEY", ""))
        self._run_agent(self.agent, job, on_step, 120)

    def run_mail_agent(self, job, on_step):
        """Lets the email writer make one draft."""
        from . import mail_agent as m
        if self.mail_agent is None:
            from .agent import SarvamAgent
            self.mail_agent = SarvamAgent(os.environ.get("SARVAM_API_KEY", ""), name=m.NAME, about=m.ABOUT, instructions=m.INSTRUCTIONS, settings=m.SETTINGS)
        self._run_agent(self.mail_agent, job, on_step, m.SECONDS)

    def _run_agent(self, agent, job, on_step, seconds):
        def cost(used):
            cached = used.get("cachedInputTokens") or 0
            return (((used.get("inputTokens") or 0) - cached) * CHAT_IN_PER_MILLION + cached * CHAT_CACHED_PER_MILLION
                    + (used.get("outputTokens") or 0) * CHAT_OUT_PER_MILLION) / 1e6
        self._call("sarvam-agent", 1.0, lambda: agent.run(job, on_step, seconds), cost)

    def ask(self, job, system, user, schema, max_tokens=2500, draft=None):
        """One JSON answer from Sarvam 105B that follows `schema`. draft: its own earlier answer, which `user` now wants changed."""
        earlier = [{"role": "assistant", "content": json.dumps(draft, ensure_ascii=False)}] if draft else []
        messages = [{"role": "system", "content": system}, *earlier, {"role": "user", "content": user}]
        shape = {"type": "json_schema", "json_schema": {"name": job, "strict": True, "schema": schema}}
        # It can use up its answer by thinking, so the second try doesn't think. With a draft, thinking makes it copy the draft.
        for effort in ("none", "low") if draft else ("low", "none"):
            text = self._think("sarvam-105b", messages, max_tokens, model=THINK_MODEL, response_format=shape,
                               reasoning_effort=effort,
                               temperature=0 if job in DECISIONS and effort == "low" else 0.3)
            try:
                reply = json.loads(text[text.index("{"):text.rindex("}") + 1])
                if set(schema["required"]) <= set(reply):
                    return reply
            except ValueError:
                pass
        raise AIError(f"sarvam-105b: unusable answer for {job}")

    def write(self, job, system, user, max_tokens=900):
        """A plain-text answer from Sarvam 105B, for questions about a document."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for _ in range(2):
            text = self._think("sarvam-105b", messages, max_tokens, model=THINK_MODEL, reasoning_effort="none",
                               temperature=STEADY.get(job, 0.3))
            if text:
                return text
        raise AIError(f"sarvam-105b: empty answer for {job}")

    def decide(self, state, questions):
        """{id: how likely yes is, 0 to 1} for yes-or-no questions about `state`. Prism writes no text, so there is nothing to misread."""
        asked = {key: {"type": "noul", **q} for key, q in questions.items()}
        size = len(json.dumps([state, asked], ensure_ascii=False))
        r = self._call("prism", size / 2 * DECIDE_PER_MILLION / 1e6,
                       lambda: self.client.decisions.create(model=DECIDE_MODEL, state=state, questions=asked))
        return {key: r.answers[key].noul for key in questions if key in r.answers}

    def vectors(self, texts, question=False):
        """One list of numbers for each text: close in meaning is close in numbers. The openings are the ones the model was trained with."""
        opening = "task: search result | query: " if question else "title: none | text: "
        out = []
        for i in range(0, len(texts), 32):
            batch = [opening + t for t in texts[i:i + 32]]
            r = self._call("token-factory", sum(map(len, batch)) / 2 * SEARCH_PER_MILLION / 1e6, lambda: self._search(batch))
            out += [x["embedding"] for x in sorted(r["data"], key=lambda x: x["index"])]
        return out

    def _search(self, texts):
        import httpx                                       # comes with the sarvamai package, which has no call for this yet
        r = httpx.post(SEARCH_URL, json={"model": SEARCH_MODEL, "input": texts}, timeout=30,
                       headers={"api-subscription-key": os.environ.get("SARVAM_API_KEY", "")})
        if r.status_code != 200:
            error = RuntimeError("embeddings refused")
            error.status_code = r.status_code
            raise error
        return r.json()

    def chat(self, messages, max_tokens=400):
        """A quick spoken reply from the conversational model."""
        text = self._think("105b-conversations", messages, max_tokens, model=CHAT_MODEL, temperature=0.6)
        if not text:
            raise AIError("105b-conversations: empty answer")
        return text

    def translate(self, text, lang):
        """What Baxi says, from English. Falls back to the English."""
        if lang == "en-IN" or not text:
            return text
        try:
            pieces = list(sentences(text, 900))
            done = [self._call("translate", len(text) / 1000 * TRANSLATE_PER_1000, lambda text=text: self.client.text.translate(
                input=text[:900], source_language_code="en-IN", target_language_code=lang, model=TRANSLATE_BETTER.get(lang, TRANSLATE_MODEL))) for text in pieces]
            return " ".join((r.translated_text or "").strip() for r in done).strip() or text
        except AIError as e:
            print("AI problem:", e)
            return text

    def to_english(self, text, lang):
        """What someone said, for Baxi's English rules. Never used to decide a yes (interpreter.py)."""
        done = [self._call("translate", len(piece) / 1000 * TRANSLATE_PER_1000, lambda piece=piece: self.client.text.translate(
            input=piece, source_language_code=lang, target_language_code="en-IN", model=TRANSLATE_BETTER.get(lang, TRANSLATE_MODEL))) for piece in sentences(text, 900)]
        return " ".join((r.translated_text or "").strip() for r in done).strip()

    # ------------------------------------------------------------- reading ---
    def read_document(self, data, mime, lang="en-IN", wait=150, pause=2):
        """(text, pages or None) of a photo, PDF or Word file."""
        if mime not in DOCUMENTS:
            raise AIError("document: only JPG, PNG, PDF and Word")
        pieces, pages = split_pdf(data) if mime == "application/pdf" else ([data], None)
        with ThreadPoolExecutor(3) as pool:
            each = min(PAGES_PER_JOB, -(-min(pages, MAX_PAGES) // len(pieces))) if pages else 1 if mime != WORD else 5
            texts = list(pool.map(lambda piece: self._read(piece, mime, lang, each * PAGE, wait, pause), pieces))
        return "\n".join(t for t in texts if t), pages

    def _read(self, data, mime, lang, estimate, wait, pause):
        job = self._call("document-ai", estimate, lambda: self.client.doc_ai.parse(
            file=[(DOCUMENTS[mime], data, mime)], language=lang, output_format="md"))
        end = time.monotonic() + wait
        try:
            while (state := self.client.doc_ai.get_status(job_id=job.job_id)).status not in FINISHED:
                if time.monotonic() > end:
                    raise AIError("document: took too long", "busy")
                time.sleep(pause)
            if state.status not in ("completed", "partially_completed"):
                raise AIError(f"document: {state.status}")
            result = self.client.doc_ai.get_results(job_id=job.job_id)
        except AIError:
            raise
        except Exception as e:
            raise AIError(f"document: {type(e).__name__}", kind_of(e)) from e
        return "\n".join(filter(None, (plain_block(b.text) for d in result.documents for p in d.pages
                                       for b in sorted(p.blocks, key=lambda b: b.reading_order or 0))))

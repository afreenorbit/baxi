"""Tests every Sarvam product Baxi uses, for real, with the key in .env. Costs about fifteen rupees.

    python check_sarvam.py              all of them
    python check_sarvam.py translate    only one: voice, understand, notice, chat, document, viva, translate, agent,
                                        dictate, prism, search, languages (the twenty that go through Translate), or one such as ta-IN

It uses the same code as Baxi, stops at 25 rupees, and never prints the key.
"""
import datetime as dt
import io
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "pi"))
from baxi import screens  # noqa: E402
from baxi.agent import Job  # noqa: E402
from baxi.brain import Brain  # noqa: E402
from baxi.config import Settings, read_env_file  # noqa: E402
from baxi.gcal import TZ  # noqa: E402
from baxi.interpreter import EXTRA, _figures, own_answer  # noqa: E402
from baxi.sarvam_ai import SarvamAI  # noqa: E402
from baxi.store import Store  # noqa: E402
from baxi.words import EN, HI, KN  # noqa: E402

SAID = {EN: "I need to finish my DBMS assignment by Friday.", HI: "मुझे शुक्रवार तक DBMS assignment पूरा करना है।",
        KN: "ನಾನು ಶುಕ್ರವಾರದೊಳಗೆ DBMS assignment ಮುಗಿಸಬೇಕು."}


def page_photo(due):
    """A made-up notice, drawn as a picture, so Document AI has to really read it."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1240, 900), "white")
    lines = ["Department of Computer Science", "NOTICE: DBMS assignment", "Write a report on database indexing.",
             f"Submit it by {due:%d %B %Y}, 5:00 PM.", "Attach a title page and two examples."]
    for i, line in enumerate(lines):
        ImageDraw.Draw(img).text((90, 90 + i * 130), line, fill="black", font=screens.font("latin", 48))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def main(only=()):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    read_env_file()
    now = dt.datetime.now(TZ)
    today = now.date()
    friday = today + dt.timedelta(days=(4 - today.weekday()) % 7 or 7)
    due = today + dt.timedelta(days=12)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = Store(Path(folder) / "check.db")
        ai = SarvamAI(store, Settings(data_dir=Path(folder), daily_rupees=25, chat_rupees=25), lambda: today)
        brain = Brain(ai, lambda: today)

        def voice(lang):
            wav = ai.speak(SAID[lang], lang)
            text, heard = ai.transcribe(wav, ["DBMS"], EN)
            return heard == lang and "DBMS" in text, f"spoke {len(wav) // 1000} KB, heard ({heard}): {text}"

        def understand():
            r = brain.understand(SAID[HI], HI)
            bit, steps = brain.plan({"title": r["title"], "deadline": friday.isoformat(), "about": SAID[HI]}, HI)
            return r["intent"] == "new_task" and r["deadline"] == friday and bool(bit), f"{r['title']}, due {r['deadline']}, first step: {steps[0]['text']}"

        def notice():
            r = brain.notice(f"NOTICE: DBMS assignment. Submit it by {due:%d %B %Y}, 5:00 PM. Attach a title page.", KN)
            return r["is_task"] and r["deadline"] == due and str(r["time"]) == "17:00:00", f"due {r['deadline']} {r['time']}: {r['summary']}"

        def chat():
            feeling, text, diary = brain.talk([{"role": "user", "content": "I drank 2 glasses of water and my mood is 4"}], "Their name is Asha.", EN)
            return ("water", 2.0, "") in diary and ("mood", 4.0, "") in diary, f"[{feeling}] {text} diary: {diary}"

        def document():
            text, _ = ai.read_document(page_photo(due), "image/jpeg", EN)
            r = brain.notice(text, EN)
            answer = brain.about_document({"name": "notice.jpg", "text": text}, "How many examples do I need?", EN)
            return r["deadline"] == due and "two" in (answer + text).lower(), f"read {len(text)} letters, due {r['deadline']}. Asked about it: {answer}"

        def viva():
            page = "Composting turns kitchen waste into manure. Sikkim became fully organic in 2016. Sorting wet and dry waste at home makes composting possible."
            q = brain.viva({"name": "notes.pdf", "text": page}, "Take my viva", [], HI)
            good, bad = brain.mark(q[0], q[0]["a"], HI), brain.mark(q[0], "मुझे लगता है यह क्रिकेट के बारे में है", HI)
            return len(q) == 3 and good[0] == "right" and bad[0] == "wrong", f"{' / '.join(x['q'] for x in q)}. Marked {good[0]}, then {bad[0]}: {bad[1]}"

        def translate():
            text = ai.translate("Your calendar event was changed. Please try again.", HI)
            return any("\u0900" <= c <= "\u097f" for c in text), text

        def agent():
            free = [(now.replace(hour=16, minute=0, second=0, microsecond=0) + dt.timedelta(days=d),
                     now.replace(hour=20, minute=0, second=0, microsecond=0) + dt.timedelta(days=d)) for d in (1, 2)]
            job = Job({"id": 1, "title": "DBMS report", "about": SAID[EN], "deadline": due.isoformat(), "due_time": None, "kind": "work"}, EN, now, 10, "", free)
            did = []
            ai.run_agent(job, lambda name, detail: did.append(name))
            ok = bool(job.first_page and job.steps and job.times)
            return ok, f"{', '.join(did)}. {len(job.steps)} steps, suggests {', '.join(f'{t:%a %H:%M}' for t in job.times)}"

        def dictate():
            text, heard = ai.dictate(ai.speak("Um, let's meet on Tuesday, no sorry, Wednesday, about the DBMS viva.", EN), ["DBMS"])
            return "Wednesday" in text and "Tuesday" not in text and "DBMS" in text, f"({heard}) {text}"

        def prism():
            said = "TO: Prof. Rao\nSAID: मुझे Prof. Rao से internship के बारे में पूछना है"
            true, false = "Could you please tell me more about the internship?", "I have been unwell for the past two weeks."
            found = brain._unsaid(f"Dear Prof. Rao,\n{true} {false}\nThank you,\nAsha", said)
            return found == {false}, f"never said: {found or 'nothing'}"

        def search():
            pages = [f"Chapter {i}. Water boils at a lower temperature on a mountain, as experiment {i} showed again in some detail." for i in range(900)]
            pages[880] = "The lab closes for the summer break, and the keys are kept by Mrs Fernandes in room 14."
            answer = brain.about_document({"name": "manual.pdf", "text": "\n".join(pages)}, "Who has the keys when the laboratory is shut?", EN)
            return "Fernandes" in answer, answer

        def language(lang):
            """Out and back: Baxi's question in their language, spoken, heard and turned into English again. Then their word for yes, and for no."""
            asked = "Shall I add the project review to your calendar tomorrow at 5:30 PM?"
            theirs = ai.translate(asked, lang)
            heard, _ = ai.transcribe(ai.speak(theirs, lang), ["project review"], lang)
            back = ai.to_english(heard, lang)
            said = [ai.transcribe(ai.speak(EXTRA[lang][k].split()[0] + ".", lang), [], lang)[0] for k in ("yes", "no")]
            ok = _figures(theirs) == _figures(asked) and "review" in back.lower() and [own_answer(x, lang) for x in said] == ["yes", "no"]
            return ok, f"{theirs}\n      back: {back}\n      yes and no were heard as: {' / '.join(said)}"

        jobs = {"Bulbul + Saaras, English": ("voice", lambda: voice(EN)), "Bulbul + Saaras, Hindi": ("voice", lambda: voice(HI)),
                "Bulbul + Saaras, Kannada": ("voice", lambda: voice(KN)), "Sarvam 105B, task and plan": ("understand", understand),
                "Sarvam 105B, notice": ("notice", notice), "Sarvam 105B Conversations": ("chat", chat),
                "Document AI": ("document", document), "Sarvam 105B, viva": ("viva", viva), "Translate": ("translate", translate),
                "Sarvam agent": ("agent", agent), "Dictate": ("dictate", dictate), "Sarvam Prism": ("prism", prism),
                "Token Factory, a long document": ("search", search)}
        jobs |= {f"Translate + Bulbul + Saaras, {lang}": (lang, lambda lang=lang: language(lang)) for lang in EXTRA}
        jobs = {name: job for name, (key, job) in jobs.items() if not only or key in only or ("languages" in only and key in EXTRA)}

        def run(job):
            start = time.perf_counter()
            try:
                ok, detail = job()
            except Exception as e:                       # AIError text never holds the key or private words
                ok, detail = False, f"{type(e).__name__}: {e}"
            return ok, detail, time.perf_counter() - start

        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(run, jobs.values()))
        for name, (ok, detail, seconds) in zip(jobs, results):
            print(f"{'PASS' if ok else 'FAIL'}  {name} ({seconds:.1f} s)\n      {detail}")
        print(f"\n{sum(r[0] for r in results)} of {len(results)} passed. About ₹{store.spent(today.isoformat()):.2f} spent.")
        store.db.close()
        return all(r[0] for r in results)


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1:]) else 1)

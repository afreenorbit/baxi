"""A free stand-in for Sarvam, so everything can be tried without a key or credits.

It follows simple English rules. It is NOT intelligent: never show its answers as Sarvam's,
and never report its results as accuracy.
"""
import re

from . import words
from .dates import find_day, find_days, mentions_time, read_time
from .sound import pack


def silence(seconds):
    return pack(b"\0\0" * int(16000 * seconds), 16000)


class PracticeAI:
    spends_money = False

    def __init__(self, today):
        self.today = today

    def transcribe(self, wav, keyterms=(), usual="en-IN"):
        return "", None                      # can't hear: type on the laptop page instead

    def dictate(self, wav, keyterms=()):
        return "", None

    def speak(self, text, lang):
        return silence(min(6, 1 + len(text) / 40))

    def translate(self, text, lang):
        return text

    def read_document(self, data, mime, lang="en-IN"):
        return ("NOTICE: DBMS assignment\nWrite a report on database indexing. Submit it by Friday.\n"
                "You need: a title page, two examples and a list of references."), 1

    def chat(self, messages, max_tokens=0):
        said = messages[-1]["content"]
        if m := re.search(r"(\d) glass", said):
            return f"[happy] Well done, I noted it. {{water:{m[1]}}}"
        if m := re.search(r"(?:mood is |^)(\d)$", said.strip(" .")):
            return f"[love] Thanks for telling me. {{mood:{m[1]}}}"
        return "[happy] I'm in practice mode. Tell me a task you've been avoiding."

    def write(self, job, system, user, max_tokens=0):
        if job in ("steps", "opening"):
            plan = self._plan(user.split("SAID:", 1)[-1].strip(), user)
            return plan["first_bit"] if job == "opening" else "\n".join(f"- {s['text']} | {s['minutes']}" for s in plan["steps"])
        if job == "viva":                                  # about the practice document above
            return ("Q: What topic is the report about?\nA: It is about database indexing.\nT: Database indexing\n"
                    "Q: What should the report contain besides the text?\nA: A title page, two examples and a list of references.\nT: Parts of the report\n"
                    "Q: What does a list of references tell the reader?\nA: Where the information came from.\nT: References")
        if job == "viva_mark":                             # counts matching words, nothing more
            answer, said = user.split("ANSWER:", 1)[1].split("SAID:", 1)
            want = {w for w in words.tokens(answer) if len(w) > 3}
            hit = len(want & set(words.tokens(said))) / max(1, len(want))
            return ("RIGHT" if hit >= .6 else "PARTLY" if hit >= .25 else "WRONG") + f"\nPractice marking. The answer: {answer.strip()}"
        return "Practice answer: it asks for a report on database indexing with two examples."

    def _date(self, text):
        day = find_day(text, self.today())
        return day.isoformat() if day else ""

    def choose(self, job, system, user, tools, max_tokens=0):
        out = []
        if job == "moves":                                 # the one event they name by its day, or the first
            named, said = user.split("SAID:", 1)
            wrong = re.search(r"not (?:on )?(?:the )?(\d+)", said)
            rows = [x for x in named.splitlines() if re.match(r"\d+\. ", x)]
            row = next((x for x in rows if wrong and f"-{int(wrong[1]):02d} " in x), rows[0])
            clock = read_time(said) if mentions_time(said) else None
            return [("move_event", {"number": int(row.split(".")[0]), "date": self._date(re.split(r"\bnot\b", said)[0]), "time": f"{clock:%H:%M}" if clock else ""})]
        said = user.split("SAID:", 1)[-1].strip()
        parts = words.pieces(said)
        if len(parts) > 1 and all(re.match(r"\W*\d+(st|nd|rd|th)\b", p) for p in parts[1:]):      # "on the 9th and 11th": one thing, two days
            days = find_days(said, self.today())
            clock = read_time(said)
            title = re.sub(r"^\W*(add|put)\s+|\s+(to|on) .*$", "", said, flags=re.I)
            return [("add_event", {"title": title, "said": said, "date": days[0].isoformat() if days else "", "time": f"{clock:%H:%M}" if clock else ""})]
        for part in parts:
            low, clock = part.lower(), read_time(part) if mentions_time(part) else None
            title = re.sub(r"^\W*(please |today |tomorrow |i |also )*(want to|need to|have to|must|should|finished|completed|did|will|add|put|remind me to)?\s*", "", part, flags=re.I)
            title = re.sub(r"\b(today|tomorrow|by|on|at|due|to my (list|calendar|to-?do list)|is done)\b.*$", "", title, flags=re.I).strip(" .") or part
            name = ("mark_done" if words.is_finished(part) else "add_event" if re.search(r"\b(class|meeting|call with|exam|quiz|appointment|calendar)\b", low) and clock
                    else "add_learning" if re.search(r"\b(learn|study|revise|practi[sc]e)\b", low)
                    else "add_task" if re.search(r"\b(assignment|report|submit|application|project)\b", low) else "add_todo")
            out.append((name, {"title": title[:48], "said": part, "date": self._date(part), "time": f"{clock:%H:%M}" if clock else ""}))
        return out

    def ask(self, job, system, user, schema, max_tokens=0, draft=None):
        if draft:
            return self._revise(user, draft["body"])
        said = user.split("SAID:", 1)[-1].strip()
        return getattr(self, "_" + job)(said, user)

    def _understand(self, said, user):
        low = said.lower()
        out = dict(intent="chat", title="", kind="work", recipient="", about=said, deadline=self._date(said), time="")
        if re.search(r"(what|show).*(task|next|do i have|list|my day|today)|my tasks", low):
            out["intent"] = "hear_tasks"
        elif re.search(r"\b(forget|delete|remove) (this|that|the) (task|one)\b", low):
            out["intent"] = "forget_task"
        elif re.search(r"\bviva\b|\b(ask|asking|test|quiz) (me|my)\b|\bquestions\b.*\b(document|pdf)\b", low):
            out["intent"] = "viva"
        elif re.search(r"\b(my calendar|event|appointment)\b|^(move|shift)\b", low):
            out["intent"] = "calendar"
        elif re.search(r"\b(stuck|avoiding this)\b", low):
            out["intent"] = "stuck"
        elif re.match(r"(no,? )?(it'?s |it is |due )?(on |by )?(\d{4}-|tomorrow|mon|tue|wed|thu|fri|sat|sun)", low):
            out["intent"] = "change_date"
        elif re.search(r"\b(start|begin|ready)\b", low) and len(low.split()) < 8:
            out["intent"] = "start"
        elif re.search(r"\b(have to|need to|must|want to|should|avoid|due|finish|write|email|book|find)\b", low):
            out["intent"] = "new_task"
            if m := re.search(r"(?:e-?mail|mail|write to) (?:to )?(?:my )?((?:prof\.? |dr\.? )?\w+)", low):
                out.update(kind="email", recipient=m[1].title(), title=f"email to {m[1].title()}")
            elif re.search(r"\b(free time|time (for|to)|slot|calendar)\b", low):
                out.update(kind="time", title=re.sub(r".*time (for|to) ", "", low).strip(" .") or "study time")
            else:
                t = re.sub(r"^.*?\b(have to|need to|must|want to|should)\b", "", said, flags=re.I)
                t = re.sub(r"^\s*(finish|write|do|complete|submit|prepare)\s+(the |my |a )?", "", t, flags=re.I)
                t = re.sub(r"^\s*(my|the)\s+", "", t, flags=re.I)
                out["title"] = re.split(r"\b(?:(?:is|are) )?(?:by|due|before|on)\b|,", t.strip(" ."))[0].strip()[:40] or said[:40]
        return out

    def _sense(self, said, user):
        """Knows only one thing: how much water is too much."""
        m = re.search(r"(\d+)\s*(?:l|litres?|liters?)\b", said, re.I)
        bad = bool(m) and int(m[1]) > 4
        return {"verdict": "unsafe" if bad else "fine", "spread": "yes" if re.search(r"\bwater\b", said) else "no",
                "why": "That is far more water than a body can use in a day" if bad else "",
                "better": "Drink about 2 litres through the day, one glass at a time" if bad else said, "title": "2 litres of water" if bad else said[:40]}

    def _put_off(self, said, user):
        things = []
        for part in words.pieces(said) or [said]:
            r = self._understand(part, "") if re.search(r"mail|write to", part, re.I) else {}
            t = re.sub(r"^(i|my|the|to|have to|need to)\s+", "", part.strip(" ."), flags=re.I)
            things.append({"title": t[:40], "kind": "email" if r.get("recipient") else "small" if re.search(r"\b(call|book|buy|pay)\b", part, re.I) else "work",
                           "recipient": r.get("recipient", ""), "said": part})
        return {"things": [] if "?" in said else things}

    def _calendar(self, said, user):
        low = said.lower()
        action = "delete" if re.search(r"\b(delete|remove|cancel)\b", low) else "add" if re.search(r"\b(add|put|book)\b", low) or "SO FAR" in user else "move" if re.search(r"\b(move|shift)\b", low) else "list"
        m = re.search(r"\b(?:add|put|book|delete|remove|cancel|move|shift)\s+(?:the |an? |my )?(.+?)\s+(?:to|from|on|in|at|tomorrow|today)\b", said, re.I)
        clock = read_time(said)
        return {"action": action, "title": m[1] if m else "", "date": self._date(said), "time": f"{clock:%H:%M}" if clock else "", "minutes": 30}

    def _plan(self, said, user):
        return {"first_bit": "1. What is it about?\n2. Two examples\n3. What I learned",
                "steps": [{"text": "Write one line under each heading in the outline", "minutes": 10},
                          {"text": "Fill in the first example", "minutes": 10},
                          {"text": "Fill in the second example", "minutes": 10},
                          {"text": "Read it once and submit it", "minutes": 10}]}

    def _email(self, said, user):
        return {"subject": "A quick question", "body": "Hello,\n\nI am writing about the matter we discussed. "
                "Could you please let me know the next step?\n\nThank you."}

    def _fill(self, said, user):
        m = re.search(r"\b(?:is|it's)\s+(.+)$", said.strip(" ."), re.I)
        return {"blank0": m[1] if m else "", "more": False}

    def _revise(self, change, body):
        if words.wants_shorter(change):                    # leaves out one sentence
            return {"subject": "A quick question", "body": re.sub(r"(?<=\n\n)[^\n]+?[.?!।]\s", "", body, count=1) + "\n\n(Practice change)"}
        return {"subject": "A quick question", "body": body + "\n\n(Practice change: " + change.strip()[:80] + ")"}

    def _notice(self, said, user):
        date = self._date(said.split("Submit")[-1])
        quote = next((ln for ln in said.splitlines() if "submit" in ln.lower()), "") if date else ""
        return {"title": "DBMS assignment", "summary": "It asks for a report on database indexing",
                "deadline": date, "time": "", "deadline_words": quote, "is_task": True, "points": ["A report on database indexing", "Two examples"], "needs": ["a title page", "two examples", "references"],
                "is_form": False}

    def _smaller(self, said, user):
        return {"step": "Open the file and write only the title", "tip": "You only need headings today, not full answers"}

    def _reason(self, said, user):
        return {"reason": "unclear"}

    def _after_call(self, said, user):
        last = [x[8:] for x in user.splitlines() if x.startswith("PERSON: ")][-1]
        what = ("finished" if words.is_finished(last) else "time" if mentions_time(last) else "start" if words.answer(last) == "yes" or words.starts_now(last)
                else "stuck" if words.reason(last) else "later")
        return {"decision": what, "reason": words.reason(last) or "unclear"}

"""Each person's private wellness diary: water, mood, notes and time at the desk.

It lives in the same file on the Pi as their tasks, and only they can see it.
Baxi is a companion, not a medical device.
"""
import datetime as dt
from html import escape

SIT, EYES, WATER, MOOD_AFTER = 50, 20, 60, 10     # minutes


class Wellness:
    def __init__(self, store, now):
        self.store, self.now = store, now
        self.told = {}                             # person -> {reminder: when Baxi last gave it}

    # ---- writing ----
    def add(self, person, kind, num=None, text=""):
        if kind == "mood":
            num = max(1, min(5, round(float(num))))
        if kind == "water":
            num = max(.5, min(5, float(num or 1)))
        self.store.add_wellness(self.now().timestamp(), person, kind, num, str(text).strip()[:4000])

    def got_up(self, person, sat_since):
        self.told.pop(person, None)
        minutes = (self.now().timestamp() - sat_since) / 60
        if minutes >= 1:
            self.add(person, "sat", minutes)

    # ---- reading ----
    def day(self, person, date, sat_since=None):
        a = dt.datetime.combine(date, dt.time(), self.now().tzinfo).timestamp()
        rows = self.store.wellness(person, a, a + 86400)
        pick = lambda kind: [r for r in rows if r["kind"] == kind]
        sat = [r["num"] for r in pick("sat")]
        if sat_since and date == self.now().date():
            sat.append((self.now().timestamp() - max(sat_since, a)) / 60)
        moods = [r["num"] for r in pick("mood")]
        water = sum(r["num"] for r in pick("water"))
        return {"date": date, "water": int(water) if water == int(water) else water, "mood": int(moods[-1]) if moods else None,
                "mood_avg": round(sum(moods) / len(moods), 1) if moods else None, "sitting": int(sum(sat)),
                "longest": int(max(sat, default=0)), "breaks": max(0, len(sat) - 1),
                "notes": [(r["ts"], r["text"]) for r in pick("journal")]}

    def summary(self, person, sat_since=None):
        d = self.day(person, self.now().date(), sat_since)
        return (f"Today: {d['water']} glasses of water; mood {d['mood'] or 'not given'}{'/5' if d['mood'] else ''}; "
                f"{d['sitting']} minutes at the desk; {d['breaks']} breaks.")

    # ---- gentle reminders ----
    def nudge(self, person, sat_since):
        """The one reminder that is due now, or None. Never two within 5 minutes."""
        now, told = self.now(), self.told.setdefault(person, {})
        t = now.timestamp()
        since = lambda key: (t - told.get(key, sat_since)) / 60
        if t - max(told.values(), default=0) < 300:
            return None
        sat = (t - sat_since) / 60
        drank = self.store.last_wellness(person, "water")
        today = self.day(person, now.date())
        if since("sit") >= SIT:
            key = "sit"
        elif (now.hour, now.minute) >= (22, 30) and "late" not in told:
            key = "late"
        elif sat >= MOOD_AFTER and now.hour >= 10 and not today["mood"] and not self.store.claimed(f"mood:{person}:{now.date()}"):
            key = "mood"
            self.store.claim(f"mood:{person}:{now.date()}")
        elif sat >= 20 and since("water") >= (WATER if "water" in told else 20) and (not drank or t - drank >= WATER * 60):
            key = "water"
        elif since("eyes") >= EYES:
            key = "eyes"
        else:
            return None
        told[key] = t
        if key == "sit":
            told["eyes"] = t                       # standing up rests your eyes too
        return key

    # ---- the weekly page ----
    def report(self, person, sat_since=None):
        today = self.now().date()
        days = [self.day(person, today - dt.timedelta(days=i), sat_since) for i in range(6, -1, -1)]
        most_water, most_sat = max([d["water"] for d in days] + [8]), max([d["sitting"] for d in days] + [240])
        hours = lambda m: f"{m // 60}h {m % 60}m"
        bar = lambda v, top: f"<i><b style='width:{min(100, v / top * 100):.0f}%'></b></i>"
        rows = "".join(f"<tr><td>{d['date']:%a %d}<td>{bar(d['water'], most_water)}{d['water']} glasses<td>{bar(d['sitting'], most_sat)}"
                       f"{hours(d['sitting'])}, longest {hours(d['longest'])}<td>{d['breaks']}<td>{d['mood_avg'] or '-'}" for d in days)
        moods = [d["mood_avg"] for d in days if d["mood_avg"]]
        cards = [("Water this week", f"{sum(d['water'] for d in days)} glasses"), ("At the desk", hours(sum(d["sitting"] for d in days))),
                 ("Average mood", f"{sum(moods) / len(moods):.1f} out of 5" if moods else "not given")]
        notes = "".join(f"<li>{dt.datetime.fromtimestamp(ts, self.now().tzinfo):%a %d, %H:%M}: {escape(text)}"
                        for d in days for ts, text in d["notes"]) or "<li>Nothing noted this week."
        return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(person)}'s week</title><style>
@font-face{{font-family:"Shantell Sans";src:url(/baxi_font.woff2) format("woff2");font-weight:400 800}}
body{{font:500 16px/1.5 "Shantell Sans","Nirmala UI",system-ui,sans-serif;background:#ffa840;color:#17120c;max-width:940px;margin:auto;padding:24px}}
h1{{font-size:36px;margin:0 0 16px}} .cards{{display:flex;gap:14px;flex-wrap:wrap}} .cards p,table,ul{{background:#fffdf7;border:4px solid #17120c;border-radius:18px 26px 16px 28px/26px 16px 28px 18px}}
.cards p{{background:#f6d776;padding:14px 18px;flex:1;min-width:150px;margin:0}} .cards strong{{display:block;font-size:24px}}
table{{width:100%;border-spacing:0;margin:20px 0;padding:6px 12px}} td,th{{padding:9px;text-align:left;font-size:15px}} td{{border-top:2px solid #d9cfc6}} ul{{margin:0 0 16px;padding:14px 18px 14px 38px}}
i{{display:block;background:#fff;border:2px solid #17120c;border-radius:7px;height:14px;margin-bottom:4px;overflow:hidden}} i b{{display:block;height:100%;background:#ff6256}}
</style><h1>{escape(person)}'s week</h1><div class="cards">{''.join(f'<p>{a}<strong>{b}</strong></p>' for a, b in cards)}</div>
<table><tr><th>Day<th>Water<th>Desk time<th>Breaks<th>Mood{rows}</table><h2>Notes</h2><ul>{notes}</ul>
<p>Kept only on Baxi. Baxi is a companion, not a medical device.</p></html>"""

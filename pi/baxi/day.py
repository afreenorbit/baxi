"""The day at a glance, and what you're doing right now. Plain rules, no AI, everything stays on the Pi.

Board      today's events, to-dos, learning goals and whatever is due, with ticks for what's finished
look()     what kind of day it is, so the screen starts differently each day
Activity   one word from the laptop, such as "code" or "fun", and how long the keyboard has been still
"""
import datetime as dt

KINDS = ("code", "write", "read", "learn", "meeting", "fun", "other")     # all the laptop may send
FRESH = 20                  # seconds until the laptop's last word is too old to use
DRIFT, DRIFT_AGAIN = 45, 300      # seconds of "fun" in a session before Baxi asks, and before it asks again
AWAY, STILL = 20, 300       # seconds without you before a session pauses; without a key before Baxi gets sleepy
LIST = ("todo", "learn")    # kinds that belong to a day's list, not to a piece of work


def board(store, person, now, events, say_clock, name_of, starts):
    """[{id, clock, title, mark, kind, due}] for today: what's still to come first, then what's done."""
    today, items = now.date().isoformat(), []
    for e in events:
        start, all_day = starts(e)
        if start.date() == now.date() and (all_day or start >= now):
            items.append({"id": None, "clock": "" if all_day else say_clock(start), "title": name_of(e), "mark": "event",
                          "kind": "event", "due": False, "at": "" if all_day else f"{start:%H:%M}"})
    for t in store.open_tasks(person):
        mine = t["kind"] in LIST and t["deadline"] and t["deadline"] <= today          # yesterday's leftovers stay on the list
        if mine or t["deadline"] == today:
            if not mine:                    # its own event, if there is one, would say the same thing twice
                items = [i for i in items if not (i["kind"] == "event" and t["title"].casefold() in i["title"].casefold())]
            clock = dt.datetime.combine(now.date(), dt.time.fromisoformat(t["due_time"])) if t["due_time"] else None
            items.append({"id": t["id"], "clock": say_clock(clock) if clock else "", "title": t["title"], "mark": "open",
                          "kind": t["kind"], "due": t["kind"] not in LIST,
                          "at": t["due_time"] or ("~" if t["kind"] in LIST else "")})         # due some time today: first
    items.sort(key=lambda i: (not i["at"], i["at"]) if i["at"] else (False, ""))
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    since = store.clock() - (now - midnight).total_seconds()
    items += [{"id": t["id"], "clock": "", "title": t["title"], "mark": "done", "kind": t["kind"], "due": False, "at": ""}
              for t in store.done_since(person, since)]
    return items


def look(items):
    """done, due, busy, learn, plain or free."""
    left = [i for i in items if i["mark"] != "done"]
    if items and not left:
        return "done"
    if any(i["due"] for i in left):
        return "due"
    if sum(i["mark"] == "event" for i in left) >= 3 or len(left) >= 5:
        return "busy"
    if any(i["kind"] == "learn" for i in left):
        return "learn"
    return "plain" if left else "free"


FACES = {"done": "love", "due": "surprised", "busy": "neutral", "learn": "happy", "plain": "happy", "free": "happy"}


class Activity:
    """What the laptop last said, for whoever is sitting here. Kept in memory only."""

    def __init__(self, clock):
        self.clock = clock
        self.reset()

    def reset(self):
        self.kind, self.since, self.at, self.still = "", 0.0, -1e9, 0.0

    def report(self, kind, still):
        now = self.clock()
        if kind != self.kind or now - self.at > FRESH:
            self.kind, self.since = kind, now
        self.at, self.still = now, still

    def now(self):
        """(kind, seconds on it, seconds without a key), or ("", 0, 0) if the laptop has said nothing lately."""
        t = self.clock()
        return (self.kind, t - self.since, self.still) if t - self.at <= FRESH else ("", 0.0, 0.0)

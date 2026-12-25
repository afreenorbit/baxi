"""Turns a spoken calendar request into ONE checked action. It never changes the calendar itself:
the assistant asks for a clear yes first, then adds or deletes exactly what was read out.
"""
import datetime as dt

from .gcal import TZ, clean_title


def starts(event):
    """(start, all_day) of a Google event."""
    when = event["start"]
    if "dateTime" in when:
        return dt.datetime.fromisoformat(when["dateTime"].replace("Z", "+00:00")).astimezone(TZ), False
    return dt.datetime.fromisoformat(when["date"]).replace(tzinfo=TZ), True


def prepare(request, calendar, now):
    """request: the checked answer of Brain.calendar. Returns one of:

    ("missing", what)              a title, day or time wasn't given
    ("past", when)                 that time has gone
    ("add", {title, start, minutes})   ("delete", event)   ("choose", [events])
    ("list", (day, [events]))      ("many", None)          ("none", day)
    """
    action, title, day, clock = request["action"], request["title"], request["day"], request["time"]
    if action == "add":
        if not title or not day or not clock:
            return "missing", "title" if not title else "day" if not day else "time"
        start = dt.datetime.combine(day, clock, now.tzinfo)
        if start < now:
            return "past", start
        return "add", {"title": title, "start": start, "minutes": request["minutes"]}
    if action == "move":
        return "move", title
    if not day:
        return "missing", "day"
    if action == "delete" and not title:
        return "missing", "title"
    if action == "list":
        events = calendar.find_day(day, everything=True)
    else:                                                  # only their own calendar can be changed
        events = calendar.find_day(day, title, f"{clock:%H:%M}" if clock else "")
    if not events:
        return "none", day
    if action == "list":
        return "list", (day, events)
    if len(events) == 1:
        return "delete", events[0]
    return ("choose", events) if len(events) <= 5 else ("many", None)


def name(event):
    return clean_title(event.get("summary"))


_NUMBERS = {1: "one first ek pehla ondu modala एक पहला पहली ಒಂದು ಮೊದಲ ಮೊದಲನೇ", 2: "two second do doosra eradu दो दूसरा दूसरी ಎರಡು ಎರಡನೇ",
            3: "three third teen teesra mooru तीन तीसरा तीसरी ಮೂರು ಮೂರನೇ", 4: "four fourth char chautha naalku चार चौथा चौथी ನಾಲ್ಕು ನಾಲ್ಕನೇ",
            5: "five fifth paanch aidu पाँच पांच पाँचवाँ ಐದು ಐದನೇ"}


def chosen(tokens, how_many):
    """"option two" -> 2, or None if it isn't clear."""
    hits = {n for n, names in _NUMBERS.items() for t in tokens if t == str(n) or t in names.split()}
    if len(hits) == 2 and 1 in hits and "one" in tokens:         # "the second one"
        hits.discard(1)
    return hits.pop() if len(hits) == 1 and max(hits) <= how_many else None

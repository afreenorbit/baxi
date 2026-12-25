"""
Google Calendar for BAXI: add events by voice and warn 20 and 5 minutes before them.

Needs ~/baxi/google_token.json, made once on the laptop by authorize_google.py.
Without that file BAXI runs normally and the calendar simply stays off.
"""
import datetime as dt
import os
import re
import threading
import time
import uuid
from zoneinfo import ZoneInfo

TOKEN_PATH = os.path.expanduser(os.environ.get("BAXI_GOOGLE_TOKEN", "~/baxi/google_token.json"))
TZ_NAME = os.environ.get("BAXI_TZ", "Asia/Kolkata")
TZ = ZoneInfo(TZ_NAME)
OTHER_CALENDARS_EVERY = 3600                                                   # seconds
NOT_EVENTS = re.compile(r"#(holiday|contacts|weather)@|addressbook#")          # holidays and birthdays don't make anyone busy
ALERT_MINUTES = (20, 5, 0) if os.environ.get("BAXI_ALERT_AT_START") == "1" else (20, 5)
ALERT_WINDOW = 2        # an alert can fire up to this many minutes late
LOOK_AHEAD_HOURS = 48


def failure_message(error):
    status = getattr(getattr(error, "resp", None), "status", None)
    if type(error).__name__ == "RefreshError" or status == 401:
        return "Google Calendar sign-in has expired or was revoked. Please sign in again on your laptop and copy the new token to the Pi."
    if status == 403:
        return "Google refused Calendar access. Please check Calendar API permissions, quotas and whether this event can be changed."
    if status == 412:
        return "That event changed since I showed it to you. Nothing was deleted. Please ask again."
    return "I couldn't confirm the Calendar operation. Please check Google Calendar before trying again."


def clean_title(text):
    """Calendar titles are spoken and shown to the AI, so strip anything tag-like."""
    return re.sub(r"[\[\]{}|]", " ", text or "").strip()[:120] or "Untitled event"


def parse_spec(spec):
    """'Dentist|YYYY-MM-DD 17:00|30' -> (title, start, minutes). Raises ValueError."""
    parts = [p.strip() for p in spec.split("|")]
    if len(parts) < 2 or not parts[0]:
        raise ValueError("expected title|YYYY-MM-DD HH:MM|minutes")
    start = dt.datetime.strptime(parts[1], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    minutes = 30
    if len(parts) > 2 and parts[2]:
        minutes = max(5, min(int(float(parts[2])), 480))
    return clean_title(parts[0]), start, minutes


def first_gap(busy, minutes, now, before, day_start=9, day_end=21):
    """First free slot of this length on a half-hour mark in the daytime, or None.

    busy = [(start, end)] as timezone-aware datetimes. The slot must END by `before`.
    """
    length = dt.timedelta(minutes=minutes)
    t = now.replace(second=0, microsecond=0) + dt.timedelta(minutes=30)
    t += dt.timedelta(minutes=-t.minute % 30)
    while t + length <= before:
        close = t.replace(hour=day_end, minute=0)
        if t.hour < day_start:
            t = t.replace(hour=day_start, minute=0)
        elif t + length > close:
            t = (t + dt.timedelta(days=1)).replace(hour=day_start, minute=0)
        elif any(a < t + length and b > t for a, b in busy):
            t += dt.timedelta(minutes=30)
        else:
            return t
    return None


def gaps(busy, minutes, now, before, day_start=9, day_end=21):
    """Every free stretch of at least this length in the daytime: [(start, end)]. Starts are on half hours."""
    t = now.replace(second=0, microsecond=0) + dt.timedelta(minutes=30)
    t += dt.timedelta(minutes=-t.minute % 30)
    out, half, length = [], dt.timedelta(minutes=30), dt.timedelta(minutes=minutes)
    while t + half <= before:
        free = day_start <= t.hour < day_end and not any(a < t + half and b > t for a, b in busy)
        if free and out and out[-1][1] == t:
            out[-1][1] = t + half
        elif free:
            out.append([t, t + half])
        t += half
    return [(a, b) for a, b in out if b - a >= length]


def moment(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def spoken_when(start, now):
    days = (start.date() - now.date()).days
    day = "today" if days == 0 else "tomorrow" if days == 1 else \
        f"{start.strftime('%A')} {start.day} {start.strftime('%B')}"
    clock = start.strftime("%I:%M %p").lstrip("0")
    return f"{day} at {clock}"


class Calendar:
    def __init__(self, service=None, token_path=TOKEN_PATH):
        self.service = service or self._connect(token_path)
        self.upcoming = []
        self.others, self.others_at = [], None             # their other calendars, such as contests or classes
        self.lock = threading.Lock()   # the Google client is not thread-safe

    @staticmethod
    def _connect(path):
        import google_auth_httplib2
        import httplib2
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(path)         # with whatever they allowed
        http = google_auth_httplib2.AuthorizedHttp(creds, http=httplib2.Http(timeout=15))
        return build("calendar", "v3", http=http, cache_discovery=False)

    def _ids(self):
        """Their own calendar first, then the others they have ticked in Google Calendar. Call this holding the lock.
        Baxi only reads the others. An older sign-in may not allow the list; then it's just their own."""
        if self.others_at is None or time.monotonic() - self.others_at > OTHER_CALENDARS_EVERY:
            self.others_at = time.monotonic()
            try:
                found = self.service.calendarList().list(maxResults=100).execute().get("items", [])
                self.others = [c["id"] for c in found if c.get("selected") and not c.get("primary") and not NOT_EVENTS.search(c["id"])][:15]
            except Exception as error:
                print("Only the main calendar can be read:", type(error).__name__)
        return ["primary", *self.others]

    def _each(self, ids, start, end, **more):
        """Events from these calendars, all pages, or an error. One broken shared calendar doesn't stop the rest."""
        for name in ids:
            page = None
            try:
                for _ in range(20):
                    kwargs = dict(calendarId=name, timeMin=start.isoformat(), timeMax=end.isoformat(), singleEvents=True,
                                  orderBy="startTime", maxResults=250, **more, **({"pageToken": page} if page else {}))
                    result = self.service.events().list(**kwargs).execute()
                    yield from result.get("items", [])
                    page = result.get("nextPageToken")
                    if not page:
                        break
                else:
                    raise RuntimeError("Too many events; search could not finish")
            except Exception as error:
                if name == "primary":
                    raise
                print("One of the other calendars couldn't be read:", type(error).__name__)

    def refresh(self, now=None):
        now = now or dt.datetime.now(TZ)
        end = now + dt.timedelta(hours=LOOK_AHEAD_HOURS)
        with self.lock:
            events = []
            for item in self._each(self._ids(), now, end):
                when = item.get("start", {})
                title = clean_title(item.get("summary"))
                if "dateTime" in when:
                    start = dt.datetime.fromisoformat(when["dateTime"].replace("Z", "+00:00")).astimezone(TZ)
                    events.append({"id": item["id"], "title": title, "start": start, "all_day": False})
                elif "date" in when:
                    start = dt.datetime.fromisoformat(when["date"]).replace(tzinfo=TZ)
                    events.append({"id": item["id"], "title": title, "start": start, "all_day": True})
            self.upcoming = sorted(events, key=lambda e: e["start"])

    def free_slot(self, minutes, now=None, before=None):
        """First free daytime slot in the next 7 days that ends by `before`. Raises on errors."""
        now = now or dt.datetime.now(TZ)
        before = min(before or now + dt.timedelta(days=7), now + dt.timedelta(days=7))
        if before <= now:
            return None
        return first_gap(self._busy(now, before), minutes, now, before)

    def _busy(self, start, end):
        """[(start, end)] of everything in all their calendars that isn't marked as free."""
        with self.lock:
            return [(moment(e["start"]["dateTime"]), moment(e["end"]["dateTime"])) for e in self._each(self._ids(), start, end)
                    if e.get("start", {}).get("dateTime") and e.get("end", {}).get("dateTime")
                    and e.get("status") != "cancelled" and e.get("transparency") != "transparent"]

    def free_times(self, minutes, now=None, before=None):
        """All free daytime stretches of at least this length in the next 7 days, up to `before`. Raises on errors."""
        now = now or dt.datetime.now(TZ)
        before = min(before or now + dt.timedelta(days=7), now + dt.timedelta(days=7))
        return gaps(self._busy(now, before), minutes, now, before) if before > now else []

    def is_free(self, start, minutes):
        end = start + dt.timedelta(minutes=minutes)
        return not any(a < end and b > start for a, b in self._busy(start, end))

    def add(self, spec, now=None):
        """Creates the event. Returns (ok, sentence BAXI should say)."""
        now = now or dt.datetime.now(TZ)
        try:
            title, start, minutes = parse_spec(spec)
        except ValueError:
            return False, "I couldn't work out the date and time for that. Please tell me again."
        if start < now - dt.timedelta(minutes=1):
            return False, f"That time, {spoken_when(start, now)}, has already passed. What time did you mean?"
        end = start + dt.timedelta(minutes=minutes)
        body = {
            "id": uuid.uuid4().hex,
            "summary": title,
            "start": {"dateTime": start.isoformat(), "timeZone": TZ_NAME},
            "end": {"dateTime": end.isoformat(), "timeZone": TZ_NAME},
        }
        # Avoid duplicate events when the user repeats a request after a slow reply.
        try:
            matches = self.find_day(start.date(), title)
            for existing in matches:
                old_start = existing.get("start", {}).get("dateTime")
                old_end = existing.get("end", {}).get("dateTime")
                if old_start and old_end:
                    a = dt.datetime.fromisoformat(old_start.replace("Z", "+00:00"))
                    b = dt.datetime.fromisoformat(old_end.replace("Z", "+00:00"))
                    if a == start and b == end:
                        return True, f"{title} is already on your calendar for {spoken_when(start, now)}. I didn't add a duplicate."
        except Exception as error:
            print("Calendar duplicate check failed:", type(error).__name__)
            return False, failure_message(error)
        try:
            with self.lock:
                self.service.events().insert(calendarId="primary", body=body).execute()
        except Exception as error:
            print("Calendar add failed:", type(error).__name__)
            # An insert timeout can occur after Google saved it. Look up our own ID;
            # never blindly repeat a write or claim failure when the result is unknown.
            try:
                with self.lock:
                    saved = self.service.events().get(calendarId="primary", eventId=body["id"]).execute()
                if saved.get("status") == "cancelled":
                    return False, failure_message(error)
            except Exception:
                return False, failure_message(error)
        try:
            self.refresh(now)
        except Exception as error:
            print("Calendar refresh failed:", type(error).__name__)
        return True, f"Done. {title} is on your calendar for {spoken_when(start, now)}."

    def find_day(self, day, title="", clock="", everything=False):
        """Read a whole local day, expanding recurring events into single occurrences.

        Match the exact title ignoring case/spacing. Never select an arbitrary
        first result. Exhaust pagination, or fail before offering deletion.
        everything=True also looks in their other calendars. Never use that to delete.
        """
        start = dt.datetime.combine(day, dt.time.min, TZ)
        end = start + dt.timedelta(days=1)
        key = " ".join(title.casefold().split())
        items = []
        with self.lock:
            for item in self._each(self._ids() if everything else ["primary"], start, end, showDeleted=False):
                if item.get("status") == "cancelled":
                    continue
                when = item.get("start", {})
                if "dateTime" in when:
                    when_dt = moment(when["dateTime"]).astimezone(TZ)
                    # Google's timeMin filters by event END; exclude previous-day overlaps.
                    if when_dt.date() != day or (clock and when_dt.strftime("%H:%M") != clock):
                        continue
                elif when.get("date") != day.isoformat() or clock:
                    continue
                if key and " ".join(item.get("summary", "").casefold().split()) != key:
                    continue
                items.append(item)
        # In time order across calendars, whole-day events first.
        return sorted(items, key=lambda e: moment(e["start"]["dateTime"]).timestamp() if "dateTime" in e.get("start", {}) else 0)

    def find_coming(self, title, now, days=60):
        """Events of their own in the coming days whose name holds every word of `title`, soonest first."""
        wanted = {w for w in re.findall(r"\w+", title.casefold()) if len(w) > 2} or {title.casefold().strip()}
        with self.lock:
            items = [e for e in self._each(["primary"], now, now + dt.timedelta(days=days), showDeleted=False)
                     if e.get("status") != "cancelled" and "dateTime" in e.get("start", {})
                     and all(w in (e.get("summary") or "").casefold() for w in wanted)]
        return sorted(items, key=lambda e: moment(e["start"]["dateTime"]))[:5]

    def delete_selected(self, selected):
        """Delete only a previously displayed occurrence, after explicit confirmation."""
        try:
            event_id, etag = selected["id"], selected.get("etag")
            if not etag:
                return False, "I couldn't verify that event's version. Nothing was deleted. Please ask again."
            with self.lock:
                current = self.service.events().get(calendarId="primary", eventId=event_id).execute()
                if current.get("status") == "cancelled":
                    self.upcoming = [e for e in self.upcoming if e["id"] != event_id]
                    return True, "That event is already removed from your calendar."
                if current.get("etag") != etag:
                    return False, "That event changed since I showed it to you. Nothing was deleted. Please ask again."
                req = self.service.events().delete(calendarId="primary", eventId=event_id,
                                                  sendUpdates="all")
                req.headers["If-Match"] = etag
                req.execute()
                # Drop immediately so the background loop won't use a stale reminder.
                self.upcoming = [e for e in self.upcoming if e["id"] != event_id]
        except Exception as error:
            print("Calendar delete failed:", type(error).__name__)
            return False, failure_message(error)
        try:
            self.refresh()
        except Exception as error:
            print("Calendar refresh failed:", type(error).__name__)
        return True, f"Removed {clean_title(selected.get('summary'))} from your calendar."

    def has_upcoming(self, event_id):
        with self.lock:
            return any(e["id"] == event_id for e in self.upcoming)

    def due_alerts(self, now=None):
        """Returns [(key, minutes, event)] for alerts whose time has come."""
        now = now or dt.datetime.now(TZ)
        due = []
        with self.lock:
            upcoming = list(self.upcoming)
        for event in upcoming:
            if event["all_day"]:
                continue
            left = (event["start"] - now).total_seconds() / 60
            for minutes in ALERT_MINUTES:
                if minutes - ALERT_WINDOW < left <= minutes:
                    due.append((f"{event['id']}:{event['start'].isoformat()}:{minutes}", minutes, event))
        return due

    def summary(self, now=None):
        """Short plain-text list of upcoming events for the AI."""
        now = now or dt.datetime.now(TZ)
        with self.lock:
            upcoming = list(self.upcoming)
        if not upcoming:
            return "No calendar events in the next 48 hours."
        items = []
        for e in upcoming[:10]:
            when = e["start"].strftime("%a %d %b") + (" all day" if e["all_day"] else e["start"].strftime(" %H:%M"))
            items.append(f"{when}: {e['title']}")
        return "Upcoming calendar events: " + "; ".join(items) + "."

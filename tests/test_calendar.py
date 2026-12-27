"""Google Calendar, with a pretend Google: nothing is added or deleted without a clear yes."""
import copy
import datetime as dt
import json
from types import SimpleNamespace as NS

import link
import pytest
from baxi.practice_ai import PracticeAI
from baxi.gcal import TZ, TZ_NAME, Calendar
from baxi_server import watch_calendar
from conftest import START, FakeCalendar, Robot

DAY = START.date() + dt.timedelta(days=2)              # Wednesday
STAMP = f"{DAY} 17:00"


def event(id="one", title="Project meeting", hour=17, day=DAY, **kw):
    start = dt.datetime.combine(day, dt.time(hour), TZ)
    return dict(id=id, summary=title, etag="v1", status="confirmed", start={"dateTime": start.isoformat()},
                end={"dateTime": (start + dt.timedelta(minutes=30)).isoformat()}, **kw)


class HTTPError(Exception):
    def __init__(self, status):
        self.resp = NS(status=status)


class Request:
    def __init__(self, fn):
        self.fn, self.headers = fn, {}
    def execute(self):
        return self.fn(self)


class Service:
    def __init__(self, items=()):
        self.items = {e['id']: copy.deepcopy(e) for e in items}
        self.inserted, self.deleted, self.listed = [], [], []
        self.timeout_after_insert = self.fail_insert = self.fail_delete = False
        self.pages = None
    def events(self):
        return self
    def list(self, **kw):
        self.listed.append(kw)
        def run(_):
            if self.pages is not None:
                return copy.deepcopy(self.pages[int(kw.get('pageToken', '0'))])
            return {'items': copy.deepcopy(list(self.items.values()))}
        return Request(run)
    def insert(self, **kw):
        def run(_):
            if self.fail_insert:
                raise HTTPError(403)
            value = dict(copy.deepcopy(kw['body']), etag='v1', status='confirmed')
            self.items[value['id']] = value
            self.inserted.append(value)
            if self.timeout_after_insert:
                raise TimeoutError()
            return copy.deepcopy(value)
        return Request(run)
    def get(self, **kw):
        def run(_):
            if kw['eventId'] not in self.items:
                raise HTTPError(404)
            return copy.deepcopy(self.items[kw['eventId']])
        return Request(run)
    def delete(self, **kw):
        def run(req):
            if self.fail_delete:
                raise HTTPError(403)
            value = self.items[kw['eventId']]
            if req.headers.get('If-Match') != value['etag']:
                raise HTTPError(412)
            self.deleted.append(kw)
            del self.items[kw['eventId']]
            return ''
        return Request(run)


@pytest.fixture
def desk(tmp_path):
    """Afreen at the desk, alone, with a pretend Google Calendar."""
    def make(*items, names=("Afreen",)):
        robot = Robot(tmp_path)
        robot.service = Service(items)
        robot.a.calendars["Afreen"] = robot.google = Calendar(service=robot.service)
        robot.sit(*names)
        robot.said()
        return robot
    return make


# ---- the calendar itself ----
def test_adding_twice_makes_one_event():
    c = Calendar(service=Service())
    assert all(c.add(f"Meeting|{STAMP}|30", START)[0] for _ in range(2))
    [body] = c.service.inserted
    assert body["start"] == {"dateTime": dt.datetime.combine(DAY, dt.time(17), TZ).isoformat(), "timeZone": TZ_NAME}


def test_timeout_after_a_successful_insert_is_checked():
    c = Calendar(service=Service())
    c.service.timeout_after_insert = True
    assert c.add(f"Meeting|{STAMP}|30", START)[0] and len(c.service.inserted) == 1


def test_a_refusal_is_never_called_a_success():
    c = Calendar(service=Service())
    c.service.fail_insert = True
    ok, text = c.add(f"Meeting|{STAMP}|30", START)
    assert not ok and "refused" in text


def test_past_events_are_refused():
    ok, text = Calendar(service=Service()).add("Meeting|2001-01-01 10:00|30", START)
    assert not ok and "passed" in text


def test_title_and_time_must_match_exactly():
    c = Calendar(service=Service([event(), event("two", "Project meeting prep", 18)]))
    assert len(c.find_day(DAY, "  PROJECT   MEETING ")) == 1
    assert c.find_day(DAY, "Project meeting", "18:00") == []


def test_every_page_of_results_is_read():
    c = Calendar(service=Service())
    c.service.pages = [{"items": [event()], "nextPageToken": "1"}, {"items": [event("two")]}]
    assert len(c.find_day(DAY, "Project meeting")) == 2 and c.service.listed[-1]["pageToken"] == "1"


# ---- by voice ----
def test_add_needs_a_clear_yes(desk):
    r = desk()
    asked = r.say("Add project review to my calendar on Wednesday at 5 pm")
    assert "Project review" in asked and "Wednesday, 9 January at 5 PM" in asked and "30 minutes" in asked
    assert r.screen()["kind"] == "confirm" and r.service.inserted == []
    assert "yes" in r.say("yes but make it 6").lower() and r.service.inserted == []
    assert "Booked: Project review" in r.say("yes")
    [body] = r.service.inserted
    assert body["summary"] == "Project review" and "2030-01-09T17:00" in body["start"]["dateTime"]
    r.say("yes")
    assert len(r.service.inserted) == 1


@pytest.mark.parametrize("said", ["no", "not now", "hmm", "yes, but wait", "yes no"])
def test_anything_else_adds_nothing(desk, said):
    r = desk()
    r.say("Add project review to my calendar on Wednesday at 5 pm")
    r.say(said)
    assert r.service.inserted == []


@pytest.mark.parametrize("said,asked", [("Add project review to my calendar at 5 pm", "Which day"),
                                        ("Add project review to my calendar on Wednesday", "What time"),
                                        ("Add project review to my calendar on Wednesday at 5", "What time"),
                                        ("Add project review to my calendar today at 9 am", "already passed")])
def test_missing_details_are_asked_never_guessed(desk, said, asked):
    r = desk()
    assert asked in r.say(said) and r.service.inserted == []


def test_delete_needs_yes_and_happens_once(desk):
    r = desk(event())
    r.google.refresh(START)
    assert "Delete Project meeting, Wednesday at 5 PM?" in r.say("Delete project meeting from my calendar on Wednesday")
    assert r.service.deleted == []
    assert "removed Project meeting" in r.say("yes")
    assert r.service.deleted[0]["eventId"] == "one" and not r.google.has_upcoming("one")
    r.say("yes")
    assert len(r.service.deleted) == 1


def test_no_keeps_the_event(desk):
    r = desk(event())
    r.say("Delete project meeting from my calendar on Wednesday")
    assert "haven't changed" in r.say("no")
    r.say("yes")
    assert r.service.deleted == []


@pytest.mark.parametrize("change", ["late", "company", "gone", "other"])
def test_a_yes_that_is_late_or_not_private_deletes_nothing(desk, change):
    r = desk(event())
    r.say("Delete project meeting from my calendar on Wednesday")
    if change == "late":
        r.sit("Afreen", seconds=r.settings.confirm_wait + 5)
    elif change == "company":
        r.sit("Afreen", unknown=1)
    elif change == "gone":
        r.leave()
    else:
        r.leave()
        r.sit("Akshay")
    r.say("yes")
    assert r.service.deleted == []


def test_several_matches_are_chosen_then_confirmed(desk):
    r = desk(event(), event("two", hour=18))
    assert "I found 2" in r.say("Delete project meeting from my calendar on Wednesday")
    r.say("yes")
    assert r.service.deleted == []
    r.say("Delete project meeting from my calendar on Wednesday")
    assert "6 PM" in r.say("the second one") and r.service.deleted == []
    r.say("yes")
    assert [d["eventId"] for d in r.service.deleted] == ["two"]


def test_an_event_changed_meanwhile_is_not_deleted(desk):
    r = desk(event())
    r.say("Delete project meeting from my calendar on Wednesday")
    r.service.items["one"]["etag"] = "v2"
    assert "changed" in r.say("yes") and r.service.deleted == []


def test_a_refused_delete_is_never_called_done(desk):
    r = desk(event())
    r.say("Delete project meeting from my calendar on Wednesday")
    r.service.fail_delete = True
    assert "refused" in r.say("yes") and r.service.deleted == []


def test_repeating_and_all_day_events(desk):
    value = event("instance", recurringEventId="series")
    value["start"] = {"date": str(DAY)}
    r = desk(value)
    asked = r.say("Delete project meeting from my calendar on Wednesday")
    assert "Only this one" in asked and " at " not in asked
    r.say("yes")
    assert r.service.deleted[0]["eventId"] == "instance"


def test_wrong_name_and_listing(desk):
    r = desk(event())
    assert "found nothing" in r.say("Delete wrong name from my calendar on Wednesday")
    assert "Project meeting, 5 PM" in r.say("What is on my calendar on Wednesday")
    assert r.service.deleted == []


def test_no_calendar_is_admitted(desk):
    r = desk(names=("Akshay",))
    assert "ಸಂಪರ್ಕವಾಗಿಲ್ಲ" in r.a.heard("Add project review to my calendar on Wednesday at 5 pm", "kn-IN").text


# ---- reminders ----
def test_reminder_once_and_only_in_private(desk):
    r = desk(event(day=START.date(), hour=11))
    r.t = 41 * 60                                       # 10:41
    look = lambda: watch_calendar(r.a, r.a.now, {})
    r.sit("Afreen", unknown=1)
    r.said()
    look()
    assert "Project meeting" not in r.said()            # not in front of a stranger, and not marked as given
    r.sit("Afreen", seconds=10)
    r.said()
    look()
    assert "Project meeting starts in 20 minutes" in r.said()
    s = r.screen()
    assert s["kind"] == "reminder" and 0 < s["left"] <= 19 * 60
    look()
    assert "Project meeting" not in r.said()            # once
    r.sit("Afreen", unknown=1, seconds=1)
    assert r.screen()["kind"] != "reminder"


# ---- the date on a notice ----
def test_notice_goes_to_the_calendar_only_with_the_yes(desk):
    r = desk()
    r.a.notice(b"%PDF", "application/pdf")
    r.work()
    r.sit("Afreen")
    assert "calendar too" in r.said() and r.service.inserted == []
    assert "on your calendar too" in r.say("yes")
    [body] = r.service.inserted
    assert "2030-01-11T17:00" in body["start"]["dateTime"] and body["summary"].endswith("due")


# ---- the whole day, and every date in a page ----
PAGE = ("DBMS course notice\nDate: 7 January 2030\nAssignment 2 report must be submitted by 9 January 2030, 5:00 PM.\n"
        "Lab quiz on 10 January 2030 at 10:00 AM.\nProject viva: 11 January 2030, 2:30 PM.")


NAMES = {"report": "Assignment 2", "quiz": "Lab quiz", "viva": "project viva"}


def with_page(robot, page=PAGE, name=lambda line: next(v for k, v in NAMES.items() if k in line)):
    robot.ai.read_document = lambda data, mime, lang="en-IN": (page, 1)
    write = robot.ai.write
    robot.ai.write = lambda job, *a, **k: name(a[1]) if job == "date_name" else write(job, *a, **k)
    robot.sit("Afreen")
    robot.said()
    robot.a.notice(b"%PDF", "application/pdf", "notice.pdf")
    robot.work()
    robot.sit("Afreen", seconds=2)


def test_the_day_is_read_out_first_and_only_once(robot):
    robot.calendar.day = [event("a", "Lab quiz", 11, START.date()), event("b", "Early class", 8, START.date())]
    robot.sit("Afreen")
    screen, said = robot.screen(), robot.said()
    assert screen["kind"] == "today" and screen["items"] == [("11 AM", "Lab quiz", "event")] and screen["look"] == "plain"
    assert "11 AM Lab quiz" in said and "Early class" not in said             # that one is over
    robot.leave()
    robot.sit("Afreen")
    assert "Lab quiz" not in robot.said()


def test_a_task_due_today_changes_the_face_and_is_offered_next(robot):
    robot.store.add_task("Afreen", "DBMS report", "work", deadline=START.date().isoformat())
    robot.a.prepare(1)
    robot.sit("Afreen")
    line = robot.a.next_line()
    assert robot.screen()["look"] == "due" and line.emotion == "surprised" and "DBMS report is due today" in line.text
    robot.sit("Afreen", seconds=30)
    assert robot.a.mode == "offered" and "DBMS report" in robot.said()


def test_the_day_is_hidden_from_other_people(robot):
    robot.calendar.day = [event("a", "Doctor", 11, START.date())]
    robot.sit("Afreen")
    robot.sit("Afreen", "Akshay", seconds=2)
    assert robot.screen()["kind"] == "face" and "Doctor" not in robot.said()


def test_no_task_is_offered_while_google_is_still_answering(robot):
    robot.store.add_task("Afreen", "DBMS report", "work")
    robot.a.prepare(1)
    robot.calendar.day = [event("a", "Lab quiz", 11, START.date())]
    for _ in range(12):
        robot.t += 1
        robot.a.seen(["Afreen"], 0)
        robot.a.tick()
    said = robot.said()
    assert robot.a.mode == "idle" and "Good morning" in said and "report" not in said
    robot.work()
    robot.sit("Afreen", seconds=1)
    assert "Lab quiz" in robot.said()


def test_a_calendar_that_fails_does_not_stop_baxi(robot):
    def broken(*a):
        raise TimeoutError
    robot.calendar.find_day = broken
    robot.sit("Afreen")
    assert "Good morning, Afreen" in robot.hello


def test_every_date_in_a_page_goes_on_the_calendar_after_one_yes(robot):
    with_page(robot)
    said = robot.said()
    assert robot.a.mode == "confirm_dates" and "3 dates" in said and "Lab quiz, Thursday, 10 January, 10 AM" in said
    assert robot.calendar.added == []
    robot.say("hmm maybe")
    assert robot.calendar.added == [] and robot.a.mode == "confirm_dates"
    assert "All 3" in robot.say("yes")
    assert robot.calendar.added == ["Assignment 2|2030-01-09 17:00|30", "Lab quiz|2030-01-10 10:00|30", "Project viva|2030-01-11 14:30|30"]
    task = robot.store.open_tasks("Afreen")[0]
    assert (task["title"], task["deadline"], task["due_time"], task["on_calendar"]) == ("Assignment 2", "2030-01-09", "17:00", 1)


def test_no_means_none_of_the_dates(robot):
    with_page(robot)
    robot.said()
    robot.say("no")
    assert robot.calendar.added == [] and not robot.store.open_tasks("Afreen")


def test_a_failed_date_is_reported_honestly(robot):
    with_page(robot)
    robot.said()
    robot.calendar.ok = False
    assert "Only 0 of 3" in robot.say("yes")


def test_a_question_with_a_day_in_it_is_not_an_answer(robot):
    """"What's on my calendar tomorrow?" was taken as the due date once, and as "do it later" another time."""
    from baxi import words
    for text in ("What is on my calendar tomorrow?", "What do I have tomorrow?", "do I have anything later?", "कल मेरे कैलेंडर में क्या है?", "ನಾಳೆ ನನಗೆ ಏನಿದೆ?"):
        assert words.asks_something(text) and words.answer(text) is None, text
    for text in ("what about tomorrow?", "can we do it tomorrow?", "is tomorrow okay?", "क्या कल कर सकते हैं?", "कल करें क्या?", "later, when I get home", "tomorrow"):
        assert words.answer(text) == "later", text
    robot.sit("Afreen")
    info = {"title": "DBMS assignment", "summary": "Normalisation", "deadline": None, "time": "16:00", "kind": "work", "dates": []}
    robot.a._set("confirm_date", 180, lang="en-IN", info=info)
    said = robot.say("What is on my calendar tomorrow?")
    assert not robot.store.open_tasks("Afreen") and "Got it" not in said
    assert robot.a.pending["Afreen"][0] == info                             # the date is asked again afterwards


def test_dates_come_from_the_page_and_never_from_the_ai(robot):
    with_page(robot, name=lambda line: "Hey there! Take a small breath" if "viva" in line else "Assignment on 25 March\nand more" if "report" in line else "Lab quiz")
    robot.said()
    robot.say("yes")
    assert robot.calendar.added == ["Assignment 2 report must be submitted|2030-01-09 17:00|30", "Lab quiz|2030-01-10 10:00|30",
                                    "Project viva|2030-01-11 14:30|30"]   # chatter and wrong dates are replaced by the page's own words


def test_a_page_with_one_date_works_as_before(robot):
    with_page(robot, "Submit the form by 9 January 2030.")
    assert robot.a.mode == "confirm_date"


def test_a_date_on_its_own_line_is_named_from_the_line_above(robot):
    seen = []
    robot.ai.write = lambda job, system, user, n=0: seen.append(user) or "x" + str(len(seen))
    found = robot.a.brain.all_dates("Lab quiz\nDue: 9 January 2030\nIssued: 8 January 2030\nProject viva in room 4 on 11 January 2030", "en-IN")
    assert [str(x["day"]) for x in found] == ["2030-01-09", "2030-01-11"]
    assert any("Lab quiz\nDue: 9 January" in x for x in seen) and not any("room 4" in x and "Issued" in x for x in seen)


# ------------------------------------------------------------------ whose calendar? the recognised person's ---
def test_the_face_decides_whose_calendar_is_used(robot):
    theirs = FakeCalendar()
    robot.a.calendars["Akshay"] = theirs
    for name in ("Afreen", "Akshay", "Afreen"):
        robot.sit(name)
        robot.say("Add project review to my calendar tomorrow at 4 pm")
        robot.say("yes")
    assert len(robot.calendar.added) == 2 and len(theirs.added) == 1


def test_a_yes_from_the_next_person_adds_nothing(robot):
    theirs = robot.a.calendars["Akshay"] = FakeCalendar()
    robot.sit("Afreen")
    robot.say("Add project review to my calendar tomorrow at 4 pm")
    robot.a.seen(["Akshay"])
    robot.say("yes")
    robot.sit("Akshay")
    robot.say("yes")
    assert not robot.calendar.added and not theirs.added


def test_someone_who_has_not_signed_in_gets_no_calendar(robot):
    robot.sit("Akshay")
    robot.say("Add project review to my calendar tomorrow at 4 pm")
    robot.say("yes")
    assert not robot.calendar.added


def test_each_person_has_their_own_sign_in(tmp_path, monkeypatch):
    monkeypatch.setattr(link, "HERE", tmp_path)
    (tmp_path / "google_token.json").write_text("{}")
    assert link.token_for("Afreen", "Afreen").endswith("google_token.json") and link.token_for("Akshay", "Afreen") == ""
    (tmp_path / "google_token_Akshay.json").write_text("{}")
    (tmp_path / "google_token_Afreen.json").write_text("{}")
    assert link.token_for("Akshay", "Afreen").endswith("google_token_Akshay.json")
    assert link.token_for("Afreen", "Afreen").endswith("google_token_Afreen.json")
    with pytest.raises(ValueError):
        link.token_file("../other")


def test_sign_in_by_link_takes_only_the_answer_to_this_link(capsys):
    from authorize_google import by_link
    used = []
    flow = NS(authorization_url=lambda **k: ("https://accounts.google.com/x", "mine"), fetch_token=lambda code: used.append(code), credentials="ok")
    typed = iter(["hello", "http://localhost:8767/?state=other&code=stolen", "http://localhost:8767/?error=access_denied",
                  " http://localhost:8767/?state=mine&code=4%2F0Abc&scope=x "])
    assert by_link(flow, "Akshay", lambda _: next(typed)) == "ok" and used == ["4/0Abc"]
    assert "different link" in capsys.readouterr().out


def test_an_unticked_permission_is_handled(capsys):
    from authorize_google import SCOPES, saved

    def creds(*granted):
        return NS(scopes=SCOPES, granted_scopes=list(granted), to_json=lambda: json.dumps({"token": "t", "scopes": SCOPES}))
    assert json.loads(saved(creds(*SCOPES)))["scopes"] == SCOPES and not capsys.readouterr().out
    assert json.loads(saved(creds(SCOPES[0])))["scopes"] == SCOPES[:1] and "only see the main one" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        saved(creds(SCOPES[1]))


class AsksAboutWork(PracticeAI):
    """Sarvam's answer to "do I have any work tomorrow?"."""

    def ask(self, name, *args, **more):
        return {"intent": "hear_tasks", "kind": "work", "title": "", "recipient": "", "about": "", "deadline": "", "time": ""} \
            if name == "understand" else super().ask(name, *args, **more)


def test_any_work_tomorrow_looks_in_the_calendar_first(tmp_path):
    r = Robot(tmp_path, ai=AsksAboutWork(lambda: START.date()))
    r.sit("Afreen", seconds=60)
    r.said()
    tomorrow = START.date() + dt.timedelta(days=1)
    assert "tomorrow" in r.say("Do I have any work tomorrow?")            # nothing on: it says for which day
    r.calendar.day = [{"summary": "Contest", "start": {"dateTime": f"{tomorrow}T20:00:00+05:30"}}]
    r.store.add_task("Afreen", "OS assignment", "work", "", "", tomorrow.isoformat(), "en-IN", None)
    for asked in ("Do I have any work tomorrow?", f"Do I have work on {tomorrow.day}th?", f"{tomorrow.day} तारीख को क्या है मेरा?", "कल कुछ काम है क्या मेरा?", "ನಾಳೆ ಏನಾದರೂ ಕೆಲಸ ಇದೆಯಾ?"):
        said = r.say(asked)
        assert "Contest" in said and "OS assignment" in said, asked
    r.store.update(1, status="done")
    said = r.say("Do I have anything to do?")                             # today is empty: tomorrow is mentioned
    assert "today" in said and "Contest" in said


def test_it_never_says_nothing_is_on_when_the_calendar_cannot_be_read(tmp_path):
    r = Robot(tmp_path, ai=AsksAboutWork(lambda: START.date()))
    r.sit("Afreen", seconds=60)
    r.said()

    def broken(*a, **k):
        raise OSError("no internet")
    r.calendar.find_day = broken
    said = r.say("Do I have any work tomorrow?")
    assert "nothing" not in said.lower() and "alendar" in said


# ---- a conversation, not single commands ----
def when(robot):
    return sorted(e["start"]["dateTime"][:16] for e in robot.service.items.values())


def test_the_answer_to_what_time_completes_the_request(desk):
    r = desk()
    assert "What time" in r.say("Add project review to my calendar on Wednesday") and r.a.mode == "need_more"
    asked = r.say("keep it at 5 pm")
    assert "project review" in asked.lower() and "9 January at 5 PM" in asked and not r.service.items
    assert "Booked" in r.say("yes") and when(r) == ["2030-01-09T17:00"]


def test_a_correction_moves_what_was_just_booked(desk):
    r = desk()
    r.say("Add project review to my calendar on Wednesday at 5 pm")
    r.say("yes")
    asked = r.say("I told you Thursday, not Wednesday")
    assert "from Wednesday at 5 PM to Thursday at 5 PM" in asked and when(r) == ["2030-01-09T17:00"]
    assert "moved" in r.say("yes") and when(r) == ["2030-01-10T17:00"]
    assert "6 PM" in r.say("move it to 6 pm") and "moved" in r.say("yes") and when(r) == ["2030-01-10T18:00"]


@pytest.mark.parametrize("said", ["no", "not now", "hmm", "yes no"])
def test_nothing_moves_without_a_clear_yes(desk, said):
    r = desk(event())
    before = when(r)
    assert "from" in r.say("Move the project meeting to Wednesday at 3 pm")
    r.say(said)
    assert when(r) == before and not r.service.deleted


def test_a_move_that_fails_loses_nothing(desk):
    r = desk(event())
    r.say("Move the project meeting to Wednesday at 3 pm")
    r.service.fail_insert = True
    assert "couldn't move" in r.say("yes") and len(r.service.items) == 1 and not r.service.deleted


def test_other_peoples_plans_and_series_are_not_moved(desk):
    r = desk(event(attendees=[{"email": "a@example.com"}]), event("two", recurringEventId="x"))
    assert "Which event" in r.say("Move the project meeting to Wednesday at 3 pm") and not r.service.deleted


def test_never_mind_and_a_new_question_end_the_wait(desk):
    r = desk(event())
    r.say("Add gym to my calendar tomorrow")
    assert "haven't changed" in r.say("never mind") and r.a.mode == "idle"
    r.say("Add gym to my calendar tomorrow")
    assert "What time" not in r.say("What do I have today?") and r.a.mode != "need_more"


def test_a_friendly_reply_never_claims_a_change(desk):
    r = desk()
    r.a.brain.understand = lambda *a: {"intent": "chat", "title": "", "kind": "work", "about": "", "recipient": "", "deadline": None, "time": None}
    assert "Which event" in r.say("I told you the 26th at 5 pm, please update it") and not r.service.items


@pytest.mark.parametrize("said, yes", [("I told you 26th actually, not 29th", True), ("मैंने 28 कहा था, 29 नहीं", True), ("ದಿನಾಂಕ ಬದಲಿಸು", True),
                                       ("Add gym tomorrow at 6 pm", False), ("कल सुबह दौड़ना है", False)])
def test_corrections_are_recognised(said, yes):
    from baxi import words
    assert words.corrects(said) is yes


def test_one_event_on_each_day_they_name(desk):
    r = desk()
    asked = r.say("Add team practice to my calendar on 9th and 11th January at 5 pm")
    assert "9 January at 5 PM" in asked and "11 January at 5 PM" in asked and not r.service.items
    r.say("yes")
    assert when(r) == ["2030-01-09T17:00", "2030-01-11T17:00"]


@pytest.mark.parametrize("said, days", [("on 26th and 29th", [26, 29]), ("26 और 29 तारीख को", [26, 29]), ("on the 26th", [26]), ("26th and 29th December", [26, 29]),
                                        ("5 pm today", [25]), ("room 26 at 5 pm", []), ("तारीख 26 ಮತ್ತು 29", [])])
def test_every_day_in_a_sentence_is_found(said, days):
    from baxi import dates
    assert [d.day for d in dates.find_days(said, dt.date(2029, 12, 25))] == days


@pytest.mark.parametrize("reply, yes", [("Got it. The 26th practice is now at 7 PM.", True), ("ठीक कर दिया।", True), ("I cannot move events.", False),
                                        ("One small step is enough today.", False)])
def test_replies_that_claim_a_change_are_caught(reply, yes):
    from baxi import words
    assert words.claims_a_change(reply) is yes


# ---- connecting a calendar on the Pi ----
def test_connecting_changes_only_one_person_and_only_if_google_accepts(tmp_path, monkeypatch, capsys):
    import json
    import sys

    import baxi.gcal as gcal
    import connect_calendar as c
    home, before = tmp_path / "home", {"Afreen": {"language": "en-IN"}, "Akshay": {"language": "en-IN"}}
    (home / "baxi2_data").mkdir(parents=True)
    token, people, settings = home / "baxi2_data/google_token_Akshay.json", tmp_path / "people.json", tmp_path / "x.env"
    people.write_text(json.dumps(before), "utf-8")
    settings.write_text("BAXI_KEY=k\n", "utf-8")
    monkeypatch.setenv("HOME", str(home)), monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setattr(sys, "argv", ["connect_calendar.py", "Akshay"])
    monkeypatch.setattr(c.use, "__defaults__", (people,))
    monkeypatch.setattr(c.also_at_the_start, "__defaults__", (settings,))
    with pytest.raises(SystemExit) as e:
        c.main()
    assert "isn't here yet" in str(e.value)
    token.write_text("{}", "utf-8")
    good = {"yes": False}

    class Fake:
        def __init__(self, token_path):
            assert token_path == str(token)

        def find_day(self, day, everything=False):
            if not good["yes"]:
                raise type("RefreshError", (Exception,), {})("private detail")
            return [1]
    monkeypatch.setattr(gcal, "Calendar", Fake)
    with pytest.raises(SystemExit) as e:
        c.main()
    assert "sign in again" in str(e.value) and "private" not in str(e.value) and json.loads(people.read_text("utf-8")) == before
    good["yes"] = True
    c.main(), c.main()
    after = json.loads(people.read_text("utf-8"))
    assert after["Afreen"] == before["Afreen"] and after["Akshay"] == {"language": "en-IN", "calendar_token": str(token)}
    assert settings.read_text("utf-8") == "BAXI_KEY=k\nBAXI_ALERT_AT_START=1\n" and "1 event today" in capsys.readouterr().out


# ---- a whole conversation about one event, as it was really said ----
class Dull:
    """An AI that adds nothing of its own: every detail must come from the words they said."""

    def __init__(self, robot, monkeypatch, action="add"):
        monkeypatch.setattr(robot.ai, "_calendar", lambda said, user: dict(action=action, title="", date="", time="", minutes=30))


@pytest.fixture
def late(desk, monkeypatch):
    r = desk()
    Dull(r, monkeypatch)
    return r


def test_a_meeting_told_in_pieces_ends_up_on_the_calendar(late):
    r = late                                               # it is Monday 7 January 2030, 10 AM
    assert "Which day" in r.say("Do one thing, I have a meeting at 0000.")
    asked = r.say("I have a meeting on 26th January 2023.")
    assert "Meeting" in asked and "26 January at 12 AM" in asked and not r.service.items
    asked = r.say("12 AM, 12 AM in the morning.")
    assert "26 January at 12 AM" in asked and not r.service.items
    asked = r.say("Did you add that into my calendar?")
    assert asked.startswith("Not yet. Add Meeting") and not r.service.items
    assert "Booked" in r.say("Add it to my Google Calendar.") and when(r) == ["2030-01-26T00:00"]
    assert "Yes, it's on your calendar: Meeting" in r.say("Did you add that into my calendar?")


def test_it_means_what_they_said_just_before(late):
    r = late
    r.say("my project meeting with Rao is on 9th January")
    r.a._idle()
    r.say("it starts at 5 pm")
    r.a._idle()
    asked = r.say("Please add it to my calendar")
    assert "Meeting" in asked and "9 January at 5 PM" in asked and not r.service.items


def test_did_you_add_it_is_answered_truthfully(late):
    assert "haven't added anything" in late.say("Did you add that into my calendar?") and not late.service.items


def test_twelve_at_night_today_is_the_coming_midnight_and_a_past_time_is_asked_again(late):
    r = late
    assert "Tuesday, 8 January at 12 AM" in r.say("I have a meeting today at 12 AM")
    r.say("no")
    assert "already passed" in r.say("I have a meeting today at 8 am")
    asked = r.say("6 pm")
    assert "Meeting" in asked and "7 January at 6 PM" in asked and not r.service.items


def test_a_part_of_the_day_is_not_a_time(late):
    late.say("I have a meeting tomorrow, there is no time yet, 1 hour")
    if late.a.mode == "need_more":
        assert "What time" in late.say("Morning.") and late.a.mode == "need_more"
        assert "8 January at 9 AM" in late.say("9 am")


def test_the_time_can_be_changed_before_saying_yes(late):
    late.say("I have a meeting tomorrow at 5 pm")
    assert "8 January at 6 PM" in late.say("no, at 6 pm") and not late.service.items
    assert "Booked" in late.say("yes") and when(late) == ["2030-01-08T18:00"]


@pytest.mark.parametrize("said, yes", [("I have a meeting at 5 pm", True), ("Do one thing, I have a meeting at 0000.", True), ("I've got an exam on Friday", True),
                                       ("Do I have a meeting today?", False), ("I have a lab quiz tomorrow at 10 and I want to buy milk", False),
                                       ("I have to prepare for the meeting", False), ("the meeting was boring", False)])
def test_telling_about_one_event(said, yes):
    from baxi.words import tells_event
    assert tells_event(said) == yes


def test_a_sign_in_file_in_the_data_folder_is_found_by_itself(tmp_path, monkeypatch):
    from baxi.config import Person
    from baxi_server import Calendars
    monkeypatch.setenv("BAXI_DATA", str(tmp_path))
    c = Calendars({"Akshay": Person("Akshay"), "Afreen": Person("Afreen")})
    assert c.token("Akshay") == ""
    (tmp_path / "google_token_Akshay.json").write_text("{}")
    assert c.token("Akshay").endswith("google_token_Akshay.json") and c.token("Afreen") == "" == c.token("Someone")

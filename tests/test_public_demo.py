"""The public page: everyone has a Baxi of their own, and nobody can spend, send or see more than they should."""
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import public_demo  # noqa: E402
from baxi.config import Settings  # noqa: E402

H = {"X-Baxi-Page": "1"}


@pytest.fixture
def demo(tmp_path):
    now = [0.0]
    app = public_demo.create_demo(Settings(data_dir=tmp_path), clock=lambda: now[0], start=False, most=3, each_hour=3)
    app.now = now
    yield app
    for v in app.visitors.values():
        v.close()


def visit(app, address="1.1.1.1"):
    c = app.test_client()
    c.first = c.get("/", headers={"X-Forwarded-For": address})
    return c


def say(c, text):
    return unquote(c.post("/api/text", data=text.encode(), headers=H).headers.get("X-Reply", ""))


def test_the_page_opens_and_says_what_is_pretend(demo):
    page = visit(demo).first.get_data(as_text=True)
    assert "pretend" in page and "never really sent" in page and 'id="language"' in page
    assert "practice mode" in page and "go to Sarvam" not in page     # practice mode is never shown as Sarvam


def test_two_visitors_never_see_each_other(demo):
    a, b = visit(demo), visit(demo)
    say(a, "I must finish my secret report by Friday")
    demo.tick()
    assert "secret report" in str(a.get("/api/status").json["tasks"])
    assert b.get("/api/status").json["tasks"] == [] and len(demo.visitors) == 2


def test_a_guessed_cookie_opens_nothing(demo):
    visit(demo)
    c = demo.test_client()
    c.set_cookie(public_demo.COOKIE, "guess")
    assert c.get("/api/status").status_code == 410


def test_an_event_goes_on_the_pretend_calendar_only_after_a_yes(demo):
    c = visit(demo)
    v = next(iter(demo.visitors.values()))
    saved = v.assistant.calendars["Guest"].service.saved
    say(c, "Add project review to my calendar tomorrow at 5 pm")
    assert not saved
    say(c, "yes")
    assert [e["summary"].lower() for e in saved.values()] == ["project review"]


def test_other_websites_cannot_press_yes(demo):
    assert visit(demo).post("/api/text", data=b"yes").status_code == 403


def test_no_calls_and_no_real_email(demo, monkeypatch):
    monkeypatch.setenv("BAXI_PHONE_GUEST", "+910000000000")
    visit(demo)
    v = next(iter(demo.visitors.values()))
    assert v.assistant.caller is None and v.assistant.phone is None and v.assistant.s.send_email is False


def test_whoever_has_gone_is_deleted(demo):
    c = visit(demo)
    folder = next(iter(demo.visitors.values())).folder
    assert folder.exists()
    demo.now[0] = 21 * 60
    demo.tick()
    assert not demo.visitors and not folder.exists() and c.get("/api/status").status_code == 410


def test_leaving_in_the_middle_of_work_does_not_crash(demo):
    for _ in range(15):
        c = visit(demo, str(_))
        say(c, "I must finish my report by Friday")
        demo.tick()                                                   # work starts in the background
        key, v = demo.visitors.popitem()
        v.close()


def test_there_is_a_limit_on_visitors(demo):
    assert [visit(demo, f"9.9.9.{i}").first.status_code for i in range(4)] == [200, 200, 200, 503]


def test_one_address_cannot_keep_opening_new_ones(tmp_path):
    app = public_demo.create_demo(Settings(data_dir=tmp_path), clock=lambda: 0.0, start=False, most=9, each_hour=2)
    assert [visit(app).first.status_code for _ in range(3)] == [200, 200, 503]
    for v in app.visitors.values():
        v.close()


def test_spending_is_counted_for_everyone_together(tmp_path):
    purse = public_demo.Purse(10)
    a, b = public_demo.VisitorStore(tmp_path / "a.db"), public_demo.VisitorStore(tmp_path / "b.db")
    a.purse = b.purse = purse
    s = Settings(data_dir=tmp_path, chat_rupees=8, daily_rupees=0)
    a.add_spend("2030-01-07", "x", 7.5)
    assert a.over_limit("2030-01-07", 1, s) == "chat_limit" and not b.over_limit("2030-01-07", 1, s)
    a.new_conversation()
    assert a.over_limit("2030-01-07", 1, s) == "chat_limit"          # "New chat" gives nothing extra
    b.add_spend("2030-01-07", "x", 2)
    assert b.over_limit("2030-01-07", 1, s) == "limit" and not b.over_limit("2030-01-08", 1, s)


def test_screen_and_health(demo):
    c = visit(demo)
    assert c.get("/api/screen.png").data[:4] == b"\x89PNG" and demo.test_client().get("/health").json["ok"]

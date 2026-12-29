"""The website: everyone gets a Baxi of their own that survives being put to sleep, and nobody can see, call or spend more than they should."""
import base64
import json
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote, urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "website")]
import one_baxi  # noqa: E402
from cloud import Lock, PretendCloud  # noqa: E402
from google_sign_in import EVENTS, LIST, Google  # noqa: E402
from server import Site, create_site  # noqa: E402

H = {"X-Baxi-Page": "1"}
SECRET = "a secret only for these tests, long enough"
VOICE = {n: "x" for n in ("SARVAM_VOICE_KEY", "SARVAM_VOICE_ORG", "SARVAM_VOICE_WORKSPACE", "SARVAM_VOICE_AGENT", "SARVAM_PHONE_CONNECTION", "SARVAM_PHONE_NUMBER")}


class FakeGoogle:
    """Google's own address, answering for whoever `who` is."""

    def __init__(self):
        self.who, self.scope, self.sent, self.aud = "ann", f"openid email profile {EVENTS} {LIST}", [], "client"

    def post(self, url, data):
        self.sent.append((url, data))
        part = base64.urlsafe_b64encode(json.dumps({"aud": self.aud, "iss": "https://accounts.google.com", "sub": self.who, "email": f"{self.who}@example.com", "given_name": self.who.title()}).encode()).decode()
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"id_token": f"a.{part}.c", "refresh_token": "a calendar secret", "scope": self.scope})


@pytest.fixture
def web():
    made = []

    def start(cloud=None, env=None, calls=False, **more):
        cloud, there = cloud or PretendCloud(), FakeGoogle()
        site = Site(env or {}, cloud=cloud, secret=SECRET, google=Google("client", "secret", there), **more)
        site.calls = calls
        app = create_site(site, start=False)
        app.google = there
        made.append(site)
        return app
    yield start
    for site in made:
        for me in list(site.homes):
            site._drop(me)
        site.workers.shutdown(wait=True)


def sign_in(app, who="ann", path="/sign-in", client=None):
    app.google.who = who
    c = client or app.test_client()
    there = parse_qs(urlparse(c.get(path).location).query)
    c.answer = c.get(f"/google/back?state={there['state'][0]}&code=x")
    c.asked = there
    return c


def ready(app, who="ann", **more):
    c = sign_in(app, who)
    r = c.post("/me", json={"ready": True, **more}, headers=H)
    assert r.status_code == 200, r.text
    return c


def say(c, text):
    return unquote(c.post("/api/text", data=text.encode(), headers=H).headers.get("X-Reply", ""))


def rest(app, seconds=3.0):
    """Lets the waiting work finish."""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.site.beat(1)
        time.sleep(.05)
        if all(not h.busy and h.assistant.jobs.empty() and not h.assistant.store.next_for_app() and not h.refreshed.get("telling") for h in app.site.homes.values()):
            return


# ---------- signing in ----------
def test_signing_in_makes_an_account_once(web):
    app = web()
    c = sign_in(app)
    assert c.answer.location == "/baxi" and c.get("/me").json["name"] == "Ann" and c.get("/me").json["ready"]      # no form first
    assert c.get("/baxi").status_code == 200
    again = sign_in(app)
    assert again.answer.location == "/baxi" and len(app.site.cloud.people) == 1


def test_someone_who_never_finished_the_old_form_gets_in(web):
    app = web()
    c = sign_in(app)
    c.post("/me", json={"ready": False}, headers=H)
    assert c.get("/baxi").status_code == 200 and sign_in(app).answer.location == "/baxi"


@pytest.mark.parametrize("picked, kept", [("deep", "deep"), ("", ""), ("nobody", ""), (5, "")])
def test_they_can_change_baxis_voice(web, picked, kept):
    app = web()
    c = ready(app, voice=picked)
    say(c, "hello")
    assert c.get("/me").json["voice"] == kept and [h.ai.voice for h in app.site.homes.values()] == [kept]


def test_signing_in_asks_google_only_who_you_are(web):
    c = sign_in(web())
    assert c.asked["scope"] == ["openid email profile"] and "code_challenge" in c.asked


def test_online_google_sends_people_back_over_https_even_if_the_header_is_lost(web):
    app = web()
    for host, start in (("heybaxi.vercel.app", "https://heybaxi.vercel.app"), ("localhost:7870", "http://localhost:7870")):
        r = app.test_client().get("/sign-in", base_url=f"http://{host}")
        assert parse_qs(urlparse(r.location).query)["redirect_uri"] == [start + "/google/back"]
        assert ("Secure" in r.headers["Set-Cookie"]) == (host != "localhost:7870")


@pytest.mark.parametrize("state", ["wrong", ""])
def test_a_sign_in_someone_else_began_is_refused(web, state):
    app = web()
    c = app.test_client()
    c.get("/sign-in")
    assert "problem" in c.get(f"/google/back?state={state}&code=x").location and not app.site.cloud.people


def test_a_sign_in_for_another_app_is_refused(web):
    app = web()
    app.google.aud = "someone else"
    assert "problem" in sign_in(app).answer.location


def test_a_made_up_cookie_opens_nothing(web):
    app = web()
    ready(app)
    c = app.test_client()
    for value in ("guess", Lock("another secret that is also quite long").shut({"what": "me", "me": next(iter(app.site.cloud.people))}),
                  app.site.lock.shut({"what": "trip", "me": next(iter(app.site.cloud.people))})):
        c.set_cookie("baxi_me", value)
        assert c.get("/api/status").status_code == 401 and c.get("/baxi").status_code == 302 and c.get("/me").json["signed_in"] is False


def test_other_websites_cannot_press_anything(web):
    c = ready(web())
    assert c.post("/api/text", data=b"yes").status_code == 403 and c.delete("/me").status_code == 403 and c.post("/me", json={"phone": "9876543210"}).status_code == 403


# ---------- their own Baxi ----------
def test_two_people_never_see_each_other(web):
    app = web()
    ann, bob = ready(app), ready(app, "bob")
    say(ann, "I must finish my secret report by Friday")
    rest(app)
    assert "secret report" in str(ann.get("/api/status").json["tasks"])
    assert bob.get("/api/status").json["tasks"] == [] and bob.get("/my/chats").json == []
    chat = ann.get("/my/chats").json[0]["id"]
    assert "secret report" in str(ann.get(f"/my/chats/{chat}").json)
    assert bob.get(f"/my/chats/{chat}").json == []
    bob.delete(f"/my/chats/{chat}", headers=H)
    assert ann.get("/my/chats").json


def test_nothing_personal_is_stored_in_the_open(web):
    app = web()
    c = ready(app, phone="98765 43210", phone_is_mine=True)
    say(c, "I must finish my secret report by Friday")
    rest(app)
    app.site.everyone_to_sleep()
    stored = str(vars(app.site.cloud))
    assert not any(x in stored for x in ("secret report", "9876543210", "ann@example.com", "Ann"))


def test_baxi_wakes_up_where_it_was_even_in_another_copy(web):
    one = web()
    c = ready(one)
    say(c, "Add project review to my calendar tomorrow at 5 pm")
    assert c.get("/api/status").json["yes_no"]
    one.site.everyone_to_sleep()
    assert not one.site.homes
    two = web(one.site.cloud)
    d = two.test_client()
    d.set_cookie("baxi_me", c.get_cookie("baxi_me").value)
    assert d.get("/api/status").json["yes_no"]                         # still the same question
    assert "Booked" in say(d, "yes")
    h = next(iter(two.site.homes.values()))
    assert [e["summary"].lower() for e in h.pretend.saved.values()] == ["project review"]


def test_what_you_put_off_all_year_survives_sleep_and_a_sent_email_counts(web):
    one = web()
    c = ready(one)
    say(c, "Clear my 2026 list")
    assert "Your list" in say(c, "email my professor and call the dentist")
    rest(one)
    one.site.everyone_to_sleep()
    two = web(one.site.cloud)
    d = two.test_client()
    d.set_cookie("baxi_me", c.get_cookie("baxi_me").value)
    assert len(d.get("/api/status").json["year"]["items"]) == 2
    assert any(m["body"].startswith("📋 Not into 2027 (0/2)\n⬜ ") for x in d.get("/my/chats").json for m in d.get("/my/chats/" + x["id"]).json)      # in their chats too
    reply = say(d, "I sent it")                 # from their own email app
    assert "dentist" in reply.lower() and [i["done"] for i in d.get("/api/status").json["year"]["items"]].count(True) == 1


def test_the_2026_button_answers_in_the_language_they_picked(web):
    c = ready(web(), language="hi-IN")
    assert "टालते" in say(c, "Clear my 2026 list")


def test_only_one_copy_runs_a_baxi_and_nothing_is_lost(web):
    one = web()
    c = ready(one)
    c.get("/api/status")
    two = web(one.site.cloud)
    d = two.test_client()
    d.set_cookie("baxi_me", c.get_cookie("baxi_me").value)
    me = next(iter(one.site.homes))
    with pytest.raises(TimeoutError):
        two.site.home(me, wait=0)
    say(c, "I must finish my report by Friday")
    rest(one)
    one.site.save(one.site.homes[me])                                  # it notices that the other one asked, saves and lets go
    assert me not in one.site.homes
    assert "report" in str(d.get("/api/status").json["tasks"])


def test_an_old_copy_never_overwrites_a_newer_one(web):
    one = web()
    c = ready(one)
    c.get("/api/status")
    me, old = next(iter(one.site.homes.items()))
    one.site.save(old)
    one.site.cloud.robots[me]["until"] = 0                             # it was frozen for a while
    two = web(one.site.cloud)
    d = two.test_client()
    d.set_cookie("baxi_me", c.get_cookie("baxi_me").value)
    say(d, "I must finish my report by Friday")
    rest(two)
    two.site.save(two.site.homes[me])
    one.site.save(old)
    assert me not in one.site.homes                                    # it found out, and saved nothing
    two.site.everyone_to_sleep()
    assert "report" in str(c.get("/api/status").json["tasks"])


def test_a_new_name_and_language_keep_the_tasks(web):
    app = web()
    c = ready(app)
    say(c, "I must finish my report by Friday")
    rest(app)
    c.post("/me", json={"name": "Meera", "language": "hi-IN"}, headers=H)
    s = c.get("/api/status").json
    assert s["person"] == "Meera" and s["language"] == "hi-IN" and "report" in str(s["tasks"])


def test_a_language_chosen_on_baxis_page_is_remembered(web):
    app = web()
    c = ready(app)
    assert c.post("/api/language", data="kn-IN", headers=H).status_code == 204
    app.site.save(next(iter(app.site.homes.values())))
    assert c.get("/me").json["language"] == "kn-IN"


def test_the_live_screen_sends_whole_pictures(web):
    c = ready(web())
    first = next(iter(c.get("/live").response))
    assert int.from_bytes(first[:4], "big") == len(first) - 4 and first[4:12] == b"\x89PNG\r\n\x1a\n"


# ---------- settings ----------
@pytest.mark.parametrize("typed, kept", [("98765 43210", "+919876543210"), ("+91 98765-43210", "+919876543210"), ("098765 43210", "+919876543210"), ("919876543210", "+919876543210"), ("", ""),
                                         ("+1 202 555 0143", None), ("12345", None), ("+911123456789", None), ("1800 123 456", None)])
def test_only_indian_mobile_numbers(typed, kept):
    assert one_baxi.number(typed) == kept


def test_a_number_needs_the_box_ticked(web):
    app = web()
    c = ready(app)
    assert c.post("/me", json={"phone": "9876543210"}, headers=H).status_code == 400
    assert c.post("/me", json={"phone": "9876543210", "phone_is_mine": True}, headers=H).json["phone"] == "+919876543210"


@pytest.mark.parametrize("bad", [{"language": "xx"}, {"name": ""}, {"name": "<>"}, [1]])
def test_strange_settings_are_refused(web, bad):
    assert ready(web()).post("/me", json=bad, headers=H).status_code == 400


def test_calendar_button_paused_while_verification_is_pending(web):
    c = ready(web())
    page = c.get("/start").text
    assert 'id="connect" disabled' in page and "/connect-calendar" not in page
    assert "Google verification pending" in page and 'id="disconnect"' in page
    assert "Go to Baxi" not in c.get("/guide").text


def test_gmail_button_is_shown_but_cannot_be_pressed_yet(web):
    page = ready(web()).get("/start").text
    assert 'id="connectMail" disabled' in page and "Coming soon" in page


def test_the_calendar_is_a_second_step_and_can_be_taken_back(web, monkeypatch):
    app = web()
    c = ready(app)
    monkeypatch.setattr(app.site.google, "calendar", lambda refresh, allowed: one_baxi.PretendCalendar())
    app.google.scope = "openid email profile"                          # they left the calendar boxes unticked
    assert "problem=calendar" in sign_in(app, path="/connect-calendar", client=c).answer.location and not c.get("/me").json["calendar"]
    app.google.scope = f"openid email profile {EVENTS}"
    assert sign_in(app, path="/connect-calendar", client=c).answer.location == "/start?calendar=on"
    assert c.asked["access_type"] == ["offline"] and EVENTS in c.asked["scope"][0]
    assert c.get("/me").json["calendar"] == "ann@example.com" and "a calendar secret" not in c.get("/me").text
    assert c.get("/api/status").json["web"]["calendar"] is True
    c.post("/me", json={"calendar": False}, headers=H)
    assert not c.get("/me").json["calendar"] and app.google.sent[-1][1] == {"token": "a calendar secret"}


def test_deleting_the_account_leaves_nothing(web):
    app = web()
    c = ready(app)
    say(c, "I must finish my report by Friday")
    rest(app)
    c.delete("/me", headers=H)
    cloud = app.site.cloud
    assert not cloud.people and not cloud.robots and not cloud.talks and not cloud.lines and not app.site.homes
    assert c.get("/api/status").status_code == 401


def test_chats_can_be_off(web):
    app = web()
    c = ready(app, save_chats=False)
    say(c, "I must finish my report by Friday")
    rest(app)
    assert c.get("/my/chats").json == []


# ---------- limits ----------
class Rings:
    """Sarvam's phone line, which never really rings here."""

    def __init__(self, monkeypatch, said=()):
        self.rung = []
        monkeypatch.setattr(one_baxi.Phone, "ring", lambda me, person, told: self.rung.append(me.mine) or "call")
        monkeypatch.setattr(one_baxi.Phone, "outcome", lambda me, attempt: {"seconds": 40.0, "said": list(said)})


def phone(app, c):
    r = c.post("/api/phone", headers=H)
    rest(app)
    h = next(h for h in app.site.homes.values() if h.assistant.phoned or True)
    for call in h.assistant.phoned:
        call["next"] = 0
    rest(app)
    return r


def test_two_calls_a_day_for_a_person_and_for_a_number(web, monkeypatch):
    line = Rings(monkeypatch)
    monkeypatch.setattr("baxi.assistant.PHONE_GAP", 0)
    app = web(env=VOICE, calls=True)
    ann = ready(app, phone="9876543210", phone_is_mine=True)
    assert ann.get("/api/status").json["phone"] is True
    for _ in range(3):
        phone(app, ann)
    assert line.rung == ["+919876543210"] * 2
    ann.delete("/me", headers=H)                                       # a new account doesn't bring new calls
    ann = ready(app, phone="9876543210", phone_is_mine=True)
    phone(app, ann)
    bob = ready(app, "bob", phone="9876543210", phone_is_mine=True)    # nor does someone else with the same number
    phone(app, bob)
    assert len(line.rung) == 2


def test_stop_calling_me_blocks_the_number_for_good(web, monkeypatch):
    line = Rings(monkeypatch, said=["Stop calling me"])
    monkeypatch.setattr("baxi.assistant.PHONE_GAP", 0)
    app = web(env=VOICE, calls=True)
    phone(app, ready(app, phone="9876543210", phone_is_mine=True))
    phone(app, ready(app, "bob", phone="9876543210", phone_is_mine=True))
    assert len(line.rung) == 1


def test_guest_returns_after_a_month_without_another_start(web, monkeypatch):
    cloud = PretendCloud()
    app = web(cloud)
    c = app.test_client()
    c.post("/guest", headers=H)
    cookie = c.get_cookie("baxi_me")
    assert cookie.max_age >= 365 * 86400
    old = sign_in(app)
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 40 * 86400)
    assert not old.get("/me").json["signed_in"]
    assert c.get("/me").json["guest"]
    renewed = c.get_cookie("baxi_me")
    assert renewed.value != cookie.value and renewed.max_age == cookie.max_age
    assert c.post("/guest", headers=H).status_code == 200
    assert sum(n for (key, day), n in cloud.counts.items() if key == "guests") == 1
    assert c.delete("/me", headers=H).status_code == 200
    c.set_cookie("baxi_me", renewed.value)
    assert not c.get("/me").json["signed_in"]


def test_legacy_guest_keeps_the_original_deadline(web, monkeypatch):
    app = web()
    c = app.test_client()
    c.post("/guest", headers=H)
    lock = app.site.lock
    data = lock.open(c.get_cookie("baxi_me").value)
    c.set_cookie("baxi_me", lock.shut({"what": "me", "me": data["me"], "guest": True}))
    assert not c.get("/me").headers.get("Set-Cookie")
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 2 * 86400)
    assert not c.get("/me").json["signed_in"]


def test_guests_get_no_calls_no_calendar_and_a_daily_limit(web):
    app = web(env={**VOICE, "BAXI_GUESTS_EACH": "2"}, calls=True)
    c = app.test_client()
    assert c.post("/guest", json={"language": "ta-IN"}, headers=H).json == {"go": "/baxi"}
    me = c.get("/me").json
    assert me["guest"] and me["language"] == "ta-IN" and not me["phone_calls"]
    c.post("/me", json={"phone": "9876543210", "phone_is_mine": True}, headers=H)
    s = c.get("/api/status").json
    assert not s["phone"] and not s["calls"] and c.post("/api/phone", headers=H).status_code == 400 and c.get("/connect-calendar").location == "/"
    assert app.test_client().post("/guest", headers=H).status_code == 200
    assert app.test_client().post("/guest", headers=H).status_code == 429


def test_everyones_spending_counts_together(web):
    app = web(env={"BAXI_SITE_RUPEES": "10"})
    other = web(app.site.cloud, env={"BAXI_SITE_RUPEES": "10"})
    ready(app).get("/api/status")
    h = next(iter(app.site.homes.values()))
    day = app.site.today().isoformat()
    h.assistant.store.add_spend(day, "chat", 6)
    assert not h.assistant.store.over_limit(day, 3, h.assistant.s)
    other.site.purse.add(day, 3)
    other.site.purse.tell(day)
    app.site.purse.tell(day)
    assert h.assistant.store.over_limit(day, 3, h.assistant.s) == "limit"


def test_the_real_settings_are_needed_online():
    from server import from_env
    with pytest.raises(SystemExit):
        from_env({"VERCEL": "1"})
    with pytest.raises(SystemExit):
        Lock("short")


def test_guest_can_go_home_and_sign_in_without_mixing_accounts(web):
    app = web()
    c = app.test_client()
    c.post("/guest", json={}, headers=H)
    assert c.get("/me").json["guest"]
    assert 'href="/" aria-label="Home"' in c.get("/baxi").text
    hero = c.get("/").text.split('<section class="hero wide">')[1].split("</section>")[0]
    assert 'href="/sign-in"' in hero and 'id="guest"' in hero
    google = hero.split('id="google"')[1].split(">")[0]
    assert 'href="/sign-in"' in google and 'enter' not in google
    sign_in(app, client=c)
    assert not c.get("/me").json["guest"]
    assert c.get("/me").json["name"] == "Ann"


def test_every_page_opens(web):
    app = web()
    c = ready(app)
    for path in ("/", "/guide", "/privacy", "/start", "/chats", "/baxi", "/words.json", "/ui/site.css", "/baxi_font.woff2", "/voice_agents.js", "/preview.png?lang=ur-IN&name=Ann"):
        assert c.get(path).status_code == 200, path
    page = c.get("/baxi").get_data(as_text=True)
    assert "window.BAXI_SITE={" in page and "/ui/menu.css" in page
    assert c.get("/start").headers["X-Frame-Options"] == "DENY"


def test_the_first_page_has_everything_its_show_needs(web):
    c = web().test_client()
    page = c.get("/").get_data(as_text=True)
    files = re.findall(r'(?:src|href)="(/ui/[^"]+)"', page)
    assert {"/ui/gsap/gsap.min.js", "/ui/gsap/ScrollTrigger.min.js", "/ui/home.js?v=1"} <= set(files)           # our own copy, so no other website sees who visits
    for name in files:
        assert c.get(name).status_code == 200, name
    script = c.get("/ui/home.js").get_data(as_text=True)
    for name in set(re.findall(r"\$\('([a-z0-9-]+)'\)", script)) | {"yes", "no", "left", "right", "face", "ask", "told", "hello"}:
        assert f'id="{name}"' in page, name


def test_a_shared_link_shows_a_picture(web):
    c = web().test_client()
    page = c.get("/", headers={"Host": "heybaxi.example"}).get_data(as_text=True)
    picture = re.search(r'property="og:image" content="([^"]+)"', page)[1]
    assert picture.startswith("https://heybaxi.example/ui/") and "summary_large_image" in page          # X and WhatsApp ignore a short address
    assert c.get(picture.removeprefix("https://heybaxi.example")).status_code == 200
    assert "<b>" not in c.get("/", headers={"Host": 'x"><b>'}).get_data(as_text=True).partition("</head>")[0]


def test_a_wrong_address_shows_a_way_back(web):
    c = web().test_client()
    page = c.get("/gudie", headers={"Accept": "text/html"})
    assert page.status_code == 404 and 'href="/"' in page.get_data(as_text=True)
    for path in ("/ui/nothing.css", "/gudie"):
        plain = c.get(path)
        assert plain.status_code == 404 and "<" not in plain.get_data(as_text=True)


def test_someone_new_gets_an_example_to_tap_in_every_language(web):
    c = ready(web())
    page, every = c.get("/baxi").get_data(as_text=True), c.get("/words.json").get_json()
    today = re.search(r"const TODAY='([^']+)'", page)[1]
    assert len(every) == 22
    for lang, found in every.items():
        assert re.search(r'[“"](.{10,})[”"]', found[today]), lang                                       # the example is what stands between the quotes


@pytest.mark.parametrize("lang", ["en-IN", "hi-IN", "kn-IN"])
def test_the_first_example_starts_a_task(web, lang):
    app = web()
    c = ready(app, language=lang)
    example = json.loads("{" + re.search(r"const AVOIDED=\{(.+?)\};", c.get("/baxi").get_data(as_text=True))[1].replace("'", '"') + "}")[lang]
    say(c, example)
    rest(app)
    assert any("DBMS" in t["title"] for t in c.get("/api/status").get_json()["tasks"])


# ---------- emails ----------
class Writer:
    """Stands in for the Sarvam agent that writes emails."""

    def __init__(self, monkeypatch):
        self.runs = 0
        monkeypatch.setattr("baxi.practice_ai.PracticeAI.run_mail_agent", self.run, raising=False)

    def run(self, job, on_step):
        self.runs += 1
        job.task = dict(job.task, recipient="Professor Rao")
        job.saw("rao@college.edu")
        job.save_email("Internship", "Dear Professor,\n\nI would like to ask about the internship. Could we talk?\n\nThank you,\nAnn", "rao@college.edu")


def write(app, c, times=1):
    a = robot(app, c)
    out = []
    for _ in range(times):
        task = a.store.add_task(a.person, "Email Professor", "email", "ask about the internship", "Professor")
        a._write_email(a.store.task(task), "en-IN")
        out.append(a._write_email(a.store.task(task), "en-IN").get("limit", False))
    return out


def robot(app, c):
    c.get("/api/status")
    return next(iter(app.site.homes.values())).assistant


def test_ten_emails_a_day_follow_the_account_and_not_the_visit(web, monkeypatch):
    writer = Writer(monkeypatch)
    app = web()
    assert write(app, ready(app), 4) == [False] * 4                    # 8 of 10
    app.site.everyone_to_sleep()
    other = web(app.site.cloud)                                        # another browser, on another copy of the website
    assert write(other, sign_in(other), 2) == [False, True] and writer.runs == 10
    c = sign_in(other)
    c.delete("/me", headers=H)                                         # a new account doesn't bring new ones
    assert write(other, ready(other), 1) == [True] and writer.runs == 10
    bob = web(app.site.cloud)
    assert write(bob, ready(bob, "bob"), 1) == [False]                 # someone else has their own ten


def test_a_broken_counter_never_stops_an_email(web, monkeypatch):
    writer, app = Writer(monkeypatch), web()
    c = ready(app)
    monkeypatch.setattr(app.site.cloud, "count", lambda *a: 1 / 0)
    assert write(app, c) == [False] and writer.runs == 2


def test_the_website_never_sends_an_email_and_keeps_the_draft(web, monkeypatch):
    Writer(monkeypatch)
    app = web()
    c = ready(app)
    a = robot(app, c)
    monkeypatch.setattr(a.mailer, "send", lambda *x: pytest.fail("the website sent an email"))
    say(c, "I have to email my professor about the internship")
    rest(app)
    task = a.store.open_tasks("Ann")[-1]
    a.add_contact("Professor", "rao@college.edu")
    a.lines = a._review(task, "en-IN")
    assert "or is it ready?" in a.lines.text
    a._keep_line(a.lines)
    assert "I can't send emails from here" in say(c, "yes") and a.mode == "idle"
    left = c.get("/api/status").json["tasks"][-1]
    assert left["draft"]["body"].startswith("Dear Professor") and left["draft"]["found_to"] == "rao@college.edu"
    rest(app)
    chat = c.get("/my/chats").json[0]["id"]
    assert any(m["body"].startswith("✉ ") and "📮 rao@college.edu" in m["body"] for m in c.get(f"/my/chats/{chat}").json)


def test_an_email_from_someone_without_a_name_leaves_the_name_blank(web, monkeypatch):
    signs = []
    monkeypatch.setattr("baxi.practice_ai.PracticeAI.run_mail_agent", lambda me, job, on_step: signs.append(job.person), raising=False)
    app = web()
    c = app.test_client()
    c.post("/guest", json={"language": "en-IN"}, headers=H)
    write(app, c)
    assert signs == ["[your name]"] * 2

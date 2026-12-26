"""The Sarvam agent: what it may do, what it is told, and what happens to what it makes. No internet."""
import datetime as dt
import json
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from conftest import START, TZ, Robot

from baxi.agent import FUNCTIONS, NAME, URL, Job, SarvamAgent
from baxi.practice_ai import PracticeAI
from baxi.sarvam_ai import AIError

TASK = {"id": 1, "title": "DBMS report", "about": "B+ trees", "deadline": "2030-01-11", "due_time": None, "kind": "work"}
at = lambda text: dt.datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
FREE = [(at("2030-01-07 16:00"), at("2030-01-07 21:00")), (at("2030-01-08 09:00"), at("2030-01-08 10:30"))]


def make(lang="en-IN", **more):
    return Job(TASK, lang, START, free=FREE, **more)


# ------------------------------------------------------------------ checks on what the agent makes ---
def test_the_agent_has_no_way_to_book_send_or_delete():
    assert {f["name"] for f in FUNCTIONS} == {"read_page", "save_first_page", "save_steps", "get_free_times", "suggest_times"}
    assert make().call("book_event", {}) == ("There is no such function.", True)


def test_suggested_times_must_be_free():
    job = make()
    for bad in (["2030-01-07 12:00"], ["2030-01-08 10:00"], ["tomorrow"], [], ["2030-01-06 17:00"]):
        answer, problem = job.call("suggest_times", {"starts": bad})
        assert problem and answer and not job.times, bad
    assert job.call("suggest_times", {"starts": ["2030-01-08 09:00", "2030-01-07 17:00", "2030-01-07 17:30"]})[1] is False
    assert job.times == [at("2030-01-07 17:00"), at("2030-01-08 09:00")]        # in order, and none that overlap


def test_it_sees_free_times_but_no_event_names():
    assert make().call("get_free_times", {})[0].splitlines() == ["Monday 2030-01-07: 16:00-21:00", "Tuesday 2030-01-08: 09:00-10:30"]
    assert "Do not suggest" in Job(TASK, "en-IN", START, free=[]).call("get_free_times", {})[0]
    assert "none" in Job(TASK, "en-IN", START).message().splitlines()[-1]


def test_sources_must_come_from_a_real_search():
    job = make()
    job.found["https://real.edu/x"] = "Real notes"
    job.call("save_first_page", {"title": "B+ trees", "lines": ["What it is | How is it different from a B tree?", "Example | Draw one with order 3"],
                                 "sources": ["https://made-up.com", "https://real.edu/x"]})
    assert job.sources == [{"title": "Real notes", "url": "https://real.edu/x"}]
    assert job.first_page.startswith("B+ trees\n\n1. What it is\n   How is it different")


def test_pages_are_tidy_headings_with_questions():
    job = make()
    plain = {"title": "B+ trees", "lines": ["1. Introduction [cite:4a24ba2a]", "Structure of the tree"], "sources": []}
    assert "a colon, and one question" in job.call("save_first_page", plain)[0] and not job.first_page
    assert not job.call("save_first_page", plain)[1] and job.first_page.endswith("1. Introduction\n2. Structure of the tree")
    job.call("save_steps", {"steps": ["Open a blank page [10m]", "Write **the title** | 5"]})
    assert [s["text"] for s in job.steps] == ["Open a blank page.", "Write the title."]


@pytest.mark.parametrize("sent", [
    "विषय | किस बारे में लिखना है?\nउदाहरण | कौन सा उदाहरण दोगे?", ["विषय | किस बारे में लिखना है?", "उदाहरण | कौन सा उदाहरण दोगे?"],
    '["विषय | किस बारे में लिखना है?", "उदाहरण | कौन सा उदाहरण दोगे?"]', '<argvalue>["विषय | किस बारे में लिखना है?\n   ",\n "उदाहरण | कौन सा उदाहरण दोगे?\n"]',
    '["विषय | किस बारे में लिखना है?", "उदाहरण | कौन सा उदाहरण दोगे?"', "विषय: किस बारे में लिखना है?\nउदाहरण: कौन सा उदाहरण दोगे?"])
def test_lines_are_read_however_they_are_sent(sent):
    job = make("hi-IN")
    assert job.call("save_first_page", {"title": "रिपोर्ट", "lines": sent, "sources": ""}) == ("Saved.", False)
    assert job.first_page == "रिपोर्ट\n\n1. विषय\n   किस बारे में लिखना है?\n2. उदाहरण\n   कौन सा उदाहरण दोगे?"


def test_everything_on_one_line_is_split_and_it_cannot_get_stuck():
    job = make()
    assert job.call("save_steps", {"steps": "Open a file | Write the title | Draw one tree"}) == ("Saved.", False)
    assert [s["text"] for s in job.steps] == ["Open a file.", "Write the title.", "Draw one tree."]
    assert ["Leave this one" in job.call("save_first_page", {"title": "x", "lines": "no"})[0] for _ in range(4)] == [False, False, True, True]


def test_steps_are_small_and_in_the_right_language():
    job = make("hi-IN")
    answer, problem = job.call("save_steps", {"steps": ["Open a new file | 2", "Write the title | 5"]})
    assert problem and "Hindi" in answer
    assert not job.call("save_steps", {"steps": ["1. नई फ़ाइल खोलो | 1", "- DBMS notes पढ़ो | 45"]})[1]
    assert job.steps == [{"text": "नई फ़ाइल खोलो।", "minutes": 5}, {"text": "DBMS notes पढ़ो।", "minutes": 10}]


def test_wrong_values_are_explained_not_crashed_on():
    job = make()
    for name, args in (("save_steps", {}), ("save_steps", {"steps": 5}), ("suggest_times", {"when": "x"}), ("save_first_page", None),
                       ("save_steps", {"steps": [None, {}]})):
        answer, problem = job.call(name, args)
        assert problem and answer, name


# ------------------------------------------------------------------ talking to Sarvam ---
class Cloud:
    """A stand-in for Sarvam's servers that follows the documented answers."""

    def __init__(self, turns, agents=()):
        self.turns, self.agents, self.calls = list(turns), list(agents), []

    def __call__(self, request):
        path, body = request.url.path, json.loads(request.content or b"{}")
        self.calls.append((request.method, path, body))
        assert request.headers["authorization"] == "Bearer k" and request.headers["x-panja-origin"] == "managed_agents"
        if path in ("/v1/responses",) or path.endswith("/tool-results"):
            events = self.turns.pop(0)
            if isinstance(events, int):
                return httpx.Response(events, json={"message": "private words"})
            return httpx.Response(200, text=": ping\n\n" + "".join(f"id: 1\ndata: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n")
        if path == "/v2/agents" and request.method == "GET":
            return httpx.Response(200, json={"data": self.agents})
        if request.method == "DELETE":
            return httpx.Response(204)
        if path == "/v2/agents":
            self.agents.append({"id": "a1", "name": body["name"], "deployState": "live"})
        if request.method == "PATCH" and path == "/v2/agents/a1":
            self.agents[0]["description"] = body["description"]
        return httpx.Response(200, json={"id": "s1" if path == "/v1/conversations" else "a1"})

    def agent(self):
        return SarvamAgent("k", httpx.Client(base_url=URL, transport=httpx.MockTransport(self)))


def asks(name, **args):
    return [{"type": "data-function-call-request", "data": {"requestId": "r-" + name, "calls": [{"toolCallId": "c", "name": name, "arguments": args}]}},
            {"type": "finish", "finishReason": "stop"}]


SEARCH = [{"type": "tool-input-available", "toolCallId": "w", "toolName": "web_search", "input": {"query": "b+ trees"}},
          {"type": "tool-output-available", "toolCallId": "w", "output": {"results": [{"title": "Notes", "url": "https://real.edu/x"}, {"url": "javascript:x"}]}}]
DONE = [{"type": "text-delta", "delta": "done"}, {"type": "finish", "messageMetadata": {"usage": {"inputTokens": 10, "outputTokens": 2}}}]


def test_a_whole_run_and_the_session_is_deleted():
    cloud = Cloud([SEARCH + asks("save_steps", steps=["Open a file | 2", "Write the title | 5"]), asks("suggest_times", starts=["2030-01-07 03:00"]),
                   asks("suggest_times", starts=["2030-01-07 17:00"]), DONE])
    job, steps, agent = make(), [], cloud.agent()
    assert agent.run(job, lambda *s: steps.append(s))["outputTokens"] == 2
    assert steps == [("web_search", "b+ trees"), ("save_steps", ""), ("suggest_times", "")]      # the refused try isn't shown as done
    assert job.times == [at("2030-01-07 17:00")] and job.found == {"https://real.edu/x": "Notes"}
    refused = [b for m, p, b in cloud.calls if p.endswith("tool-results")][1]["results"][0]
    assert refused["isError"] and "not free" in refused["output"]
    assert cloud.calls[-1][:2] == ("DELETE", "/v1/conversations/s1")


def test_the_agent_runs_on_sarvams_own_model_and_is_made_once():
    cloud = Cloud([DONE, DONE, DONE])
    cloud.agent().run(make())
    created = next(b for m, p, b in cloud.calls if (m, p) == ("POST", "/v2/agents"))
    assert created["name"] == NAME and created["settings"]["model"] == "sarvam-105b"
    before = len(cloud.calls)
    cloud.agent().run(make())                              # a restart finds it again
    assert not [p for m, p, b in cloud.calls[before:] if p == "/v2/agents/a1/deploy"]
    cloud.agents[0]["description"] = "Setup old"
    before = len(cloud.calls)
    cloud.agent().run(make())
    assert [p for m, p, b in cloud.calls[before:] if p == "/v2/agents/a1/deploy"] and len(cloud.agents) == 1


def test_two_tasks_at_once_set_the_agent_up_once_and_a_conflict_is_no_problem():
    """Sarvam answers 409 when there is nothing new to save, because another copy of Baxi has just saved it."""
    class Busy(Cloud):
        def __call__(self, request):
            answer = super().__call__(request)
            time.sleep(0.01)
            return httpx.Response(409, json={}) if request.url.path.endswith("/versions") else answer
    cloud = Busy([DONE] * 4, [{"id": "a1", "name": NAME, "deployState": "live", "description": "Setup old"}])
    agent = cloud.agent()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: agent.run(make()), range(4)))
    assert [p for m, p, b in cloud.calls].count("/v2/agents/a1/deploy") == 1 and not cloud.turns


@pytest.mark.parametrize("turn, kind", [(401, "key"), (429, "busy"), (503, "busy"), ([{"type": "error", "errorText": "x"}], "busy")])
def test_problems_are_reported_without_private_words(turn, kind):
    cloud = Cloud([turn])
    with pytest.raises(AIError) as e:
        cloud.agent().run(make())
    assert e.value.kind == kind and "private" not in str(e.value)
    assert cloud.calls[-1][0] == "DELETE"


# ------------------------------------------------------------------ in Baxi ---
class AgentAI(PracticeAI):
    """Practice answers, with an agent that does a fixed job."""
    fail = False

    def run_agent(self, job, on_step):
        self.job = job
        job.found["https://real.edu/x"] = "Notes"
        for name, args in (("save_first_page", {"title": "B+ trees", "lines": ["What it is | Why use one?", "Example | Draw one"], "sources": ["https://real.edu/x"]}),
                           ("save_steps", {"steps": ["Open a new file | 2", "Write the title | 5"]}), ("get_free_times", {}),
                           ("suggest_times", {"starts": ["2030-01-07 17:00", "2030-01-08 10:00"]})):
            if self.fail and name == "suggest_times":
                raise AIError("sarvam agent: took too long", "busy")
            answer, problem = job.call(name, args)
            assert not problem, answer
            on_step(name, "")


@pytest.fixture
def baxi(tmp_path):
    robot = Robot(tmp_path, ai=AgentAI(lambda: START.date()))
    robot.sit("Afreen")
    robot.t += 30
    return robot


def offer(baxi):
    baxi.say("I have to finish my DBMS report by Friday")
    baxi.work()
    baxi.sit("Afreen", seconds=30)
    return baxi.said()


def test_it_starts_the_task_then_asks_before_booking(baxi):
    said = offer(baxi)
    assert "a first page and 2 small steps" in said and "today at 5 PM and tomorrow at 10 AM, for 60 minutes?" in said, said
    assert baxi.a.mode == "confirm_slots" and baxi.screen()["kind"] == "confirm" and not baxi.calendar.added
    assert baxi.a.status()["yes_no"]
    assert "say yes or no" in baxi.say("hmm maybe").lower() or not baxi.calendar.added
    assert baxi.say("yes").startswith("Booked: Work on")
    assert [x.split("|")[1:] for x in baxi.calendar.added] == [["2030-01-07 17:00", "60"], ["2030-01-08 10:00", "60"]]
    task = baxi.store.open_tasks("Afreen")[0]
    assert "slots" not in task["draft"] and task["draft"]["sources"][0]["url"] == "https://real.edu/x"
    baxi.say("yes")
    assert len(baxi.calendar.added) == 2                   # a second yes books nothing more


def test_no_books_nothing_and_offers_the_first_step(baxi):
    offer(baxi)
    said = baxi.say("no")
    assert not baxi.calendar.added and "Open a new file" in said and baxi.a.mode == "offered"
    baxi.say("yes")
    assert baxi.a.mode == "working" and not baxi.calendar.added


def test_another_time_is_asked_again_before_booking(baxi):
    offer(baxi)
    said = baxi.say("no, tomorrow at 6 pm")
    assert "6 PM" in said and not baxi.calendar.added and baxi.a.mode == "confirm_slots"
    assert "already have something" in baxi.say("make it 1 pm tomorrow") and not baxi.calendar.added
    baxi.say("yes")
    assert [x.split("|")[1] for x in baxi.calendar.added] == ["2030-01-08 18:00"]


def test_nothing_is_booked_if_someone_else_is_there(baxi):
    offer(baxi)
    baxi.a.seen(["Afreen"], 1)
    baxi.a.seen(["Akshay"])
    baxi.say("yes")
    assert not baxi.calendar.added


def test_ignoring_it_books_nothing(baxi):
    offer(baxi)
    baxi.sit("Afreen", seconds=100)
    assert not baxi.calendar.added and baxi.a.mode != "confirm_slots"


def test_if_the_agent_stops_its_work_is_kept(baxi):
    baxi.ai.fail = True
    said = offer(baxi)
    assert "already started" in said and baxi.a.mode == "offered", said
    assert baxi.store.steps(baxi.store.open_tasks("Afreen")[0]["id"])[0]["text"] == "Open a new file."


def test_the_page_shows_what_sarvam_did_only_to_its_owner(baxi):
    offer(baxi)
    did = [x["did"] for x in baxi.a.status()["sarvam"]]
    assert did[0].startswith("started on") and did[1:] == ["wrote your first page", "made small steps", "checked when you're free", "picked times to suggest"]
    baxi.leave()
    baxi.sit("Akshay")
    assert baxi.a.status()["sarvam"] == []


def test_the_agent_gets_the_assignment_page_and_no_event_names(baxi):
    baxi.calendar.day = [{"summary": "Doctor visit", "start": {"dateTime": "2030-01-07T12:00:00+05:30"}}]
    baxi.a.notice(b"%PDF", "application/pdf", "dbms.pdf")
    baxi.work()
    baxi.sit("Afreen", seconds=60)                         # after their day has been on the screen
    assert baxi.a.mode == "confirm_date"
    baxi.say("yes")
    baxi.work()
    assert "database indexing" in baxi.ai.job.call("read_page", {})[0] and "ASSIGNMENT PAGE: yes" in baxi.ai.job.message()
    assert "Doctor" not in baxi.ai.job.message() + baxi.ai.job.call("get_free_times", {})[0]


def test_small_lists_do_not_use_the_agent(baxi):
    baxi.say("today I want to buy milk, call the bank and learn graphs")
    baxi.work()
    assert not hasattr(baxi.ai, "job")

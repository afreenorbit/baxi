"""The microphone and touch layer on the Pi, with the voice on the laptop. No hardware: sound, touches and time are made up."""
import io
import math
import struct
import wave

import numpy as np
import pytest

import pi_audio
from baxi import screens, touch
from baxi.mic import OPEN, TAIL, Mic
from baxi.sarvam_ai import AIError


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def mic():
    m = Mic(Clock())
    m.poll(False)
    return m


def wait(m, seconds):
    for _ in range(round(seconds / 0.2)):
        m.clock.t += 0.2
        m.poll(m.hearing)


# ---- when the mic is open ----
def test_the_mic_is_shut_while_baxi_talks_then_opens_for_a_while(mic):
    assert mic.state() == "off"
    mic.spoke(3, True)
    wait(mic, 3 + TAIL - 0.4)
    assert mic.state() == "off"
    wait(mic, 0.8)
    assert mic.state() == "open"
    wait(mic, OPEN)
    assert mic.state() == "off"


def test_it_stays_shut_when_there_is_nobody_to_listen_to(mic):
    mic.spoke(1, False)
    wait(mic, 5)
    assert mic.state() == "off"


def test_talk_stop_and_send(mic):
    mic.press("on")
    assert mic.state() == "open"
    assert mic.poll(True) == "hearing"
    wait(mic, OPEN + 5)
    assert mic.state() == "hearing"                        # a long answer isn't cut off
    mic.press("send")
    assert mic.poll(True) == "send" and mic.poll(False) == "off"
    mic.press("on")
    mic.press("off")
    assert mic.state() == "off" and mic.poll(True) == "off"      # a late "I hear someone" doesn't open it


def test_a_noisy_room_gives_up_after_two_tries(mic):
    for expected in ("open", "open", "off"):
        mic.missed()
        assert mic.state() == expected
        mic.poll(True), mic.poll(False)


def test_a_reply_nobody_collects_is_dropped(mic):
    mic.waiting.append((mic.clock(), "Afreen", None, "", None))
    assert mic.state() == "thinking"
    wait(mic, 21)
    assert mic.state() == "off" and not mic.waiting


# ---- cutting out one turn ----
def sound(seconds, level):
    """Loud sound is bumpy, like real syllables. That's how speech is told from a fan."""
    n = pi_audio.SLICE_BYTES // 2
    one = lambda v: struct.pack(f"<{n}h", *(int(v * 32768 * math.sqrt(2) * math.sin(i / 3)) for i in range(n)))
    loud, soft = one(level), one(level / 10 if level > .01 else level)
    return [soft if i % 8 == 7 else loud for i in range(round(seconds * 1000 / pi_audio.SLICE_MS))]


def run(turns, pieces, state="open"):
    for i, p in enumerate(pieces):
        wav = turns.add(p, "hearing" if state == "open" and turns.hearing else state)
        if wav:
            return (i + 1) * pi_audio.SLICE_MS / 1000, wave.open(io.BytesIO(wav)).getnframes() / pi_audio.RATE
    return None


def test_five_quiet_seconds_end_your_turn():
    at, length = run(pi_audio.Turns(5), sound(1, .001) + sound(3, .05) + sound(9, .001))
    assert abs(at - 9) < 0.5 and 3.5 < length < 5          # the wait itself isn't sent
    at, _ = run(pi_audio.Turns(5), sound(2, .05) + sound(4, .001) + sound(2, .05) + sound(9, .001))
    assert abs(at - 13) < 0.5                              # a pause to think
    at, _ = run(pi_audio.Turns(2), sound(3, .05) + sound(9, .001))
    assert abs(at - 5) < 0.5


def test_noise_and_a_shut_mic_record_nothing():
    assert run(pi_audio.Turns(), sound(20, .001)) is None
    fan = sound(.06, .015) * 300
    assert run(pi_audio.Turns(), fan) is None
    assert run(pi_audio.Turns(), sound(2, .001) + sound(.06, .5) + sound(9, .001)) is None      # one knock
    for state in ("off", "thinking"):
        t = pi_audio.Turns()
        assert run(t, sound(4, .1) + sound(9, .001), state) is None and not t.pcm and not t.lead


def test_what_was_heard_is_forgotten_when_the_mic_shuts():
    t = pi_audio.Turns()
    for p in sound(2, .05):
        t.add(p, "hearing" if t.hearing else "open")
    assert t.hearing
    t.add(sound(.06, .05)[0], "off")
    assert not t.hearing and not t.pcm


def test_send_ends_the_turn_at_once():
    t = pi_audio.Turns()
    for p in sound(2, .05):
        t.add(p, "hearing" if t.hearing else "open")
    t.add(sound(.06, .05)[0], "hearing")
    assert t.add(sound(.06, .05)[0], "send")


def test_the_microphone_is_found_by_name(monkeypatch):
    listed = "**** List of CAPTURE Hardware Devices ****\ncard 2: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]\n"
    monkeypatch.setattr(pi_audio.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": listed}))
    assert pi_audio.find_microphone() == "plughw:CARD=Device,DEV=0"
    monkeypatch.setattr(pi_audio.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""}))
    assert pi_audio.find_microphone() is None


# ---- the server ----
WAV = pi_audio.wav_from_pcm(b"".join(sound(1, .05)))


@pytest.fixture
def web(robot, monkeypatch):
    robot.sit("Afreen")
    robot.said()
    robot.web, robot.app.mic.clock = robot.app.test_client(), Clock()
    robot.web.get("/mic")
    monkeypatch.setattr(robot.ai, "transcribe", lambda *a, **k: ("I need to finish my lab report by Friday", "en-IN"))
    return robot


def test_the_pi_hears_and_the_laptop_page_answers(web):
    assert web.web.post("/pi_talk", data=WAV).get_json()["heard"].startswith("I need to finish")
    assert web.web.get("/status").get_json()["mic"] == "thinking"
    r = web.web.get("/events")
    assert r.status_code == 200 and r.mimetype == "audio/wav" and len(r.data) > 100
    assert "lab%20report" in r.headers["X-Transcript"] and "lab%20report" in r.headers["X-Reply"].lower()
    assert web.web.get("/mic").get_json()["state"] == "off"       # Baxi is talking
    web.app.mic.clock.t += 9
    assert web.web.get("/mic").get_json()["state"] == "open"      # your turn


def test_an_answer_is_not_read_to_someone_else(web):
    web.web.post("/pi_talk", data=WAV)
    web.leave()
    web.sit("Akshay")
    web.said()
    assert web.web.get("/events").status_code == 204


def test_noise_gets_no_answer_and_trouble_is_named(web, monkeypatch):
    monkeypatch.setattr(web.ai, "spends_money", True, raising=False)
    monkeypatch.setattr(web.ai, "transcribe", lambda *a, **k: ("", "en-IN"))
    assert web.web.post("/pi_talk", data=WAV).status_code == 204 and not web.app.mic.waiting

    def fail(*a, **k):
        raise AIError("x", "offline")
    monkeypatch.setattr(web.ai, "transcribe", fail)
    assert "Wi-Fi" in web.web.post("/pi_talk", data=WAV).get_json()["reply"] and not web.app.mic.thinking


def test_baxi_never_starts_talking_over_you(web):
    web.a._announce("hello", name="Afreen")
    web.web.post("/mic", data="on")
    web.web.get("/mic?hearing=1")
    assert web.web.get("/events").status_code == 204
    web.web.get("/mic?hearing=0")
    assert web.web.get("/events").status_code == 200


def test_mic_routes_check_what_they_get_and_need_the_key(tmp_path):
    from conftest import Robot
    page = Robot(tmp_path, key="secret").app.test_client()
    assert page.get("/mic").status_code == 401 and page.post("/pi_talk", data=WAV).status_code == 401
    ok = {"X-Baxi-Key": "secret"}
    assert page.post("/mic", data="loud", headers=ok).status_code == 400 and page.post("/pi_talk", data=b"x", headers=ok).status_code == 400
    assert page.get("/status", headers=ok).get_json()["mic"] is None


# ---- touch ----
def test_buttons_are_where_they_are_drawn():
    img = np.asarray(screens.render(screens.samples()["4_confirm"]))
    for x, y in ((30, 165), (290, 220)):
        said = screens.touched({"kind": "confirm"}, x, y)
        assert tuple(img[y, x]) == {"yes": screens.GREEN, "no": screens.RED}[said]
    assert screens.touched({"kind": "confirm"}, 160, 190) == screens.touched({"kind": "confirm"}, 80, 60) == ""
    from baxi import words
    assert [words.reason(screens.touched({"kind": "why"}, x, y)) for y in (90, 190) for x in (80, 240)] == list(words.REASONS)


def test_touching_yes_is_a_yes_but_not_too_soon_or_with_company(web):
    web.say("I need to write the lab report")
    web.work()
    web.say("forget this task")
    assert web.a.mode == "confirm_forget"
    web.app.tap(80, 190)
    assert web.store.open_tasks("Afreen")                  # the question had only just appeared
    web.t += 1
    web.app.tap(160, 60)
    assert web.store.open_tasks("Afreen")                  # not on a button
    web.a.company = True
    web.app.tap(80, 190)
    assert web.store.open_tasks("Afreen")
    web.a.company = False
    web.app.tap(80, 190)
    assert not web.store.open_tasks("Afreen") and web.app.mic.waiting


def test_touching_anywhere_else_is_the_talk_button(web):
    web.app.tap(100, 100)
    assert web.app.mic.state() == "open"
    web.app.tap(100, 100)
    assert web.app.mic.state() == "off"


GOOD = {"clk": 11, "cs": 7, "din": 10, "do": 9, "irq": None}


@pytest.mark.parametrize("change, why", [({}, None), ({"cs": 5}, None), ({"clk": 21, "din": 20, "do": 19, "cs": 18, "irq": 16}, None), ({"cs": 25}, "DC"),
                                         ({"irq": 17}, "sensor"), ({"irq": 24}, "sensor"), ({"cs": 8}, "CS"), ({"do": 7}, "same"), ({"clk": 5}, "LCD"), ({"cs": None}, "numbers"), ({"cs": 40}, "numbers")])
def test_wrong_touch_pins_are_refused(change, why):
    found = touch.problem({**GOOD, **change})
    assert found is None if why is None else why in found


class Finger:
    """A touch chip turned a quarter and mirrored, as on these boards."""
    at = None

    def read(self, command):
        if self.at is None:
            return {touch.Z1: 0, touch.Z2: 4095}.get(command, 0)
        x, y = self.at
        return {touch.Z1: 900, touch.Z2: 2500, touch.X: 300 + y * 14, touch.Y: 3800 - x * 11}[command]


def test_one_tap_is_one_touch_in_the_right_place():
    finger = Finger()
    raw = lambda x, y: (300 + y * 14, 3800 - x * 11)
    marks = [(40, 40), (280, 40), (280, 200), (40, 200)]
    t = touch.Touch({**GOOD, "fit": touch.make_fit([raw(*m) for m in marks], marks)}, bus=finger)
    taps = []
    for at, times in ((None, 5), ((84, 190), 20), (None, 5), ((240, 60), 20), (None, 5)):
        finger.at = at
        taps += [p for p in (t.step() for _ in range(times)) if p]
    assert len(taps) == 2 and all(abs(a - b) <= 1 for got, want in zip(taps, ((84, 190), (240, 60))) for a, b in zip(got, want))


def test_a_loose_wire_is_not_a_touch():
    for value in (0, 4095):
        bus = type("B", (), {"read": lambda self, c: value})()
        assert touch.Touch(GOOD, bus=bus).raw() is None


def test_touch_is_off_without_its_file(tmp_path):
    assert touch.load(tmp_path / "touch.json") is None


# ---- the real wiring ----
class Chip:
    """An XPT2046 as its data sheet describes it: reads a command on rising clocks, and puts out each bit on a falling one."""
    VALUES = {touch.X: 0xABC, touch.Y: 0x123, touch.Z1: 0x7F1, touch.Z2: 0x001}

    def __init__(self, pins):
        self.at, self.level, self.clocks, self.command, self.out = {v: k for k, v in pins.items()}, {}, 0, 0, 0

    def set(self, gpio, value):
        name, old = self.at[gpio], self.level.get(gpio, 0)
        self.level[gpio] = value
        if name == "cs" and value != old:
            self.clocks = self.command = self.out = 0
        if name != "clk" or value == old or self.level[self.gpio("cs")]:
            return
        if value:
            self.clocks += 1
            if self.clocks <= 8:
                self.command = self.command << 1 | self.level.get(self.gpio("din"), 0)
        else:
            bit = 11 - (self.clocks - 9)
            self.out = self.VALUES[self.command] >> bit & 1 if self.clocks >= 9 and bit >= 0 else 0

    def gpio(self, name):
        return next(g for g, n in self.at.items() if n == name)


def test_the_wires_in_the_guide_read_the_chip_correctly(monkeypatch):
    import sys
    from types import ModuleType

    import touch_setup
    assert touch.problem(touch_setup.WIRES) is None
    chip = Chip(touch_setup.WIRES)

    class Out:
        def __init__(self, gpio, initial_value=False):
            self.gpio = gpio
            chip.set(gpio, int(initial_value))
        value = property(lambda self: chip.level[self.gpio], lambda self, v: chip.set(self.gpio, int(v)))
        on, off = lambda self: chip.set(self.gpio, 1), lambda self: chip.set(self.gpio, 0)

    class In:
        def __init__(self, gpio):
            assert chip.at[gpio] == "do"
        value = property(lambda self: chip.out)
    fake = ModuleType("gpiozero")
    fake.DigitalOutputDevice, fake.DigitalInputDevice = Out, In
    monkeypatch.setitem(sys.modules, "gpiozero", fake)
    t = touch.Touch(touch_setup.WIRES)
    assert isinstance(t.bus, touch.WireBus) and {c: t.bus.read(c) for c in chip.VALUES} == chip.VALUES


def test_finding_the_sensor_changes_only_its_own_line(tmp_path):
    import find_sensor
    assert find_sensor.pick({17: 0, 24: 9}) == 24 and find_sensor.pick({17: 3, 24: 9}) is None and find_sensor.pick({17: 0, 24: 0}) is None
    for before, after in (("A=1\nB=x y\n", "A=1\nB=x y\nBAXI_PIR_GPIO=24\n"), ("A=1\nBAXI_PIR_GPIO=17\nB=2\n", "A=1\nBAXI_PIR_GPIO=24\nB=2\n")):
        path = tmp_path / "x.env"
        path.write_text(before, "utf-8")
        find_sensor.save(24, path)
        assert path.read_text("utf-8") == after


# ---- finding wires that aren't where they should be ----
class ChipBus:
    """The touch chip on wires that may be in another order. Reads sense only if ours matches."""

    def __init__(self, real, pins):
        self.ok = all(real[k] == pins[k] for k in ("clk", "cs", "din", "do"))
        self.clk = self.cs = self.din = self.do = type("Part", (), {"close": lambda self: None})()

    def read(self, command):
        return {touch.Z1: 900, touch.Z2: 2500, touch.X: 1200, touch.Y: 2700}[command] if self.ok else 0


@pytest.mark.parametrize("real", [{"clk": 21, "cs": 18, "din": 20, "do": 19}, {"clk": 21, "cs": 18, "din": 19, "do": 20}, {"clk": 20, "cs": 16, "din": 21, "do": 19}])
def test_swapped_touch_wires_are_found(real):
    import find_wires
    found = find_wires.try_orders(sorted(find_wires.TOUCH), lambda pins: ChipBus(real, pins))
    assert found == [(real["clk"], real["cs"], real["din"], real["do"])]


def test_a_dead_or_stuck_touch_layer_finds_nothing():
    import find_wires
    for value in (0, 4095, 2000):
        bus = lambda pins, v=value: type("B", (ChipBus,), {"read": lambda self, c: v})(pins, pins)
        assert find_wires.try_orders(sorted(find_wires.TOUCH), bus) == []


def test_listening_tells_a_press_from_a_sensor_and_an_empty_pin():
    import find_wires
    now = [0.0]

    def look(levels):
        wires = {g: type("W", (), {"value": property(lambda self, f=f: f(now[0]))})() for g, f in levels.items()}
        now[0] = 0.0
        return find_wires.listen(wires, 4, lambda: now[0], lambda s: now.__setitem__(0, now[0] + s))
    rest, a = look({16: lambda t: 1, 24: lambda t: 0, 5: lambda t: 1})
    held, b = look({16: lambda t: 0, 24: lambda t: 0, 5: lambda t: 1})
    assert find_wires.went_low(rest, held, a, b) == [16]
    seen, looks = look({24: lambda t: 1 < t < 3, 5: lambda t: 0})
    assert find_wires.went_high(seen, looks) == [24] and seen[24][1] == 2


def test_the_wire_finder_never_touches_the_lcds_pins():
    import find_wires
    assert not {7, 8, 9, 10, 11, 25, 27} & set(find_wires.FREE) and find_wires.TOUCH <= set(find_wires.FREE)
    assert len(set(find_wires.FREE.values())) == len(find_wires.FREE)


def test_a_pin_in_use_is_skipped(capsys):
    import find_wires

    def make(g, **how):
        if g == 16:
            raise RuntimeError("GPIO busy")
        return g
    got = find_wires.open_inputs(make, find_wires.FREE, pull_up=True)
    assert 16 not in got and len(got) == len(find_wires.FREE) - 1 and "pin 36 (GPIO 16) is in use" in capsys.readouterr().out


# ---- quick answers ----
def test_an_answer_is_delivered_as_soon_as_it_is_ready(web):
    import threading
    import time
    threading.Timer(0.4, lambda: web.web.application.test_client().post("/pi_talk", data=WAV)).start()
    start = time.monotonic()
    r = web.web.get("/events?wait=5")
    assert r.status_code == 200 and time.monotonic() - start < 1.5
    start = time.monotonic()
    assert web.web.get("/events?wait=0.3").status_code == 204 and 0.25 < time.monotonic() - start < 1
    assert len(web.web.post("/pi_talk", data=WAV).get_json()["seconds"]) == 3


# ---- waking up ----
@pytest.mark.parametrize("said, rest", [("Hello.", ""), ("Hello Baxi!", ""), ("Hi there", ""), ("Hey Boxy, who won the final?", "who won the final?"), ("Baxi take my viva", "take my viva"),
                                        ("Okay so Baxi, stop", "stop"), ("Who won the IPL, Baxi?", "Who won the IPL,"), ("हेलो बैक्सी, मेरा viva लो", "मेरा viva लो"),
                                        ("Hello, I am really tired", "I am really tired"), ("So I told him to come tomorrow", None), ("", None), ("the taxi is here", None)])
def test_what_wakes_baxi(said, rest):
    from baxi.words import calls_baxi
    assert calls_baxi(said) == rest


@pytest.fixture
def ear(web):
    web.app.mic.wake = True
    web.web.get("/mic")
    return web


def says(monkeypatch, robot, text):
    monkeypatch.setattr(robot.ai, "transcribe", lambda *a, **k: (text, "en-IN"))
    return robot.web.post("/pi_talk?wake=1", data=WAV)


def test_hello_wakes_it_and_then_the_mic_is_open(ear, monkeypatch):
    assert ear.web.get("/mic").get_json()["state"] == ear.web.get("/mic?hearing=1").get_json()["state"] == "ear"
    assert says(monkeypatch, ear, "Hello.").get_json()["reply"] == "Yes, Afreen? I'm listening."
    assert ear.web.get("/events").status_code == 200
    ear.app.mic.clock.t += 6
    assert ear.web.get("/mic").get_json()["state"] == "open"
    assert "lab report" in says(monkeypatch, ear, "Baxi, I need to finish my lab report by Friday").get_json()["reply"].lower()


def test_talk_that_is_not_for_baxi_is_dropped_and_soon_not_listened_to(ear, monkeypatch, capsys):
    for i in range(4):
        assert ear.web.get("/mic").get_json()["state"] == "ear"
        assert says(monkeypatch, ear, "so I told him about the exam").status_code == 204
    assert ear.web.get("/mic").get_json()["state"] == "off"
    ear.app.mic.clock.t += 61
    assert ear.web.get("/mic").get_json()["state"] == "ear"
    assert not ear.app.mic.waiting and "exam" not in str(ear.a.history) + capsys.readouterr().out and not ear.store.open_tasks("Afreen")


def test_it_listens_for_its_name_only_when_someone_it_knows_is_alone(ear):
    ear.a.company = True
    assert ear.web.get("/mic").get_json()["state"] == "off"
    ear.a.company, ear.app.mic.wake = False, False
    assert ear.web.get("/mic").get_json()["state"] == "off"


def test_hello_is_noticed_after_one_quiet_second():
    t = pi_audio.Turns(2)
    at, _ = run(t, sound(1, .001) + sound(1, .05) + sound(9, .001), "ear")
    assert abs(at - 3) < .3 and t.woke
    assert run(t, sound(1, .001) + sound(1, .05) + sound(9, .001))[0] > 3.7 and not t.woke


# ---- one page speaks ----
def test_only_the_newest_page_speaks_and_nothing_is_lost(robot):
    import requests
    from talk_app import create_app
    robot.sit("Afreen")
    robot.said()
    pi, hook = robot.app.test_client(), {}

    def send(method, url, data=None, timeout=0, headers=None):
        r = pi.open(url.replace("http://pi", ""), method=method, data=data, headers=headers)
        if "/events" in url and hook:
            hook.pop("then")()
        out = requests.Response()
        out.status_code, out._content = r.status_code, r.data
        out.headers.update(dict(r.headers))
        return out
    page = create_app("http://pi", "", send=send).test_client()
    how = dict(base_url="http://localhost:8765")
    claim = lambda name: page.post("/page", data=name, headers={"X-Baxi-Page": "1"}, **how)
    events = lambda name: page.get("/api/events?page=" + name, **how)
    claim("one")
    robot.a._announce("hello", name="Old"), robot.a._announce("hello", name="New")
    claim("two")                                           # a second window opens
    assert events("one").status_code == 409
    r = events("two")
    assert "New" in r.headers["X-Reply"] and events("two").status_code == 204       # the old line was dropped
    robot.a._announce("hello", name="Late")
    hook["then"] = lambda: claim("three")                  # opened while page two was waiting for an answer
    assert events("two").status_code == 409 and "Late" in events("three").headers["X-Reply"] and events("three").status_code == 204


def test_a_whole_sentence_after_its_name_is_not_cut_off():
    t = pi_audio.Turns(5)
    speech = sound(1, .001) + sound(3, .05) + sound(4, .001) + sound(3, .05) + sound(9, .001)       # "Baxi, I have a meeting ... tomorrow at five"
    at, length = run(t, speech, "ear")
    assert abs(at - 16) < .4 and length > 9.5 and t.woke
    at, _ = run(pi_audio.Turns(5), sound(1, .001) + sound(1, .05) + sound(9, .001), "ear")
    assert abs(at - 3) < .3                                # just "hello Baxi" is still answered quickly


def test_baxi_is_patient_unless_told_otherwise():
    import re
    from pathlib import Path
    here = Path(pi_audio.__file__).parent
    assert "BAXI_SILENCE:-5}" in (here / "start_pi.sh").read_text("utf-8")
    assert re.search(r'"--silence", type=float, default=5\.0', (here / "pi_audio.py").read_text("utf-8"))


def talking(seconds, voice, room, seed=1):
    """Real talk: syllables, and a voice that gets softer and louder over a sentence, on top of the room's own noise."""
    import random
    r, out, n = random.Random(seed), [], pi_audio.SLICE_BYTES // 2
    for i in range(round(seconds * 1000 / pi_audio.SLICE_MS)):
        level = math.hypot(room * r.uniform(.85, 1.15), voice * (.35 + .65 * abs(math.sin(i / 3.1))) * (.55 + .45 * math.sin(i / 27)))
        out.append(struct.pack(f"<{n}h", *(max(-32767, min(32767, int(r.gauss(0, level) * 32768))) for _ in range(n))))
    return out


@pytest.mark.parametrize("voice, room", [(.06, .002), (.025, .002), (.025, .006), (.012, .002), (.015, .004), (.09, .015)])
def test_a_long_sentence_without_a_pause_is_heard_to_its_end(voice, room):
    at, kept = run(pi_audio.Turns(5), talking(2, 0, room) + talking(12, voice, room) + talking(9, 0, room, 2))
    assert 17.5 < at < 20 and kept > 11.5                  # it ended at 14 s; Baxi used to stop after 9 s and keep 5


@pytest.mark.parametrize("room", [0.002, 0.006])
def test_an_unsteady_fan_does_not_keep_the_microphone_open(room):
    """At the desk a short sentence once gave 60 seconds of sound. The wait is 5 seconds after the last word, not after the last flutter."""
    import math
    import random
    rng, waits = random.Random(3), []
    for _ in range(40):
        watch, k = pi_audio.SilenceWatch(0.0, 5.0), 0
        while k < 1000:
            now, k = k * .06, k + 1
            voice = 0.08 * (.35 + .65 * abs(math.sin(k / 3.1))) * (.6 + .4 * math.sin(k / 27)) if 1.5 < now < 9 else 0
            if watch.hear(math.hypot(room * math.exp(rng.gauss(0, .16)) + (.03 if rng.random() < .01 else 0), voice), now):
                break
        waits.append(now - 9)
    assert min(waits) > 4 and sorted(waits)[20] < 5.5 and max(waits) < 10

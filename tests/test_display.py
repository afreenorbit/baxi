"""The LCD and the laptop page show the same face, and neither goes black."""
import sys
from types import ModuleType

import numpy as np
import pytest

from baxi import display as shown
from baxi.display import Display


class Chip:
    """What an ILI9341 does with the commands that matter here. After a reset it sleeps, and shows black."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.awake = self.on = False
        self.colours, self.picture, self.last = None, None, None

    def write(self, data, is_data):
        if not is_data:
            self.last = data[0]
            if self.last == 0x01:
                self.reset()
            self.awake = self.awake or self.last == 0x11
            self.on = self.on or self.last == 0x29
        elif self.last == 0x3A:
            self.colours = data[0]
        elif self.last == 0x2C:
            self.picture = bytes(data)

    def visible(self):
        ok = self.awake and self.on and self.colours == 0x55 and self.picture
        return np.frombuffer(self.picture, ">u2").reshape(240, 320) if ok else np.zeros((240, 320), int)


@pytest.fixture
def lcd(monkeypatch):
    chip, pins = Chip(), {}

    class Pin:
        def __init__(self, gpio, initial_value=False):
            pins[gpio] = initial_value
            self.on, self.off = lambda: pins.update({gpio: True}), lambda: pins.update({gpio: False})

    class Spi:
        def open(self, *a):
            pass

        def writebytes(self, data):
            chip.write(data, pins[25])
        writebytes2 = writebytes
    for name, part in (("spidev", {"SpiDev": Spi}), ("gpiozero", {"DigitalOutputDevice": Pin})):
        fake = ModuleType(name)
        fake.__dict__.update(part)
        monkeypatch.setitem(sys.modules, name, fake)
    monkeypatch.delitem(sys.modules, "baxi.lcd", raising=False)
    from baxi.lcd import LCD
    screen = LCD()
    screen.chip = chip
    yield screen
    sys.modules.pop("baxi.lcd", None)


def as_lcd(frame):
    a = np.asarray(frame.convert("RGB"), np.uint16)
    return ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)


def test_the_lcd_and_the_page_show_the_same_picture(lcd):
    d = Display(lambda: {"kind": "face"}, lcd)
    for emotion, state in (("happy", "speaking"), ("sad", "speaking"), ("neutral", "listening"), ("neutral", "thinking")):
        d.feel(emotion, 9)
        d.set_state(state, 9)
        d.step()
        assert (lcd.chip.visible() == as_lcd(d.frame)).all() and lcd.chip.visible().any()


def test_an_lcd_that_went_black_comes_back(lcd):
    d = Display(lambda: {"kind": "face"}, lcd)
    d.step()
    lcd.chip.reset()                                       # a glitch on a wire
    d.step()
    assert not lcd.chip.visible().any()
    d.wake_at = 0                                          # a second later
    d.step()
    assert (lcd.chip.visible() == as_lcd(d.frame)).all()


def test_a_screen_that_cannot_be_drawn_becomes_the_calm_face(lcd):
    d = Display(lambda: {"kind": "face"}, lcd)
    d.get_screen = lambda: {"kind": "no such screen"}
    d.step()
    assert lcd.chip.visible().any() and (lcd.chip.visible() == as_lcd(d.frame)).all()


def test_a_loose_lcd_is_tried_again_and_named_once(capsys):
    class Loose:
        shown = broken = 0
        wake = lambda self: None

        def show(self, frame):
            if self.broken:
                raise OSError("wire")
            self.shown += 1
    part = Loose()
    d = Display(lambda: {"kind": "face"}, part)
    part.broken = True
    d.step(), d.step()
    part.broken = False
    d.step()
    assert part.shown == 1 and capsys.readouterr().out.count("LCD problem") == 1


def test_baxi_does_not_doze_while_it_sees_someone():
    d = Display(lambda: {"kind": "face"})
    d.asleep = True                                        # the movement sensor: nobody has moved for a while
    d.draw()
    assert d.emotion == "sleepy"
    d.someone = lambda: True
    d.draw()
    assert d.emotion == "neutral" and shown.WAKE <= 2


QUESTION = {"kind": "viva", "n": 1, "total": 3, "question": "Who won the final, and by how much?"}


def test_a_viva_question_is_shown_only_while_it_is_your_turn(lcd):
    from baxi import screens
    d = Display(lambda: dict(QUESTION), lcd)
    text = lambda: np.asarray(d.frame)[130:200].max(axis=2) > 200       # where the words are, and the eyes are not
    d.next_blink = d.clock() + 60
    for state, words_shown in (("idle", True), ("listening", True), ("thinking", False), ("speaking", False), ("idle", True)):
        d.set_state(state, 9)
        d.look = d.target = [0.0, 0.0]
        d.step()
        white = (np.asarray(d.frame).min(axis=2) > 200).sum()
        assert (white > 100) == words_shown, state                      # only words are white; the eyes have a colour
    assert screens.render(dict(QUESTION)) is not None and text() is not None


def test_stopping_leaves_sleeping_eyes_and_no_old_timer(lcd):
    d = Display(lambda: {"kind": "countdown", "left": 271, "total": 300}, lcd)
    d.start()
    import time
    time.sleep(.2)
    timer = lcd.chip.visible().copy()
    d.stop()
    after = lcd.chip.visible()
    from baxi.face import draw_face
    assert not d.thread.is_alive() and (after != timer).any()
    assert (after == as_lcd(draw_face("sleepy", "idle"))).all()


# ---- finding Sarvam ----
def test_sarvams_address_is_remembered_and_an_old_one_is_better_than_waiting(monkeypatch):
    import time

    from baxi import net
    asked, state = [], {"works": True}

    def slow(host, port, *a, **k):
        asked.append(host)
        if not state["works"]:
            time.sleep(.5)
            raise OSError("no answer")
        return [(2, 1, 6, "", ("1.2.3.4", port))]
    monkeypatch.setattr(net, "_real", slow)
    monkeypatch.setattr(net, "_known", {})
    first = net.getaddrinfo("api.sarvam.ai", 443, 0, 1)
    assert first == net.getaddrinfo(b"api.sarvam.ai", 443) and len(asked) == 1
    monkeypatch.setattr(net, "FRESH", -1)
    state["works"], start = False, time.monotonic()
    assert net.getaddrinfo("api.sarvam.ai", 443) == first and time.monotonic() - start < .2
    time.sleep(.6)
    assert net.getaddrinfo("api.sarvam.ai", 443) == first and len(asked) >= 2
    state["works"] = True
    net.getaddrinfo("www.googleapis.com", 443), net.getaddrinfo("www.googleapis.com", 443)
    assert asked.count("www.googleapis.com") == 2          # everything else is left alone


def test_letters_run_the_right_way_with_a_font_that_has_them():
    from baxi import screens
    assert [s for s, _ in screens.runs("ہیلو Afreen")] == ["latin", "arab"]       # drawn from the left, read from the right
    assert screens.runs("ᱪᱮᱫ?") == [["olck", "ᱪᱮᱫ"], ["latin", "?"]]
    assert [s for s, _ in screens.runs("DBMS ಕೆಲಸ")] == ["latin", "knda"]


def test_yes_and_no_stay_inside_their_buttons():
    from baxi import screens
    for word in ("வேண்டாம்", "வேண்டாம் வேண்டாம்", "No"):
        text, size = screens.fit(word, 40, 124, 1)
        assert screens.width(text[0], size) <= 124

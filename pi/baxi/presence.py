"""The HC-SR501 movement sensor (OUT on GPIO 17, physical pin 11, unless BAXI_PIR_GPIO says otherwise; see find_sensor.py).

It only sees movement, so "away" means no movement for AWAY_AFTER seconds. It wakes and rests Baxi's
face; who is here, and for how long, comes from the laptop camera.
"""
import os
import threading
import time

from gpiozero import DigitalInputDevice

AWAY_AFTER, PIR_PIN, SETTLE = 180, int(os.environ.get("BAXI_PIR_GPIO") or 17), 30


class Presence:
    def __init__(self, on_change, on_move=lambda: None):
        """on_change(True or False) when someone comes or goes; on_move() while there is movement."""
        self.pir = DigitalInputDevice(PIR_PIN, pull_up=False)
        self.on_change, self.on_move, self.present, self.last = on_change, on_move, False, 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def step(self, now):
        if self.pir.value:
            self.last = now
            self.on_move()
            if not self.present:
                self.present = True
                self.on_change(True)
        elif self.present and now - self.last > AWAY_AFTER:
            self.present = False
            self.on_change(False)

    def _run(self):
        time.sleep(SETTLE)                 # the sensor gives false alarms just after power-on
        while True:
            try:
                self.step(time.time())
            except Exception as e:         # one problem must not stop the sensor
                print("Presence problem:", type(e).__name__)
            time.sleep(.3)

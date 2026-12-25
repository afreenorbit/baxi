"""
Presence sensor test for the HC-SR501 PIR on the Raspberry Pi 5.

Wiring: VCC -> pin 2 (5 V), GND -> pin 9, OUT -> pin 11 (GPIO 17).
The HC-SR501's OUT pin gives 3.3 V, which is safe for the Pi.

Run:  python pir_test.py      (Ctrl+C to stop)
After power-on the sensor needs about 60 seconds to settle; it may trigger
randomly during that time.
"""
import time

from gpiozero import DigitalInputDevice

pir = DigitalInputDevice(17, pull_up=False)

print("Waiting 60 s for the sensor to settle... (keep still or leave the room)")
time.sleep(60)
print("Ready. Wave your hand in front of the dome. Ctrl+C to stop.\n")

last = None
count = 0
try:
    while True:
        now = pir.value
        if now != last:
            stamp = time.strftime("%H:%M:%S")
            if now:
                count += 1
                print(f"{stamp}  MOTION detected  (#{count})")
            else:
                print(f"{stamp}  no motion")
            last = now
        time.sleep(0.1)
except KeyboardInterrupt:
    print(f"\nStopped. Motion detected {count} times.")

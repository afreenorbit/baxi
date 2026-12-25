"""Optional devices behind background queues; defaults are all disabled.

The Flask server continues if a device fails. Hardware errors are visible in
health output. No device retries a failed mutation automatically.
"""
import json
import logging
import queue
from pathlib import Path
import threading
import time

from .devices import Head, Lights, Speaker, HelpButton

LOG = logging.getLogger('baxi.hardware')
DEFAULT_CONFIG = Path(__file__).resolve().parent / 'hardware_settings.json'


class HardwareRuntime:
    def __init__(self, path=DEFAULT_CONFIG, on_help=None):
        self.path = Path(path)
        self.stop = threading.Event()
        self.events = queue.Queue(maxsize=8)
        self.audio = queue.Queue(maxsize=5)
        self.lock = threading.Lock()
        self.state, self.until = 'idle', 0
        self.errors, self.devices = {}, {}
        self.on_help = on_help
        self.threads = []
        self.closing = False
        try:
            self.cfg = json.loads(self.path.read_text())
        except Exception as error:
            self.cfg = {}
            self.errors['config'] = str(error)
            return
        for name, adapter in [('servos', Head), ('leds', Lights), ('speaker', Speaker), ('button', HelpButton)]:
            config = self.cfg.get(name, {})
            if not config.get('enabled', False):
                continue
            try:
                if name == 'button':
                    self.devices[name] = adapter(config, self.help_request, hardware=True)
                else:
                    self.devices[name] = adapter(config, hardware=True)
            except Exception as error:
                self.errors[name] = str(error)
                LOG.warning('%s disabled: %s', name, error)
        for name, target in [('effects', self._effects), ('audio', self._audio)]:
            worker = threading.Thread(target=target, name='baxi-' + name, daemon=True)
            worker.start()
            self.threads.append(worker)

    def set_state(self, state, seconds=0):
        with self.lock:
            self.state, self.until = state, time.monotonic() + max(0, seconds) if seconds else 0
        try:
            self.events.put_nowait(state)
        except queue.Full:
            LOG.warning('Motion queue full; dropping gesture')

    def help_request(self):
        try:
            self.events.put_nowait('help')
        except queue.Full:
            LOG.warning('Help request dropped: queue full')

    def play(self, data):
        if 'speaker' not in self.devices:
            return False
        try:
            self.audio.put_nowait(data)
            return True
        except queue.Full:
            LOG.warning('Speaker queue full; audio remains available to laptop')
            return False

    def health(self):
        with self.lock:
            return {'state': self.state, 'enabled': sorted(self.devices), 'errors': dict(self.errors),
                    'config': str(self.path), 'speaker_pending': self.audio.qsize()}

    def _failed(self, name, error):
        with self.lock:
            self.errors[name] = str(error)
        LOG.exception('Optional %s feature failed', name)

    def _effects(self):
        while not self.stop.is_set():
            state = None
            try:
                state = self.events.get(timeout=0.05)
            except queue.Empty:
                pass
            if state:
                if state == 'help':
                    with self.lock:
                        self.state, self.until = 'help', time.monotonic() + 5
                    if self.on_help:
                        try:
                            self.on_help()
                        except Exception as error:
                            self._failed('help_callback', error)
                head = self.devices.get('servos')
                if head:
                    try:
                        head.gesture(state, self.stop)
                    except Exception as error:
                        self._failed('servos', error)
                self.events.task_done()
            with self.lock:
                if self.until and time.monotonic() >= self.until:
                    self.state, self.until = 'idle', 0
                current = self.state
            lights = self.devices.get('leds')
            if lights:
                try:
                    lights.show(current, time.monotonic())
                except Exception as error:
                    self._failed('leds', error)
                    self.stop.wait(1)

    def _audio(self):
        while not self.stop.is_set():
            try:
                data = self.audio.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.devices['speaker'].play(data)
            except Exception as error:
                self._failed('speaker', error)
            finally:
                self.audio.task_done()

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.stop.set()
        # aplay has a 45-second timeout; avoid releasing devices while workers use them.
        for worker in self.threads:
            worker.join(timeout=46)
        for device in self.devices.values():
            close = getattr(device, 'close', None)
            if close:
                try:
                    close()
                except Exception:
                    LOG.exception('Device cleanup failed')

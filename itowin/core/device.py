"""Watches for an iPhone on USB and reports, in plain words, what the user needs to do."""
from __future__ import annotations

import asyncio
import inspect
import threading
from dataclasses import dataclass
from typing import Callable, Optional

# states
NONE = "none"          # nothing plugged in
NO_DRIVER = "driver"   # Apple's iPhone service isn't installed on Windows
UNLOCK = "unlock"      # phone is locked
TRUST = "trust"        # waiting for the user to tap Trust
DENIED = "denied"      # user tapped Don't Trust
READY = "ready"        # connected and trusted


@dataclass
class DeviceState:
    state: str
    name: str = ""
    serial: str = ""


async def _aw(x):
    return await x if inspect.isawaitable(x) else x


async def probe(last: Optional[DeviceState] = None) -> DeviceState:
    try:
        from pymobiledevice3 import exceptions as ex
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.usbmux import list_devices
    except ImportError:
        return DeviceState(NO_DRIVER)
    try:
        devices = await _aw(list_devices())
    except Exception as e:
        if "usbmux" in type(e).__name__.lower() or "connection" in type(e).__name__.lower():
            return DeviceState(NO_DRIVER)
        return DeviceState(NONE)
    usb = [d for d in devices if str(getattr(d, "connection_type", "USB")).upper() == "USB"] or devices
    if not usb:
        return DeviceState(NONE)
    serial = getattr(usb[0], "serial", "") or ""
    if last and last.state == READY and last.serial == serial:
        return last  # still the same trusted phone; don't open a new session every poll
    try:
        ld = await _aw(create_using_usbmux(serial=serial or None, autopair=True, pair_timeout=2))
        name = getattr(ld, "display_name", None) or "Your iPhone"
        close = getattr(ld, "close", None)
        if close:
            try:
                await _aw(close())
            except Exception:
                pass
        return DeviceState(READY, name, serial)
    except getattr(ex, "PairingDialogResponsePendingError", ()):
        return DeviceState(TRUST, serial=serial)
    except getattr(ex, "UserDeniedPairingError", ()):
        return DeviceState(DENIED, serial=serial)
    except (getattr(ex, "PasswordRequiredError", ()), getattr(ex, "PasscodeRequiredError", ())):
        return DeviceState(UNLOCK, serial=serial)
    except Exception:
        # most other failures here mean the phone is locked or still deciding
        return DeviceState(UNLOCK, serial=serial)


class DeviceWatcher:
    """Polls every couple of seconds in a background thread. Pause it while copying."""

    def __init__(self, on_change: Callable[[DeviceState], None], interval: float = 2.0):
        self.on_change = on_change
        self.interval = interval
        self.paused = threading.Event()
        self.stopped = threading.Event()
        self.last: Optional[DeviceState] = None
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self.stopped.set()

    def _loop(self):
        loop = asyncio.new_event_loop()
        while not self.stopped.is_set():
            if not self.paused.is_set():
                try:
                    st = loop.run_until_complete(probe(self.last))
                except Exception:
                    st = DeviceState(NONE)
                if self.last is None or (st.state, st.name) != (self.last.state, self.last.name):
                    self.last = st
                    self.on_change(st)
            self.stopped.wait(self.interval)
        loop.close()

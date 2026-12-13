"""
Copy every photo/video from an iPhone over USB using Apple's own connection
(usbmux + AFC, via pymobiledevice3). Works even when Windows' own photo import
(This PC > Apple iPhone) shows nothing.
"""
from __future__ import annotations

import asyncio
import inspect
import os
import posixpath
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .pipeline import (SKIP_EXT, ExistingIndex, Manifest, human, place_file, tmp_dir)


class CableError(Exception):
    """Friendly error to show the user."""


@dataclass
class Progress:
    stage: str = ""          # connecting / scanning / copying / done
    found: int = 0
    total: int = 0
    done: int = 0
    skipped: int = 0
    failed: int = 0
    bytes_done: int = 0
    bytes_total: int = 0
    speed: float = 0.0
    eta: float = 0.0
    current: str = ""
    device: str = ""
    errors: list = field(default_factory=list)


async def _aw(x):
    return await x if inspect.isawaitable(x) else x


CONNECT_HELP = (
    "We couldn't reach your iPhone\n\n"
    "Unlock your iPhone and keep it plugged in. If it asks \"Trust This Computer?\", tap Trust. "
    "Still stuck? Try another USB port or cable."
)


class CableCopier:
    def __init__(self, dest: Path, layout: str, convert_heic: bool,
                 on_progress: Callable[[Progress], None], cancel: threading.Event):
        self.dest = Path(dest)
        self.layout = layout
        self.convert = convert_heic
        self.on_progress = on_progress
        self.cancel = cancel
        self.p = Progress()

    def _emit(self):
        self.on_progress(self.p)

    def run(self) -> Progress:
        """Blocking; call from a worker thread."""
        return asyncio.run(self._run())

    async def _connect(self):
        try:
            from pymobiledevice3.lockdown import create_using_usbmux
            from pymobiledevice3.services.afc import AfcService
        except ImportError as e:
            raise CableError(f"Something is missing\n\niToWin couldn't load its iPhone connection ({e}). Please reinstall iToWin.")
        try:
            lockdown = await _aw(create_using_usbmux())
        except Exception as e:
            raise CableError(CONNECT_HELP)
        return lockdown, AfcService

    async def _run(self) -> Progress:
        p = self.p
        p.stage = "connecting"
        self._emit()
        lockdown, AfcService = await self._connect()
        p.device = getattr(lockdown, "display_name", None) or "iPhone"
        udid = getattr(lockdown, "udid", None) or "iphone"
        self.dest.mkdir(parents=True, exist_ok=True)
        manifest = Manifest(self.dest)
        tmpd = tmp_dir(self.dest)

        async with AfcService(lockdown=lockdown) as afc:
            # ---- scan ----
            p.stage = "scanning"
            self._emit()
            files: list[tuple[str, int, Optional[datetime]]] = []

            async def walk(d):
                if self.cancel.is_set():
                    return
                try:
                    names = await _aw(afc.listdir(d))
                except Exception as e:
                    p.errors.append(f"Can't read {d}: {e}")
                    return
                for n in sorted(names):
                    path = posixpath.join(d, n)
                    st = await _aw(afc.stat(path))
                    if st.get("st_ifmt") == "S_IFDIR":
                        await walk(path)
                    elif posixpath.splitext(n)[1].lower() not in SKIP_EXT:
                        bt = st.get("st_birthtime") or st.get("st_mtime")
                        files.append((path, int(st["st_size"]), bt if isinstance(bt, datetime) else None))
                        p.found = len(files)
                        if p.found % 200 == 0:
                            self._emit()

            await walk("/DCIM")
            p.found = len(files)
            if self.cancel.is_set():
                p.stage = "cancelled"
                self._emit()
                return p
            if not files:
                raise CableError(
                    "No photos found on this iPhone\n\nKeep your iPhone unlocked and try again. If iCloud Photos is set to "
                    "\"Optimize iPhone Storage\", the full photos live in iCloud instead of on the phone.")

            # ---- decide what to copy ----
            p.stage = "checking"
            self._emit()
            existing = None
            todo = []
            for path, size, bt in files:
                rel = path[len("/DCIM/"):]
                key = f"cable|{udid}|{rel}|{size}"
                if key in manifest:
                    p.skipped += 1
                    continue
                if existing is None:  # only look through the folder if the list doesn't cover it
                    existing = ExistingIndex(self.dest)
                if existing.has(rel, size):
                    manifest.add(key)  # repair the list
                    p.skipped += 1
                    continue
                todo.append((path, rel, size, bt, key))
            p.total = len(todo)
            p.bytes_total = sum(t[2] for t in todo)
            free = shutil.disk_usage(self.dest).free
            if p.bytes_total and free < p.bytes_total * 1.02 + 200 * 1024 * 1024:
                raise CableError(
                    f"Not enough space on this drive\n\nYour photos need about {human(p.bytes_total)}, but only "
                    f"{human(free)} is free here. Choose a folder on another drive, like D:.")
            p.stage = "copying"
            self._emit()

            # ---- copy ----
            t0 = time.time()
            for path, rel, size, bt, key in todo:
                if self.cancel.is_set():
                    p.stage = "cancelled"
                    self._emit()
                    return p
                p.current = rel
                tmp = tmpd / f"{uuid.uuid4().hex}{posixpath.splitext(rel)[1]}"
                for attempt in (1, 2):
                    try:
                        try:
                            await _aw(afc.pull(path, str(tmp), progress_bar=False))
                        except TypeError:
                            await _aw(afc.pull(path, str(tmp)))
                        if tmp.stat().st_size != size:
                            raise IOError("incomplete copy")
                        place_file(tmp, rel, self.dest, self.layout, self.convert, fallback_time=bt)
                        manifest.add(key)
                        p.done += 1
                        break
                    except Exception as e:
                        if tmp.exists():
                            try:
                                tmp.unlink()
                            except OSError:
                                pass
                        if _is_disconnect(e):
                            raise CableError(
                                "Your iPhone disconnected\n\nNothing is lost. Plug it back in, unlock it and press Try again - "
                                "we'll carry on from where we stopped. Tip: set Auto-Lock to Never while copying.")
                        if attempt == 2:
                            p.failed += 1
                            p.errors.append(f"{rel}: {e}")
                p.bytes_done += size
                el = max(time.time() - t0, 0.1)
                p.speed = p.bytes_done / el
                p.eta = (p.bytes_total - p.bytes_done) / p.speed if p.speed else 0
                self._emit()

        p.stage = "done"
        p.current = ""
        self._emit()
        return p


def _is_disconnect(e: Exception) -> bool:
    name = type(e).__name__.lower()
    msg = str(e).lower()
    return any(w in name for w in ("connectionterminated", "connectionfailed", "brokenpipe", "nodevice",
                                   "connectionreset", "connectionabort")) or \
        any(w in msg for w in ("connection reset", "broken pipe", "connection terminated", "no device",
                               "device not connected", "connection closed"))

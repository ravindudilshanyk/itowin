"""
Shared file placement: every photo that arrives (cable, Wi-Fi or an existing
folder) goes through place_file(), so naming, date sorting and HEIC->JPG
behave the same everywhere.
"""
from __future__ import annotations

import os
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIC_OK = True
except Exception:  # pragma: no cover
    HEIC_OK = False

# Layouts
LAYOUT_IPHONE = "iphone"    # keep iPhone folders: 100APPLE\IMG_0001.HEIC
LAYOUT_SINGLE = "single"    # one folder:  2024-08-15_143210_IMG_0001.HEIC
LAYOUT_MONTHLY = "monthly"  # 2024\2024-08\2024-08-15_143210_IMG_0001.HEIC
LAYOUTS = {
    LAYOUT_SINGLE: "One folder, renamed by date",
    LAYOUT_MONTHLY: "Year / month folders, renamed by date",
    LAYOUT_IPHONE: "Same folders as the iPhone (100APPLE...)",
}

MEDIA_EXT = {".heic", ".heif", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".dng", ".tif", ".tiff",
             ".mov", ".mp4", ".m4v", ".3gp", ".avi"}
EXIF_EXT = {".heic", ".heif", ".jpg", ".jpeg", ".tif", ".tiff", ".dng"}
HEIC_EXT = {".heic", ".heif"}
SKIP_EXT = {".aae"}  # iPhone edit sidecar files

STATE_DIR = ".itowin"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
_name_lock = threading.Lock()


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def safe_name(name: str) -> str:
    name = os.path.basename(str(name or "")).strip()
    name = "".join("_" if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in name)
    return name or f"photo_{datetime.now():%Y%m%d_%H%M%S}"


def exif_date(path: Path, ext: Optional[str] = None) -> Optional[datetime]:
    if (ext or path.suffix).lower() not in EXIF_EXT:
        return None
    try:
        with Image.open(path) as im:
            ex = im.getexif()
            raw = ex.get_ifd(0x8769).get(36867) or ex.get(306)
            if raw:
                return datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return None


class Manifest:
    """Remembers what already arrived, so nothing is copied twice."""

    def __init__(self, dest: Path):
        self.path = dest / STATE_DIR / "received.txt"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        _hide(self.path.parent)
        self._lock = threading.Lock()
        self.keys: set[str] = set()
        if self.path.exists():
            self.keys = {l for l in self.path.read_text(encoding="utf-8").splitlines() if l}

    def __contains__(self, key: str) -> bool:
        return key in self.keys

    def __len__(self) -> int:
        return len(self.keys)

    def add(self, key: str) -> None:
        with self._lock:
            if key not in self.keys:
                self.keys.add(key)
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(key + "\n")


def tmp_dir(dest: Path) -> Path:
    d = dest / STATE_DIR / "tmp"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _hide(p: Path) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(p), 0x02 | 0x04)  # hidden + system
        except Exception:
            pass


def _reserve(target: Path) -> Path:
    """Pick a free name (adds _2, _3...) and reserve it atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    stem, ext = target.stem, target.suffix
    n = 1
    with _name_lock:
        while True:
            cand = target if n == 1 else target.with_name(f"{stem}_{n}{ext}")
            try:
                fd = os.open(cand, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                return cand
            except FileExistsError:
                n += 1


def target_for(dest: Path, layout: str, rel: str, when: datetime, ext: str) -> Path:
    rel_path = Path(rel.replace("\\", "/"))
    stem = rel_path.stem
    if layout == LAYOUT_IPHONE:
        return dest / rel_path.parent / f"{stem}{ext}"
    name = f"{when:%Y-%m-%d_%H%M%S}_{stem}{ext}"
    if layout == LAYOUT_MONTHLY:
        return dest / f"{when:%Y}" / f"{when:%Y-%m} {MONTHS[when.month - 1]}" / name
    return dest / name


TAG = "itowin-original:"


def convert_to_jpg(src: Path, out: Path, original: str = "", original_size: int = 0) -> None:
    with Image.open(src) as im:
        exif = im.getexif()
        icc = im.info.get("icc_profile")
        fixed = ImageOps.exif_transpose(im)
        if 0x0112 in exif:
            exif[0x0112] = 1  # already rotated
        extra = {"comment": f"{TAG}{original}|{original_size}".encode()} if original else {}
        fixed.convert("RGB").save(out, "JPEG", quality=92, exif=exif.tobytes(), icc_profile=icc, **extra)


def place_file(tmp: Path, rel: str, dest: Path, layout: str, convert_heic: bool,
               fallback_time: Optional[datetime] = None, move: bool = True) -> Path:
    """Put tmp (a fully received file) into its final place. Returns final path.

    rel: original relative name, e.g. "100APPLE/IMG_0001.HEIC"
    move: True = tmp is consumed; False = tmp is left untouched (copy).
    """
    ext = Path(rel).suffix.lower() or tmp.suffix.lower()
    when = exif_date(tmp, ext)
    when = when or fallback_time or datetime.fromtimestamp(tmp.stat().st_mtime)

    do_convert = convert_heic and HEIC_OK and ext in HEIC_EXT
    out_ext = ".jpg" if do_convert else Path(rel).suffix
    final = _reserve(target_for(dest, layout, rel, when, out_ext))
    try:
        if do_convert:
            try:
                convert_to_jpg(tmp, final, Path(rel).name, tmp.stat().st_size)
            except Exception:
                # conversion failed: keep the original instead of losing it
                os.remove(final)
                final = _reserve(target_for(dest, layout, rel, when, Path(rel).suffix))
                shutil.copy2(tmp, final)
            if move:
                os.remove(tmp)
        elif move:
            os.replace(tmp, final) if _same_drive(tmp, final) else shutil.move(str(tmp), str(final))
        else:
            shutil.copy2(tmp, final)
        ts = when.timestamp()
        os.utime(final, (ts, ts))
    except Exception:
        try:
            if final.exists() and final.stat().st_size == 0:
                os.remove(final)
        except OSError:
            pass
        raise
    return final


def _same_drive(a: Path, b: Path) -> bool:
    try:
        return os.stat(a).st_dev == os.stat(b.parent).st_dev
    except OSError:
        return False


# ------------------------------------------------------------------ already-there detection
_DATED = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}_(.+)$")
_COPY_SUFFIX = re.compile(r"^(.+)_\d{1,2}$")


def _stems(stem: str) -> set[str]:
    """Original names a file could have come from: strips our date prefix and _2/_3 suffixes."""
    out = {stem.lower()}
    m = _DATED.match(stem)
    if m:
        out.add(m.group(1).lower())
    for x in list(out):
        m = _COPY_SUFFIX.match(x)
        if m:
            out.add(m.group(1).lower())
    return out


class ExistingIndex:
    """Photos already in the save folder, found by looking at the files themselves.

    Works even if the .itowin list was deleted, and recognises photos copied by older tools
    (as long as name and size match). Converted JPGs are recognised by the note iToWin writes in them.
    """

    def __init__(self, dest: Path, read_jpg_notes: bool = True):
        self.keys: set[tuple[str, str, int]] = set()
        if not dest.exists():
            return
        for root, dirs, files in os.walk(dest):
            dirs[:] = [d for d in dirs if d != STATE_DIR]
            for f in files:
                p = Path(root) / f
                stem, ext = os.path.splitext(f)
                ext = ext.lower()
                if ext not in MEDIA_EXT:
                    continue
                try:
                    size = p.stat().st_size
                except OSError:
                    continue
                for st in _stems(stem):
                    self.keys.add((st, ext, size))
                if read_jpg_notes and ext in (".jpg", ".jpeg"):
                    try:
                        with Image.open(p) as im:
                            c = im.info.get("comment", b"")
                        c = c.decode("utf-8", "ignore") if isinstance(c, bytes) else str(c)
                        if c.startswith(TAG):
                            name, _, sz = c[len(TAG):].rpartition("|")
                            o_stem, o_ext = os.path.splitext(name)
                            self.keys.add((o_stem.lower(), o_ext.lower(), int(sz)))
                    except Exception:
                        pass

    def has(self, name: str, size: int) -> bool:
        stem, ext = os.path.splitext(os.path.basename(name))
        return (stem.lower(), ext.lower(), int(size)) in self.keys

"""Small drawings for the UI, rendered with Pillow (smooth edges in light and dark mode)."""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

TEAL = "#10B8B1"
TEAL_DARK = "#0B8F8A"
AMBER = "#F6A62B"
RED = "#E5484D"

THEME = {
    "light": {"bg": "#F5F7F7", "card": "#FFFFFF", "line": "#E3E8E8", "text": "#0F1B1D",
              "muted": "#5B6B6E", "soft": "#E3F7F6", "phone": "#1B2B2D", "screen": "#EEF3F3"},
    "dark": {"bg": "#0D1314", "card": "#152022", "line": "#253433", "text": "#E8F0F0",
             "muted": "#93A4A6", "soft": "#12302F", "phone": "#C9D6D7", "screen": "#1C2A2C"},
}

SS = 3  # supersampling for smooth edges


def _rgba(hex_color: str, a: int = 255):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _canvas(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def _done(img, w, h):
    return img.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------------ app icon
def app_icon(size=1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size))
    gd = ImageDraw.Draw(grad)
    a, b = _rgba("#14C7BF"), _rgba(TEAL_DARK)
    for y in range(size):
        t = y / size
        gd.line([(0, y), (size, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (size, size), 0)
    m = size / 1024
    ImageDraw.Draw(mask).rounded_rectangle([40 * m, 40 * m, size - 40 * m, size - 40 * m], radius=230 * m, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    W = (255, 255, 255, 255)
    # phone
    d.rounded_rectangle([230 * m, 200 * m, 530 * m, 780 * m], radius=72 * m, outline=W, width=int(46 * m))
    d.rounded_rectangle([335 * m, 236 * m, 425 * m, 262 * m], radius=13 * m, fill=W)
    # photo inside phone
    d.ellipse([312 * m, 350 * m, 378 * m, 416 * m], fill=W)
    d.polygon([(285 * m, 650 * m), (370 * m, 515 * m), (420 * m, 585 * m), (458 * m, 540 * m), (480 * m, 650 * m)], fill=W)
    # amber arrow
    A = _rgba(AMBER)
    d.rounded_rectangle([590 * m, 455 * m, 760 * m, 525 * m], radius=35 * m, fill=A)
    d.polygon([(730 * m, 380 * m), (860 * m, 490 * m), (730 * m, 600 * m)], fill=A)
    return img


# ------------------------------------------------------------------ phone status illustration
@lru_cache(maxsize=32)
def phone(status: str, mode: str, w: int = 150, h: int = 190) -> Image.Image:
    """status: none | wait | warn | ready"""
    t = THEME[mode]
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    s = SS
    # soft halo
    halo = {"ready": _rgba(TEAL, 40), "warn": _rgba(AMBER, 45), "wait": _rgba(TEAL, 28)}.get(status)
    if halo:
        d.ellipse([(75 - 68) * s, (84 - 68) * s, (75 + 68) * s, (84 + 68) * s], fill=halo)
    # phone body
    px0, py0, px1, py1 = 45 * s, 22 * s, 105 * s, 145 * s
    d.rounded_rectangle([px0, py0, px1, py1], radius=14 * s, fill=_rgba(t["screen"]), outline=_rgba(t["phone"]),
                        width=5 * s)
    d.rounded_rectangle([66 * s, 29 * s, 84 * s, 34 * s], radius=3 * s, fill=_rgba(t["phone"]))
    # little photo on screen
    c = _rgba(t["muted"], 150)
    d.ellipse([58 * s, 56 * s, 70 * s, 68 * s], fill=c)
    d.polygon([(54 * s, 112 * s), (70 * s, 86 * s), (80 * s, 99 * s), (88 * s, 90 * s), (96 * s, 112 * s)], fill=c)
    if status == "none":
        # cable hanging below
        cc = _rgba(t["muted"], 200)
        d.rounded_rectangle([69 * s, 158 * s, 81 * s, 176 * s], radius=2 * s, fill=cc)
        d.line([(75 * s, 176 * s), (75 * s, 188 * s)], fill=cc, width=4 * s)
        d.rectangle([71 * s, 152 * s, 73 * s, 158 * s], fill=cc)
        d.rectangle([77 * s, 152 * s, 79 * s, 158 * s], fill=cc)
    else:
        # badge
        bx, by, r = 104 * s, 140 * s, 20 * s
        col = {"ready": TEAL, "warn": AMBER, "wait": TEAL}[status]
        d.ellipse([bx - r - 4 * s, by - r - 4 * s, bx + r + 4 * s, by + r + 4 * s], fill=_rgba(t["card"]))
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=_rgba(col))
        Wc = (255, 255, 255, 255)
        if status == "ready":
            d.line([(bx - 9 * s, by + 1 * s), (bx - 2 * s, by + 8 * s), (bx + 10 * s, by - 7 * s)], fill=Wc,
                   width=5 * s, joint="curve")
        elif status == "warn":
            d.rounded_rectangle([bx - 2.5 * s, by - 11 * s, bx + 2.5 * s, by + 3 * s], radius=2 * s, fill=Wc)
            d.ellipse([bx - 3 * s, by + 6 * s, bx + 3 * s, by + 12 * s], fill=Wc)
        else:  # wait: three dots
            for dx in (-8, 0, 8):
                d.ellipse([bx + (dx - 2.5) * s, by - 2.5 * s, bx + (dx + 2.5) * s, by + 2.5 * s], fill=Wc)
    return _done(img, w, h)


# ------------------------------------------------------------------ progress ring
def ring(frac: float, mode: str, size: int = 220, width: int = 16, spin: float | None = None) -> Image.Image:
    t = THEME[mode]
    img = _canvas(size, size)
    d = ImageDraw.Draw(img)
    s = SS
    pad = width / 2 + 2
    box = [pad * s, pad * s, (size - pad) * s, (size - pad) * s]
    d.arc(box, 0, 360, fill=_rgba(t["line"]), width=width * s)
    if spin is not None:
        start = spin % 360
        d.arc(box, start, start + 90, fill=_rgba(TEAL), width=width * s)
        _caps(d, size, pad, width, start, start + 90)
    elif frac > 0:
        end = -90 + 360 * min(frac, 1)
        d.arc(box, -90, end, fill=_rgba(TEAL), width=width * s)
        if frac < 1:
            _caps(d, size, pad, width, -90, end)
    return _done(img, size, size)


def _caps(d, size, pad, width, a0, a1):
    import math
    s = SS
    c = size / 2 * s
    r = (size / 2 - pad - width / 2) * s
    for a in (a0, a1):
        x = c + r * math.cos(math.radians(a))
        y = c + r * math.sin(math.radians(a))
        d.ellipse([x - width / 2 * s, y - width / 2 * s, x + width / 2 * s, y + width / 2 * s], fill=_rgba(TEAL))


# ------------------------------------------------------------------ big result badges
@lru_cache(maxsize=8)
def result(kind: str, mode: str, size: int = 110) -> Image.Image:
    """kind: ok | pause | warn"""
    t = THEME[mode]
    img = _canvas(size, size)
    d = ImageDraw.Draw(img)
    s = SS
    col = {"ok": TEAL, "pause": TEAL, "warn": AMBER}[kind]
    d.ellipse([0, 0, size * s, size * s], fill=_rgba(col, 45))
    m = 14 * s
    d.ellipse([m, m, size * s - m, size * s - m], fill=_rgba(col))
    c = size * s / 2
    W = (255, 255, 255, 255)
    if kind == "ok":
        d.line([(c - 20 * s, c + 1 * s), (c - 5 * s, c + 16 * s), (c + 22 * s, c - 14 * s)], fill=W, width=9 * s,
               joint="curve")
    elif kind == "pause":
        d.rounded_rectangle([c - 15 * s, c - 18 * s, c - 5 * s, c + 18 * s], radius=3 * s, fill=W)
        d.rounded_rectangle([c + 5 * s, c - 18 * s, c + 15 * s, c + 18 * s], radius=3 * s, fill=W)
    else:
        d.rounded_rectangle([c - 5 * s, c - 22 * s, c + 5 * s, c + 6 * s], radius=4 * s, fill=W)
        d.ellipse([c - 6 * s, c + 12 * s, c + 6 * s, c + 24 * s], fill=W)
    return _done(img, size, size)


# ------------------------------------------------------------------ tiny icons
@lru_cache(maxsize=32)
def icon(name: str, size: int = 18, color: str | None = None, mode: str = "light") -> Image.Image:
    t = THEME[mode]
    col = _rgba(color or t["text"])
    img = _canvas(size, size)
    d = ImageDraw.Draw(img)
    s = SS * size / 18
    lw = max(int(1.8 * s), 2)
    if name == "moon":
        d.ellipse([2 * s, 2 * s, 16 * s, 16 * s], fill=col)
        d.ellipse([6 * s, -1 * s, 19 * s, 12 * s], fill=(0, 0, 0, 0))
    elif name == "sun":
        import math
        d.ellipse([5.5 * s, 5.5 * s, 12.5 * s, 12.5 * s], fill=col)
        for k in range(8):
            a = math.radians(k * 45)
            d.line([(9 * s + 5.5 * s * math.cos(a), 9 * s + 5.5 * s * math.sin(a)),
                    (9 * s + 8 * s * math.cos(a), 9 * s + 8 * s * math.sin(a))], fill=col, width=lw)
    elif name == "back":
        d.line([(15 * s, 9 * s), (3.5 * s, 9 * s)], fill=col, width=lw)
        d.line([(8.5 * s, 4 * s), (3.5 * s, 9 * s), (8.5 * s, 14 * s)], fill=col, width=lw, joint="curve")
    elif name == "folder":
        d.rounded_rectangle([1.5 * s, 3 * s, 9 * s, 8 * s], radius=1.5 * s, fill=col)
        d.rounded_rectangle([1.5 * s, 5 * s, 16.5 * s, 15 * s], radius=2 * s, fill=col)
    elif name == "wifi":
        for i, r in enumerate((7.5, 5, 2.5)):
            d.arc([9 * s - r * s * 1.2, 12 * s - r * s * 1.2, 9 * s + r * s * 1.2, 12 * s + r * s * 1.2], 220, 320,
                  fill=col, width=lw)
        d.ellipse([7.6 * s, 12.6 * s, 10.4 * s, 15.4 * s], fill=col)
    elif name == "info":
        d.ellipse([1.5 * s, 1.5 * s, 16.5 * s, 16.5 * s], outline=col, width=lw)
        d.rounded_rectangle([8.1 * s, 7.8 * s, 9.9 * s, 13 * s], radius=0.8 * s, fill=col)
        d.ellipse([8 * s, 4.6 * s, 10 * s, 6.6 * s], fill=col)
    elif name == "lock":
        d.rounded_rectangle([3 * s, 8 * s, 15 * s, 16 * s], radius=2 * s, fill=col)
        d.arc([5.5 * s, 2 * s, 12.5 * s, 11 * s], 180, 360, fill=col, width=lw)
        d.line([(5.5 * s + lw / 2, 6.5 * s), (5.5 * s + lw / 2, 8.5 * s)], fill=col, width=lw)
        d.line([(12.5 * s - lw / 2, 6.5 * s), (12.5 * s - lw / 2, 8.5 * s)], fill=col, width=lw)
    elif name == "arrow":
        d.line([(3 * s, 9 * s), (14.5 * s, 9 * s)], fill=col, width=lw)
        d.line([(9.5 * s, 4 * s), (14.5 * s, 9 * s), (9.5 * s, 14 * s)], fill=col, width=lw, joint="curve")
    return _done(img, size, size)

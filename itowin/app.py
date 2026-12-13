"""iToWin by Civora - the desktop window.

One flow: plug in the iPhone -> pick a folder -> tick how you want the photos -> Copy.
Wi-Fi is a secondary path for when there's no cable.
"""
from __future__ import annotations

import dataclasses
import json
import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog, font as tkfont

import customtkinter as ctk
from PIL import Image

from . import APP_NAME, BRAND, SLOGAN, SOURCE_URL, VERSION
from . import ui_art as art
from .core import device as dev
from .core.pipeline import LAYOUT_IPHONE, LAYOUT_MONTHLY, LAYOUT_SINGLE, human

# ---------------------------------------------------------------- Civora palette (light, dark)
TEAL = "#10B8B1"
TEAL_HOVER = "#0E9F99"
AMBER = "#F6A62B"
BG = ("#F5F7F7", "#0D1314")
CARD = ("#FFFFFF", "#152022")
LINE = ("#E3E8E8", "#253433")
TEXT = ("#0F1B1D", "#E8F0F0")
MUTED = ("#5B6B6E", "#93A4A6")
SOFT = ("#E3F7F6", "#12302F")
AMBER_SOFT = ("#FEF3E0", "#3A2C12")
AMBER_TEXT = ("#9A5F06", "#F6C26B")
SUBTLE_BTN = ("#EEF2F2", "#1D2B2D")
SUBTLE_HOVER = ("#E1E8E8", "#253638")

FAMILY = {"regular": ("Segoe UI", "normal"), "semibold": ("Segoe UI Semibold", "normal"),
          "bold": ("Segoe UI", "bold"), "extrabold": ("Segoe UI", "bold")}


def F(size: int, weight: str = "regular") -> ctk.CTkFont:
    fam, w = FAMILY[weight]
    return ctk.CTkFont(family=fam, size=size, weight=w)


def resource(rel: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel


def mode() -> str:
    return "dark" if ctk.get_appearance_mode() == "Dark" else "light"


def cimg(fn, *args, size=None):
    """CTkImage with automatic light/dark versions from an ui_art function."""
    li, di = fn(*args, mode="light"), fn(*args, mode="dark")
    return ctk.CTkImage(light_image=li, dark_image=di, size=size or li.size)


def nice(n: int) -> str:
    return f"{n:,}"


def eta_text(s: float) -> str:
    if s <= 0:
        return ""
    if s < 60:
        return "less than a minute left"
    if s < 5400:
        m = round(s / 60)
        return f"about {m} min left"
    return f"about {s / 3600:.1f} hours left"


def open_folder(path: str) -> None:
    Path(path).mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ---------------------------------------------------------------- settings
def settings_file() -> Path:
    root = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "Civora" / "iToWin"
    root.mkdir(parents=True, exist_ok=True)
    return root / "settings.json"


class Settings(dict):
    DEFAULTS = {"dest": str(Path.home() / "Pictures" / "iPhone Photos"), "sort": True, "monthly": False,
                "jpg": False, "appearance": "Light"}

    def __init__(self):
        super().__init__(self.DEFAULTS)
        try:
            self.update(json.loads(settings_file().read_text(encoding="utf-8")))
        except Exception:
            pass

    def set(self, k, v):
        self[k] = v
        try:
            settings_file().write_text(json.dumps(self, indent=2), encoding="utf-8")
        except Exception:
            pass


# ---------------------------------------------------------------- building blocks
def card(master, **kw):
    return ctk.CTkFrame(master, fg_color=CARD, corner_radius=20, border_width=1, border_color=LINE, **kw)


def primary(master, text, command, height=54, **kw):
    return ctk.CTkButton(master, text=text, command=command, height=height, corner_radius=14,
                         fg_color=TEAL, hover_color=TEAL_HOVER, text_color="#FFFFFF",
                         text_color_disabled=("#FFFFFF", "#9FB3B4"), font=F(16, "bold"), **kw)


def subtle(master, text, command, height=42, **kw):
    return ctk.CTkButton(master, text=text, command=command, height=height, corner_radius=12,
                         fg_color=SUBTLE_BTN, hover_color=SUBTLE_HOVER, text_color=TEXT, font=F(14, "semibold"),
                         **kw)


def link(master, text, command, color=TEAL, **kw):
    return ctk.CTkButton(master, text=text, command=command, fg_color="transparent", hover_color=SOFT,
                         text_color=color, font=F(14, "bold"), height=34, corner_radius=10, **kw)


def label(master, text, size=14, weight="regular", color=TEXT, wrap=0, **kw):
    return ctk.CTkLabel(master, text=text, font=F(size, weight), text_color=color, justify="left",
                        anchor="w", wraplength=wrap, **kw)


class Option(ctk.CTkFrame):
    """A tick box with a title and a one-line explanation under it."""

    def __init__(self, master, title, desc, value, command, indent=0):
        super().__init__(master, fg_color="transparent")
        self.var = ctk.BooleanVar(value=value)
        self.box = ctk.CTkCheckBox(self, text="", variable=self.var, width=24, checkbox_width=22,
                                   checkbox_height=22, corner_radius=7, border_width=2, fg_color=TEAL,
                                   hover_color=TEAL_HOVER, border_color=("#B9C6C6", "#3A4C4D"),
                                   command=lambda: command(self.var.get()))
        self.box.grid(row=0, column=0, rowspan=2, sticky="n", padx=(indent, 10), pady=(2, 0))
        self.t = label(self, title, 15, "bold")
        self.t.grid(row=0, column=1, sticky="w")
        self.d = label(self, desc, 13, color=MUTED, wrap=380)
        self.d.grid(row=1, column=1, sticky="w")
        for w in (self.t, self.d):
            w.bind("<Button-1>", lambda e: self.toggle())
            w.configure(cursor="hand2")

    def toggle(self):
        if self.box.cget("state") == "disabled":
            return
        self.box.toggle()

    def enable(self, on: bool):
        self.box.configure(state="normal" if on else "disabled")
        c = TEXT if on else MUTED
        self.t.configure(text_color=c)


# ---------------------------------------------------------------- home
STATUS_COPY = {
    dev.NONE: ("none", "Plug in your iPhone", "Connect it to this PC with its charging cable. We'll find it on our own."),
    dev.NO_DRIVER: ("warn", "One quick install first",
                    "Windows needs Apple's free iPhone driver. Install \"Apple Devices\" from the Microsoft Store, "
                    "then come back here."),
    dev.UNLOCK: ("wait", "Unlock your iPhone", "Open it with your passcode so we can see your photos."),
    dev.TRUST: ("warn", "Tap \"Trust\" on your iPhone",
                "A message is waiting on your iPhone. Tap Trust, then enter your passcode."),
    dev.DENIED: ("warn", "Access was declined",
                 "Unplug your iPhone, plug it back in, and this time tap Trust."),
    dev.READY: ("ready", "{name} is ready", "Connected and trusted. Choose your options and start copying."),
}


class Home(ctk.CTkFrame):
    def __init__(self, master, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app, st = app, app.st
        self.columnconfigure(0, weight=5, uniform="c")
        self.columnconfigure(1, weight=7, uniform="c")
        self.rowconfigure(1, weight=1)

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")
        label(hdr, "Your iPhone photos, on your PC.", 30, "extrabold").pack(fill="x")
        label(hdr, "Every photo and video, copied in one go. Nothing is ever copied twice.", 15,
              color=MUTED).pack(fill="x", pady=(2, 0))

        # ---- left: device status
        left = card(self)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 18), pady=(22, 0))
        inner = ctk.CTkFrame(left, fg_color="transparent")
        inner.place(relx=0.5, rely=0.46, anchor="center", relwidth=0.84)
        self.pic = ctk.CTkLabel(inner, text="")
        self.pic.pack(pady=(0, 14))
        self.s_title = ctk.CTkLabel(inner, text="", font=F(20, "extrabold"), text_color=TEXT, wraplength=300)
        self.s_title.pack()
        self.s_body = ctk.CTkLabel(inner, text="", font=F(14), text_color=MUTED, wraplength=290, justify="center")
        self.s_body.pack(pady=(6, 0))
        self.s_action = primary(inner, "Open Microsoft Store", self.open_store, height=40)
        self.s_hint = ctk.CTkLabel(inner, text="", font=F(12), text_color=MUTED)
        self.s_hint.pack(pady=(14, 0))
        wl = link(left, "No cable? Send over Wi-Fi", app.show_wifi, color=AMBER_TEXT, width=10,
                  image=cimg(art.icon, "arrow", 16, art.AMBER, size=(14, 14)), compound="right")
        wl.place(relx=0.5, rely=1.0, y=-22, anchor="s")

        # ---- right: options + go
        right = card(self)
        right.grid(row=1, column=1, sticky="nsew", pady=(22, 0))
        body = ctk.CTkFrame(right, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=28, pady=26)

        label(body, "SAVE PHOTOS TO", 12, "bold", MUTED).pack(fill="x")
        row = ctk.CTkFrame(body, fg_color=SUBTLE_BTN, corner_radius=12)
        row.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(row, text="", image=cimg(art.icon, "folder", size=(18, 18))).pack(side="left", padx=(14, 8))
        self.dest_lbl = ctk.CTkLabel(row, text="", font=F(14, "semibold"), text_color=TEXT, anchor="w")
        self.dest_lbl.pack(side="left", fill="x", expand=True, pady=11)
        link(row, "Change", self.pick_folder, width=80).pack(side="right", padx=6)
        self.show_dest()

        label(body, "HOW DO YOU WANT THEM?", 12, "bold", MUTED).pack(fill="x", pady=(22, 12))
        self.o_sort = Option(body, "Sort by date", "All photos in one folder, named by the day they were taken.",
                             st["sort"], self.on_sort)
        self.o_sort.pack(fill="x")
        self.o_month = Option(body, "A folder for each month", "Like 2024 › 2024-08 August, so it's easy to browse.",
                              st["monthly"], lambda v: st.set("monthly", v), indent=32)
        self.o_month.pack(fill="x", pady=(10, 0))
        self.o_jpg = Option(body, "Convert to JPG", "HEIC photos become JPG, so they open on any PC and app.",
                            st["jpg"], lambda v: st.set("jpg", v))
        self.o_jpg.pack(fill="x", pady=(16, 0))
        self.o_month.enable(st["sort"])

        bottom = ctk.CTkFrame(body, fg_color="transparent")
        bottom.pack(side="bottom", fill="x")
        self.go = primary(bottom, "Copy all photos", self.start)
        self.go.pack(fill="x")
        ctk.CTkLabel(bottom, text="Only new photos are copied. You can stop anytime.", font=F(13),
                     text_color=MUTED).pack(pady=(10, 0))

        self.set_state(dev.DeviceState(dev.NONE))

    # -- actions
    def layout(self) -> str:
        if not self.o_sort.var.get():
            return LAYOUT_IPHONE
        return LAYOUT_MONTHLY if self.o_month.var.get() else LAYOUT_SINGLE

    def on_sort(self, v):
        self.app.st.set("sort", v)
        self.o_month.enable(v)

    def show_dest(self):
        p = self.app.st["dest"]
        short = p if len(p) <= 44 else "…" + p[-43:]
        self.dest_lbl.configure(text=short)

    def pick_folder(self):
        d = filedialog.askdirectory(initialdir=self.app.st["dest"], title="Where should your photos go?")
        if d:
            self.app.st.set("dest", os.path.normpath(d))
            self.show_dest()

    def open_store(self):
        webbrowser.open("ms-windows-store://search/?query=Apple%20Devices")

    def set_state(self, s: dev.DeviceState):
        self.state = s
        kind, title, body = STATUS_COPY[s.state]
        self.pic.configure(image=ctk.CTkImage(light_image=art.phone(kind, "light"),
                                              dark_image=art.phone(kind, "dark"), size=(150, 190)))
        self.s_title.configure(text=title.format(name=s.name or "Your iPhone"))
        self.s_body.configure(text=body)
        if s.state == dev.NO_DRIVER:
            self.s_action.pack(pady=(16, 0))
        else:
            self.s_action.pack_forget()
        hints = {dev.READY: "", dev.NO_DRIVER: "", dev.NONE: "Looking for your iPhone…"}
        self.s_hint.configure(text=hints.get(s.state, "Waiting for your iPhone…"))
        ready = s.state == dev.READY
        self.go.configure(state="normal" if ready else "disabled",
                          fg_color=TEAL if ready else ("#A9DEDB", "#1E4644"))

    def start(self):
        self.app.start_copy(self.layout(), self.o_jpg.var.get())


# ---------------------------------------------------------------- copy screen
class CopyView(ctk.CTkFrame):
    def __init__(self, master, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        box = card(self)
        box.pack(fill="both", expand=True)
        self.inner = ctk.CTkFrame(box, fg_color="transparent")
        self.inner.place(relx=0.5, rely=0.48, anchor="center")

        self.ring_holder = ctk.CTkFrame(self.inner, fg_color="transparent", width=220, height=220)
        self.ring = ctk.CTkLabel(self.ring_holder, text="")
        self.ring.place(relx=0.5, rely=0.5, anchor="center")
        self.pct = ctk.CTkLabel(self.ring_holder, text="", font=F(40, "extrabold"), text_color=TEXT,
                                fg_color=CARD)
        self.pct.place(relx=0.5, rely=0.47, anchor="center")
        self.pct_sub = ctk.CTkLabel(self.ring_holder, text="", font=F(13), text_color=MUTED, fg_color=CARD)
        self.pct_sub.place(relx=0.5, rely=0.64, anchor="center")
        self.badge = ctk.CTkLabel(self.inner, text="")

        self.title = ctk.CTkLabel(self.inner, text="", font=F(26, "extrabold"), text_color=TEXT)
        self.line1 = ctk.CTkLabel(self.inner, text="", font=F(16, "semibold"), text_color=TEXT, wraplength=520)
        self.line2 = ctk.CTkLabel(self.inner, text="", font=F(14), text_color=MUTED, wraplength=520,
                                  justify="center")
        self.tip = ctk.CTkLabel(self.inner, text="", font=F(13, "semibold"), text_color=AMBER_TEXT,
                                fg_color=AMBER_SOFT, corner_radius=12, wraplength=520)
        self.buttons = ctk.CTkFrame(self.inner, fg_color="transparent")
        self.b1 = primary(self.buttons, "", lambda: None, width=200, height=48)
        self.b2 = subtle(self.buttons, "", lambda: None, width=160, height=48)
        self._spin = 0
        self._spinning = False

    # -- layout helpers
    def _layout(self, top: str):
        for w in (self.ring_holder, self.badge, self.title, self.line1, self.line2, self.tip, self.buttons):
            w.pack_forget()
        (self.ring_holder if top == "ring" else self.badge).pack(pady=(0, 18))
        self.title.pack()
        self.line1.pack(pady=(8, 0))
        self.line2.pack(pady=(4, 0))
        self.after_idle(self._hide_empty)

    def _hide_empty(self):
        for w in (self.line1, self.line2):
            if not w.cget("text"):
                w.pack_forget()

    def _buttons(self, b1=None, b2=None):
        for b in (self.b1, self.b2):
            b.pack_forget()
        if b1:
            self.b1.configure(text=b1[0], command=b1[1], state="normal")
            self.b1.pack(side="left", padx=6)
        if b2:
            self.b2.configure(text=b2[0], command=b2[1], state="normal")
            self.b2.pack(side="left", padx=6)
        self.buttons.pack(pady=(26, 0))

    def _set_ring(self, frac=None):
        if frac is None:
            img_l, img_d = art.ring(0, "light", spin=self._spin), art.ring(0, "dark", spin=self._spin)
        else:
            img_l, img_d = art.ring(frac, "light"), art.ring(frac, "dark")
        self.ring.configure(image=ctk.CTkImage(light_image=img_l, dark_image=img_d, size=(220, 220)))

    def _spin_tick(self):
        if not self._spinning:
            return
        self._spin = (self._spin + 12) % 360
        self._set_ring(None)
        self.after(40, self._spin_tick)

    def spinning(self, on: bool):
        if on and not self._spinning:
            self._spinning = True
            self._spin_tick()
        elif not on:
            self._spinning = False

    # -- states
    def connecting(self):
        self._layout("ring")
        self.spinning(True)
        self.pct.configure(text="…")
        self.pct_sub.configure(text="")
        self.title.configure(text="Connecting to your iPhone")
        self.line1.configure(text="Keep it unlocked for a moment.")
        self.line2.configure(text="")
        self._buttons(None, ("Cancel", self.app.stop_copy))

    def show(self, p):
        if p.stage == "scanning":
            self._layout("ring")
            self.spinning(True)
            self.pct.configure(text=nice(p.found))
            self.pct_sub.configure(text="found")
            self.title.configure(text="Finding your photos")
            self.line1.configure(text=f"Looking through {p.device}…")
            self.line2.configure(text="This takes a minute for big libraries.")
            return
        if p.stage == "checking":
            self._layout("ring")
            self.spinning(True)
            self.pct.configure(text=nice(p.found))
            self.pct_sub.configure(text="on iPhone")
            self.title.configure(text="Checking your folder")
            self.line1.configure(text="Making sure nothing gets copied twice…")
            self.line2.configure(text="")
            return
        if p.stage != "copying":
            return
        self.spinning(False)
        frac = p.bytes_done / p.bytes_total if p.bytes_total else 1.0
        if self.title.cget("text") != "Copying your photos":
            self._layout("ring")
            self.title.configure(text="Copying your photos")
            self.tip.configure(text="  Keep your iPhone unlocked and plugged in until this finishes.  ")
            self.tip.pack(pady=(18, 0), ipady=8)
            self._buttons(None, ("Stop", self.app.stop_copy))
        self._set_ring(frac)
        self.pct.configure(text=f"{int(frac * 100)}%")
        self.pct_sub.configure(text="copied")
        self.line1.configure(text=f"{nice(p.done)} of {nice(p.total)} photos and videos")
        bits = [f"{human(p.bytes_done)} of {human(p.bytes_total)}"]
        if p.speed:
            bits.append(f"{human(p.speed)}/s")
        e = eta_text(p.eta)
        if e:
            bits.append(e)
        extra = f"\n{nice(p.skipped)} were already on your PC" if p.skipped else ""
        self.line2.configure(text="   •   ".join(bits) + extra)

    def stopping(self):
        self.b2.configure(text="Stopping…", state="disabled")

    def finished(self, p):
        self.spinning(False)
        self._layout("badge")
        if p.stage == "cancelled":
            self.badge.configure(image=cimg(art.result, "pause", size=(110, 110)))
            self.title.configure(text="Copy paused")
            self.line1.configure(text=f"{nice(p.done)} photos copied so far.")
            self.line2.configure(text="Press Continue anytime. We'll pick up right where we stopped.")
            self._buttons(("Continue", self.app.resume_copy), ("Back", self.app.show_home))
            return
        self.badge.configure(image=cimg(art.result, "ok" if not p.failed else "warn", size=(110, 110)))
        if p.done == 0 and not p.failed:
            self.title.configure(text="You're all caught up")
            self.line1.configure(text="Every photo on this iPhone is already on your PC.")
            self.line2.configure(text="")
        else:
            self.title.configure(text="All done!" if not p.failed else "Almost done")
            self.line1.configure(text=f"{nice(p.done)} photos and videos are now on your PC.")
            extra = []
            if p.skipped:
                extra.append(f"{nice(p.skipped)} were already there.")
            if p.failed:
                extra.append(f"{nice(p.failed)} couldn't be copied. Press Copy again to retry them.")
            self.line2.configure(text=" ".join(extra))
        self._buttons(("Open folder", lambda: open_folder(self.app.st["dest"])),
                      ("Copy again" if p.failed else "Done", self.app.resume_copy if p.failed else self.app.show_home))

    def error(self, msg: str):
        self.spinning(False)
        self._layout("badge")
        title, _, body = msg.partition("\n\n")
        self.badge.configure(image=cimg(art.result, "warn", size=(110, 110)))
        self.title.configure(text=title)
        self.line1.configure(text="")
        self.line2.configure(text=body)
        self._buttons(("Try again", self.app.resume_copy), ("Back", self.app.show_home))


# ---------------------------------------------------------------- Wi-Fi
class WifiView(ctk.CTkFrame):
    def __init__(self, master, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        link(top, "Back", self.back, color=TEXT, width=10, image=cimg(art.icon, "back", size=(16, 16)),
             compound="left").pack(side="left", padx=(0, 0))
        label(self, "Send over Wi-Fi", 30, "extrabold").pack(fill="x", pady=(10, 0))
        label(self, "No cable? No problem. Your photos travel straight across your home Wi-Fi.", 15,
              color=MUTED).pack(fill="x", pady=(4, 22))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="both", expand=True)
        row.columnconfigure(0, weight=5, uniform="w")
        row.columnconfigure(1, weight=7, uniform="w")
        row.rowconfigure(0, weight=1)

        qcard = card(row)
        qcard.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        qi = ctk.CTkFrame(qcard, fg_color="transparent")
        qi.place(relx=0.5, rely=0.48, anchor="center")
        self.qr = ctk.CTkLabel(qi, text="", fg_color="#FFFFFF", corner_radius=16)
        self.qr.pack()
        label(qi, "Scan with your iPhone camera", 15, "bold").pack(pady=(16, 0))
        self.url = ctk.CTkLabel(qi, text="", font=F(13), text_color=MUTED)
        self.url.pack(pady=(2, 0))
        self.count = ctk.CTkLabel(qi, text="", font=F(13, "bold"), text_color=TEAL_HOVER, fg_color=SOFT,
                                  corner_radius=999)
        self.count.pack(pady=(14, 0), ipadx=10, ipady=2)

        scard = card(row)
        scard.grid(row=0, column=1, sticky="nsew")
        si = ctk.CTkFrame(scard, fg_color="transparent")
        si.pack(fill="both", expand=True, padx=28, pady=26)
        label(si, "THREE EASY STEPS", 12, "bold", MUTED).pack(fill="x", pady=(0, 14))
        steps = [("Join the same Wi-Fi", "Your iPhone and this PC need to be on the same network."),
                 ("Scan the code", "Open the Camera app, point it at the code, and tap the link."),
                 ("Choose your photos", "Pick a batch and they arrive here. Repeat for the next batch.")]
        for i, (t, d) in enumerate(steps, 1):
            r = ctk.CTkFrame(si, fg_color="transparent")
            r.pack(fill="x", pady=(0, 16))
            ctk.CTkLabel(r, text=str(i), width=34, height=34, corner_radius=17, fg_color=SOFT,
                         text_color=TEAL_HOVER, font=F(15, "extrabold")).pack(side="left", anchor="n")
            tx = ctk.CTkFrame(r, fg_color="transparent")
            tx.pack(side="left", fill="x", expand=True, padx=(14, 0))
            label(tx, t, 15, "bold").pack(fill="x")
            label(tx, d, 13, color=MUTED, wrap=360).pack(fill="x")
        note = ctk.CTkFrame(si, fg_color=SUBTLE_BTN, corner_radius=12)
        note.pack(side="bottom", fill="x")
        ctk.CTkLabel(note, text="", image=cimg(art.icon, "lock", size=(16, 16))).pack(side="left", padx=(14, 10),
                                                                                     pady=12, anchor="n")
        label(note, "Private by design. Photos stay inside your home network - no internet or mobile data "
                    "is used. Page not opening? Set this PC's Wi-Fi to Private in Windows settings.",
              13, color=MUTED, wrap=440).pack(side="left", fill="x", expand=True, pady=12, padx=(0, 14))
        self.rx = None
        self.q: queue.Queue = queue.Queue()

    def start(self):
        from .core.wifi import WifiReceiver
        home: Home = self.app.home
        self.rx = WifiReceiver(Path(self.app.st["dest"]), home.layout() if home.layout() != LAYOUT_IPHONE
                               else LAYOUT_SINGLE, home.o_jpg.var.get(), lambda n, s: self.q.put(n))
        try:
            self.rx.start()
        except Exception as e:
            self.rx = None
            self.url.configure(text=f"Couldn't start: {e}")
            return
        url = self.rx.urls[0]
        self.url.configure(text=url.split("/?")[0].replace("http://", ""))
        import qrcode
        q = qrcode.QRCode(border=2, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(url)
        q.make(fit=True)
        im = q.make_image(fill_color="#0F1B1D", back_color="white").convert("RGB")
        self.qr.configure(image=ctk.CTkImage(light_image=im, dark_image=im, size=(210, 210)))
        self.count.configure(text=f"  {nice(len(self.rx.manifest))} received so far  ")
        self.after(400, self.poll)

    def poll(self):
        if not self.rx:
            return
        got = 0
        try:
            while True:
                self.q.get_nowait()
                got += 1
        except queue.Empty:
            pass
        if got:
            self.count.configure(text=f"  {nice(self.rx.received)} received just now  ")
        self.after(400, self.poll)

    def stop(self):
        if self.rx:
            self.rx.stop()
            self.rx = None

    def back(self):
        self.stop()
        self.app.show_home()


# ---------------------------------------------------------------- about
class SendView(ctk.CTkFrame):
    """PC -> iPhone: pick photos/files, show a QR code, the iPhone saves them over Wi-Fi."""

    def __init__(self, master, app: "App"):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.paths: list[str] = []
        self.files: list[Path] = []
        self.server = None
        self.q: queue.Queue = queue.Queue()

        label(self, "Send to your iPhone", 30, "extrabold").pack(fill="x")
        label(self, "Photos, videos, PDFs, music - pick anything on this PC and save it on your iPhone over Wi-Fi.",
              15, color=MUTED).pack(fill="x", pady=(2, 0))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=(22, 0))
        row.columnconfigure(0, weight=6, uniform="s")
        row.columnconfigure(1, weight=6, uniform="s")
        row.rowconfigure(0, weight=1)

        # ---- left: what to send
        left = card(row)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        li = ctk.CTkFrame(left, fg_color="transparent")
        li.pack(fill="both", expand=True, padx=26, pady=24)
        label(li, "WHAT TO SEND", 12, "bold", MUTED).pack(fill="x")
        btns = ctk.CTkFrame(li, fg_color="transparent")
        btns.pack(fill="x", pady=(10, 0))
        btns.columnconfigure((0, 1), weight=1, uniform="b")
        subtle(btns, "Add photos & files", self.add_files).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        subtle(btns, "Add a folder", self.add_folder).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.summary = label(li, "", 22, "extrabold")
        self.summary.pack(fill="x", pady=(20, 0))
        self.detail = label(li, "", 13, color=MUTED)
        self.detail.pack(fill="x")
        self.listbox = ctk.CTkScrollableFrame(li, fg_color=SUBTLE_BTN, corner_radius=12, height=150)
        self.listbox.pack(fill="both", expand=True, pady=(12, 0))
        self.clear_btn = link(li, "Clear all", self.clear, color=MUTED, width=10)
        self.clear_btn.pack(anchor="e", pady=(6, 0))

        # ---- right: share
        right = card(row)
        right.grid(row=0, column=1, sticky="nsew")
        self.ri = ctk.CTkFrame(right, fg_color="transparent")
        self.ri.pack(fill="both", expand=True, padx=26, pady=24)

        # idle state
        self.idle = ctk.CTkFrame(self.ri, fg_color="transparent")
        label(self.idle, "HOW IT WORKS", 12, "bold", MUTED).pack(fill="x", pady=(0, 14))
        steps = [("Add what you want to send", "Choose photos, videos or files on the left."),
                 ("Scan the code with your iPhone", "Both need to be on the same Wi-Fi."),
                 ("Tap Save all", "The page on your iPhone shows the last two taps to put photos in Photos.")]
        for i, (t, d) in enumerate(steps, 1):
            r = ctk.CTkFrame(self.idle, fg_color="transparent")
            r.pack(fill="x", pady=(0, 14))
            ctk.CTkLabel(r, text=str(i), width=34, height=34, corner_radius=17, fg_color=SOFT,
                         text_color=TEAL_HOVER, font=F(15, "extrabold")).pack(side="left", anchor="n")
            tx = ctk.CTkFrame(r, fg_color="transparent")
            tx.pack(side="left", fill="x", expand=True, padx=(14, 0))
            label(tx, t, 15, "bold").pack(fill="x")
            label(tx, d, 13, color=MUTED, wrap=330).pack(fill="x")
        self.go = primary(self.idle, "Show the code", self.start)
        self.go.pack(side="bottom", fill="x")

        # sharing state
        self.live = ctk.CTkFrame(self.ri, fg_color="transparent")
        self.qr = ctk.CTkLabel(self.live, text="", fg_color="#FFFFFF", corner_radius=16)
        self.qr.pack(pady=(4, 0))
        label(self.live, "Scan with your iPhone camera", 15, "bold").pack(pady=(14, 0))
        self.addr = ctk.CTkLabel(self.live, text="", font=F(13), text_color=MUTED)
        self.addr.pack()
        self.saved = ctk.CTkLabel(self.live, text="", font=F(13, "bold"), text_color=TEAL_HOVER, fg_color=SOFT,
                                  corner_radius=999)
        self.saved.pack(pady=(12, 0), ipadx=10, ipady=2)
        subtle(self.live, "Stop sending", self.stop_sharing, height=44).pack(side="bottom", fill="x")
        label(self.live, "Keep iToWin open until your iPhone has finished downloading.", 12,
              color=MUTED).pack(side="bottom", pady=(0, 10))

        self.idle.pack(fill="both", expand=True)
        self.refresh()

    # -- picking
    def add_files(self):
        got = filedialog.askopenfilenames(title="Choose photos, videos or files to send")
        if got:
            self._add(list(got))

    def add_folder(self):
        d = filedialog.askdirectory(title="Choose a folder to send")
        if d:
            self._add([d])

    def _add(self, items):
        from .core.share import collect
        self.paths += [os.path.normpath(x) for x in items]
        self.files = collect(self.paths)
        if self.server:  # restart so the iPhone sees the new list
            self.stop_sharing()
            self.start()
        self.refresh()

    def clear(self):
        self.stop_sharing()
        self.paths, self.files = [], []
        self.refresh()

    def refresh(self):
        from .core.share import kind_of
        for w in self.listbox.winfo_children():
            w.destroy()
        n = len(self.files)
        if not n:
            self.summary.configure(text="Nothing added yet")
            self.detail.configure(text="Add photos, a whole folder, or any files.")
            label(self.listbox, "Your list will appear here.", 13, color=MUTED).pack(fill="x", padx=10, pady=10)
            self.clear_btn.pack_forget()
        else:
            size = sum(f.stat().st_size for f in self.files if f.exists())
            kinds = [kind_of(f) for f in self.files]
            bits = [f"{nice(c)} {w}{'s' if c != 1 else ''}" for w, c in
                    (("photo", kinds.count("image")), ("video", kinds.count("video")), ("file", kinds.count("file")))
                    if c]
            self.summary.configure(text=f"{nice(n)} item{'s' if n != 1 else ''}")
            self.detail.configure(text=f"{human(size)}  \u2022  " + ", ".join(bits))
            for f in self.files[:300]:
                r = ctk.CTkFrame(self.listbox, fg_color="transparent")
                r.pack(fill="x", padx=6, pady=1)
                ctk.CTkLabel(r, text=f.name, font=F(13), text_color=TEXT, anchor="w").pack(side="left")
                ctk.CTkLabel(r, text=human(f.stat().st_size), font=F(12), text_color=MUTED).pack(side="right")
            if n > 300:
                label(self.listbox, f"\u2026and {nice(n - 300)} more", 12, color=MUTED).pack(fill="x", padx=6)
            self.clear_btn.pack(anchor="e", pady=(6, 0))
        on = bool(n)
        self.go.configure(state="normal" if on else "disabled", fg_color=TEAL if on else ("#A9DEDB", "#1E4644"))

    # -- sharing
    def start(self):
        if not self.files or self.server:
            return
        from .core.share import ShareServer
        self.server = ShareServer(self.files, lambda k, n: self.q.put(n))
        try:
            self.server.start()
        except Exception as e:
            self.server = None
            self.detail.configure(text=f"Couldn't start sharing: {e}")
            return
        url = self.server.urls[0]
        import qrcode
        q = qrcode.QRCode(border=2, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(url)
        q.make(fit=True)
        im = q.make_image(fill_color="#0F1B1D", back_color="white").convert("RGB")
        self.qr.configure(image=ctk.CTkImage(light_image=im, dark_image=im, size=(200, 200)))
        self.addr.configure(text=url.split("/?")[0].replace("http://", ""))
        self.saved.configure(text="  Waiting for your iPhone\u2026  ")
        self.idle.pack_forget()
        self.live.pack(fill="both", expand=True)
        self.after(400, self.poll)

    def poll(self):
        if not self.server:
            return
        n = None
        try:
            while True:
                n = self.q.get_nowait()
        except queue.Empty:
            pass
        if n is not None:
            self.saved.configure(text=f"  {nice(n)} downloaded by your iPhone  ")
        self.after(400, self.poll)

    def stop_sharing(self):
        if self.server:
            self.server.stop()
            self.server = None
        self.live.pack_forget()
        self.idle.pack(fill="both", expand=True)


class AboutView(ctk.CTkFrame):
    def __init__(self, master, app: "App"):
        super().__init__(master, fg_color="transparent")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        link(top, "Back", app.show_home, color=TEXT, width=10, image=cimg(art.icon, "back", size=(16, 16)),
             compound="left").pack(side="left")
        c = card(self)
        c.pack(fill="both", expand=True, pady=(14, 0))
        inner = ctk.CTkFrame(c, fg_color="transparent")
        inner.place(relx=0.5, rely=0.47, anchor="center")
        logo = Image.open(resource("assets/icon_128.png"))
        ctk.CTkLabel(inner, text="", image=ctk.CTkImage(logo, size=(84, 84))).pack()
        ctk.CTkLabel(inner, text=APP_NAME, font=F(30, "extrabold"), text_color=TEXT).pack(pady=(12, 0))
        ctk.CTkLabel(inner, text=f"Version {VERSION}  •  by {BRAND}", font=F(14), text_color=MUTED).pack()
        ctk.CTkLabel(inner, text=SLOGAN, font=F(14, "bold"), text_color=AMBER_TEXT).pack(pady=(6, 18))
        ctk.CTkLabel(inner, text="iToWin moves photos both ways. iPhone to PC copies your whole camera roll using Apple's "
                                 "own connection - even when Windows can't see your photos. PC to iPhone sends photos "
                                 "and files over your home Wi-Fi.\n\n"
                                 "Free and open source under the GNU GPL v3. Built with pymobiledevice3, "
                                 "Pillow, pillow-heif, CustomTkinter, qrcode and the Manrope font.\n"
                                 "Not affiliated with Apple or Microsoft. iPhone is a trademark of Apple Inc.",
                     font=F(13), text_color=MUTED, wraplength=520, justify="center").pack()
        b = ctk.CTkFrame(inner, fg_color="transparent")
        b.pack(pady=(22, 0))
        subtle(b, "Source code", lambda: webbrowser.open(SOURCE_URL), width=150).pack(side="left", padx=6)
        subtle(b, "License", lambda: webbrowser.open("https://www.gnu.org/licenses/gpl-3.0.html"), width=150).pack(side="left", padx=6)


# ---------------------------------------------------------------- window
class App(ctk.CTk):
    def __init__(self):
        self.st = Settings()
        ctk.set_appearance_mode(self.st["appearance"])
        super().__init__(fg_color=BG)
        self._pick_fonts()
        self.title(f"{APP_NAME} by {BRAND}")
        self.geometry("1060x740")
        self.minsize(980, 700)
        self._set_icon()

        # header
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=36, pady=(22, 0))
        logo = Image.open(resource("assets/icon_128.png"))
        ctk.CTkLabel(head, text="", image=ctk.CTkImage(logo, size=(38, 38))).pack(side="left")
        names = ctk.CTkFrame(head, fg_color="transparent")
        names.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(names, text=APP_NAME, font=F(20, "extrabold"), text_color=TEXT, height=22,
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(names, text=f"by {BRAND}", font=F(12, "semibold"), text_color=MUTED, height=16,
                     anchor="w").pack(fill="x")
        self.theme_btn = ctk.CTkButton(head, text="", width=40, height=40, corner_radius=12, fg_color=SUBTLE_BTN,
                                       hover_color=SUBTLE_HOVER, command=self.toggle_theme)
        self.theme_btn.pack(side="right")
        ctk.CTkButton(head, text="", width=40, height=40, corner_radius=12, fg_color=SUBTLE_BTN,
                      hover_color=SUBTLE_HOVER, image=cimg(art.icon, "info", size=(18, 18)),
                      command=self.show_about).pack(side="right", padx=(0, 8))
        self._theme_icon()
        self.direction = ctk.CTkSegmentedButton(
            head, values=["iPhone to PC", "PC to iPhone"], command=self.on_direction, height=40,
            font=F(14, "bold"), corner_radius=12, fg_color=SUBTLE_BTN, selected_color=TEAL,
            selected_hover_color=TEAL_HOVER, unselected_color=SUBTLE_BTN, unselected_hover_color=SUBTLE_HOVER,
            text_color=TEXT)
        self.direction.set("iPhone to PC")
        self.direction.place(relx=0.5, rely=0.5, anchor="center")
        self._style_direction()

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=36, pady=(18, 30))
        self.home = Home(self.body, self)
        self.copyv = CopyView(self.body, self)
        self.wifi = WifiView(self.body, self)
        self.about = AboutView(self.body, self)
        self.send = SendView(self.body, self)
        self.current = None
        self.show(self.home)

        # copy state
        self.cancel = threading.Event()
        self.worker = None
        self.q: queue.Queue = queue.Queue()
        self.last_opts = (LAYOUT_SINGLE, False)

        # watch for the iPhone
        self.dq: queue.Queue = queue.Queue()
        self.watcher = dev.DeviceWatcher(self.dq.put)
        self.watcher.start()
        self.after(200, self._poll_device)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # -- setup
    def _pick_fonts(self):
        fams = set(tkfont.families(self))
        if "Manrope" in fams:
            FAMILY["regular"] = ("Manrope", "normal")
            FAMILY["bold"] = ("Manrope", "bold")
            FAMILY["semibold"] = ("Manrope SemiBold", "normal") if "Manrope SemiBold" in fams else ("Manrope", "bold")
            FAMILY["extrabold"] = ("Manrope ExtraBold", "normal") if "Manrope ExtraBold" in fams else ("Manrope", "bold")
        elif "Segoe UI Semibold" not in fams:
            for k in FAMILY:
                FAMILY[k] = ("TkDefaultFont", "bold" if k != "regular" else "normal")

    def _set_icon(self):
        try:
            if os.name == "nt":
                self.iconbitmap(str(resource("assets/icon.ico")))
            else:
                from PIL import ImageTk
                self._icon = ImageTk.PhotoImage(Image.open(resource("assets/icon_128.png")))
                self.iconphoto(True, self._icon)
        except Exception:
            pass

    def _theme_icon(self):
        name = "sun" if mode() == "dark" else "moon"
        self.theme_btn.configure(image=ctk.CTkImage(art.icon(name, mode=mode()), size=(18, 18)))

    def toggle_theme(self):
        new = "Light" if mode() == "dark" else "Dark"
        ctk.set_appearance_mode(new)
        self.st.set("appearance", new)
        self._theme_icon()

    # -- navigation
    def show(self, view):
        if self.current is view:
            return
        if self.current is not None:
            self.current.pack_forget()
        view.pack(fill="both", expand=True)
        self.current = view

    def show_home(self):
        self.wifi.stop()
        self.watcher.paused.clear()
        self.direction.set("iPhone to PC")
        self._style_direction()
        self.show(self.home)

    def _style_direction(self):
        """White text on the selected (teal) tab, normal text on the other."""
        cur = self.direction.get()
        for v, b in getattr(self.direction, "_buttons_dict", {}).items():
            b.configure(text_color="#FFFFFF" if v == cur else TEXT)

    def on_direction(self, value):
        if self.worker and self.worker.is_alive():
            self.direction.set("iPhone to PC")  # finish the copy first
            self._style_direction()
            return
        self._style_direction()
        if value == "PC to iPhone":
            self.wifi.stop()
            self.show(self.send)
        else:
            self.show_home()

    def show_wifi(self):
        self.show(self.wifi)
        self.wifi.start()

    def show_about(self):
        if self.worker and self.worker.is_alive():
            return
        self.wifi.stop()
        self.show(self.about)

    # -- device
    def _poll_device(self):
        try:
            while True:
                self.home.set_state(self.dq.get_nowait())
        except queue.Empty:
            pass
        self.after(300, self._poll_device)

    # -- copying
    def start_copy(self, layout, jpg):
        self.last_opts = (layout, jpg)
        self._run_copy()

    def resume_copy(self):
        self._run_copy()

    def _run_copy(self):
        if self.worker and self.worker.is_alive():
            return
        from .core.cable import CableCopier
        layout, jpg = self.last_opts
        self.watcher.paused.set()
        self.cancel.clear()
        self.show(self.copyv)
        self.copyv.connecting()
        cp = CableCopier(Path(self.st["dest"]), layout, jpg,
                         lambda p: self.q.put(("p", dataclasses.replace(p, errors=list(p.errors)))), self.cancel)

        def work():
            try:
                self.q.put(("end", cp.run()))
            except Exception as e:
                self.q.put(("err", e))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()
        self.after(100, self._poll_copy)

    def _poll_copy(self):
        last = None
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "p":
                    last = val
                else:
                    if last:
                        self.copyv.show(last)
                    self._copy_done(kind, val)
                    return
        except queue.Empty:
            pass
        if last:
            self.copyv.show(last)
        self.after(120, self._poll_copy)

    def _copy_done(self, kind, val):
        self.watcher.last = None  # re-check the phone after copying
        self.watcher.paused.clear()
        if kind == "err":
            from .core.cable import CableError
            msg = str(val) if isinstance(val, CableError) else (
                f"Something went wrong\n\n{type(val).__name__}: {val}")
            self.copyv.error(msg)
        else:
            self.copyv.finished(val)

    def stop_copy(self):
        if self.worker and self.worker.is_alive():
            self.cancel.set()
            self.copyv.stopping()
        else:
            self.show_home()

    def on_close(self):
        if self.worker and self.worker.is_alive():
            from tkinter import messagebox
            if not messagebox.askyesno(APP_NAME, "Your photos are still copying.\n\nStop and close? "
                                                 "Next time we'll continue where we stopped."):
                return
            self.cancel.set()
        self.wifi.stop()
        self.send.stop_sharing()
        self.watcher.stop()
        self.destroy()


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Civora.iToWin")
        except Exception:
            pass
        for f in ("Manrope.ttf", "Manrope-Bold.ttf", "Manrope-SemiBold.ttf", "Manrope-ExtraBold.ttf"):
            try:
                ctk.FontManager.load_font(str(resource(f"assets/fonts/{f}")))
            except Exception:
                pass
    App().mainloop()

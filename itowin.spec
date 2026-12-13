# PyInstaller build recipe:  pyinstaller itowin.spec
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [
    ("assets/icon.ico", "assets"),
    ("assets/icon_128.png", "assets"),
    ("assets/fonts", "assets/fonts"),
    ("LICENSE", "."),
]
binaries, hidden = [], []
for pkg in ("pymobiledevice3", "customtkinter", "pillow_heif"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h
hidden += collect_submodules("itowin") + ["PIL._tkinter_finder", "PIL.ImageTk"]

a = Analysis(
    ["main.py"],
    datas=datas,
    binaries=binaries,
    hiddenimports=hidden,
    # 'av' is a 100 MB video library pymobiledevice3 only needs for screen recording
    excludes=["av", "matplotlib", "numpy.tests", "IPython", "pytest", "cv2"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="iToWin",
    icon="assets/icon.ico",
    console=False,
    version="version_info.txt",
)
coll = COLLECT(exe, a.binaries, a.datas, name="iToWin")

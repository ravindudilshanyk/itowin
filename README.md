# iToWin by Civora

**Move photos between your iPhone and your PC, both ways.**

![iToWin](docs/screenshot-home.png)

iToWin copies your whole iPhone camera roll to a Windows PC with one button, even when Windows' own import shows nothing. It can also send photos and files from the PC to the iPhone over Wi-Fi.

*Built for Real Life.*

## What it does

### iPhone to PC

- **One button, everything copied.** Uses Apple's own connection (the same one Apple Devices uses), so it works even when *This PC → Apple iPhone* is empty.
- **Tells you what to do.** iToWin watches for your iPhone and shows the next step: plug it in, unlock it, tap Trust, or install Apple's driver.
- **Nothing is copied twice.** Stop anytime, or the cable can drop out. Next time iToWin continues where it stopped.
- **Your choice of folders, with tick boxes:**
  - **Sort by date:** all photos in one folder, named like `2024-08-15_143210_IMG_1234.HEIC`
  - **A folder for each month:** `2024 › 2024-08 August`
  - **Convert to JPG:** HEIC photos become JPG, keeping their rotation, date and colours
- **No cable? Use Wi-Fi.** Scan a QR code with the iPhone camera and send photos from Safari. Photos stay inside your home network and use no mobile data.

### PC to iPhone
- **Pick anything:** photos, videos, PDFs, music, or whole folders.
- **Scan and save:** the iPhone scans a QR code and opens a page with everything on it.
  - **Save all:** one download opens into a folder in the Files app. *Select All → Share → Save Images* puts the photos in the Photos app as normal photos.
  - **One at a time:** press and hold a photo, then *Save to Photos*.
  - Documents and music stay in the Files app.
- **Plays by Apple's rules:** nothing is written into the iPhone's photo library behind its back, so the library stays healthy.

### Everywhere
- **Light and dark mode** in Civora's colours.

| Copying | PC to iPhone | iPhone page |
|---|---|---|
| ![Copying](docs/screenshot-copying.png) | ![Send](docs/screenshot-send.png) | ![iPhone page](docs/screenshot-iphone-send-page.png) |

## Install

1. Download `iToWin-Setup-x.y.z.exe` from **Releases** and run it.
2. For cable copying, Windows also needs **Apple Devices** from the Microsoft Store (free). iToWin reminds you if it's missing.
3. Plug in your iPhone, unlock it, tap **Trust**, and press **Copy all photos**.

> If Windows shows "Windows protected your PC", click **More info → Run anyway**. New apps get this warning until they are code-signed.

## Build from source

You need Windows 10/11, Python 3.10–3.12, and [Inno Setup 6](https://jrsoftware.org/isdl.php) for the installer.

```bat
build.bat
```

This creates `dist\iToWin\iToWin.exe` and `dist-installer\iToWin-Setup-1.0.0.exe`.

To run it without building:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

In **VS Code**, open the folder, choose the `.venv` interpreter, and press **F5** (*Run iToWin*).

**Automatic releases:** push a tag such as `v1.0.0`. The included workflow (`.github/workflows/build.yml`) builds the installer on Windows and attaches it to a GitHub Release.

## Project layout

```
main.py                    entry point (python main.py, or --selftest)
itowin/app.py              the window: home, copy progress, Wi-Fi, about
itowin/ui_art.py           drawings: icon, phone states, progress ring, icons
itowin/core/device.py      watches for the iPhone and its trust state
itowin/core/cable.py       copies over Apple's USB connection (pymobiledevice3 / AFC)
itowin/core/wifi.py        Wi-Fi receiver and the iPhone upload page (iPhone to PC)
itowin/core/share.py       Wi-Fi sharing page for PC to iPhone
itowin/core/pipeline.py    naming, date sorting, month folders, HEIC to JPG, resume list
itowin.spec                PyInstaller recipe
installer/iToWin.iss       Inno Setup installer
assets/fonts/              Manrope (SIL Open Font License)
```

## Brand

| Role | Colour |
|---|---|
| Primary (teal) | `#10B8B1` |
| Accent (amber) | `#F6A62B` |
| Font | Manrope |

## Troubleshooting

| You see | Do this |
|---|---|
| "One quick install first" | Install **Apple Devices** from the Microsoft Store. |
| "Tap Trust on your iPhone" | Tap Trust on the iPhone and enter your passcode. |
| Copy stops part-way | Set iPhone **Auto-Lock → Never**, then press **Try again**. iToWin carries on where it stopped. |
| Fewer photos than expected | If iCloud *Optimize iPhone Storage* is on, full-size originals are in iCloud, not on the phone. |
| Wi-Fi page won't open | Put both devices on the same Wi-Fi and set the PC's network to **Private**. |
| Photos sent to iPhone aren't in Photos | In the Files app, open the downloaded folder, *Select All → Share → Save Images*. |

## License

iToWin is free software under the **GNU General Public License v3.0 or later**. See [LICENSE](LICENSE).

It's built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0), [Pillow](https://python-pillow.org), [pillow-heif](https://github.com/bigcat88/pillow_heif), [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter), [qrcode](https://github.com/lincolnloop/python-qrcode) and the [Manrope](https://github.com/sharanda/manrope) font (SIL OFL 1.1, see `assets/fonts/OFL-Manrope.txt`).

iToWin is not affiliated with or endorsed by Apple Inc. or Microsoft. iPhone is a trademark of Apple Inc.; Windows is a trademark of Microsoft Corporation.

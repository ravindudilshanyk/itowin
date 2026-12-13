@echo off
REM Builds dist\iToWin\iToWin.exe and (if Inno Setup is installed) the installer.
cd /d "%~dp0"

where python >nul 2>nul || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)

if not exist .venv (
  echo Creating build environment...
  python -m venv .venv || (pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r requirements.txt pyinstaller || (pause & exit /b 1)

echo.
echo Building iToWin.exe ...
pyinstaller itowin.spec --noconfirm --clean || (pause & exit /b 1)

dist\iToWin\iToWin.exe --selftest
if errorlevel 1 (echo Self-test FAILED & pause & exit /b 1)
echo Self-test passed.

set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo.
  echo App built in dist\iToWin\ - run iToWin.exe to try it.
  echo To also build the installer, install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this again.
  pause & exit /b 0
)
echo.
echo Building installer ...
%ISCC% installer\iToWin.iss || (pause & exit /b 1)
echo.
echo Done! Installer is in dist-installer\
pause

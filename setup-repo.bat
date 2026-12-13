@echo off
REM One-time setup: puts the VS Code and GitHub build files in place, and creates a git repository.
cd /d "%~dp0"

if not exist .vscode mkdir .vscode
copy /Y repo-setup\launch.json .vscode\launch.json >nul
copy /Y repo-setup\extensions.json .vscode\extensions.json >nul
if not exist .github\workflows mkdir .github\workflows
copy /Y repo-setup\build.yml .github\workflows\build.yml >nul
echo VS Code and GitHub build files are in place.

where git >nul 2>nul || (echo. & echo Git is not installed, so the repository was not created. Get it from https://git-scm.com/download/win & pause & exit /b)
if exist .git (echo Git repository already exists. & pause & exit /b)
git init -b main
git add .
git commit -m "iToWin 1.0.0 by Civora"
echo.
echo Done! Your project is ready to publish on GitHub.
pause

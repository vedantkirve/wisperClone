@echo off
:: wisperclone — Windows startup script
cd /d "%~dp0"

if not exist ".venv" (
    echo [setup] creating virtual environment...
    uv venv
)

echo [setup] installing dependencies...
uv pip install -r requirements.txt -q

echo [setup] starting wisperclone...
echo [setup] make sure Docker backend is running: docker compose up (from repo root)
echo.
echo [NOTE] Default hotkey on Windows is Ctrl+Shift+Space (not Alt+Space)
echo [NOTE] Alt+Space is reserved by Windows for the window menu
echo.
.venv\Scripts\python.exe main.py

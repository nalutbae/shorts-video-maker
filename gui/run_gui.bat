@echo off
rem Run the GUI from source on Windows (creates a virtual environment on first run).
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Creating virtual environment...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo Python 3.9+ is required: https://www.python.org/downloads/
        pause
        exit /b 1
    )
    echo [2/2] Installing packages ^(first run only, this can take several minutes^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Package installation failed.
        pause
        exit /b 1
    )
)

start "" ".venv\Scripts\pythonw.exe" main.py %*

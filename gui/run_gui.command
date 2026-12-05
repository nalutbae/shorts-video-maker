#!/bin/bash
# Run the GUI from source on macOS (double-click in Finder).
# Creates a virtual environment on first run.
cd "$(dirname "$0")" || exit 1

if [[ ! -x .venv/bin/python ]]; then
    if ! command -v python3 >/dev/null; then
        echo "Python 3.9+ is required: https://www.python.org/downloads/"
        read -r -p "Press Enter to close"
        exit 1
    fi
    echo "[1/2] Creating virtual environment..."
    python3 -m venv .venv || exit 1
    echo "[2/2] Installing packages (first run only, this can take several minutes)..."
    .venv/bin/python -m pip install --upgrade pip
    if ! .venv/bin/python -m pip install -r requirements.txt; then
        echo "Package installation failed."
        read -r -p "Press Enter to close"
        exit 1
    fi
fi

exec .venv/bin/python main.py "$@"

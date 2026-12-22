#!/usr/bin/env sh
# YT-DLP GUI launcher for macOS / Linux: creates .venv, installs dependencies, starts the app.
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
    PY=""
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then
            PY="$candidate"
            break
        fi
    done
    if [ -z "$PY" ]; then
        echo "ERROR: Python 3.12 or newer is required: https://www.python.org/downloads/" >&2
        exit 1
    fi
    echo "Creating the virtual environment (.venv)..."
    "$PY" -m venv .venv
fi

# Reinstall only when requirements.txt changed since the last install
if ! cmp -s requirements.txt .venv/requirements.installed; then
    echo "Installing dependencies..."
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
    cp requirements.txt .venv/requirements.installed
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "WARNING: FFmpeg was not found on PATH. Merging, audio extraction and embedding will fail." >&2
fi

echo "Starting YT-DLP GUI on http://localhost:8501 (Ctrl+C to stop)..."
exec .venv/bin/python -m streamlit run app.py

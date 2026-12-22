import os
import re
import subprocess
import sys


def sanitize_dirname(name: str, fallback: str = "Playlist") -> str:
    """Strip characters that are invalid in directory names on Windows/macOS/Linux."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name).strip()
    name = name.rstrip(". ")  # Windows rejects trailing dots/spaces
    return name[:200] or fallback


def open_folder(path: str) -> None:
    """Open *path* in the system file explorer (Windows, macOS, Linux)."""
    if not os.path.isdir(path):
        return
    if sys.platform == "win32":
        subprocess.Popen(["explorer", os.path.normpath(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def format_duration(seconds: int) -> str:
    """Convert a duration in seconds to a human-readable string (e.g. '1h 23m 45s')."""
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"

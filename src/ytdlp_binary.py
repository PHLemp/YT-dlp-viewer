"""Management of the yt-dlp binary bundled with the app (location, version, update)."""

import os
import shutil
import stat
import subprocess
import sys
import urllib.request
from functools import cache
from pathlib import Path

from .constants import ALL_JS_RUNTIMES, EXTRA_JS_RUNTIMES, YTDLP_DOWNLOAD_URL, YTDLP_EXE

# Prevents a console window from flashing for every subprocess on Windows
NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def get_ytdlp() -> str:
    """Return the path of the bundled yt-dlp binary (it may not exist yet)."""
    return str(YTDLP_EXE)


@cache
def available_js_runtimes() -> tuple[str, ...]:
    """JavaScript runtimes found on PATH (checked once per process)."""
    return tuple(name for name in ALL_JS_RUNTIMES if shutil.which(name))


def ytdlp_cmd(*args: str) -> list[str]:
    """
    Build a yt-dlp command line. Output is forced to UTF-8: on Windows yt-dlp
    otherwise writes to pipes in the ANSI code page, corrupting accented titles
    and filenames. Installed JS runtimes other than deno (enabled by default)
    are enabled for YouTube challenge solving.
    """
    js = [arg for name in available_js_runtimes() if name in EXTRA_JS_RUNTIMES
          for arg in ("--js-runtimes", name)]
    return [get_ytdlp(), "--encoding", "utf-8", *js, *args]


def ytdlp_exists() -> bool:
    return YTDLP_EXE.is_file()


def ytdlp_version() -> str | None:
    """Return the bundled yt-dlp version string, or ``None`` if it cannot be run."""
    if not ytdlp_exists():
        return None
    try:
        result = subprocess.run(
            [get_ytdlp(), "--version"],
            capture_output=True, text=True, timeout=30,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _download_binary(dest: Path) -> None:
    tmp = dest.with_name(dest.name + ".download")
    urllib.request.urlretrieve(YTDLP_DOWNLOAD_URL, tmp)
    if sys.platform != "win32":
        tmp.chmod(tmp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.replace(tmp, dest)


def update_ytdlp() -> tuple[bool, str]:
    """
    Update the bundled binary in place with ``yt-dlp -U``, or download the
    latest release from GitHub when the binary is missing.

    Must not be called while a download is running (the binary is locked on Windows).

    Returns:
        (success, output message)
    """
    if not ytdlp_exists():
        try:
            _download_binary(YTDLP_EXE)
        except Exception as exc:
            return False, str(exc)
        return True, f"Downloaded {YTDLP_DOWNLOAD_URL} -> {YTDLP_EXE}"

    try:
        result = subprocess.run(
            [get_ytdlp(), "-U"],
            capture_output=True, text=True, timeout=300,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    output = (result.stdout + result.stderr).strip()
    return result.returncode == 0, output

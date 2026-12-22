"""src.ui — Streamlit UI component modules."""

import subprocess
import time

from ..ytdlp_binary import NO_WINDOW
from .i18n import get_t


def stream_process(cmd: list[str], placeholder, refresh_s: float = 0.25) -> tuple[int, str]:
    """
    Execute *cmd* and stream its combined stdout/stderr into *placeholder*
    (a ``st.empty()`` widget), redrawing at most every *refresh_s* seconds.

    Used for short synchronous commands (e.g. ``--list-formats``); downloads
    go through :class:`src.jobs.DownloadManager` instead.

    Returns:
        (returncode, full_output_string)
    """
    t = get_t()
    lines: list[str] = []
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding="utf-8",
            errors="replace",
            creationflags=NO_WINDOW,
        )
        last_draw = 0.0
        for raw in proc.stdout:
            line = raw.rstrip()
            if line:
                lines.append(line)
            now = time.monotonic()
            if now - last_draw >= refresh_s:
                placeholder.code("\n".join(lines[-60:]), language="text")
                last_draw = now
        proc.wait()
        placeholder.code("\n".join(lines[-60:]), language="text")
        return proc.returncode, "\n".join(lines)
    except FileNotFoundError:
        msg = t["ytdlp_missing_err"]
    except OSError as exc:
        msg = t["process_error"].format(error=exc)
    lines.append(f"[ERROR] {msg}")
    placeholder.error(msg)
    return 1, "\n".join(lines)

"""Thread-safe, crash-safe persistence of the download history (JSON file)."""

import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path

from .constants import HISTORY_FILE, HISTORY_LOG_MAX_CHARS, HISTORY_MAX

log = logging.getLogger(__name__)


def truncate_log(text: str, max_chars: int = HISTORY_LOG_MAX_CHARS) -> str:
    """Keep only the tail of a yt-dlp log (the end holds the result and errors)."""
    if len(text) <= max_chars:
        return text
    return "…\n" + text[-max_chars:]


class HistoryStore:
    """
    In-memory history backed by a JSON file.

    - All access is serialised by a lock (download jobs write from worker threads).
    - Writes are atomic: temp file + ``os.replace``, so a crash never leaves a
      half-written file.
    - A corrupted file is renamed to ``history.corrupt-<timestamp>.json``
      instead of being silently overwritten.
    """

    def __init__(self, path: Path = HISTORY_FILE, max_entries: int = HISTORY_MAX):
        self._path = Path(path)
        self._max = max_entries
        self._lock = threading.Lock()
        self._entries: list[dict] = self._load()

    @property
    def path(self) -> Path:
        return self._path

    def _load(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            with open(self._path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, list):
                raise ValueError("history root is not a JSON array")
            return [
                {**e, "output": truncate_log(e.get("output", ""))}
                for e in data if isinstance(e, dict)
            ]
        except (OSError, ValueError) as exc:
            backup = self._path.with_name(
                f"{self._path.stem}.corrupt-{datetime.now():%Y%m%d-%H%M%S}{self._path.suffix}"
            )
            log.error("Unreadable history file %s (%s) — moved to %s", self._path, exc, backup)
            try:
                os.replace(self._path, backup)
            except OSError:
                log.exception("Could not back up corrupted history file")
            return []

    def _save(self) -> None:
        self._entries = self._entries[-self._max:]
        tmp = self._path.with_name(self._path.name + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._entries, fh, ensure_ascii=False, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self._path)
        except OSError:
            log.exception("Could not write history file %s", self._path)

    def all(self) -> list[dict]:
        """Return a snapshot of the entries, oldest first."""
        with self._lock:
            return list(self._entries)

    def add(self, entry: dict) -> None:
        entry = {**entry, "output": truncate_log(entry.get("output", ""))}
        with self._lock:
            self._entries.append(entry)
            self._save()

    def delete(self, entry_id: str) -> None:
        with self._lock:
            self._entries = [e for e in self._entries if e.get("id") != entry_id]
            self._save()

    def clear(self) -> None:
        with self._lock:
            self._entries = []
            self._save()

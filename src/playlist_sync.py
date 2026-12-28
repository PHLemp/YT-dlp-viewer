"""Background synchronisation of playlists with their online version.

Opening a playlist shows its manifest immediately; the online listing
(``yt-dlp --flat-playlist``, no request per video) is fetched in a thread and
merged by video key when it arrives. At most one synchronisation runs per
playlist; its status survives reruns and page reloads.
"""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from .config import DownloadConfig
from .downloader import fetch_video_info
from .playlist import Playlist, SyncSummary, match_files, merge_online
from .playlist_store import PlaylistStore, folder_key

ERROR_NO_URL = "no_url"
ERROR_NOT_PLAYLIST = "not_playlist"
ERROR_OTHER_PLAYLIST = "other_playlist"

Fetcher = Callable[[str, DownloadConfig], tuple[dict | None, str]]


def online_identity(info: dict) -> tuple[str, str]:
    return (info.get("extractor_key") or info.get("ie_key") or "").lower(), str(info.get("id") or "")


def same_playlist(identity: tuple[str, str], info: dict) -> bool:
    """False when a playlist that already has an identity is given another playlist's listing."""
    return not identity[1] or identity == online_identity(info)


def apply_online(pl: Playlist, info: dict) -> tuple[SyncSummary, list[str]]:
    """Merge the online listing, link files of converted playlists, re-check the folder."""
    summary = merge_online(pl, info)
    untracked = match_files(pl)
    pl.refresh_files()
    return summary, untracked


def fetch_playlist(url: str, cfg: DownloadConfig) -> tuple[dict | None, str]:
    """Flat playlist listing of *url*; ``(None, error)`` when it is not a readable playlist."""
    info, error = fetch_video_info(url, replace(cfg, no_playlist=False))
    if info is None:
        return None, error
    if info.get("_type") != "playlist" or info.get("playlist_unreadable"):
        return None, ERROR_NOT_PLAYLIST
    return info, ""


@dataclass
class SyncStatus:
    running: bool = True
    started_at: float = field(default_factory=time.monotonic)
    summary: SyncSummary | None = None
    untracked: list[str] = field(default_factory=list)
    error: str = ""


class PlaylistSyncer:
    def __init__(self, store: PlaylistStore, fetcher: Fetcher = fetch_playlist):
        self._store = store
        self._fetcher = fetcher
        self._lock = threading.Lock()
        self._status: dict[str, SyncStatus] = {}

    def status(self, folder: str | Path) -> SyncStatus | None:
        with self._lock:
            return self._status.get(folder_key(folder))

    def start(self, folder: str | Path, cfg: DownloadConfig, url: str = "") -> bool:
        """
        Start synchronising *folder* (with *url* when given: it becomes the
        playlist URL). Returns False when a synchronisation is already running.
        """
        key = folder_key(folder)
        with self._lock:
            current = self._status.get(key)
            if current is not None and current.running:
                return False
            status = SyncStatus()
            self._status[key] = status
        url = url or self._store.read(folder, lambda pl: pl.url)
        if not url:
            status.error, status.running = ERROR_NO_URL, False
            return True
        threading.Thread(
            target=self._work, args=(folder, cfg, url, status), name="playlist-sync", daemon=True,
        ).start()
        return True

    def _work(self, folder: str | Path, cfg: DownloadConfig, url: str, status: SyncStatus) -> None:
        try:
            info, error = self._fetcher(url, cfg)
            if info is None:
                status.error = error or ERROR_NOT_PLAYLIST
                return
            if not same_playlist(self._store.read(folder, lambda pl: pl.identity), info):
                status.error = ERROR_OTHER_PLAYLIST
                return
            status.summary, status.untracked = self._store.update(folder, lambda pl: apply_online(pl, info))
        except Exception as exc:  # report in the UI instead of dying silently
            status.error = str(exc)
        finally:
            status.running = False

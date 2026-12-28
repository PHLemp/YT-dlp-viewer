"""Process-wide access to playlist manifests and the index of known playlists.

- :class:`PlaylistStore` keeps the manifests in memory. Every access goes
  through one lock (download jobs update items from worker threads while the
  UI reads them) and every change is saved atomically. A version counter per
  playlist lets the UI cache what it builds from a manifest.
- A manifest changed on disk by someone else (folder replaced, copied back…)
  is reloaded on the next access.
- ``playlists.json`` (next to ``history.json``) is only an index of folders:
  it can be rebuilt by scanning the download folder.
"""

import json
import logging
import os
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TypeVar

from .config import DownloadConfig
from .constants import PLAYLISTS_FILE
from .legacy import convert_legacy, is_legacy_folder
from .playlist import Playlist, has_manifest, load_playlist, manifest_path, new_playlist, save_playlist
from .utils import sanitize_dirname

log = logging.getLogger(__name__)

T = TypeVar("T")


def folder_key(folder: str | Path) -> str:
    return os.path.normcase(os.path.abspath(str(folder)))


@dataclass
class _Loaded:
    playlist: Playlist
    version: int
    mtime: float


class PlaylistNotFound(LookupError):
    pass


class PlaylistStore:
    def __init__(self, registry_path: Path = PLAYLISTS_FILE):
        self._registry_path = Path(registry_path)
        self._lock = threading.RLock()
        self._loaded: dict[str, _Loaded] = {}
        self._versions: dict[str, int] = {}
        self._registry: dict[str, dict] = self._load_registry()
        self._forgotten: set[str] = set()   # removed from the list by this instance

    # ------------------------------------------------------------ registry

    def _load_registry(self) -> dict[str, dict]:
        try:
            with open(self._registry_path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return {}
        entries = data.get("playlists") if isinstance(data, dict) else None
        return {
            folder_key(e["path"]): e for e in entries or []
            if isinstance(e, dict) and isinstance(e.get("path"), str)
        }

    def _merge_disk(self) -> None:
        """
        Take in the entries written by another instance of the app (another
        port or process shares the file, not the memory), so that saving
        never drops them.
        """
        disk = self._load_registry()
        self._registry = {
            **{k: v for k, v in disk.items() if k not in self._forgotten},
            **self._registry,
        }

    def _save_registry(self) -> None:
        self._merge_disk()
        tmp = self._registry_path.with_name(self._registry_path.name + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"playlists": list(self._registry.values())}, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self._registry_path)
        except OSError:
            log.exception("Could not write %s", self._registry_path)

    def _register(self, pl: Playlist, used: bool = False) -> None:
        key = folder_key(pl.folder)
        self._forgotten.discard(key)
        entry = self._registry.get(key, {})
        new = {
            "path": str(pl.folder), "extractor": pl.extractor.lower(), "playlist_id": pl.playlist_id,
            "title": pl.name, "last_used": entry.get("last_used", ""),
        }
        if used:
            new["last_used"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if new != entry:
            self._registry[key] = new
            self._save_registry()

    def known(self) -> list[dict]:
        """Registered playlist folders that still hold a manifest, most recently used first."""
        with self._lock:
            self._merge_disk()
            entries = [dict(e) for e in self._registry.values() if has_manifest(e["path"])]
        return sorted(entries, key=lambda e: (e.get("last_used", ""), e.get("title", "")), reverse=True)

    def forget(self, folder: str | Path) -> None:
        """Remove a folder from the list (the folder itself is not touched)."""
        with self._lock:
            key = folder_key(folder)
            self._loaded.pop(key, None)
            self._registry.pop(key, None)
            self._forgotten.add(key)
            self._save_registry()

    def mark_used(self, folder: str | Path) -> None:
        with self._lock:
            pl = self._get(folder)
            self._register(pl, used=True)

    def scan(self, roots: Iterable[str | Path]) -> list[str]:
        """
        Register the playlist folders found right under *roots* and return the
        old-format folders (to be converted by the user).
        """
        legacy = []
        for root in dict.fromkeys(str(r) for r in roots if r):
            try:
                subdirs = [entry.path for entry in os.scandir(root) if entry.is_dir()]
            except OSError:
                continue
            for path in subdirs:
                if has_manifest(path):
                    try:
                        with self._lock:
                            self._register(self._get(path))
                    except PlaylistNotFound:
                        pass
                elif is_legacy_folder(path):
                    legacy.append(path)
        return sorted(legacy, key=str.casefold)

    def find_copies(self, extractor: str, playlist_id: str, roots: Iterable[str | Path] = ()) -> list[str]:
        """Folders holding the playlist *playlist_id* (registered ones + those found under *roots*)."""
        if not playlist_id:
            return []
        self.scan(roots)
        identity = (extractor.lower(), playlist_id)
        with self._lock:
            return [
                e["path"] for e in self._registry.values()
                if (e.get("extractor", ""), e.get("playlist_id", "")) == identity and has_manifest(e["path"])
            ]

    # ------------------------------------------------------------ manifests

    def _get(self, folder: str | Path) -> Playlist:
        key = folder_key(folder)
        loaded = self._loaded.get(key)
        try:
            mtime = manifest_path(folder).stat().st_mtime
        except OSError:
            mtime = None
        if loaded is not None and (mtime is None or mtime == loaded.mtime):
            return loaded.playlist
        pl = load_playlist(folder) if mtime is not None else None
        if pl is None:
            if loaded is not None:
                return loaded.playlist  # manifest deleted meanwhile: keep the in-memory one
            raise PlaylistNotFound(str(folder))
        pl.refresh_files()
        self._versions[key] = self._versions.get(key, 0) + 1
        self._loaded[key] = _Loaded(pl, self._versions[key], mtime)
        return pl

    def _save(self, pl: Playlist) -> None:
        key = folder_key(pl.folder)
        save_playlist(pl)
        self._versions[key] = self._versions.get(key, 0) + 1
        self._loaded[key] = _Loaded(pl, self._versions[key], manifest_path(pl.folder).stat().st_mtime)
        self._register(pl)

    def exists(self, folder: str | Path) -> bool:
        return has_manifest(folder)

    def version(self, folder: str | Path) -> int:
        """Changes every time the playlist changes (in the app or on disk)."""
        with self._lock:
            self._get(folder)
            return self._versions[folder_key(folder)]

    def read(self, folder: str | Path, fn: Callable[[Playlist], T]) -> T:
        """Run *fn* on the playlist under the lock (*fn* must not keep references to it)."""
        with self._lock:
            return fn(self._get(folder))

    def update(self, folder: str | Path, fn: Callable[[Playlist], T]) -> T:
        """Run *fn* on the playlist under the lock, then save it."""
        with self._lock:
            pl = self._get(folder)
            result = fn(pl)
            self._save(pl)
            return result

    def create(self, folder: str | Path, cfg: DownloadConfig, info: dict | None = None) -> Playlist:
        """New manifest in *folder* (created if needed) with *cfg* as default settings."""
        with self._lock:
            pl = new_playlist(folder, cfg, info)
            pl.refresh_files()
            self._save(pl)
            return pl

    def convert(self, folder: str | Path, cfg: DownloadConfig) -> Playlist:
        """Write the manifest of an old-format folder (see :mod:`src.legacy`)."""
        with self._lock:
            pl = convert_legacy(folder, cfg)
            pl.refresh_files()
            self._save(pl)
            return pl

    def open(self, folder: str | Path, cfg: DownloadConfig) -> Playlist:
        """Load *folder*, converting it first when it is an old-format folder."""
        with self._lock:
            if not has_manifest(folder) and is_legacy_folder(folder):
                return self.convert(folder, cfg)
            pl = self._get(folder)
            self._register(pl)
            return pl


def new_folder(root: str | Path, title: str) -> Path:
    """
    Folder for a new playlist: ``root/<title>``, or ``root/<title> (2)``… when
    that name is already taken by anything else than an empty folder.
    """
    base = sanitize_dirname(title, fallback="Playlist")
    root = Path(root)
    candidate, n = root / base, 1
    while candidate.exists() and (not candidate.is_dir() or any(candidate.iterdir())):
        n += 1
        candidate = root / f"{base} ({n})"
    return candidate

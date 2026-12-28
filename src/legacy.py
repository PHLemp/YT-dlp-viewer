"""Conversion of playlist folders created before the manifest existed.

Such a folder only holds the downloaded files and one yt-dlp download archive
per format (``.yt-dlp-archive-<mode>-<quality>-<ext>.txt``, or the older
``.yt-dlp-archive-<mode>-<ext>.txt``). Converting it writes a manifest with
one item per archived video, marked as downloaded with the settings encoded in
the archive name. Files keep their names (``NN - Title.ext``); they are linked
to their video by title once the playlist has been synchronised online
(:func:`src.playlist.match_files`). Archives are never modified nor deleted.
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .config import DownloadConfig
from .constants import AUDIO_FORMAT_EXT, AUDIO_QUALITIES, QUALITY_OPTIONS, VIDEO_CONTAINERS
from .playlist import (
    AUDIO,
    DONE,
    Playlist,
    PlaylistItem,
    default_quality,
    format_kind,
    known_format,
    has_manifest,
    new_playlist,
    settings_of,
)

_ARCHIVE_RE = re.compile(r"^\.yt-dlp-archive-(audio|video)-(?:([^-]+)-)?([^-.]+)\.txt$")
# Archives are named after the final extension: .m4a is the m4a format (aac was an alias)
_EXT_TO_AUDIO_FORMAT = {ext: fmt for fmt, ext in AUDIO_FORMAT_EXT.items() if ext != "m4a"}
_AUDIO_QUALITY_KEYS = {value: key for key, value in AUDIO_QUALITIES.items()}


@dataclass(frozen=True)
class LegacyArchive:
    path: Path
    format: str        # manifest format (mp3, mp4…)
    quality: str       # manifest quality key
    keys: tuple[str, ...]


def read_archive(path: str | Path) -> list[str]:
    """Entries (``"<extractor> <id>"``) of a download archive, in file order; empty if unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return list(dict.fromkeys(line.strip() for line in fh if line.strip()))
    except OSError:
        return []


def parse_archive_name(name: str) -> tuple[str, str] | None:
    """``(format, quality key)`` encoded in an archive file name, ``None`` if it is not one."""
    match = _ARCHIVE_RE.match(name)
    if not match:
        return None
    mode, quality, ext = match.groups()
    if mode == AUDIO:
        fmt = known_format(_EXT_TO_AUDIO_FORMAT.get(ext, ext))
        if fmt is None or format_kind(fmt) != AUDIO:
            return None
        return fmt, _AUDIO_QUALITY_KEYS.get(quality or "", default_quality(AUDIO))
    if ext not in VIDEO_CONTAINERS:
        return None
    return ext, quality if quality in QUALITY_OPTIONS else default_quality(mode)


def find_archives(folder: str | Path) -> list[LegacyArchive]:
    archives = []
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return []
    for entry in entries:
        settings = parse_archive_name(entry.name) if entry.is_file() else None
        if settings:
            archives.append(LegacyArchive(Path(entry.path), *settings, tuple(read_archive(entry.path))))
    # Most complete archive first: it gives the playlist defaults
    return sorted(archives, key=lambda a: (-len(a.keys), a.path.name))


def is_legacy_folder(folder: str | Path) -> bool:
    """An old-format playlist folder: download archives but no manifest."""
    return os.path.isdir(folder) and not has_manifest(folder) and bool(find_archives(folder))


def convert_legacy(folder: str | Path, cfg: DownloadConfig) -> Playlist:
    """
    Build the manifest of an old-format folder (not saved). Every archived
    video becomes a downloaded item; with several archives (same playlist in
    several formats), the most complete one gives the playlist defaults and a
    video keeps the settings of the first archive it appears in.
    """
    folder = Path(folder)
    archives = find_archives(folder)
    pl = new_playlist(folder, cfg)
    pl.title = folder.name
    if archives:
        pl.default_format, pl.default_quality = archives[0].format, archives[0].quality
    else:
        pl.default_format, pl.default_quality = settings_of(cfg)
    for archive in archives:
        for key in archive.keys:
            if key in pl.items or " " not in key:
                continue
            video_id = key.split(" ", 1)[1]
            pl.items[key] = PlaylistItem(
                key=key, id=video_id, state=DONE,
                downloaded_with={"format": archive.format, "quality": archive.quality},
                added_at=pl.created_at,
            )
    return pl

"""Playlist manifest: a playlist folder describes itself in ``yt-dlp-playlist.json``.

The manifest is the source of truth for a playlist: its identity (extractor,
playlist id, URL), the user's alias, the default download settings and one
entry per video (online metadata, per-video format/quality, state, file).
Everything is stored relative to the folder, so a folder copied to another
computer or received from someone else works as is.

Functions here are pure apart from reading/writing the manifest and listing
the folder; locking is done by :class:`src.playlist_store.PlaylistStore`.
"""

import json
import logging
import os
import re
import unicodedata
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import datetime
from pathlib import Path

from .config import DownloadConfig
from .constants import (
    AUDIO_FORMAT_EXT,
    AUDIO_FORMATS,
    AUDIO_QUALITIES,
    DEFAULT_QUALITY,
    FORMAT_ALIASES,
    LEGACY_AUDIO_FORMATS,
    PLAYLIST_MANIFEST,
    QUALITY_OPTIONS,
    VIDEO_CONTAINERS,
)

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1

# Stored item states
MISSING, DONE, FAILED, UNAVAILABLE, IGNORED = "missing", "done", "failed", "unavailable", "ignored"
# Derived states (never stored): see Playlist.state_of()
OUTDATED, FILE_MISSING = "outdated", "file_missing"
STATES = (MISSING, DONE, OUTDATED, FILE_MISSING, FAILED, UNAVAILABLE, IGNORED)
_STORED_STATES = frozenset({MISSING, DONE, FAILED, UNAVAILABLE, IGNORED})
# Effective states that "Download missing" handles (outdated files are only redone on request)
TO_DOWNLOAD = frozenset({MISSING, FAILED, FILE_MISSING})
# Effective states that "Process selection" handles
NEEDS_WORK = TO_DOWNLOAD | {OUTDATED}

PRESENT, REMOVED = "present", "removed"     # PlaylistItem.online
VIDEO, AUDIO = "video", "audio"
FORMATS: list[str] = [*VIDEO_CONTAINERS, *AUDIO_FORMATS]          # offered in the UI
KNOWN_FORMATS: list[str] = [*FORMATS, *LEGACY_AUDIO_FORMATS]       # still valid in manifests
DEFAULT_AUDIO_QUALITY = "vbr0"
_AUDIO_QUALITY_KEYS = {value: key for key, value in AUDIO_QUALITIES.items()}

# Playlist-level options (not customisable per video)
OPTION_FIELDS = ("audio_normalize", "embed_metadata", "embed_thumbnail", "write_subs", "embed_subs", "sub_langs")

# Placeholder titles of flat playlist entries that can no longer be watched
_UNAVAILABLE_TITLES = frozenset({"[Private video]", "[Deleted video]"})


def format_kind(fmt: str) -> str:
    return AUDIO if fmt in AUDIO_FORMATS or fmt in LEGACY_AUDIO_FORMATS or fmt in FORMAT_ALIASES else VIDEO


def known_format(fmt) -> str | None:
    """*fmt* under its current name (``aac`` → ``m4a``), ``None`` when it is not a format."""
    fmt = FORMAT_ALIASES.get(fmt, fmt) if isinstance(fmt, str) else None
    return fmt if fmt in KNOWN_FORMATS else None


def format_choices(*current: str | None) -> list[str]:
    """Formats offered in a list: the current ones, plus *current* no longer offered (vorbis)."""
    return [*FORMATS, *(f for f in dict.fromkeys(current) if f in LEGACY_AUDIO_FORMATS)]


def format_ext(fmt: str) -> str:
    """Extension of the file produced for *fmt* (``aac`` → ``m4a``, ``vorbis`` → ``ogg``)."""
    return AUDIO_FORMAT_EXT.get(fmt, fmt)


def quality_options(kind: str) -> list[str]:
    """Quality keys for a kind: ``QUALITY_OPTIONS`` (video) or ``AUDIO_QUALITIES`` (audio)."""
    return list(AUDIO_QUALITIES) if kind == AUDIO else list(QUALITY_OPTIONS)


def default_quality(kind: str) -> str:
    return DEFAULT_AUDIO_QUALITY if kind == AUDIO else DEFAULT_QUALITY


def valid_quality(fmt: str, quality: str | None) -> str:
    """*quality* when it applies to *fmt*, otherwise the default quality of its kind."""
    kind = format_kind(fmt)
    return quality if quality in quality_options(kind) else default_quality(kind)


def settings_of(cfg: DownloadConfig) -> tuple[str, str]:
    """``(format, quality key)`` of a download configuration."""
    if cfg.is_audio:
        fmt = FORMAT_ALIASES.get(cfg.audio_format, cfg.audio_format)
        return fmt, _AUDIO_QUALITY_KEYS.get(cfg.audio_quality, DEFAULT_AUDIO_QUALITY)
    return cfg.video_container, cfg.quality


def with_settings(cfg: DownloadConfig, fmt: str, quality: str) -> DownloadConfig:
    """*cfg* producing *fmt* at *quality* (a quality key that fits the format, see :func:`valid_quality`)."""
    if format_kind(fmt) == AUDIO:
        return replace(cfg, mode=AUDIO, audio_format=fmt, audio_quality=AUDIO_QUALITIES[quality])
    return replace(cfg, mode=VIDEO, video_container=fmt, quality=quality)


def entry_key(entry: dict | None) -> str | None:
    """Identity of a playlist entry: yt-dlp's archive key (``"youtube <id>"``)."""
    entry = entry or {}
    extractor = (entry.get("ie_key") or entry.get("extractor_key") or entry.get("extractor") or "").lower()
    video_id = entry.get("id")
    if not (extractor and video_id):
        return None
    return f"{extractor} {video_id}"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _thumbnail(entry: dict) -> str:
    thumbs = [t for t in entry.get("thumbnails") or [] if isinstance(t, dict) and t.get("url")]
    if thumbs:
        # Smallest one that is still readable in a grid cell
        sized = [t for t in thumbs if (t.get("width") or 0) >= 120]
        return (sized[0] if sized else thumbs[-1])["url"]
    return entry.get("thumbnail") or ""


# Types of the PlaylistItem fields that may be None
_OPTIONAL_TYPES = {
    "duration": int, "format": str, "quality": str, "size": int, "downloaded_with": dict, "previous": dict,
}


@dataclass
class PlaylistItem:
    key: str
    id: str
    url: str = ""
    title: str = ""
    channel: str = ""
    duration: int | None = None
    thumbnail: str = ""
    position: int = 0                  # order in the online playlist (informative only)
    online: str = PRESENT
    format: str | None = None          # None: playlist default
    quality: str | None = None         # None: playlist default (or default of the format's kind)
    state: str = MISSING
    file: str = ""                     # path relative to the playlist folder ("" = unknown)
    size: int | None = None
    downloaded_with: dict | None = None  # {"format": ..., "quality": ...} of the file on disk
    downloaded_at: str = ""
    last_error: str = ""
    added_at: str = ""
    # Settings before the user changed them ({"format", "quality"}), until the item is downloaded again
    previous: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "PlaylistItem | None":
        if not isinstance(data, dict) or not isinstance(data.get("key"), str) or not data.get("id"):
            return None
        values = {}
        for f in fields(cls):
            if f.name in ("key", "id"):
                continue
            value = data.get(f.name, f.default)
            expected = _OPTIONAL_TYPES.get(f.name, type(f.default))
            ok = (value is None and f.name in _OPTIONAL_TYPES) or (
                isinstance(value, expected) and not (isinstance(value, bool) and expected is int)
            )
            values[f.name] = value if ok else f.default
        item = cls(key=data["key"], id=str(data["id"]), **values)
        if item.state not in _STORED_STATES:
            item.state = MISSING
        item.format = known_format(item.format)
        for name in ("downloaded_with", "previous"):
            settings = getattr(item, name)
            if settings is not None and settings.get("format") in FORMAT_ALIASES:
                setattr(item, name, {**settings, "format": known_format(settings["format"])})
        return item

    @property
    def watch_url(self) -> str:
        if self.url:
            return self.url
        if self.key.startswith("youtube "):
            return f"https://www.youtube.com/watch?v={self.id}"
        return ""


@dataclass(frozen=True)
class SyncSummary:
    added: int = 0
    removed: int = 0
    renamed: int = 0
    total: int = 0


@dataclass
class Playlist:
    folder: Path
    extractor: str = ""
    playlist_id: str = ""
    url: str = ""
    title: str = ""
    alias: str = ""
    created_at: str = ""
    updated_at: str = ""
    last_sync: str = ""
    default_format: str = "mp4"
    default_quality: str = DEFAULT_QUALITY
    options: dict = field(default_factory=dict)
    previous_defaults: dict | None = None  # defaults before a pending change ({"format", "quality"})
    items: dict[str, PlaylistItem] = field(default_factory=dict)
    files: set[str] | None = None      # names in the folder (refresh_files); None = not checked

    # ------------------------------------------------------------ identity

    @property
    def name(self) -> str:
        return self.alias or self.title or self.folder.name

    @property
    def identity(self) -> tuple[str, str]:
        return self.extractor.lower(), self.playlist_id

    # ------------------------------------------------------------ settings

    def effective(self, item: PlaylistItem) -> tuple[str, str]:
        """``(format, quality)`` an item is downloaded with: its own, or the playlist default."""
        fmt = item.format or self.default_format
        quality = item.quality
        if quality is None and format_kind(fmt) == format_kind(self.default_format):
            quality = self.default_quality
        return fmt, valid_quality(fmt, quality)

    def item_config(self, base: DownloadConfig, fmt: str, quality: str) -> DownloadConfig:
        """Configuration of one download group: app settings (cookies, rate limit…) + playlist ones."""
        options = {name: self.options[name] for name in OPTION_FIELDS
                   if isinstance(self.options.get(name), type(getattr(base, name)))}
        return replace(
            with_settings(base, fmt, quality),
            output_dir=str(self.folder),
            no_playlist=True,
            output_tpl="",
            **options,
        )

    def set_defaults(self, cfg: DownloadConfig) -> None:
        self.default_format, self.default_quality = settings_of(cfg)
        self.options = {name: getattr(cfg, name) for name in OPTION_FIELDS}

    # ------------------------------------------------------------ states

    def state_of(self, item: PlaylistItem) -> str:
        """Stored state, refined with what is on disk and the current settings."""
        if item.state != DONE:
            return item.state
        if item.file and self.files is not None and item.file not in self.files and not os.path.isabs(item.file):
            return FILE_MISSING
        if item.downloaded_with:
            done_with = (item.downloaded_with.get("format"), item.downloaded_with.get("quality"))
            if done_with != self.effective(item):
                return OUTDATED
        return DONE

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATES, 0)
        for item in self.items.values():
            counts[self.state_of(item)] += 1
        return counts

    def ordered(self) -> list[PlaylistItem]:
        """Items in online order; removed ones and unknown positions last."""
        return sorted(self.items.values(), key=lambda i: (i.online == REMOVED, i.position or 10**9))

    def keys_in_state(self, states: frozenset[str], online_only: bool = True) -> list[str]:
        return [
            item.key for item in self.ordered()
            if self.state_of(item) in states and not (online_only and item.online == REMOVED)
        ]

    # ------------------------------------------------------------ files

    def colliding_keys(self) -> set[str]:
        """Items whose title is shared with another item: their files get an `` [id]`` suffix."""
        by_title: dict[str, list[str]] = {}
        for item in self.items.values():
            if item.title:
                by_title.setdefault(item.title.casefold(), []).append(item.key)
        return {key for keys in by_title.values() if len(keys) > 1 for key in keys}

    def download_groups(self, keys: list[str]) -> list[tuple[tuple[str, str, bool], list[str]]]:
        """
        Split *keys* into groups downloaded with the same yt-dlp command:
        ``((format, quality, with_id), keys)``, in playlist order.
        """
        colliding = self.colliding_keys()
        order = {item.key: n for n, item in enumerate(self.ordered())}
        groups: dict[tuple[str, str, bool], list[str]] = {}
        for key in sorted((k for k in dict.fromkeys(keys) if k in self.items), key=order.__getitem__):
            fmt, quality = self.effective(self.items[key])
            groups.setdefault((fmt, quality, key in colliding), []).append(key)
        return list(groups.items())

    def refresh_files(self) -> None:
        try:
            self.files = {entry.name for entry in os.scandir(self.folder) if entry.is_file()}
        except OSError:
            self.files = set()

    def relative(self, path: str) -> str:
        """*path* relative to the folder when it is inside it, absolute otherwise."""
        try:
            return str(Path(path).resolve().relative_to(self.folder.resolve()))
        except (ValueError, OSError):
            return path

    def absolute(self, item: PlaylistItem) -> Path | None:
        return (self.folder / item.file) if item.file else None

    # ------------------------------------------------------------ (de)serialisation

    def to_dict(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "extractor": self.extractor,
            "playlist_id": self.playlist_id,
            "url": self.url,
            "title": self.title,
            "alias": self.alias,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_sync": self.last_sync,
            "defaults": {"format": self.default_format, "quality": self.default_quality, **self.options},
            "previous_defaults": self.previous_defaults,
            "items": [item.to_dict() for item in self.ordered()],
        }

    @classmethod
    def from_dict(cls, folder: Path, data: dict) -> "Playlist":
        def text(name: str) -> str:
            value = data.get(name)
            return value if isinstance(value, str) else ""

        defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
        fmt = known_format(defaults.get("format")) or "mp4"
        pl = cls(
            folder=Path(folder),
            extractor=text("extractor"), playlist_id=text("playlist_id"), url=text("url"),
            title=text("title"), alias=text("alias"), created_at=text("created_at"),
            updated_at=text("updated_at"), last_sync=text("last_sync"),
            default_format=fmt, default_quality=valid_quality(fmt, defaults.get("quality")),
            options={k: v for k, v in defaults.items() if k in OPTION_FIELDS},
        )
        previous = data.get("previous_defaults")
        if isinstance(previous, dict) and known_format(previous.get("format")):
            before = known_format(previous["format"])
            pl.previous_defaults = {"format": before, "quality": valid_quality(before, previous.get("quality"))}
        for raw in data.get("items") or []:
            item = PlaylistItem.from_dict(raw)
            if item is not None and item.key not in pl.items:
                pl.items[item.key] = item
        return pl


# ---------------------------------------------------------------------------
# Creation, online merge
# ---------------------------------------------------------------------------

def new_playlist(folder: str | Path, cfg: DownloadConfig, info: dict | None = None) -> Playlist:
    pl = Playlist(folder=Path(folder), created_at=_now())
    pl.set_defaults(cfg)
    if info:
        merge_online(pl, info)
    return pl


def merge_online(pl: Playlist, info: dict) -> SyncSummary:
    """
    Merge a flat playlist (``yt-dlp --flat-playlist -J``) into *pl*, by video
    key: new videos are added as missing, videos no longer listed are marked
    removed (their file is kept), titles and positions are updated.
    """
    pl.title = info.get("title") or pl.title
    pl.url = info.get("webpage_url") or info.get("original_url") or pl.url
    pl.extractor = info.get("extractor_key") or info.get("ie_key") or pl.extractor
    pl.playlist_id = str(info.get("id") or pl.playlist_id)
    now = _now()
    seen: set[str] = set()
    added = renamed = 0
    for position, entry in enumerate(info.get("entries") or [], start=1):
        key = entry_key(entry)
        if key is None or key in seen:
            continue
        seen.add(key)
        title = entry.get("title") or ""
        placeholder = title in _UNAVAILABLE_TITLES
        item = pl.items.get(key)
        if item is None:
            item = PlaylistItem(key=key, id=str(entry["id"]), added_at=now)
            pl.items[key] = item
            added += 1
        elif title and not placeholder and item.title and item.title != title:
            renamed += 1
        if title and (not placeholder or not item.title):
            item.title = title
        item.url = entry.get("url") or entry.get("webpage_url") or item.url
        item.channel = entry.get("channel") or entry.get("uploader") or item.channel
        if isinstance(entry.get("duration"), (int, float)):
            item.duration = int(entry["duration"])
        item.thumbnail = _thumbnail(entry) or item.thumbnail
        item.position = position
        item.online = PRESENT
        if placeholder and item.state == MISSING:
            item.state = UNAVAILABLE
    removed = 0
    for key, item in pl.items.items():
        if key not in seen and item.online == PRESENT:
            item.online = REMOVED
            removed += 1
    pl.last_sync = now
    return SyncSummary(added=added, removed=removed, renamed=renamed, total=len(seen))


# ---------------------------------------------------------------------------
# Matching files that were downloaded before the manifest existed
# ---------------------------------------------------------------------------

_INDEX_PREFIX_RE = re.compile(r"^\d+ - ")
_MEDIA_EXTS = frozenset({*VIDEO_CONTAINERS, *(format_ext(f) for f in KNOWN_FORMATS), "mov", "avi", "flv", "3gp"})


def normalize_title(text: str) -> str:
    """
    Comparable form of a title or file stem: yt-dlp replaces characters that
    are invalid in file names with full-width look-alikes (``?`` → ``？``); NFKC
    maps them back, then only letters and digits are kept.
    """
    text = text.replace("\u29f8", "/").replace("\u29f9", "\\")
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def media_files(folder: Path) -> list[str]:
    try:
        return sorted(
            entry.name for entry in os.scandir(folder)
            if entry.is_file() and Path(entry.name).suffix.lstrip(".").lower() in _MEDIA_EXTS
        )
    except OSError:
        return []


def match_files(pl: Playlist) -> list[str]:
    """
    Link downloaded items that have no known file (converted playlists) to the
    files of the folder, by title (``NN - `` index prefixes are ignored).
    Returns the media files that belong to no item.
    """
    files = media_files(pl.folder)
    owned = {item.file for item in pl.items.values() if item.file}
    index: dict[str, list[str]] = {}
    for name in files:
        if name in owned:
            continue
        stem = _INDEX_PREFIX_RE.sub("", Path(name).stem)
        index.setdefault(normalize_title(stem), []).append(name)

    for item in pl.ordered():
        if item.state != DONE or item.file or not item.title:
            continue
        if item.title in _UNAVAILABLE_TITLES:
            # Archived as unavailable by an older version: nothing was downloaded
            item.state, item.downloaded_with = UNAVAILABLE, None
            continue
        candidates = index.get(normalize_title(item.title)) or []
        if not candidates:
            continue
        wanted = format_ext((item.downloaded_with or {}).get("format") or "")
        name = next((c for c in candidates if Path(c).suffix.lstrip(".").lower() == wanted), candidates[0])
        candidates.remove(name)
        item.file = name
        try:
            item.size = (pl.folder / name).stat().st_size
        except OSError:
            pass
        owned.add(name)
    return [name for name in files if name not in owned]


# ---------------------------------------------------------------------------
# Edits made from the playlist page
# ---------------------------------------------------------------------------

def _settings(pl: Playlist, item: PlaylistItem) -> dict:
    fmt, quality = pl.effective(item)
    return {"format": fmt, "quality": quality}


def _defaults(pl: Playlist) -> dict:
    return {"format": pl.default_format, "quality": pl.default_quality}


def _settings_with(pl: Playlist, item: PlaylistItem, defaults: dict) -> dict:
    """Effective settings of *item* if the playlist defaults were *defaults*."""
    saved = pl.default_format, pl.default_quality
    pl.default_format, pl.default_quality = defaults["format"], defaults["quality"]
    try:
        return _settings(pl, item)
    finally:
        pl.default_format, pl.default_quality = saved


def _on_disk(item: PlaylistItem, settings: dict) -> bool:
    return item.state == DONE and item.downloaded_with == settings


def container_fallback(item: PlaylistItem) -> str:
    """Extension of a downloaded file saved in another container than its format's (``""`` otherwise)."""
    if item.state != DONE or not item.file or not item.downloaded_with:
        return ""
    ext = Path(item.file).suffix.lstrip(".").lower()
    wanted = format_ext(item.downloaded_with.get("format") or "")
    return ext if ext and wanted and ext != wanted else ""


def is_custom(item: PlaylistItem) -> bool:
    """📌 The item has its own settings: it does not follow the playlist defaults."""
    return bool(item.format or item.quality)


def item_change_pending(pl: Playlist, item: PlaylistItem) -> bool:
    """
    ✏️ The item's own settings were changed and its file does not match them
    yet (a downloaded file already in the new settings means nothing to do).
    """
    after = _settings(pl, item)
    if not item.previous or item.previous == after:
        return False
    return not _on_disk(item, after)


def follows_default_change(pl: Playlist, item: PlaylistItem) -> bool:
    """✏️ The item follows the playlist defaults, they changed and its file does not match them yet."""
    if not pl.previous_defaults or item_change_pending(pl, item):
        return False
    after = _settings(pl, item)
    return _settings_with(pl, item, pl.previous_defaults) != after and not _on_disk(item, after)


def change_pending(pl: Playlist, item: PlaylistItem) -> bool:
    """✏️ A change to validate (download again) or undo."""
    return item_change_pending(pl, item) or follows_default_change(pl, item)


def pending_changes(pl: Playlist) -> list[PlaylistItem]:
    """Items changed one by one (their own settings), in playlist order."""
    return [item for item in pl.ordered() if item_change_pending(pl, item)]


def default_change(pl: Playlist) -> tuple[dict, dict, list[str]] | None:
    """Pending change of the playlist defaults: ``(before, after, keys of the items it affects)``."""
    if not pl.previous_defaults:
        return None
    keys = [item.key for item in pl.ordered() if follows_default_change(pl, item)]
    return pl.previous_defaults, _defaults(pl), keys


def prune_changes(pl: Playlist) -> None:
    """Forget the changes that are done (files downloaded again) or no longer differ."""
    for item in pl.items.values():
        if item.previous and not item_change_pending(pl, item):
            item.previous = None
    if pl.previous_defaults and (
        pl.previous_defaults == _defaults(pl)
        or not any(follows_default_change(pl, item) for item in pl.items.values())
    ):
        pl.previous_defaults = None


def _note_change(pl: Playlist, item: PlaylistItem, before: dict) -> None:
    """Remember the settings an item had before the first change; forget them when it is back to them."""
    after = _settings(pl, item)
    if after == before:
        return
    if item.previous is None:
        item.previous = before
    if not item_change_pending(pl, item):
        item.previous = None


def _normalize(pl: Playlist, item: PlaylistItem) -> None:
    """Drop the item settings equal to the playlist defaults (the effective settings do not change)."""
    if item.format == pl.default_format:
        item.format = None
    if item.quality is not None:
        quality, item.quality = item.quality, None
        if pl.effective(item)[1] != quality:
            item.quality = quality


def set_item_settings(pl: Playlist, key: str, fmt: str | None = None, quality: str | None = None) -> bool:
    """
    Change the format and/or quality of one item. A value equal to the
    playlist default is stored as ``None`` (the item follows the default);
    switching between audio and video resets the quality to the kind default.
    A quality that does not apply to the item's format (``720p`` for an MP3)
    is refused: the item keeps its quality and ``False`` is returned.
    The settings before the change are kept in ``previous`` until it is
    downloaded again or undone.
    """
    item = pl.items[key]
    before = _settings(pl, item)
    accepted = True
    fmt = known_format(fmt)
    if fmt is not None:
        current = item.format or pl.default_format
        item.format = None if fmt == pl.default_format else fmt
        if format_kind(fmt) != format_kind(current):
            item.quality = None
    if quality is not None:
        effective_fmt = item.format or pl.default_format
        if quality in quality_options(format_kind(effective_fmt)):
            item.quality = None
            default = pl.effective(item)[1]
            item.quality = None if quality == default else quality
        else:
            accepted = False
    _note_change(pl, item, before)
    return accepted


def reset_item_settings(pl: Playlist, keys: list[str]) -> None:
    for key in keys:
        item = pl.items.get(key)
        if item is not None:
            before = _settings(pl, item)
            item.format = item.quality = None
            _note_change(pl, item, before)


def _new_defaults(pl: Playlist, fmt: str) -> str:
    return known_format(fmt) or pl.default_format


def default_change_impact(pl: Playlist, fmt: str, quality: str) -> list[str]:
    """Downloaded items whose file would no longer match if the defaults became *fmt* / *quality*."""
    fmt = _new_defaults(pl, fmt)
    new = {"format": fmt, "quality": valid_quality(fmt, quality)}
    return [
        item.key for item in pl.ordered()
        if _on_disk(item, _settings(pl, item)) and _settings_with(pl, item, new) != _settings(pl, item)
    ]


def set_defaults(pl: Playlist, fmt: str, quality: str, options: dict, keep_downloaded: bool = False) -> None:
    """
    Change the playlist defaults. The change is kept as one pending change
    (``previous_defaults``) until the items it affects are downloaded again,
    or undone with :func:`undo_default_change`. With *keep_downloaded*, the
    downloaded items keep the settings of their file (they get their own
    settings 📌) and only the others follow the new defaults.
    """
    before = _defaults(pl)
    if keep_downloaded:
        for key in default_change_impact(pl, fmt, quality):
            item = pl.items[key]
            item.format, item.quality = item.downloaded_with["format"], item.downloaded_with["quality"]
    pl.default_format = _new_defaults(pl, fmt)
    pl.default_quality = valid_quality(pl.default_format, quality)
    pl.options = {name: options[name] for name in OPTION_FIELDS if name in options}
    for item in pl.items.values():
        _normalize(pl, item)
    if pl.previous_defaults is None and before != _defaults(pl):
        pl.previous_defaults = before
    prune_changes(pl)


def undo_default_change(pl: Playlist) -> None:
    """Give the playlist back the defaults it had before the pending change."""
    if pl.previous_defaults:
        pl.default_format = pl.previous_defaults["format"]
        pl.default_quality = valid_quality(pl.default_format, pl.previous_defaults["quality"])
        pl.previous_defaults = None
        for item in pl.items.values():
            _normalize(pl, item)
        prune_changes(pl)


def undo_changes(pl: Playlist, keys: list[str]) -> None:
    """Give *keys* back the settings they had before their pending change."""
    for key in keys:
        item = pl.items.get(key)
        if item is not None and item.previous:
            previous = item.previous
            set_item_settings(pl, key, previous.get("format"), previous.get("quality"))
            item.previous = None


def set_ignored(pl: Playlist, keys: list[str], ignored: bool) -> None:
    """Ignored items are skipped by "Download missing"; un-ignoring restores what is on disk."""
    pl.refresh_files()
    for key in keys:
        item = pl.items.get(key)
        if item is None:
            continue
        if ignored:
            item.state = IGNORED
        elif item.state == IGNORED:
            on_disk = bool(item.file) and item.file in (pl.files or ())
            item.state = DONE if on_disk and item.downloaded_with else MISSING


def delete_files(pl: Playlist, keys: list[str], ignore_after: bool) -> tuple[int, list[str]]:
    """
    Delete the files of *keys*. The items become missing (downloaded again by
    "Download missing") or ignored. Returns ``(deleted files, errors)``.
    """
    deleted, errors = 0, []
    for key in keys:
        item = pl.items.get(key)
        if item is None:
            continue
        path = pl.absolute(item)
        if path is not None:
            try:
                if path.is_file():
                    path.unlink()
                    deleted += 1
            except OSError as exc:
                errors.append(f"{item.file}: {exc}")
                continue
        item.file, item.size, item.downloaded_with = "", None, None
        item.state = IGNORED if ignore_after else MISSING
    pl.refresh_files()
    return deleted, errors


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def manifest_path(folder: str | Path) -> Path:
    return Path(folder) / PLAYLIST_MANIFEST


def has_manifest(folder: str | Path) -> bool:
    return manifest_path(folder).is_file()


def load_playlist(folder: str | Path) -> Playlist | None:
    """
    Read the manifest of *folder*. ``None`` when there is none; an unreadable
    one is renamed to ``yt-dlp-playlist.corrupt-<timestamp>.json`` (never overwritten).
    """
    path = manifest_path(folder)
    if not path.is_file():
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("manifest root is not a JSON object")
    except (OSError, ValueError) as exc:
        backup = path.with_name(f"{path.stem}.corrupt-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}")
        log.error("Unreadable playlist manifest %s (%s) — moved to %s", path, exc, backup)
        try:
            os.replace(path, backup)
        except OSError:
            log.exception("Could not back up corrupted manifest")
        return None
    return Playlist.from_dict(Path(folder), data)


def save_playlist(pl: Playlist) -> None:
    """Atomic write: temp file, fsync, then ``os.replace``."""
    pl.updated_at = _now()
    if not pl.created_at:
        pl.created_at = pl.updated_at
    path = manifest_path(pl.folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(pl.to_dict(), fh, ensure_ascii=False, indent=1)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)

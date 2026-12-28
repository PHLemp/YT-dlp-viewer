"""Display labels shared by the playlist views."""

from ..constants import FIXED_QUALITY_FORMATS
from ..playlist import AUDIO, DONE, OUTDATED, format_kind
from ..playlist_store import PlaylistNotFound
from .state import get_playlist_store

STATE_ICONS = {
    "missing": "⬜", "done": "✅", "outdated": "🔄", "file_missing": "❓",
    "failed": "❌", "unavailable": "🚫", "ignored": "🙈",
}


def format_label(fmt: str) -> str:
    return f"{'🎵' if format_kind(fmt) == AUDIO else '🎬'} {fmt}"


def quality_label(quality: str, t: dict) -> str:
    return t.get(f"quality_{quality}") or t.get(f"aq_{quality}") or quality


def state_label(state: str, t: dict) -> str:
    return f"{STATE_ICONS.get(state, '')} {t[f'pl_state_{state}']}"


def settings_label(fmt: str, quality: str, t: dict) -> str:
    if fmt == "opus":   # see FIXED_QUALITY_FORMATS: the quality has no effect
        return f"{format_label(fmt)} · {t['quality_original']}"
    if fmt in FIXED_QUALITY_FORMATS:
        return f"{format_label(fmt)} · {t['quality_lossless']}"
    return f"{format_label(fmt)} · {quality_label(quality, t)}"


def copy_label(folder: str, t: dict) -> str:
    """One line describing a local copy of a playlist: name, settings, progress, folder."""
    def describe(pl) -> str:
        counts = pl.counts()
        done = counts[DONE] + counts[OUTDATED]
        return t["pl_copy_label"].format(
            name=pl.name, settings=settings_label(pl.default_format, pl.default_quality, t),
            done=done, total=len(pl.items), folder=folder,
        )
    try:
        return get_playlist_store().read(folder, describe)
    except PlaylistNotFound:
        return folder

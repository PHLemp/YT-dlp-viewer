"""Starting downloads from the UI: URL submission and the "Relaunch" menu."""

import os

import streamlit as st

from ..config import DownloadConfig, changed_fields
from ..constants import AUDIO_QUALITIES
from ..downloader import AGE_RESTRICTED
from .state import get_manager

_TOASTS = "_pending_toasts"

# Setting -> label key
_LABELS = {
    "output_dir": "output_dir_label",
    "mode": "dl_mode_label",
    "audio_format": "audio_format_label",
    "audio_quality": "audio_quality_label",
    "audio_normalize": "normalize_label",
    "quality": "video_quality_label",
    "video_container": "video_container_label",
    "embed_metadata": "embed_metadata_label",
    "embed_thumbnail": "embed_thumbnail_label",
    "write_subs": "write_subs_label",
    "embed_subs": "embed_subs_label",
    "sub_langs": "sub_langs_label",
    "no_playlist": "no_playlist_label",
    "rate_limit": "rate_limit_label",
    "use_cookies": "use_cookies_label",
    "cookies_browser": "cookies_browser_label",
    "fast_download": "fast_download_label",
    "format_fallback": "format_fallback_label",
}
_AUDIO_QUALITY_KEYS = {value: key for key, value in AUDIO_QUALITIES.items()}


def queue_toast(message: str) -> None:
    """Show *message* on the next run (toasts sent right before ``st.rerun()`` are lost)."""
    st.session_state.setdefault(_TOASTS, []).append(message)


def show_queued_toasts() -> None:
    for message in st.session_state.pop(_TOASTS, []):
        st.toast(message)


def start_downloads(urls: list[str], cfg: DownloadConfig, t: dict, playlist_dir: str = "") -> None:
    """
    Queue *urls*, skipping duplicates and URLs already queued or downloading.
    *playlist_dir* forces the playlist folder (relaunch into the same copy).
    """
    manager = get_manager()
    active = {job.url for job in manager.jobs() if job.active}
    unique = list(dict.fromkeys(urls))
    new = [url for url in unique if url not in active]
    if new:
        if playlist_dir:
            jobs, batch_dir = manager.submit(new, cfg, playlist_dir=playlist_dir)
        else:
            jobs, batch_dir = manager.submit(new, cfg)
        queue_toast(t["jobs_queued"].format(n=len(jobs)))
        if batch_dir:
            queue_toast(t["batch_folder_info"].format(name=batch_dir))
    if len(new) < len(unique):
        queue_toast(t["urls_duplicate"].format(n=len(unique) - len(new)))


def _value(name: str, cfg: DownloadConfig, t: dict) -> str:
    value = getattr(cfg, name)
    if isinstance(value, bool):
        return t["value_on"] if value else t["value_off"]
    if name == "mode":
        return t[f"mode_{value}"]
    if name == "quality":
        return t.get(f"quality_{value}", value)
    if name == "audio_quality":
        key = _AUDIO_QUALITY_KEYS.get(value)
        return t[f"aq_{key}"] if key else value
    if name == "cookies_browser":
        return value.capitalize()
    if name == "format_fallback":
        return t[f"format_fallback_{value}"]
    return value or "—"


def describe(cfg: DownloadConfig, t: dict) -> str:
    """One-line summary of the settings that matter most when relaunching."""
    if cfg.is_audio:
        parts = [f"🎵 {cfg.audio_format}", _value("audio_quality", cfg, t)]
    else:
        parts = [f"🎬 {cfg.video_container}", _value("quality", cfg, t)]
    parts.append(f"🍪 {cfg.cookies_browser.capitalize()}" if cfg.use_cookies else t["relaunch_no_cookies"])
    return " · ".join(parts)


def render_relaunch(
    url: str, saved: DownloadConfig | None, current: DownloadConfig,
    error_kinds: list[str] | set[str], key: str, t: dict, playlist_dir: str = "",
) -> None:
    """
    "Relaunch" menu: with the settings of the original download, or with the
    current Download page settings (only the differences are listed). A playlist is
    relaunched into the same folder (*playlist_dir*), with its own formats.
    """
    playlist_dir = playlist_dir if playlist_dir and os.path.isdir(playlist_dir) else ""
    with st.popover(t["relaunch_btn"], width="stretch", key=key):
        if playlist_dir:
            st.caption(t["relaunch_playlist_hint"])
        if saved is not None:
            if st.button(t["relaunch_same_btn"], key=f"{key}_same", width="stretch"):
                _relaunch(url, saved, t, playlist_dir)
            st.caption(describe(saved, t))
        else:
            st.caption(t["relaunch_no_saved"])

        changes = changed_fields(saved, current) if saved is not None else None
        if st.button(
            t["relaunch_current_btn"], key=f"{key}_current", width="stretch",
            disabled=changes == [], type="primary" if changes else "secondary",
        ):
            _relaunch(url, current, t, playlist_dir)
        if changes:
            st.markdown("  \n".join(
                f"**{t[_LABELS[name]]}** : {_value(name, saved, t)} → {_value(name, current, t)}"
                for name in changes
            ))
        elif changes == []:
            st.caption(t["relaunch_no_change"])
        else:
            st.caption(describe(current, t))

        if AGE_RESTRICTED in error_kinds and not current.use_cookies:
            st.info(t["relaunch_cookies_hint"])


def _relaunch(url: str, cfg: DownloadConfig, t: dict, playlist_dir: str = "") -> None:
    start_downloads([url], cfg, t, playlist_dir)
    st.rerun()

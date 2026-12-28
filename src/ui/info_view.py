"""Info view: Information / Formats lookups and their display.

A lookup runs in a background thread started by the button click and its
results are kept in the session. Reruns (end of a download, settings change, a
browser reconnecting…) only display or wait for it: they never start a new
request. Reading Chromium cookies with the yt-dlp-ChromeCookieUnlock plugin
restarts the browser's network process, so the page reconnects during the
request; restarting it on that rerun would loop forever.
"""

import threading
import time

import streamlit as st

from ..config import DownloadConfig
from ..constants import VIDEO_CONTAINERS
from ..downloader import (
    classify_error,
    estimate_size,
    fetch_video_info,
    list_formats,
    list_formats_cmd,
    max_heights,
)
from ..playlist import settings_of
from ..utils import format_duration
from .download_view import render_error_hints
from .format_info import audio_mb_per_min, file_size
from .i18n import get_t
from .playlist_labels import settings_label

_LOOKUP = "_lookup"


def result_settings(kind: str, cfg: DownloadConfig) -> tuple:
    """Settings that change what Information ("info") or Formats ("formats") returns."""
    cookies = (cfg.use_cookies, cfg.cookies_browser if cfg.use_cookies else "")
    return (cfg.no_playlist, *cookies) if kind == "info" else cookies


def start_lookup(kind: str, urls: list[str], cfg: DownloadConfig) -> None:
    """Start Information ("info") or Formats ("formats") for *urls* in the background."""
    lookup = {"kind": kind, "urls": urls, "cfg": cfg, "items": {}}

    def work() -> None:
        fetch = fetch_video_info if kind == "info" else list_formats
        for url in urls:
            try:
                lookup["items"][url] = fetch(url, cfg)
            except Exception as exc:  # keep the other URLs going; shown as an error
                lookup["items"][url] = (None, str(exc)) if kind == "info" else (1, str(exc))

    lookup["thread"] = threading.Thread(target=work, name="ytdlp-lookup", daemon=True)
    lookup["thread"].start()
    st.session_state[_LOOKUP] = lookup


def clear_lookup() -> None:
    st.session_state.pop(_LOOKUP, None)


def render_lookup(cfg: DownloadConfig) -> None:
    """Show the last lookup, waiting for the URLs still being fetched. *cfg* is the current Download page config."""
    lookup = st.session_state.get(_LOOKUP)
    if not lookup:
        return
    t = get_t()
    kind, items = lookup["kind"], lookup["items"]
    if result_settings(kind, lookup["cfg"]) != result_settings(kind, cfg):
        st.info(t["lookup_outdated"])
    for url in lookup["urls"]:
        st.subheader(f"{'ℹ️' if kind == 'info' else '📋'} {url[:90]}")
        if url not in items:
            with st.spinner(t["spinner_info"]):
                while url not in items and lookup["thread"].is_alive():
                    time.sleep(0.1)
        if url in items:
            if kind == "info":
                render_info(url, lookup["cfg"], items[url], current=cfg)
            else:
                render_formats(url, lookup["cfg"], items[url])


def render_info(url: str, cfg: DownloadConfig, data: tuple[dict | None, str], current: DownloadConfig | None = None) -> None:
    """
    Display the metadata of *url*: video card, or playlist card.

    Args:
        url: The media URL.
        cfg: Configuration the lookup was made with.
        data: ``(info, error)`` from :func:`src.downloader.fetch_video_info`.
        current: Configuration of the Download page now (estimated size), *cfg* by default.
    """
    t = get_t()
    info, error = data

    if not info:
        st.error(t["info_error"])
        if error:
            st.code(error, language="text")
            kinds = {k for k in map(classify_error, error.splitlines()) if k}
            render_error_hints(kinds, cfg.use_cookies, cfg.cookies_browser, t)
        return

    if info.get("_type") == "playlist":
        _render_playlist(info, cfg, t)
        return
    if info.get("playlist_unreadable"):
        hint = t["info_playlist_unreadable"]
        if not cfg.use_cookies:
            hint += " " + t["info_playlist_unreadable_cookies"]
        st.warning(hint)

    col_thumb, col_meta = st.columns([2, 3])

    with col_thumb:
        thumb = info.get("thumbnail")
        if thumb:
            st.image(thumb, width="stretch")

    with col_meta:
        st.markdown(f"**{t['info_title']} :** {info.get('title', 'N/A')}")
        st.markdown(
            f"**{t['info_uploader']} :** {info.get('uploader', info.get('channel', 'N/A'))}"
        )

        duration = info.get("duration")
        if duration:
            st.markdown(f"**{t['info_duration']} :** {format_duration(int(duration))}")

        views = info.get("view_count")
        if views:
            st.markdown(f"**{t['info_views']} :** {views:,}")

        likes = info.get("like_count")
        if likes:
            st.markdown(f"**{t['info_likes']} :** {likes:,}")

        upload = info.get("upload_date", "")
        if upload and len(upload) == 8:
            st.markdown(
                f"**{t['info_upload_date']} :**"
                f" {upload[:4]}-{upload[4:6]}-{upload[6:]}"
            )

        st.markdown(f"**{t['info_site']} :** {info.get('extractor_key', 'N/A')}")
        st.markdown(f"**{t['info_id']} :** `{info.get('id', 'N/A')}`")

        heights = max_heights(info.get("formats") or [])
        if heights["mkv"]:
            st.markdown(f"**{t['info_max_quality']} :** " + " · ".join(
                f"{container} {f'{height}p' if height else '—'}" for container, height in heights.items()
            ))
        size = _size_line(info, current or cfg, t)
        if size:
            st.markdown(size)

        webpage = info.get("webpage_url", url)
        st.markdown(f"**{t['info_link']} :** [{webpage[:60]}]({webpage})")

    desc = (info.get("description") or "").strip()
    if desc:
        with st.expander(t["info_description"]):
            st.text(desc[:3000] + ("…" if len(desc) > 3000 else ""))

    formats = info.get("formats", [])
    if formats:
        with st.expander(t["info_formats"].format(n=len(formats))):
            rows = []
            for f in formats:
                rows.append(
                    {
                        "ID":              f.get("format_id", ""),
                        "Extension":       f.get("ext", ""),
                        t["fmt_col_res"]:  f.get("resolution", f.get("format_note", "")),
                        "VCodec":          (f.get("vcodec") or "—").split(".")[0],
                        "ACodec":          (f.get("acodec") or "—").split(".")[0],
                        t["fmt_col_size"]: (
                            round(f["filesize"] / 1_048_576, 1)
                            if f.get("filesize")
                            else None
                        ),
                    }
                )
            st.dataframe(rows, width="stretch")


def _size_line(info: dict, cfg: DownloadConfig, t: dict) -> str:
    """Estimated size of the download with the current format: per container for a video, or the audio file."""
    if cfg.is_audio:
        fmt, quality = settings_of(cfg)
        sizes, duration = audio_mb_per_min(fmt, quality), info.get("duration")
        if not sizes or not duration:
            return ""
        low, high = (file_size(mb * duration / 60 * 1_000_000, t) for mb in sizes)
        label = t["info_size_estimate"].format(settings=settings_label(fmt, quality, t))
        return f"**{label} :** ≈ {low if low == high else f'{low}–{high}'}"
    max_height = int(cfg.quality[:-1]) if cfg.quality.endswith("p") else None
    estimates = {c: estimate_size(info.get("formats") or [], c, max_height) for c in VIDEO_CONTAINERS}
    if not any(estimates.values()):
        return ""
    parts = [
        f"{c} {est[0]}p ≈ {file_size(est[1], t)}" if est else f"{c} —" for c, est in estimates.items()
    ]
    label = t["info_size_estimate"].format(settings=t[f"quality_{cfg.quality}"])
    return f"**{label} :** " + " · ".join(parts)


def _render_playlist(info: dict, cfg: DownloadConfig, t: dict) -> None:
    """Playlist card: summary, then the list of its items (flat metadata, no per-video request)."""
    entries = [e for e in info.get("entries") or [] if isinstance(e, dict)]
    count = info.get("playlist_count") or len(entries)
    st.markdown(f"#### {t['info_playlist_badge'].format(n=count)}")
    st.caption(t["info_playlist_no_playlist_hint"] if cfg.no_playlist else t["info_playlist_download_hint"])

    col_thumb, col_meta = st.columns([2, 3])
    with col_thumb:
        thumbs = info.get("thumbnails") or next((e.get("thumbnails") for e in entries if e.get("thumbnails")), None)
        if thumbs and thumbs[-1].get("url"):
            st.image(thumbs[-1]["url"], width="stretch")

    with col_meta:
        st.markdown(f"**{t['info_title']} :** {info.get('title') or 'N/A'}")
        uploader = info.get("uploader") or info.get("channel")
        if uploader:
            st.markdown(f"**{t['info_uploader']} :** {uploader}")
        durations = [e.get("duration") for e in entries]
        if entries and all(durations):
            st.markdown(f"**{t['info_total_duration']} :** {format_duration(int(sum(durations)))}")
        st.markdown(f"**{t['info_site']} :** {info.get('extractor_key', 'N/A')}")
        st.markdown(f"**{t['info_id']} :** `{info.get('id', 'N/A')}`")
        webpage = info.get("webpage_url")
        if webpage:
            st.markdown(f"**{t['info_link']} :** [{webpage[:60]}]({webpage})")

    desc = (info.get("description") or "").strip()
    if desc:
        with st.expander(t["info_description"]):
            st.text(desc[:3000] + ("…" if len(desc) > 3000 else ""))

    if entries:
        with st.expander(t["info_playlist_entries"].format(n=len(entries))):
            rows = [
                {
                    "#": index,
                    t["info_title"]: e.get("title") or e.get("url") or e.get("id", ""),
                    t["info_duration"]: format_duration(int(e["duration"])) if e.get("duration") else "",
                    t["info_link"]: e.get("url") or "",
                }
                for index, e in enumerate(entries, start=1)
            ]
            st.dataframe(
                rows, width="stretch", hide_index=True,
                column_config={t["info_link"]: st.column_config.LinkColumn()},
            )


def render_formats(url: str, cfg: DownloadConfig, data: tuple[int, str]) -> None:
    """
    Display the raw ``yt-dlp --list-formats`` output of *url*.

    Args:
        url: The media URL.
        cfg: Configuration the lookup was made with.
        data: ``(returncode, output)`` from :func:`src.downloader.list_formats`.
    """
    t = get_t()
    returncode, output = data
    with st.expander(t["expander_cmd"], expanded=False):
        st.code(" ".join(list_formats_cmd(url, cfg)), language="bash")
    if output:
        st.code(output, language="text")
    if returncode != 0:
        st.error(t["info_formats_error"].format(code=returncode))

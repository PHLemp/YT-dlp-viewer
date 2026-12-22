"""Info view: media info card and format listing for a single URL."""

import streamlit as st

from ..config import DownloadConfig
from ..downloader import classify_error, fetch_video_info, list_formats_cmd
from . import stream_process
from ..utils import format_duration
from .download_view import render_error_hints
from .i18n import get_t


def render_info(url: str, cfg: DownloadConfig) -> None:
    """
    Fetch and display video metadata (thumbnail, title, stats, formats…)
    for a single *url*.

    Args:
        url: The media URL to inspect.
        cfg: Configuration produced by :func:`src.ui.sidebar.render_sidebar`.
    """
    t = get_t()
    st.subheader(f"ℹ️ {url[:90]}")
    out_ph = st.empty()

    with st.spinner(t["spinner_info"]):
        info, error = fetch_video_info(url, cfg)

    if not info:
        with out_ph.container():
            st.error(t["info_error"])
            if error:
                st.code(error, language="text")
                kinds = {k for k in map(classify_error, error.splitlines()) if k}
                render_error_hints(kinds, cfg.use_cookies, cfg.cookies_browser, t)
        return

    out_ph.empty()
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


def render_formats(url: str, cfg: DownloadConfig) -> None:
    """
    Run ``yt-dlp --list-formats`` and stream the raw output for *url*.

    Args:
        url: The media URL.
        cfg: Configuration produced by :func:`src.ui.sidebar.render_sidebar`.
    """
    t = get_t()
    st.subheader(f"📋 {url[:90]}")
    out_ph = st.empty()

    cmd = list_formats_cmd(url, cfg)

    with st.expander(t["expander_cmd"], expanded=False):
        st.code(" ".join(cmd), language="bash")

    returncode, _ = stream_process(cmd, out_ph)
    if returncode != 0:
        st.error(t["info_formats_error"].format(code=returncode))

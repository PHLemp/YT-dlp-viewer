"""Download page: URL input, action buttons, Information / Formats results, queue and history."""

import streamlit as st

from .actions import start_downloads
from .download_view import render_jobs
from .format_panel import render_format_panel
from .history_view import render_history
from .i18n import get_t
from .info_view import clear_lookup, render_lookup, start_lookup
from .navigation import load_playlist_url

_URLS = "url_input"
_CLEAR_URLS = "_clear_urls"


def render_download_page() -> None:
    t = get_t()
    st.title("🎬 YT-DLP GUI")
    st.caption(t["app_caption"])

    # A widget value can only be changed before the widget is created in the run
    if st.session_state.pop(_CLEAR_URLS, False):
        st.session_state[_URLS] = ""

    url_input = st.text_area(
        t["url_input_label"],
        placeholder=t["url_input_placeholder"],
        height=110,
        key=_URLS,
    )
    cfg = render_format_panel(t)

    col_dl, col_custom, col_info, col_fmt, col_clr = st.columns([3, 2, 2, 2, 1])
    with col_dl:
        btn_download = st.button(t["btn_download"], type="primary", width="stretch")
    with col_custom:
        btn_customise = st.button(t["btn_customise"], width="stretch", help=t["btn_customise_help"])
    with col_info:
        btn_info = st.button(t["btn_info"], width="stretch")
    with col_fmt:
        btn_formats = st.button(t["btn_formats"], width="stretch")
    with col_clr:
        btn_clear = st.button("🗑️", width="stretch", help=t["btn_clear_help"])

    st.divider()

    if btn_clear:
        st.session_state[_CLEAR_URLS] = True
        clear_lookup()
        st.rerun()

    if btn_download or btn_info or btn_formats or btn_customise:
        urls = [u.strip() for u in url_input.strip().splitlines() if u.strip()]

        if not urls:
            st.warning(t["warn_no_url"])
        elif btn_download:
            # Downloads run in background threads: the page stays responsive
            start_downloads(urls, cfg, t)
            st.session_state[_CLEAR_URLS] = True
            st.rerun()
        elif btn_customise:
            load_playlist_url(urls[0])
        else:
            start_lookup("info" if btn_info else "formats", urls, cfg)

    # Last Information / Formats results, kept until 🗑️ or the next click
    render_lookup(cfg)

    render_jobs(cfg)
    render_history(cfg)

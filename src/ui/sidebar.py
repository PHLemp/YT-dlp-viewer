"""Sidebar UI: settings shared by every page, and the yt-dlp / FFmpeg section.

The format settings (mode, format, quality, embedding…) are on the Download
page (src/ui/format_panel.py): the playlist manager uses each playlist's own.
Every setting is persisted to ``settings.json`` and restored on the next visit.
"""

import os
import shutil

import streamlit as st

from ..config import DownloadConfig
from ..constants import COOKIE_BROWSERS, FORMAT_FALLBACKS
from ..ytdlp_binary import available_js_runtimes, update_ytdlp, ytdlp_exists
from .i18n import LANGUAGES, get_t
from .prefs import DEFAULTS, bound_widget, build_config
from .state import (
    claim_ytdlp_auto_install,
    current_ytdlp_version,
    get_manager,
    invalidate_ytdlp_version,
)


def _render_ytdlp_section(t: dict) -> None:
    st.subheader(t["section_ytdlp"])
    # First launch after a fresh clone: the binary is not in the repository
    if not ytdlp_exists() and claim_ytdlp_auto_install():
        with st.spinner(t["ytdlp_auto_installing"]):
            st.session_state["ytdlp_update_result"] = update_ytdlp()
        invalidate_ytdlp_version()
    version = current_ytdlp_version()
    if version:
        st.success(t["ytdlp_version"].format(version=version))
    else:
        st.error(t["ytdlp_missing"])

    busy = get_manager().has_active()
    label = t["ytdlp_update_btn"] if ytdlp_exists() else t["ytdlp_install_btn"]
    if st.button(label, disabled=busy, help=t["ytdlp_update_busy"] if busy else None, width="stretch"):
        with st.spinner(t["ytdlp_updating"]):
            st.session_state["ytdlp_update_result"] = update_ytdlp()
        invalidate_ytdlp_version()
        st.rerun()

    result = st.session_state.get("ytdlp_update_result")
    if result:
        ok, output = result
        (st.success if ok else st.error)(t["ytdlp_update_ok"] if ok else t["ytdlp_update_fail"])
        if output:
            st.code(output, language="text")

    if shutil.which("ffmpeg"):
        st.caption(t["ffmpeg_ok"])
    else:
        st.warning(t["ffmpeg_missing"])


def render_sidebar() -> DownloadConfig:
    """
    Render the shared settings and return the configuration of the saved
    preferences (the Download page overrides it with its format panel).
    """
    with st.sidebar:
        # Language first so that t[] is correct for the rest of the page
        lang_names = {code: name for name, code in LANGUAGES.items()}
        lang = bound_widget(
            st.selectbox, "lang", "🌐 Language / Langue",
            list(lang_names), format_func=lang_names.get,
        )
        st.session_state["lang"] = lang
        t = get_t()

        st.header(t["sidebar_header"])
        bound_widget(
            st.text_input, "output_dir", t["output_dir_label"],
            placeholder=DEFAULTS["output_dir"], help=t["output_dir_help"],
        )
        bound_widget(st.checkbox, "fast_download", t["fast_download_label"], help=t["fast_download_help"])
        bound_widget(
            st.selectbox, "format_fallback", t["format_fallback_label"], FORMAT_FALLBACKS,
            format_func=lambda k: t[f"format_fallback_{k}"], help=t["format_fallback_help"],
        )

        st.divider()
        st.subheader(t["section_advanced"])
        bound_widget(
            st.text_input, "rate_limit", t["rate_limit_label"],
            placeholder=t["rate_limit_placeholder"], help=t["rate_limit_help"],
        )
        if bound_widget(st.checkbox, "use_cookies", t["use_cookies_label"], help=t["use_cookies_help"]):
            bound_widget(
                st.selectbox, "cookies_browser", t["cookies_browser_label"], COOKIE_BROWSERS,
                format_func=str.capitalize, help=t["cookies_browser_help"],
            )
            if not available_js_runtimes():
                st.warning(t["js_runtime_missing"])

        st.divider()
        _render_ytdlp_section(t)

        st.divider()
        with st.expander(t["debug_expander"]):
            st.caption(t["debug_pid"].format(pid=os.getpid()))
            if st.button(t["stop_btn"], type="secondary"):
                st.warning(t["stopping"])
                os._exit(0)  # sys.exit() is intercepted by Streamlit; os._exit() bypasses it

    return build_config()

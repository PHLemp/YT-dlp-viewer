"""Sidebar UI: renders all configuration controls and returns a DownloadConfig.

Every setting is persisted to ``settings.json`` and restored on the next visit.
"""

import os
import shutil
from dataclasses import fields

import streamlit as st

from ..config import DownloadConfig
from ..constants import (
    AUDIO_FORMATS,
    AUDIO_QUALITIES,
    COOKIE_BROWSERS,
    QUALITY_OPTIONS,
    VIDEO_CONTAINERS,
)
from ..settings import load_settings, save_settings
from ..ytdlp_binary import available_js_runtimes, update_ytdlp, ytdlp_exists
from .i18n import DEFAULT_LANG, LANGUAGES, get_t
from .state import (
    claim_ytdlp_auto_install,
    current_ytdlp_version,
    get_manager,
    invalidate_ytdlp_version,
)

_PREFS = "prefs"
_PREFS_SAVED = "prefs_saved"

# Persisted preference name -> default value (types are enforced on load)
_DEFAULTS: dict = {
    "lang": DEFAULT_LANG,
    **{f.name: f.default for f in fields(DownloadConfig) if f.name not in ("audio_quality", "output_tpl")},
    "audio_quality": "vbr0",  # key into AUDIO_QUALITIES
}


def _prefs() -> dict:
    if _PREFS not in st.session_state:
        saved = load_settings()
        prefs = {
            name: saved[name] if isinstance(saved.get(name), type(default)) else default
            for name, default in _DEFAULTS.items()
        }
        st.session_state[_PREFS] = prefs
        st.session_state[_PREFS_SAVED] = dict(prefs)
    return st.session_state[_PREFS]


def _widget(widget, name: str, label: str, options: list | None = None, **kwargs):
    """
    Render *widget* bound to the persisted preference *name*.

    Streamlit drops the state of widgets that are not rendered (e.g. audio
    options in video mode), so the value is seeded from ``prefs`` every time
    the widget key is missing and copied back to ``prefs`` afterwards.
    """
    prefs = _prefs()
    key = f"w_{name}"
    if key not in st.session_state:
        value = prefs[name]
        if options is not None and value not in options:
            value = _DEFAULTS[name]
        st.session_state[key] = value
    if options is not None:
        value = widget(label, options, key=key, **kwargs)
    else:
        value = widget(label, key=key, **kwargs)
    prefs[name] = value
    return value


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
    """Render the full sidebar configuration panel and return the resulting config."""
    with st.sidebar:
        # Language first so that t[] is correct for the rest of the page
        lang_names = {code: name for name, code in LANGUAGES.items()}
        lang = _widget(
            st.selectbox, "lang", "🌐 Language / Langue",
            list(lang_names), format_func=lang_names.get,
        )
        st.session_state["lang"] = lang
        t = get_t()

        st.header(t["sidebar_header"])
        output_dir = _widget(
            st.text_input, "output_dir", t["output_dir_label"],
            placeholder=_DEFAULTS["output_dir"], help=t["output_dir_help"],
        )

        st.divider()
        st.subheader(t["section_format"])
        mode = _widget(
            st.radio, "mode", t["dl_mode_label"], ["video", "audio"],
            format_func=lambda m: t[f"mode_{m}"], horizontal=True,
        )
        prefs = _prefs()

        if mode == "audio":
            _widget(st.selectbox, "audio_format", t["audio_format_label"], AUDIO_FORMATS)
            _widget(
                st.selectbox, "audio_quality", t["audio_quality_label"], list(AUDIO_QUALITIES),
                format_func=lambda k: t[f"aq_{k}"], help=t["audio_quality_help"],
            )
            _widget(st.checkbox, "audio_normalize", t["normalize_label"], help=t["normalize_help"])
        else:
            _widget(
                st.selectbox, "quality", t["video_quality_label"], list(QUALITY_OPTIONS),
                format_func=lambda k: t[f"quality_{k}"],
            )
            _widget(st.selectbox, "video_container", t["video_container_label"], VIDEO_CONTAINERS)

        st.divider()
        st.subheader(t["section_options"])
        _widget(st.checkbox, "embed_metadata", t["embed_metadata_label"], help=t["embed_metadata_help"])
        _widget(st.checkbox, "embed_thumbnail", t["embed_thumbnail_label"])

        if mode == "video":
            with st.expander(t["subs_expander"]):
                _widget(st.checkbox, "write_subs", t["write_subs_label"])
                _widget(st.checkbox, "embed_subs", t["embed_subs_label"], help=t["embed_subs_help"])
                _widget(st.text_input, "sub_langs", t["sub_langs_label"], help=t["sub_langs_help"])

        no_playlist = _widget(st.checkbox, "no_playlist", t["no_playlist_label"], help=t["no_playlist_help"])
        _widget(
            st.checkbox, "fast_download", t["fast_download_label"],
            help=t["fast_download_help"], disabled=no_playlist,
        )

        st.divider()
        st.subheader(t["section_advanced"])
        _widget(
            st.text_input, "rate_limit", t["rate_limit_label"],
            placeholder=t["rate_limit_placeholder"], help=t["rate_limit_help"],
        )
        if _widget(st.checkbox, "use_cookies", t["use_cookies_label"], help=t["use_cookies_help"]):
            _widget(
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

    if prefs != st.session_state[_PREFS_SAVED]:
        save_settings(prefs)
        st.session_state[_PREFS_SAVED] = dict(prefs)

    return DownloadConfig(
        output_dir=output_dir.strip() or _DEFAULTS["output_dir"],
        mode=mode,
        audio_format=prefs["audio_format"],
        audio_quality=AUDIO_QUALITIES.get(prefs["audio_quality"], "0"),
        audio_normalize=prefs["audio_normalize"],
        quality=prefs["quality"],
        video_container=prefs["video_container"],
        embed_metadata=prefs["embed_metadata"],
        embed_thumbnail=prefs["embed_thumbnail"],
        write_subs=prefs["write_subs"],
        embed_subs=prefs["embed_subs"],
        sub_langs=prefs["sub_langs"],
        no_playlist=prefs["no_playlist"],
        rate_limit=prefs["rate_limit"],
        use_cookies=prefs["use_cookies"],
        cookies_browser=prefs["cookies_browser"],
        fast_download=prefs["fast_download"],
    )

"""User preferences: widgets bound to ``settings.json`` and the resulting DownloadConfig.

The widgets live in two places: the sidebar (settings shared by every page) and
the format panel of the Download page. Both use :func:`bound_widget`, so every
value is restored on the next visit and saved as soon as it changes.
"""

from dataclasses import fields

import streamlit as st

from ..config import DownloadConfig
from ..constants import AUDIO_QUALITIES, FORMAT_ALIASES
from ..settings import load_settings, save_settings
from .i18n import DEFAULT_LANG

_PREFS = "prefs"
_PREFS_SAVED = "prefs_saved"

# Persisted preference name -> default value (types are enforced on load)
DEFAULTS: dict = {
    "lang": DEFAULT_LANG,
    **{f.name: f.default for f in fields(DownloadConfig) if f.name not in ("audio_quality", "output_tpl")},
    "audio_quality": "vbr0",  # key into AUDIO_QUALITIES
}

# Audio formats no longer offered: the saved preference moves to the closest one
_RENAMED_AUDIO_FORMATS = {**FORMAT_ALIASES, "vorbis": "opus"}


def prefs() -> dict:
    if _PREFS not in st.session_state:
        saved = load_settings()
        values = {
            name: saved[name] if isinstance(saved.get(name), type(default)) else default
            for name, default in DEFAULTS.items()
        }
        values["audio_format"] = _RENAMED_AUDIO_FORMATS.get(values["audio_format"], values["audio_format"])
        st.session_state[_PREFS] = values
        st.session_state[_PREFS_SAVED] = dict(values)
    return st.session_state[_PREFS]


def widget_key(name: str) -> str:
    return f"w_{name}"


def current(name: str):
    """Value of preference *name*, including a change made in this run before its widget is drawn."""
    return st.session_state.get(widget_key(name), prefs()[name])


def bound_widget(widget, name: str, label: str, options: list | None = None, **kwargs):
    """
    Render *widget* bound to the persisted preference *name*.

    Streamlit drops the state of widgets that are not rendered (e.g. audio
    options in video mode, or the format panel on another page), so the value
    is seeded from ``prefs`` every time the widget key is missing and copied
    back to ``prefs`` afterwards.
    """
    values = prefs()
    key = widget_key(name)
    if key not in st.session_state:
        value = values[name]
        if options is not None and value not in options:
            value = DEFAULTS[name]
        st.session_state[key] = value
    if options is not None:
        value = widget(label, options, key=key, **kwargs)
    else:
        value = widget(label, key=key, **kwargs)
    values[name] = value
    if values != st.session_state[_PREFS_SAVED]:
        save_settings(values)
        st.session_state[_PREFS_SAVED] = dict(values)
    return value


def build_config() -> DownloadConfig:
    """DownloadConfig of the current preferences."""
    values = prefs()
    return DownloadConfig(
        output_dir=values["output_dir"].strip() or DEFAULTS["output_dir"],
        mode=values["mode"],
        audio_format=values["audio_format"],
        audio_quality=AUDIO_QUALITIES.get(values["audio_quality"], "0"),
        audio_normalize=values["audio_normalize"],
        quality=values["quality"],
        video_container=values["video_container"],
        embed_metadata=values["embed_metadata"],
        embed_thumbnail=values["embed_thumbnail"],
        write_subs=values["write_subs"],
        embed_subs=values["embed_subs"],
        sub_langs=values["sub_langs"],
        no_playlist=values["no_playlist"],
        rate_limit=values["rate_limit"],
        use_cookies=values["use_cookies"],
        cookies_browser=values["cookies_browser"],
        fast_download=values["fast_download"],
        format_fallback=values["format_fallback"],
    )

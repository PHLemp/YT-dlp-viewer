"""Format panel of the Download page: mode, format, quality and embedding options.

These settings only apply to downloads started from the Download page: a
playlist opened in the playlist manager uses its own defaults.
"""

import streamlit as st

from ..config import DownloadConfig
from ..constants import (
    AUDIO_FORMAT_EXT,
    AUDIO_FORMATS,
    AUDIO_QUALITIES,
    QUALITY_OPTIONS,
    THUMBNAIL_EXTS,
    VIDEO_CONTAINERS,
)
from .format_info import format_caption, formats_help, quality_applies, quality_help
from .playlist_labels import settings_label
from .prefs import bound_widget, build_config, current


def _summary(t: dict) -> str:
    if current("mode") == "audio":
        return settings_label(current("audio_format"), current("audio_quality"), t)
    return settings_label(current("video_container"), current("quality"), t)


def render_format_panel(t: dict) -> DownloadConfig:
    """Render the panel (collapsed, its title sums up the format) and return the full configuration."""
    with st.expander(t["section_format"].format(settings=_summary(t)), key="dl_format"):
        col_mode, col_fmt, col_quality, col_extra = st.columns([2, 2, 3, 2], vertical_alignment="bottom")
        with col_mode:
            mode = bound_widget(
                st.radio, "mode", t["dl_mode_label"], ["video", "audio"],
                format_func=lambda m: t[f"mode_{m}"],
            )
        if mode == "audio":
            with col_fmt:
                fmt = bound_widget(st.selectbox, "audio_format", t["audio_format_label"], AUDIO_FORMATS,
                                   help=formats_help(t, AUDIO_FORMATS, current("audio_quality")))
            with col_quality:
                quality = bound_widget(
                    st.selectbox, "audio_quality", t["audio_quality_label"], list(AUDIO_QUALITIES),
                    format_func=lambda k: t[f"aq_{k}"], help=quality_help(fmt, t), disabled=not quality_applies(fmt),
                )
            with col_extra:
                bound_widget(st.checkbox, "audio_normalize", t["normalize_label"], help=t["normalize_help"])
        else:
            with col_fmt:
                fmt = bound_widget(st.selectbox, "video_container", t["video_container_label"], VIDEO_CONTAINERS,
                                   help=formats_help(t, VIDEO_CONTAINERS))
            with col_quality:
                quality = bound_widget(
                    st.selectbox, "quality", t["video_quality_label"], list(QUALITY_OPTIONS),
                    format_func=lambda k: t[f"quality_{k}"],
                )
        st.caption(format_caption(fmt, quality, t))

        st.caption(t["section_options"])
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            bound_widget(st.checkbox, "embed_metadata", t["embed_metadata_label"], help=t["embed_metadata_help"])
            ext = AUDIO_FORMAT_EXT.get(current("audio_format"), current("audio_format")) if mode == "audio" \
                else current("video_container")
            if ext in THUMBNAIL_EXTS:
                bound_widget(st.checkbox, "embed_thumbnail", t["embed_thumbnail_label"])
            else:  # the preference is kept for the formats that support it
                st.checkbox(t["embed_thumbnail_label"], value=False, disabled=True, key="w_embed_thumbnail_na",
                            help=t["thumbnail_unsupported_help"])
        with col_b:
            bound_widget(st.checkbox, "no_playlist", t["no_playlist_label"], help=t["no_playlist_help"])
        if mode == "video":
            with col_c:
                st.caption(t["subs_expander"])
                bound_widget(st.checkbox, "write_subs", t["write_subs_label"])
                bound_widget(st.checkbox, "embed_subs", t["embed_subs_label"], help=t["embed_subs_help"])
                bound_widget(st.text_input, "sub_langs", t["sub_langs_label"], help=t["sub_langs_help"])
    return build_config()

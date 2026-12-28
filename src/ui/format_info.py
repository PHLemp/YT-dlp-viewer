"""
Help shown where a format is chosen: a short description of each format, an
estimate of the audio file size, and whether the audio quality applies.
"""

import streamlit as st

from ..constants import AUDIO_QUALITIES, FIXED_QUALITY_FORMATS
from ..playlist import AUDIO, FORMATS, format_kind, quality_options
from .playlist_labels import format_label, quality_label

# Stereo audio, MB per minute: (speech, music). Measured with the FFmpeg settings
# yt-dlp uses (src/downloader.py), from YouTube's Opus audio. CBR is exact.
_SIZE_MB_PER_MIN: dict[str, dict[str, tuple[float, float]]] = {
    "mp3": {"vbr0": (1.2, 1.8), "vbr2": (0.9, 1.3), "vbr5": (0.6, 0.8), "vbr9": (0.35, 0.5)},
    "m4a": {"vbr0": (2.0, 3.1), "vbr2": (2.0, 3.1), "vbr5": (1.8, 2.4), "vbr9": (0.6, 0.7)},
}
_FIXED_SIZE_MB_PER_MIN: dict[str, tuple[float, float]] = {
    "opus": (0.8, 1.0),     # YouTube's audio, copied as is
    "flac": (5.8, 9.2),
    "wav": (11.5, 11.5),    # 48 kHz, 16 bits
}

# How widely a format plays: 4 = everywhere … 1 = limited (shown as stars)
COMPATIBILITY: dict[str, int] = {
    "mp4": 4, "mkv": 3, "webm": 2,
    "mp3": 4, "m4a": 3, "opus": 2, "flac": 2, "wav": 4, "vorbis": 2,
}


def quality_applies(fmt: str) -> bool:
    """False for the audio formats where yt-dlp ignores --audio-quality (see FIXED_QUALITY_FORMATS)."""
    return fmt not in FIXED_QUALITY_FORMATS


def _mb(value: float, t: dict) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".") if value < 0.5 else f"{value:.1f}"
    return text.replace(".", t["decimal_sep"])


def audio_mb_per_min(fmt: str, quality: str) -> tuple[float, float] | None:
    """Estimated size of an audio file in MB per minute (speech, music); ``None`` when unknown."""
    if format_kind(fmt) != AUDIO:
        return None
    if fmt in _FIXED_SIZE_MB_PER_MIN:
        return _FIXED_SIZE_MB_PER_MIN[fmt]
    if quality.startswith("cbr") and quality in AUDIO_QUALITIES and fmt in _SIZE_MB_PER_MIN:
        size = int(AUDIO_QUALITIES[quality].rstrip("K")) * 60 / 8 / 1000
        return size, size
    return _SIZE_MB_PER_MIN.get(fmt, {}).get(quality)


def file_size(size_bytes: float, t: dict) -> str:
    """``281 Mo`` / ``1,2 Go``."""
    mb = size_bytes / 1_000_000
    if mb >= 1000:
        return t["size_gb"].format(size=f"{mb / 1000:.1f}".replace(".", t["decimal_sep"]))
    return t["size_mb"].format(size=f"{mb:.0f}" if mb >= 10 else _mb(max(mb, 0.1), t))


def size_estimate(fmt: str, quality: str, t: dict) -> str:
    """``≈ 1,2–1,8 Mo/min`` for an audio format, ``""`` when unknown (video, old formats)."""
    sizes = audio_mb_per_min(fmt, quality)
    if sizes is None:
        return ""
    low, high = sizes
    if _mb(low, t) == _mb(high, t):
        return t["size_estimate"].format(size=_mb(low, t))
    return t["size_estimate_range"].format(low=_mb(low, t), high=_mb(high, t))


def quality_help(fmt: str, t: dict) -> str:
    """Help of the quality field: why it has no effect, or what VBR / CBR mean."""
    if fmt == "opus":
        return t["quality_opus_help"]
    if not quality_applies(fmt):
        return t["quality_lossless_help"]
    return t["audio_quality_help"] if format_kind(fmt) == AUDIO else None


def formats_help(t: dict, formats: list[str] = FORMATS, quality: str = "") -> str:
    """Tooltip comparing *formats*, one line each: compatibility, use, size of audio files at *quality*."""
    def line(fmt: str) -> str:
        size = size_estimate(fmt, quality, t)
        return f"{format_label(fmt)} — {_stars(fmt)} {t[f'fmt_short_{fmt}']}" + (f" ({size})" if size else "")
    return "  \n".join([t["compat_legend"], *map(line, formats)])


def _stars(fmt: str) -> str:
    level = COMPATIBILITY.get(fmt, 1)
    return "★" * level + "☆" * (4 - level)


def format_caption(fmt: str, quality: str, t: dict) -> str:
    """Compatibility of *fmt* (first line), then quality and use, with the estimated size of an audio file."""
    level = t[f"compat_{COMPATIBILITY.get(fmt, 1)}"]
    size = size_estimate(fmt, quality, t)
    return (f"{_stars(fmt)} **{level}** — {t[f'fmt_compat_{fmt}']}  \n"
            f"{t[f'fmt_info_{fmt}']}" + (f" **{size}**" if size else ""))


def pick_format_quality(
    t: dict, key: str, fmt: str, quality: str, formats: list[str], columns: bool = True,
) -> tuple[str, str]:
    """
    Format and quality selectboxes with their help, and the description of the
    chosen format below. Widget keys: ``{key}_fmt`` and ``{key}_q_{kind}``.
    """
    col_fmt, col_quality = st.columns(2) if columns else (st.container(), st.container())
    fmt = col_fmt.selectbox(
        t["pl_col_format"], formats, index=formats.index(fmt) if fmt in formats else 0,
        format_func=format_label, key=f"{key}_fmt",
        help=formats_help(t, formats, st.session_state.get(f"{key}_q_{AUDIO}", quality)),
    )
    qualities = quality_options(format_kind(fmt))
    quality = col_quality.selectbox(
        t["pl_col_quality"], qualities, index=qualities.index(quality) if quality in qualities else 0,
        format_func=lambda q: quality_label(q, t), key=f"{key}_q_{format_kind(fmt)}",
        disabled=not quality_applies(fmt), help=quality_help(fmt, t),
    )
    st.caption(format_caption(fmt, quality, t))
    return fmt, quality

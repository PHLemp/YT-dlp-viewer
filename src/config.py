"""Typed download configuration shared by the settings UI, the downloader and the job manager."""

from dataclasses import asdict, dataclass, fields
from typing import Literal

from .constants import (
    AUDIO_FORMAT_EXT,
    DEFAULT_COOKIE_BROWSER,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_QUALITY,
    DEFAULT_SUB_LANGS,
    FALLBACK_FAIL,
    FORMAT_ALIASES,
    FORMAT_FALLBACKS,
    THUMBNAIL_EXTS,
)


@dataclass(frozen=True)
class DownloadConfig:
    output_dir: str = DEFAULT_OUTPUT_DIR
    mode: Literal["video", "audio"] = "video"
    audio_format: str = "mp3"
    audio_quality: str = "0"          # yt-dlp --audio-quality value
    audio_normalize: bool = False
    quality: str = DEFAULT_QUALITY    # key into QUALITY_OPTIONS
    video_container: str = "mp4"
    embed_metadata: bool = True
    embed_thumbnail: bool = False
    write_subs: bool = False
    embed_subs: bool = False
    sub_langs: str = DEFAULT_SUB_LANGS
    no_playlist: bool = True
    rate_limit: str = ""
    use_cookies: bool = False         # --cookies-from-browser <cookies_browser>
    cookies_browser: str = DEFAULT_COOKIE_BROWSER
    fast_download: bool = False       # playlists: adaptive fast/calm pacing (src/pacing.py)
    format_fallback: str = FALLBACK_FAIL  # container unable to hold the streams: FORMAT_FALLBACKS
    output_tpl: str = ""              # internal: resolved -o template (set by the job manager)

    @property
    def is_audio(self) -> bool:
        return self.mode == "audio"

    @property
    def final_ext(self) -> str:
        """Extension of the file produced once post-processing is done."""
        if self.is_audio:
            return AUDIO_FORMAT_EXT.get(self.audio_format, self.audio_format)
        return self.video_container

    @property
    def thumbnail_supported(self) -> bool:
        """yt-dlp cannot embed a thumbnail in every format (webm, wav)."""
        return self.final_ext in THUMBNAIL_EXTS

    @property
    def format_label(self) -> str:
        return self.audio_format if self.is_audio else self.video_container

    def to_dict(self) -> dict:
        """User settings, for the history (``output_tpl`` is resolved per job)."""
        data = asdict(self)
        del data["output_tpl"]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "DownloadConfig":
        """Inverse of :meth:`to_dict`; unknown or ill-typed values fall back to the defaults."""
        defaults = cls()
        values = {
            f.name: data[f.name]
            for f in fields(cls)
            if f.name != "output_tpl" and isinstance(data.get(f.name), type(getattr(defaults, f.name)))
        }
        if values.get("mode") not in ("video", "audio"):
            values.pop("mode", None)
        if values.get("format_fallback") not in FORMAT_FALLBACKS:
            values.pop("format_fallback", None)
        if values.get("audio_format") in FORMAT_ALIASES:
            values["audio_format"] = FORMAT_ALIASES[values["audio_format"]]
        return cls(**values)


_COMMON_FIELDS = ("output_dir", "mode", "embed_metadata", "embed_thumbnail", "no_playlist", "rate_limit", "use_cookies")
_AUDIO_FIELDS = ("audio_format", "audio_quality", "audio_normalize")
_VIDEO_FIELDS = ("quality", "video_container", "write_subs", "embed_subs")


def changed_fields(old: DownloadConfig, new: DownloadConfig) -> list[str]:
    """
    Settings that differ between *old* and *new*, ignoring those that have no
    effect in either configuration (e.g. the audio format of two video downloads).
    """
    either = (old, new)
    names = list(_COMMON_FIELDS)
    if any(not c.no_playlist for c in either):
        names.append("fast_download")
    if any(c.use_cookies for c in either):
        names.append("cookies_browser")
    if any(c.is_audio for c in either):
        names += _AUDIO_FIELDS
    if any(not c.is_audio for c in either):
        names += _VIDEO_FIELDS
        if any(c.write_subs or c.embed_subs for c in either):
            names.append("sub_langs")
        if any(not c.is_audio and c.video_container == "webm" for c in either):
            names.append("format_fallback")
    return [name for name in names if getattr(old, name) != getattr(new, name)]

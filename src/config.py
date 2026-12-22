"""Typed download configuration shared by the sidebar, the downloader and the job manager."""

from dataclasses import dataclass
from typing import Literal

from .constants import (
    AUDIO_FORMAT_EXT,
    DEFAULT_COOKIE_BROWSER,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_QUALITY,
    DEFAULT_SUB_LANGS,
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
    def format_label(self) -> str:
        return self.audio_format if self.is_audio else self.video_container

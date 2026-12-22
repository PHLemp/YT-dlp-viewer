"""
src — YT-DLP GUI internal package (no Streamlit imports outside ``src.ui``).

Public re-exports for convenience:

    from src import DownloadConfig, build_download_cmd, ...
"""

from .config import DownloadConfig
from .downloader import (
    DownloadPlan,
    PlaylistProgress,
    ProbeResult,
    build_download_cmd,
    fetch_playlist_info,
    fetch_video_info,
    prepare_download,
    probe_info,
    resolve_output_path,
)
from .history import HistoryStore
from .jobs import DownloadManager, Job
from .settings import load_settings, save_settings
from .utils import format_duration, open_folder, sanitize_dirname
from .ytdlp_binary import get_ytdlp, update_ytdlp, ytdlp_version

__all__ = [
    "DownloadConfig",
    "DownloadPlan",
    "PlaylistProgress",
    "ProbeResult",
    "build_download_cmd",
    "fetch_playlist_info",
    "fetch_video_info",
    "prepare_download",
    "probe_info",
    "resolve_output_path",
    "HistoryStore",
    "DownloadManager",
    "Job",
    "load_settings",
    "save_settings",
    "format_duration",
    "open_folder",
    "sanitize_dirname",
    "get_ytdlp",
    "update_ytdlp",
    "ytdlp_version",
]

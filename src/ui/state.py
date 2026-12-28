"""Process-wide singletons shared by every Streamlit session (local, single-user app)."""

import threading

import streamlit as st

from ..constants import YTDLP_EXE
from ..history import HistoryStore
from ..jobs import DownloadManager
from ..playlist_store import PlaylistStore
from ..playlist_sync import PlaylistSyncer
from ..ytdlp_binary import ytdlp_version


@st.cache_resource
def get_history_store() -> HistoryStore:
    return HistoryStore()


@st.cache_resource
def get_playlist_store() -> PlaylistStore:
    return PlaylistStore()


@st.cache_resource
def get_syncer() -> PlaylistSyncer:
    return PlaylistSyncer(get_playlist_store())


@st.cache_resource
def get_manager() -> DownloadManager:
    return DownloadManager(get_history_store(), playlists=get_playlist_store())


@st.cache_data(show_spinner=False)
def _cached_version(mtime: float, size: int) -> str | None:
    # Parameters must not start with "_": Streamlit excludes those from the cache key.
    return ytdlp_version()


def current_ytdlp_version() -> str | None:
    """yt-dlp version, re-queried only when the binary file changes (update)."""
    try:
        st_ = YTDLP_EXE.stat()
    except OSError:
        return None
    return _cached_version(st_.st_mtime, st_.st_size)


def invalidate_ytdlp_version() -> None:
    _cached_version.clear()


@st.cache_resource
def _auto_install_flag() -> dict:
    return {"lock": threading.Lock(), "claimed": False}


def claim_ytdlp_auto_install() -> bool:
    """True only for the first caller of the process: the missing binary is
    downloaded automatically once, so an offline start does not retry forever."""
    flag = _auto_install_flag()
    with flag["lock"]:
        if flag["claimed"]:
            return False
        flag["claimed"] = True
        return True

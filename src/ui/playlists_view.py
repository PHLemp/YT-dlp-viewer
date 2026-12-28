"""Playlists page: the playlists the app knows, loading an online playlist, importing a folder.

Loading an online playlist fetches its listing in a background thread (the page
stays usable). The playlist can then be created in a new folder or linked to an
existing one: a folder holding another copy, a folder received from someone
else, or an old-format folder (converted on the spot, its files are kept).
"""

import os
import threading

import streamlit as st

from ..config import DownloadConfig
from ..legacy import is_legacy_folder
from ..playlist import (
    DONE,
    FAILED,
    FORMATS,
    MISSING,
    OUTDATED,
    format_kind,
    quality_options,
    settings_of,
    valid_quality,
    with_settings,
)
from ..playlist_store import PlaylistNotFound, folder_key, new_folder
from ..playlist_sync import ERROR_NOT_PLAYLIST, apply_online, fetch_playlist, online_identity, same_playlist
from ..utils import sanitize_dirname
from .i18n import get_t
from .navigation import LOAD_URL, OPEN_FOLDER
from .playlist_detail import mark_synced, render_detail
from .playlist_labels import copy_label, format_label, quality_label, settings_label
from .state import get_history_store, get_playlist_store

_LOAD = "_pl_load"             # online playlist being loaded: {"url", "thread", "result"}
_LOAD_URL = "pl_load_url"
_SCAN = "_pl_scan"             # old-format folders found by the last search
_IMPORT_PATH = "pl_import_path"
_NEW_FORMAT = "pl_new_fmt"
_NEW_QUALITY = "pl_new_q"


def render_playlists_page(cfg: DownloadConfig) -> None:
    folder = st.session_state.get(OPEN_FOLDER)
    if folder:
        if get_playlist_store().exists(folder):
            render_detail(folder, cfg)
            return
        st.session_state.pop(OPEN_FOLDER, None)
    _render_list(cfg, get_t())


def _open(folder: str) -> None:
    st.session_state[OPEN_FOLDER] = folder
    st.session_state.pop(_LOAD, None)
    st.rerun()


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def _render_list(cfg: DownloadConfig, t: dict) -> None:
    st.title(t["pl_title"])
    st.caption(t["pl_caption"])

    pending_url = st.session_state.pop(LOAD_URL, None)
    if pending_url:
        st.session_state[_LOAD_URL] = pending_url
        _start_load(pending_url, cfg)

    with st.container(border=True):
        st.subheader(t["pl_load_header"])
        col_url, col_btn = st.columns([5, 1], vertical_alignment="bottom")
        url = col_url.text_input(
            t["pl_load_url_label"], key=_LOAD_URL, placeholder="https://www.youtube.com/playlist?list=…",
        )
        if col_btn.button(t["pl_load_btn"], type="primary", width="stretch", key="pl_load_btn"):
            if url.strip():
                _start_load(url.strip(), cfg)
            else:
                st.warning(t["warn_no_url"])
        _render_load(cfg, t)

    _render_known(t)

    with st.expander(t["pl_import_header"], key="pl_import"):
        _render_import(cfg, t)


def _render_known(t: dict) -> None:
    store = get_playlist_store()
    known = store.known()
    st.subheader(t["pl_known_header"])
    if not known:
        st.caption(t["pl_known_empty"])
        return
    for entry in known:
        path = entry["path"]
        try:
            name, counts, total, settings, last_sync = store.read(path, lambda pl: (
                pl.name, pl.counts(), len(pl.items), (pl.default_format, pl.default_quality), pl.last_sync,
            ))
        except PlaylistNotFound:
            continue
        with st.container(border=True, key=f"plcard_{folder_key(path)}"):
            col_main, col_open, col_forget = st.columns([6, 1, 1], vertical_alignment="center")
            with col_main:
                st.markdown(f"**📃 {name}**  \n{settings_label(*settings, t)}")
                st.caption(t["pl_card_counts"].format(
                    done=counts[DONE] + counts[OUTDATED], total=total,
                    missing=counts[MISSING], failed=counts[FAILED],
                    sync=last_sync or t["pl_never"],
                ) + f"  \n`{path}`")
            if col_open.button(t["pl_open_btn"], key=f"plopen_{folder_key(path)}", width="stretch", type="primary"):
                _open(path)
            if col_forget.button(t["pl_forget_btn"], key=f"plforget_{folder_key(path)}", width="stretch",
                                 help=t["pl_forget_help"]):
                store.forget(path)
                st.rerun()


# ---------------------------------------------------------------------------
# Loading an online playlist
# ---------------------------------------------------------------------------

def _start_load(url: str, cfg: DownloadConfig) -> None:
    load = {"url": url, "result": None}
    # The format picker of the previous load is pre-filled again from the current preferences
    for key in [k for k in st.session_state if k == _NEW_FORMAT or str(k).startswith(_NEW_QUALITY)]:
        del st.session_state[key]

    def work() -> None:
        try:
            load["result"] = fetch_playlist(url, cfg)
        except Exception as exc:  # shown in the page
            load["result"] = (None, str(exc))

    load["thread"] = threading.Thread(target=work, name="playlist-load", daemon=True)
    load["thread"].start()
    st.session_state[_LOAD] = load


@st.fragment(run_every=1.0)
def _wait_load(t: dict) -> None:
    load = st.session_state.get(_LOAD)
    if load is None or load["result"] is not None:
        st.rerun()
    st.info(t["pl_loading"].format(url=load["url"]))


def _render_load(cfg: DownloadConfig, t: dict) -> None:
    load = st.session_state.get(_LOAD)
    if load is None:
        return
    if load["result"] is None:
        _wait_load(t)
        return
    info, error = load["result"]
    if info is None:
        st.error(t["pl_not_playlist"] if error == ERROR_NOT_PLAYLIST else t["pl_load_error"])
        if error and error != ERROR_NOT_PLAYLIST:
            st.code(error, language="text")
        return

    store = get_playlist_store()
    title = info.get("title") or "Playlist"
    count = info.get("playlist_count") or len(info.get("entries") or [])
    st.markdown(f"#### 📃 {title}")
    st.caption(t["pl_loaded_count"].format(n=count))

    copies = store.find_copies(*online_identity(info), roots=[cfg.output_dir])
    if copies:
        st.markdown(t["pl_existing_copies"])
        for folder in copies:
            col_label, col_btn = st.columns([6, 1], vertical_alignment="center")
            col_label.caption(copy_label(folder, t))
            if col_btn.button(t["pl_open_btn"], key=f"plcopy_{folder_key(folder)}", width="stretch"):
                _open(folder)

    new_path = str(new_folder(cfg.output_dir, title))
    mode = st.radio(
        t["pl_dest_label"], ["new", "existing"], key="pl_dest_mode", horizontal=True,
        format_func=lambda m: t["pl_dest_new"] if m == "new" else t["pl_dest_existing"],
    )
    folder = None
    if mode == "new":
        st.caption(t["pl_dest_new_path"].format(path=new_path))
    else:
        suggestions = _suggestions(load["url"], title, cfg, set(map(folder_key, copies)))
        folder = st.selectbox(
            t["pl_dest_folder_label"], suggestions, index=0 if suggestions else None, key="pl_dest_folder",
            accept_new_options=True, placeholder=t["pl_dest_folder_placeholder"], help=t["pl_dest_folder_help"],
        )
        if folder and is_legacy_folder(folder):
            st.info(t["pl_dest_legacy"])
    # A new manifest takes its default format from here; an existing or old-format folder keeps its own
    if mode == "new" or (folder and not store.exists(_abspath(folder)) and not is_legacy_folder(folder)):
        cfg = _pick_settings(cfg, t)
    label = t["pl_create_btn"] if mode == "new" else t["pl_link_btn"]
    if st.button(label, type="primary", key="pl_link", disabled=mode == "existing" and not folder):
        error = _link(info, folder, cfg)
        if error:
            st.error(t[error])
        else:
            _open(folder or new_path)


def _suggestions(url: str, title: str, cfg: DownloadConfig, exclude: set[str]) -> list[str]:
    """Folders that probably hold this playlist: from the history, by name, old-format folders."""
    found = [
        entry["output_dir"] for entry in reversed(get_history_store().all())
        if entry.get("url") == url and entry.get("output_dir")
    ]
    found.append(os.path.join(cfg.output_dir, sanitize_dirname(title, fallback="Playlist")))
    found += get_playlist_store().scan([cfg.output_dir])
    result, seen = [], set(exclude)
    for path in found:
        key = folder_key(path)
        if key not in seen and os.path.isdir(path):
            seen.add(key)
            result.append(path)
    return result


def _abspath(folder: str) -> str:
    return os.path.abspath(os.path.expanduser(folder.strip()))


def _pick_settings(cfg: DownloadConfig, t: dict) -> DownloadConfig:
    """Default format and quality of a new playlist, pre-filled with the Download page's."""
    st.caption(t["pl_new_settings_help"])
    fmt, quality = settings_of(cfg)
    col_fmt, col_quality = st.columns(2)
    fmt = col_fmt.selectbox(
        t["pl_col_format"], FORMATS, index=FORMATS.index(fmt) if fmt in FORMATS else 0,
        format_func=format_label, key=_NEW_FORMAT,
    )
    qualities = quality_options(format_kind(fmt))
    quality = col_quality.selectbox(
        t["pl_col_quality"], qualities, index=qualities.index(valid_quality(fmt, quality)),
        format_func=lambda q: quality_label(q, t), key=f"{_NEW_QUALITY}_{format_kind(fmt)}",
    )
    return with_settings(cfg, fmt, quality)


def _link(info: dict, folder: str | None, cfg: DownloadConfig) -> str:
    """Create the playlist (new folder) or link *folder* to it. Returns an error key or ""."""
    store = get_playlist_store()
    if folder is None:
        target = new_folder(cfg.output_dir, info.get("title") or "Playlist")
        store.create(target, cfg, info)
        mark_synced(str(target))
        return ""
    folder = _abspath(folder)
    if not os.path.isdir(folder):
        return "pl_folder_not_found"
    if store.exists(folder):
        if not same_playlist(store.read(folder, lambda pl: pl.identity), info):
            return "pl_folder_other_playlist"
    elif is_legacy_folder(folder):
        store.convert(folder, cfg)
    else:
        store.create(folder, cfg)
    store.update(folder, lambda pl: apply_online(pl, info))
    mark_synced(folder)
    return ""


# ---------------------------------------------------------------------------
# Import / search
# ---------------------------------------------------------------------------

def _render_import(cfg: DownloadConfig, t: dict) -> None:
    store = get_playlist_store()
    st.caption(t["pl_import_help"])
    col_path, col_btn = st.columns([5, 1], vertical_alignment="bottom")
    path = col_path.text_input(t["pl_import_path_label"], key=_IMPORT_PATH)
    if col_btn.button(t["pl_import_btn"], key="pl_import_btn", width="stretch") and path.strip():
        folder = os.path.abspath(os.path.expanduser(path.strip()))
        if store.exists(folder):
            store.open(folder, cfg)
            _open(folder)
        elif is_legacy_folder(folder):
            store.convert(folder, cfg)
            _open(folder)
        else:
            st.error(t["pl_import_nothing"])

    if st.button(t["pl_scan_btn"].format(path=cfg.output_dir), key="pl_scan"):
        st.session_state[_SCAN] = store.scan([cfg.output_dir])
    legacy = st.session_state.get(_SCAN)
    if legacy is not None:
        if not legacy:
            st.caption(t["pl_scan_none"])
        for folder in legacy:
            col_label, col_btn = st.columns([6, 1], vertical_alignment="center")
            col_label.markdown(f"📁 `{folder}`")
            if col_btn.button(t["pl_convert_btn"], key=f"plconv_{folder_key(folder)}", width="stretch"):
                if is_legacy_folder(folder):
                    store.convert(folder, cfg)
                st.session_state[_SCAN] = [f for f in legacy if f != folder]
                _open(folder)

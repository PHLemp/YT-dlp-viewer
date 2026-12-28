"""Playlist detail page: a spreadsheet-like view of one playlist.

- The manifest is shown at once; the online listing is synchronised in the
  background (src/playlist_sync.py) and merged when it arrives.
- The grid (``st.data_editor``) is indexed by video key and every committed
  edit is saved immediately, so filters, sorting and reruns never lose one.
  Programmatic changes (selection buttons, bulk edits) give the grid a new
  key: otherwise the edits it keeps would be applied again on top of them.
- The grid is not refreshed while the user works in it: downloads update the
  manifest, and a compact live panel offers to refresh the table.
"""

import zlib

import pandas as pd
import streamlit as st

from ..config import DownloadConfig
from ..constants import AUDIO_QUALITIES, QUALITY_OPTIONS
from ..jobs import AWAITING, DOWNLOADING
from ..playlist import (
    AUDIO,
    FORMATS,
    NEEDS_WORK,
    OPTION_FIELDS,
    PRESENT,
    STATES,
    TO_DOWNLOAD,
    VIDEO,
    change_pending,
    default_change,
    default_change_impact,
    is_custom,
    item_change_pending,
    undo_default_change,
    Playlist,
    delete_files,
    format_kind,
    quality_options,
    reset_item_settings,
    set_defaults,
    set_ignored,
    set_item_settings,
    undo_changes,
)
from ..playlist_store import folder_key
from ..playlist_sync import ERROR_NO_URL, ERROR_NOT_PLAYLIST, ERROR_OTHER_PLAYLIST
from ..utils import open_folder
from .actions import queue_toast
from .i18n import get_t
from .navigation import OPEN_FOLDER
from .playlist_labels import format_label, quality_label, state_label
from .state import get_history_store, get_manager, get_playlist_store, get_syncer

_SYNCED = "_pl_synced"          # folders synchronised during this session
_SELECTION = "_pl_selection"    # folder key -> selected item keys
_NONCE = "_pl_grid_nonce"       # bumped to reset the grid after programmatic changes
_FRAMES = "_pl_frames"          # folder key -> (version, lang, DataFrame)
_DELETE = "_pl_delete"          # pending delete confirmation: (folder, keys)
_ALL = "all"
_QUALITIES = [*QUALITY_OPTIONS, *AUDIO_QUALITIES]
_EDITABLE = ("sel", "format", "quality")


def mark_synced(folder: str) -> None:
    """The playlist was just merged with its online listing: no automatic sync on opening."""
    st.session_state.setdefault(_SYNCED, set()).add(folder_key(folder))


def _selection(folder: str) -> set[str]:
    return st.session_state.setdefault(_SELECTION, {}).setdefault(folder_key(folder), set())


def _reset_grid() -> None:
    st.session_state[_NONCE] = st.session_state.get(_NONCE, 0) + 1


def render_detail(folder: str, cfg: DownloadConfig) -> None:
    t = get_t()
    syncer = get_syncer()
    key = folder_key(folder)
    synced = st.session_state.setdefault(_SYNCED, set())
    if key not in synced:
        synced.add(key)
        syncer.start(folder, cfg)

    pending = st.session_state.pop(_DELETE, None)
    if pending and folder_key(pending[0]) == key:
        _confirm_delete(pending[0], pending[1], t)

    _render_header(folder, cfg, t)
    _render_sync(folder, cfg, t)
    _render_defaults(folder, t)
    _render_job(folder, t)
    _grid_section(folder, cfg)


# ---------------------------------------------------------------------------
# Header, synchronisation, default settings
# ---------------------------------------------------------------------------

def _render_header(folder: str, cfg: DownloadConfig, t: dict) -> None:
    store = get_playlist_store()
    name, alias, title, url = store.read(folder, lambda pl: (pl.name, pl.alias, pl.title, pl.url))
    col_back, col_title = st.columns([1, 6], vertical_alignment="center")
    if col_back.button(t["pl_back_btn"], key="pl_back", width="stretch"):
        st.session_state.pop(OPEN_FOLDER, None)
        st.rerun()
    col_title.title(f"📃 {name}")

    col_alias, col_url = st.columns(2)
    with col_alias:
        alias_key = f"pl_alias_{folder_key(folder)}"
        if alias_key not in st.session_state:
            st.session_state[alias_key] = alias
        st.text_input(
            t["pl_alias_label"], key=alias_key, placeholder=title, help=t["pl_alias_help"],
            on_change=lambda: store.update(folder, lambda pl: setattr(pl, "alias", st.session_state[alias_key].strip())),
        )
    with col_url:
        if url:
            st.markdown(f"**{t['pl_url_label']}**  \n[{url[:70]}]({url})")
        else:
            guess = next((e["url"] for e in reversed(get_history_store().all())
                          if e.get("output_dir") and folder_key(e["output_dir"]) == folder_key(folder)
                          and e.get("url")), "")
            new_url = st.text_input(t["pl_url_label"], value=guess, key=f"pl_url_{folder_key(folder)}",
                                    help=t["pl_url_missing_help"])
            if st.button(t["pl_url_link_btn"], key="pl_url_link", disabled=not new_url.strip()):
                get_syncer().start(folder, cfg, url=new_url.strip())
                st.rerun()

    col_path, col_open = st.columns([6, 1], vertical_alignment="center")
    col_path.caption(f"📁 `{folder}`")
    if col_open.button(t["open_folder_btn"], key="pl_open_folder", width="stretch"):
        open_folder(folder)


def _render_sync(folder: str, cfg: DownloadConfig, t: dict) -> None:
    status = get_syncer().status(folder)
    if status is not None and status.running:
        _wait_sync(folder, t)
        return
    col_status, col_btn = st.columns([6, 1], vertical_alignment="center")
    with col_status:
        if status is None:
            last_sync = get_playlist_store().read(folder, lambda pl: pl.last_sync)
            st.caption(t["pl_sync_last"].format(date=last_sync) if last_sync else t["pl_sync_never"])
        elif status.error:
            messages = {
                ERROR_NO_URL: t["pl_sync_no_url"], ERROR_NOT_PLAYLIST: t["pl_not_playlist"],
                ERROR_OTHER_PLAYLIST: t["pl_folder_other_playlist"],
            }
            st.warning(messages.get(status.error, t["pl_sync_error"].format(error=status.error)))
        elif status.summary is not None:
            s = status.summary
            st.caption(t["pl_sync_done"].format(added=s.added, removed=s.removed, renamed=s.renamed, total=s.total))
            if status.untracked:
                with st.expander(t["pl_untracked"].format(n=len(status.untracked)), key="pl_untracked"):
                    st.caption(t["pl_untracked_help"])
                    st.code("\n".join(status.untracked), language="text")
    if col_btn.button(t["pl_sync_btn"], key="pl_sync", width="stretch"):
        get_syncer().start(folder, cfg)
        st.rerun()


@st.fragment(run_every=1.0)
def _wait_sync(folder: str, t: dict) -> None:
    status = get_syncer().status(folder)
    if status is None or not status.running:
        st.rerun()
    st.info(t["pl_syncing"])


def _forget_defaults_form(folder: str) -> None:
    """The defaults widgets keep what was typed: drop them so that they show the saved defaults again."""
    suffix = folder_key(folder)
    for key in [k for k in st.session_state if str(k).startswith("pl_def_") and suffix in str(k)]:
        del st.session_state[key]


def _render_defaults(folder: str, t: dict) -> None:
    store = get_playlist_store()
    fmt, quality, options = store.read(folder, lambda pl: (pl.default_format, pl.default_quality, dict(pl.options)))
    with st.expander(t["pl_defaults_header"].format(settings=f"{format_label(fmt)} · {quality_label(quality, t)}"),
                     key="pl_defaults"):
        st.caption(t["pl_defaults_help"])
        new_fmt = st.selectbox(t["pl_col_format"], FORMATS, index=FORMATS.index(fmt), format_func=format_label,
                               key=f"pl_def_fmt_{folder_key(folder)}")
        kind_qualities = quality_options(format_kind(new_fmt))
        new_quality = st.selectbox(
            t["pl_col_quality"], kind_qualities,
            index=kind_qualities.index(quality) if quality in kind_qualities else 0,
            format_func=lambda q: quality_label(q, t), key=f"pl_def_q_{folder_key(folder)}_{format_kind(new_fmt)}",
        )
        labels = {
            "audio_normalize": t["normalize_label"], "embed_metadata": t["embed_metadata_label"],
            "embed_thumbnail": t["embed_thumbnail_label"], "write_subs": t["write_subs_label"],
            "embed_subs": t["embed_subs_label"], "sub_langs": t["sub_langs_label"],
        }
        defaults = DownloadConfig()
        current = {name: options.get(name, getattr(defaults, name)) for name in OPTION_FIELDS}
        new_options = {}
        cols = st.columns(3)
        for n, name in enumerate(OPTION_FIELDS):
            value = current[name]
            widget_key = f"pl_def_{name}_{folder_key(folder)}"
            with cols[n % 3]:
                if isinstance(value, bool):
                    new_options[name] = st.checkbox(labels[name], value=value, key=widget_key)
                else:
                    new_options[name] = st.text_input(labels[name], value=value, key=widget_key)
        changed = (new_fmt, new_quality, new_options) != (fmt, quality, current)
        impacted = store.read(folder, lambda pl: len(default_change_impact(pl, new_fmt, new_quality)))
        keep = False
        if changed and impacted:
            st.warning(t["pl_defaults_impact"].format(n=impacted, settings=_settings_text(fmt, quality, t)))
            keep = st.radio(
                t["pl_defaults_scope"], [False, True], key=f"pl_def_scope_{folder_key(folder)}",
                format_func=lambda k: t["pl_defaults_scope_keep" if k else "pl_defaults_scope_all"].format(n=impacted),
            )
        if st.button(t["pl_defaults_save"], key="pl_def_save", type="primary", disabled=not changed):
            store.update(folder, lambda pl: set_defaults(pl, new_fmt, new_quality, new_options, keep_downloaded=keep))
            _forget_defaults_form(folder)
            _reset_grid()
            st.rerun()


# ---------------------------------------------------------------------------
# Live download panel
# ---------------------------------------------------------------------------

def _render_job(folder: str, t: dict) -> None:
    if get_manager().active_playlist_job(folder) is not None:
        _job_live(folder, t)


@st.fragment(run_every=1.0)
def _job_live(folder: str, t: dict) -> None:
    manager = get_manager()
    job = manager.active_playlist_job(folder)
    if job is None:
        st.rerun()  # full rerun: the table shows the final states
        return
    with st.container(border=True, key="pl_job"):
        col_main, col_refresh, col_cancel = st.columns([5, 1, 1], vertical_alignment="center")
        with col_main:
            st.markdown(f"**{t[f'job_status_{job.status}']}**")
            playlist = job.playlist
            if job.status == AWAITING:
                st.caption(t["pl_job_awaiting"])
            elif job.status == DOWNLOADING and playlist is not None and playlist.total:
                overall = playlist.overall_percent(job.progress or 0.0)
                st.progress(min(int(overall), 100), text=t["playlist_progress"].format(
                    current=playlist.current, total=playlist.total, pct=overall,
                ))
                if playlist.current_title:
                    st.caption(t["playlist_current"].format(title=playlist.current_title[:120]))
        if col_refresh.button(t["pl_refresh_btn"], key="pl_job_refresh", width="stretch"):
            st.rerun()
        if col_cancel.button(t["job_cancel_btn"], key="pl_job_cancel", width="stretch"):
            manager.cancel(job.id)
            st.rerun()


# ---------------------------------------------------------------------------
# Grid
# ---------------------------------------------------------------------------

def _frame(folder: str, t: dict) -> tuple[pd.DataFrame, dict[str, int]]:
    """Rows of the playlist (cached per manifest version and language) and state counts."""
    store = get_playlist_store()
    version = store.version(folder)
    # Files removed outside the app do not change the manifest: compare the folder too
    files = store.read(folder, lambda pl: (pl.refresh_files(), hash(frozenset(pl.files or ())))[1])
    lang = st.session_state.get("lang", "")
    cache = st.session_state.setdefault(_FRAMES, {})
    cached = cache.get(folder_key(folder))
    if cached and cached[:3] == (version, lang, files):
        return cached[3], cached[4]

    def build(pl: Playlist) -> tuple[pd.DataFrame, dict[str, int]]:
        rows = []
        for item in pl.ordered():
            fmt, quality = pl.effective(item)
            state = pl.state_of(item)
            rows.append({
                "key": item.key,
                "thumb": item.thumbnail or None,
                "title": item.title or item.id,
                "state_label": state_label(state, t),
                "format": fmt,
                "quality": quality,
                "custom": ("📌" if is_custom(item) else "") + ("✏️" if change_pending(pl, item) else ""),
                "size": item.size,
                "duration": item.duration,
                "channel": item.channel,
                "position": item.position or None,
                "online": item.online == PRESENT,
                "link": item.watch_url or None,
                "file": item.file,
                "error": item.last_error,
                "before": (
                    _settings_text(item.previous["format"], item.previous["quality"], t)
                    if item_change_pending(pl, item) else ""
                ),
                "pending": change_pending(pl, item),
                "state": state,
                "kind": format_kind(fmt),
            })
        frame = pd.DataFrame(rows, columns=[
            "key", "thumb", "title", "state_label", "format", "quality", "custom", "size", "duration",
            "channel", "position", "online", "link", "file", "error", "before", "pending", "state", "kind",
        ]).set_index("key")
        frame["size"] = frame["size"].astype("Int64")
        frame["position"] = frame["position"].astype("Int64")
        frame["duration"] = pd.to_timedelta(pd.to_numeric(frame["duration"]).astype("float64"), unit="s")
        frame["pending"] = frame["pending"].astype(bool)
        change = default_change(pl)
        frame.attrs["default_change"] = None if change is None else (
            _settings_text(change[0]["format"], change[0]["quality"], t),
            _settings_text(change[1]["format"], change[1]["quality"], t),
            change[2],
        )
        return frame, pl.counts()

    frame, counts = store.read(folder, build)
    cache[folder_key(folder)] = (version, lang, files, frame, counts)
    return frame, counts


def _filtered(frame: pd.DataFrame, t: dict, counts: dict[str, int], folder: str) -> pd.DataFrame:
    fkey = folder_key(folder)
    col_state, col_kind, col_search = st.columns([4, 2, 3], vertical_alignment="bottom")
    with col_state:
        states = st.pills(
            t["pl_filter_state"], [s for s in STATES if counts.get(s)], selection_mode="multi",
            format_func=lambda s: f"{state_label(s, t)} {counts[s]}", key=f"pl_f_state_{fkey}",
        )
    with col_kind:
        kind = st.segmented_control(
            t["pl_filter_kind"], [_ALL, VIDEO, AUDIO], default=_ALL, key=f"pl_f_kind_{fkey}",
            format_func=lambda k: {_ALL: t["history_filter_all"], VIDEO: "🎬", AUDIO: "🎵"}[k],
        )
    with col_search:
        search = st.text_input(t["pl_filter_search"], key=f"pl_f_search_{fkey}", placeholder="🔍")
    hide_removed = st.toggle(t["pl_filter_hide_removed"], key=f"pl_f_removed_{fkey}")

    view = frame
    if states:
        view = view[view["state"].isin(states)]
    if kind in (VIDEO, AUDIO):
        view = view[view["kind"] == kind]
    if search.strip():
        needle = search.strip().casefold()
        view = view[view["title"].str.casefold().str.contains(needle, regex=False)
                    | view["channel"].fillna("").str.casefold().str.contains(needle, regex=False)]
    if hide_removed:
        view = view[view["online"]]
    return view


def grid_changes(
    ids: list[str], edited: dict, previous: dict | None = None,
) -> tuple[dict[str, bool], dict[str, dict]]:
    """
    Item edits from the grid state (``edited_rows`` keyed by row position):
    ``({key: selected}, {key: {"format"/"quality": value}})``. The editor
    keeps every edit since it was created: values already seen in *previous*
    (the state at the last callback) are skipped.
    """
    previous = previous or {}
    selection: dict[str, bool] = {}
    settings: dict[str, dict] = {}
    for position, values in edited.items():
        before = previous.get(position) or previous.get(str(position)) or {}
        position = int(position)
        if position >= len(ids):
            continue
        key = ids[position]
        if "sel" in values:
            selection[key] = bool(values["sel"])
        changed = {
            name: values[name] for name in ("format", "quality")
            if values.get(name) and values[name] != before.get(name)
        }
        if changed:
            settings[key] = changed
    return selection, settings


def apply_grid_settings(pl: Playlist, changes: dict[str, dict]) -> tuple[list[str], bool]:
    """
    Apply format/quality edits. Returns the items whose quality was refused
    (it does not apply to their format) and whether the grid must be redrawn
    from the manifest: after a refusal, or when an item switched between
    audio and video (its quality changed too).
    """
    refused, refresh = [], False
    for key, settings in changes.items():
        item = pl.items.get(key)
        if item is None:
            continue
        kind = format_kind(pl.effective(item)[0])
        if not set_item_settings(pl, key, settings.get("format"), settings.get("quality")):
            refused.append(key)
            refresh = True
        if format_kind(pl.effective(item)[0]) != kind:
            refresh = True
    return refused, refresh


def _on_edit(folder: str, editor_key: str) -> None:
    """Save the committed edits of the grid (selection, format, quality)."""
    ids = st.session_state.get(f"{editor_key}_ids") or []
    edited = (st.session_state.get(editor_key) or {}).get("edited_rows") or {}
    seen_key = f"{editor_key}_seen"
    selected, changes = grid_changes(ids, edited, st.session_state.get(seen_key))
    st.session_state[seen_key] = {pos: dict(values) for pos, values in edited.items()}
    selection = _selection(folder)
    for key, value in selected.items():
        (selection.add if value else selection.discard)(key)
    if changes:
        refused, refresh = get_playlist_store().update(folder, lambda pl: apply_grid_settings(pl, changes))
        if refresh:
            _reset_grid()
        if refused:
            st.toast(get_t()["pl_quality_refused"].format(n=len(refused)))


def _settings_text(fmt: str, quality: str, t: dict) -> str:
    return f"{format_label(fmt)} · {quality_label(quality, t)}"


_DEFAULTS_ROW = "__defaults__"


def _render_changes(folder: str, cfg: DownloadConfig, frame: pd.DataFrame, selection: set[str], t: dict) -> None:
    """
    ✏️ Pending changes, kept until the videos are downloaded again: one line
    for a change of the playlist defaults (with the number of videos it
    affects), one line per video changed on its own.
    """
    explicit = frame[frame["before"] != ""]
    defaults_row = frame.attrs.get("default_change")
    if explicit.empty and not defaults_row:
        return
    pending_keys = list(frame.index[frame["pending"]])
    titles, befores, afters, states, index = [], [], [], [], []
    if defaults_row:
        before, after, affected = defaults_row
        titles.append(t["pl_changes_defaults_row"].format(n=len(affected)))
        befores.append(before)
        afters.append(after)
        states.append("")
        index.append(_DEFAULTS_ROW)
    titles += list(explicit["title"])
    befores += list(explicit["before"])
    afters += [_settings_text(f, q, t) for f, q in zip(explicit["format"], explicit["quality"])]
    states += list(explicit["state_label"])
    index += list(explicit.index)

    with st.expander(t["pl_changes_header"].format(n=len(pending_keys)), key="pl_changes"):
        st.caption(t["pl_changes_help"])
        rows = pd.DataFrame({
            t["pl_col_title"]: titles, t["pl_col_before"]: befores,
            t["pl_col_after"]: afters, t["pl_col_state"]: states,
        }, index=index)
        event = st.dataframe(
            rows, hide_index=True, on_select="rerun", selection_mode="multi-row",
            key=f"pl_changes_table_{st.session_state.get(_NONCE, 0)}",
            height=min(38 + 35 * len(rows), 320),
        )
        picked = [rows.index[i] for i in event.selection.rows]
        picked_items = [key for key in picked if key != _DEFAULTS_ROW]
        picked_keys = picked_items + (defaults_row[2] if defaults_row and _DEFAULTS_ROW in picked else [])
        store, manager = get_playlist_store(), get_manager()
        busy = manager.active_playlist_job(folder) is not None

        def undo(keys: list[str], defaults: bool) -> None:
            def apply(pl: Playlist) -> None:
                undo_changes(pl, keys)
                if defaults:
                    undo_default_change(pl)
            store.update(folder, apply)
            _reset_grid()
            if defaults:
                _forget_defaults_form(folder)
                st.rerun()   # the defaults form is outside this fragment
            st.rerun(scope="fragment")

        col_validate, col_undo, col_all, col_select = st.columns(4)
        if col_validate.button(t["pl_changes_validate"].format(n=len(picked_keys or pending_keys)),
                               key="pl_changes_validate", type="primary", width="stretch",
                               disabled=busy or not pending_keys, help=t["pl_busy"] if busy else t["pl_changes_validate_help"]):
            manager.submit_playlist(folder, cfg, picked_keys or pending_keys)
            st.rerun()
        if col_undo.button(t["pl_changes_undo_sel"].format(n=len(picked)), key="pl_changes_undo",
                           width="stretch", disabled=not picked):
            undo(picked_items, _DEFAULTS_ROW in picked)
        if col_all.button(t["pl_changes_undo_all"], key="pl_changes_undo_all", width="stretch"):
            undo(list(explicit.index), True)
        if col_select.button(t["pl_changes_select"], key="pl_changes_select", width="stretch",
                             help=t["pl_changes_select_help"]):
            selection.clear()
            selection.update(picked_keys or pending_keys)
            _reset_grid()
            st.rerun(scope="fragment")


def _grid_quality_label(quality: str, t: dict) -> str:
    return f"{'🎵' if quality in AUDIO_QUALITIES else '🎬'} {quality_label(quality, t)}"


@st.fragment
def _grid_section(folder: str, cfg: DownloadConfig) -> None:
    t = get_t()
    frame, counts = _frame(folder, t)
    st.markdown(t["pl_counts"].format(
        total=len(frame), **{f"n_{state}": counts.get(state, 0) for state in STATES},
    ))
    view = _filtered(frame, t, counts, folder)
    selection = _selection(folder)
    selection &= set(frame.index)
    ids = list(view.index)

    col_all, col_none, col_invert, col_missing, col_info = st.columns([1, 1, 1, 1, 3], vertical_alignment="center")
    if col_all.button(t["pl_sel_all"], key="pl_sel_all", width="stretch", help=t["pl_sel_all_help"]):
        selection.update(ids)
        _reset_grid()
    if col_none.button(t["pl_sel_none"], key="pl_sel_none", width="stretch"):
        selection.clear()
        _reset_grid()
    if col_invert.button(t["pl_sel_invert"], key="pl_sel_invert", width="stretch", help=t["pl_sel_all_help"]):
        visible = set(ids)
        selection.symmetric_difference_update(visible)
        _reset_grid()
    if col_missing.button(t["pl_sel_missing"], key="pl_sel_missing", width="stretch", help=t["pl_sel_missing_help"]):
        selection.clear()
        selection.update(frame.index[frame["state"].isin(TO_DOWNLOAD)])
        _reset_grid()
    col_info.caption(t["pl_selected"].format(n=len(selection), shown=len(view), total=len(frame)))
    _render_changes(folder, cfg, frame, selection, t)

    if view.empty:
        st.info(t["pl_no_match"])
        _render_actions(folder, cfg, frame, sorted(selection, key=frame.index.get_loc), t)
        return
    data = view.drop(columns=["state", "kind", "before", "pending"])
    data.insert(0, "sel", pd.Series([key in selection for key in ids], index=data.index, dtype=bool))
    columns = [
        "sel", "thumb", "title", "state_label", "format", "quality", "custom", "size", "duration",
        "channel", "position", "online", "link", "file", "error",
    ]
    if not data["thumb"].notna().any():
        columns.remove("thumb")
    editor_key = f"pl_grid_{st.session_state.get(_NONCE, 0)}_{zlib.crc32(chr(10).join(ids).encode())}"
    st.session_state[f"{editor_key}_ids"] = ids
    st.data_editor(
        data,
        key=editor_key,
        on_change=_on_edit,
        args=(folder, editor_key),
        hide_index=True,
        placeholder="",
        height=min(38 + 35 * max(len(data), 3), 700),
        disabled=[c for c in data.columns if c not in _EDITABLE],
        column_order=columns,
        column_config={
            "sel": st.column_config.CheckboxColumn("✔", width="small", pinned=True),
            "thumb": st.column_config.ImageColumn("", width="small", pinned=True),
            "title": st.column_config.TextColumn(t["pl_col_title"], width="large", pinned=True),
            "state_label": st.column_config.TextColumn(t["pl_col_state"]),
            "format": st.column_config.SelectboxColumn(
                t["pl_col_format"], options=FORMATS, format_func=format_label, required=True,
            ),
            "quality": st.column_config.SelectboxColumn(
                t["pl_col_quality"], options=_QUALITIES, format_func=lambda q: _grid_quality_label(q, t), required=True,
                help=t["pl_col_quality_help"], width="medium",
            ),
            "custom": st.column_config.TextColumn("📌✏️", width="small", help=t["pl_col_custom_help"]),
            "size": st.column_config.NumberColumn(t["pl_col_size"], format="bytes"),
            "duration": st.column_config.NumberColumn(t["pl_col_duration"], format="compact"),
            "channel": st.column_config.TextColumn(t["pl_col_channel"]),
            "position": st.column_config.NumberColumn("#", format="%d", help=t["pl_col_position_help"]),
            "online": st.column_config.CheckboxColumn(t["pl_col_online"], help=t["pl_col_online_help"]),
            "link": st.column_config.LinkColumn("", display_text="▶", width="small"),
            "file": st.column_config.TextColumn(t["pl_col_file"]),
            "error": st.column_config.TextColumn(t["pl_col_error"]),
        },
    )
    _render_actions(folder, cfg, frame, sorted(selection, key=frame.index.get_loc), t)


def _render_actions(folder: str, cfg: DownloadConfig, frame: pd.DataFrame, selected: list[str], t: dict) -> None:
    manager, store = get_manager(), get_playlist_store()
    busy = manager.active_playlist_job(folder) is not None
    to_download = int((frame["state"].isin(TO_DOWNLOAD) & frame["online"]).sum())
    needs_work = [key for key in selected if frame.at[key, "state"] in NEEDS_WORK]
    busy_help = t["pl_busy"] if busy else None

    col_missing, col_process, col_redo = st.columns(3)
    if col_missing.button(t["pl_dl_missing"].format(n=to_download), key="pl_dl_missing", type="primary",
                          width="stretch", disabled=busy or not to_download, help=busy_help):
        manager.submit_playlist(folder, cfg)
        st.rerun()
    if col_process.button(t["pl_dl_selection"].format(n=len(needs_work)), key="pl_dl_selection", width="stretch",
                          disabled=busy or not needs_work, help=busy_help or t["pl_dl_selection_help"]):
        manager.submit_playlist(folder, cfg, needs_work)
        st.rerun()
    if col_redo.button(t["pl_dl_force"].format(n=len(selected)), key="pl_dl_force", width="stretch",
                       disabled=busy or not selected, help=busy_help or t["pl_dl_force_help"]):
        manager.submit_playlist(folder, cfg, selected, force=True)
        st.rerun()

    col_bulk, col_reset, col_ignore, col_unignore, col_delete = st.columns(5)
    with col_bulk, st.popover(t["pl_bulk_btn"], width="stretch", disabled=not selected):
        fmt = st.selectbox(t["pl_col_format"], FORMATS, format_func=format_label, key="pl_bulk_fmt")
        kind_qualities = quality_options(format_kind(fmt))
        quality = st.selectbox(t["pl_col_quality"], kind_qualities, format_func=lambda q: quality_label(q, t),
                               key=f"pl_bulk_q_{format_kind(fmt)}")
        if st.button(t["pl_bulk_apply"].format(n=len(selected)), key="pl_bulk_apply", type="primary"):
            def apply(pl: Playlist) -> None:
                for key in selected:
                    if key in pl.items:
                        set_item_settings(pl, key, fmt, quality)
            store.update(folder, apply)
            _reset_grid()
            st.rerun(scope="fragment")
    if col_reset.button(t["pl_reset_btn"], key="pl_reset", width="stretch", disabled=not selected,
                        help=t["pl_reset_help"]):
        store.update(folder, lambda pl: reset_item_settings(pl, selected))
        _reset_grid()
        st.rerun(scope="fragment")
    if col_ignore.button(t["pl_ignore_btn"], key="pl_ignore", width="stretch", disabled=not selected,
                         help=t["pl_ignore_help"]):
        store.update(folder, lambda pl: set_ignored(pl, selected, True))
        _reset_grid()
        st.rerun(scope="fragment")
    if col_unignore.button(t["pl_unignore_btn"], key="pl_unignore", width="stretch", disabled=not selected):
        store.update(folder, lambda pl: set_ignored(pl, selected, False))
        _reset_grid()
        st.rerun(scope="fragment")
    with_files = [key for key in selected if frame.at[key, "file"]]
    if col_delete.button(t["pl_delete_btn"].format(n=len(with_files)), key="pl_delete", width="stretch",
                         disabled=busy or not with_files, help=busy_help):
        st.session_state[_DELETE] = (folder, with_files)
        st.rerun()


def _confirm_delete(folder: str, keys: list[str], t: dict) -> None:
    store = get_playlist_store()
    files = store.read(folder, lambda pl: [pl.items[k].file for k in keys if k in pl.items and pl.items[k].file])

    @st.dialog(t["pl_delete_title"])
    def dialog() -> None:
        st.write(t["pl_delete_confirm"].format(n=len(files)))
        st.code("\n".join(files[:15]) + (f"\n… (+{len(files) - 15})" if len(files) > 15 else ""), language="text")
        after = st.radio(
            t["pl_delete_after"], ["missing", "ignored"], key="pl_delete_after",
            format_func=lambda a: t[f"pl_delete_after_{a}"],
        )
        if st.button(t["pl_delete_confirm_btn"], type="primary", key="pl_delete_ok"):
            deleted, errors = store.update(folder, lambda pl: delete_files(pl, keys, after == "ignored"))
            queue_toast(t["pl_deleted"].format(n=deleted))
            for error in errors:
                queue_toast(error)
            _reset_grid()
            st.rerun()

    dialog()

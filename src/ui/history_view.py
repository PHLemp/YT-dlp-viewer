"""History view: persistent download history panel."""

import streamlit as st

from ..config import DownloadConfig
from ..constants import HISTORY_PAGE_SIZE
from ..history import truncate_log
from ..jobs import STATUS_ICONS
from ..utils import open_folder
from .actions import render_relaunch
from .download_view import render_outcome
from .i18n import get_t
from .state import get_history_store

_ALL = "all"
_LIMIT = "history_limit"
_STATUS_BY_ICON = {icon: status for status, icon in STATUS_ICONS.items()}


def render_history(cfg: DownloadConfig) -> None:
    """Render the download history stored in ``history.json``. *cfg* is the current Download page configuration."""
    t = get_t()
    store = get_history_store()
    history = store.all()

    st.divider()
    col_h, col_hclr = st.columns([5, 1])

    with col_h:
        st.subheader(t["history_header"])
        st.caption(t["history_count"].format(n=len(history)) if history else t["history_empty"])

    if not history:
        return

    with col_hclr, st.popover(t["history_clear_btn"], width="stretch", key="clear_history"):
        st.write(t["history_clear_confirm"].format(n=len(history)))
        if st.button(t["history_clear_confirm_btn"], key="clear_history_confirm", type="primary", width="stretch"):
            store.clear()
            st.rerun()

    counts = {icon: 0 for icon in STATUS_ICONS.values()}
    for item in history:
        if item.get("status") in counts:
            counts[item["status"]] += 1
    choice = st.segmented_control(
        t["history_filter_label"], [_ALL, *(icon for icon, n in counts.items() if n)],
        format_func=lambda s: t["history_filter_all"] if s == _ALL else f"{s} {counts[s]}",
        default=_ALL, key="history_filter", label_visibility="collapsed",
        on_change=lambda: st.session_state.pop(_LIMIT, None),
    )
    items = [
        item for item in reversed(history)
        if choice in (None, _ALL) or item.get("status") == choice
    ]

    limit = st.session_state.get(_LIMIT, HISTORY_PAGE_SIZE)
    for index, item in enumerate(items[:limit]):
        _render_entry(item, item.get("id") or f"idx{index}", cfg, store, t)

    remaining = len(items) - limit
    if remaining > 0 and st.button(t["history_more_btn"].format(n=remaining), key="history_more"):
        st.session_state[_LIMIT] = limit + HISTORY_PAGE_SIZE
        st.rerun()


def _render_entry(item: dict, item_id: str, cfg: DownloadConfig, store, t: dict) -> None:
    title_disp = item.get("title") or item.get("url", "")
    date_disp = item.get("date", "")
    mode_icon = "🎵" if item.get("mode") == "audio" else "🎬"
    label = f"{item.get('status', '')} {mode_icon}  {title_disp[:65]}  —  {date_disp}"
    saved = DownloadConfig.from_dict(item["config"]) if isinstance(item.get("config"), dict) else None
    summary = item.get("summary") if isinstance(item.get("summary"), dict) else {}

    with st.expander(label, key=f"hist_{item_id}"):
        col_meta, col_open, col_relaunch, col_del = st.columns([3, 1, 1, 1])

        with col_meta:
            st.markdown(
                f"**{t['history_url']} :** {item.get('url', '')}  \n"
                f"**{t['history_date']} :** {date_disp}  \n"
                f"**{t['history_format']} :** {mode_icon} {item.get('format', '')}"
            )

        output_dir = item.get("output_dir", "")
        with col_open:
            if output_dir and st.button(
                t["history_open_btn"], key=f"open_{item_id}", help=output_dir, width="stretch",
            ):
                open_folder(output_dir)

        with col_relaunch:
            if item.get("url"):
                render_relaunch(
                    item["url"], saved, cfg, summary.get("error_kinds") or [], f"relaunch_{item_id}", t,
                    playlist_dir=item.get("playlist_dir") or "",
                )

        with col_del:
            if st.button(
                t["history_delete_btn"], key=f"del_{item_id}", help=t["history_delete_help"], width="stretch",
            ):
                store.delete(item.get("id", ""))
                st.rerun()

        status = _STATUS_BY_ICON.get(item.get("status", ""), "")
        if summary:  # entries saved before outcomes were recorded only have the log
            render_outcome(status, summary, saved or cfg, f"histerrors_{item_id}", t)

        log = item.get("output", "")
        if log:
            with st.expander(t["job_log_expander"], key=f"histlog_{item_id}"):
                st.code(truncate_log(log, 3000), language="text")

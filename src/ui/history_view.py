"""History view: persistent download history panel."""

import streamlit as st

from ..history import truncate_log
from ..utils import open_folder
from .i18n import get_t
from .state import get_history_store


def render_history() -> None:
    """Render the download history stored in ``history.json``."""
    t = get_t()
    store = get_history_store()
    history = store.all()

    st.divider()
    col_h, col_hclr = st.columns([5, 1])

    with col_h:
        st.subheader(t["history_header"])
        if history:
            st.caption(t["history_count"].format(n=len(history)))
        else:
            st.caption(t["history_empty"])

    with col_hclr:
        if history and st.button(t["history_clear_btn"], key="clear_history"):
            store.clear()
            st.rerun()

    for item in reversed(history):
        item_id = item.get("id", "")
        title_disp = item.get("title") or item.get("url", "")
        date_disp = item.get("date", "")
        mode_icon = "🎵" if item.get("mode") == "audio" else "🎬"
        label = f"{item.get('status', '')} {mode_icon}  {title_disp[:65]}  —  {date_disp}"

        with st.expander(label):
            col_meta, col_open, col_del = st.columns([4, 1, 1])

            with col_meta:
                st.markdown(
                    f"**{t['history_url']} :** {item.get('url', '')}  \n"
                    f"**{t['history_date']} :** {date_disp}  \n"
                    f"**{t['history_format']} :** {mode_icon} {item.get('format', '')}"
                )

            output_dir = item.get("output_dir", "")
            with col_open:
                if output_dir and st.button(
                    t["history_open_btn"], key=f"open_{item_id}", help=output_dir,
                ):
                    open_folder(output_dir)

            with col_del:
                if st.button(
                    t["history_delete_btn"], key=f"del_{item_id}", help=t["history_delete_help"],
                ):
                    store.delete(item_id)
                    st.rerun()

            log = item.get("output", "")
            if log:
                st.code(truncate_log(log, 3000), language="text")

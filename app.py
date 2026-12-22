import streamlit as st

from src.ui.download_view import render_jobs
from src.ui.history_view import render_history
from src.ui.i18n import get_t
from src.ui.info_view import render_formats, render_info
from src.ui.sidebar import render_sidebar
from src.ui.state import get_manager

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="YT-DLP GUI",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    div[data-baseweb="select"] *,
    div[data-baseweb="select"] { cursor: pointer !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

cfg = render_sidebar()
t = get_t()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("🎬 YT-DLP GUI")
st.caption(t["app_caption"])

# ---------------------------------------------------------------------------
# URL input + action buttons
# ---------------------------------------------------------------------------

url_input = st.text_area(
    t["url_input_label"],
    placeholder=t["url_input_placeholder"],
    height=110,
)

col_dl, col_info, col_fmt, col_clr = st.columns([3, 2, 2, 1])
with col_dl:
    btn_download = st.button(t["btn_download"], type="primary", width="stretch")
with col_info:
    btn_info = st.button(t["btn_info"], width="stretch")
with col_fmt:
    btn_formats = st.button(t["btn_formats"], width="stretch")
with col_clr:
    btn_clear = st.button("🗑️", width="stretch", help=t["btn_clear_help"])

st.divider()

# ---------------------------------------------------------------------------
# Clear
# ---------------------------------------------------------------------------

if btn_clear:
    st.rerun()

# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

if btn_download or btn_info or btn_formats:
    urls = [u.strip() for u in url_input.strip().splitlines() if u.strip()]

    if not urls:
        st.warning(t["warn_no_url"])
    elif btn_download:
        # Downloads run in background threads: the page stays responsive
        jobs, batch_dir = get_manager().submit(urls, cfg)
        st.toast(t["jobs_queued"].format(n=len(jobs)))
        if batch_dir:
            st.toast(t["batch_folder_info"].format(name=batch_dir))
    else:
        for url in urls:
            if btn_info:
                render_info(url, cfg)
            else:
                render_formats(url, cfg)

# ---------------------------------------------------------------------------
# Download queue + history
# ---------------------------------------------------------------------------

render_jobs()
render_history()

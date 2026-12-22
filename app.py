import streamlit as st

from src.ui.actions import show_queued_toasts, start_downloads
from src.ui.download_view import render_jobs
from src.ui.history_view import render_history
from src.ui.i18n import get_t
from src.ui.info_view import clear_lookup, render_lookup, start_lookup
from src.ui.sidebar import render_sidebar

_URLS = "url_input"
_CLEAR_URLS = "_clear_urls"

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
show_queued_toasts()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("🎬 YT-DLP GUI")
st.caption(t["app_caption"])

# ---------------------------------------------------------------------------
# URL input + action buttons
# ---------------------------------------------------------------------------

# A widget value can only be changed before the widget is created in the run
if st.session_state.pop(_CLEAR_URLS, False):
    st.session_state[_URLS] = ""

url_input = st.text_area(
    t["url_input_label"],
    placeholder=t["url_input_placeholder"],
    height=110,
    key=_URLS,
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
# Clear: URLs and Information / Formats results
# ---------------------------------------------------------------------------

if btn_clear:
    st.session_state[_CLEAR_URLS] = True
    clear_lookup()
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
        start_downloads(urls, cfg, t)
        st.session_state[_CLEAR_URLS] = True
        st.rerun()
    else:
        start_lookup("info" if btn_info else "formats", urls, cfg)

# Last Information / Formats results, kept until 🗑️ or the next click
render_lookup(cfg)

# ---------------------------------------------------------------------------
# Download queue + history
# ---------------------------------------------------------------------------

render_jobs(cfg)
render_history(cfg)

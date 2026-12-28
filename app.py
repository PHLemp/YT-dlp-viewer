import streamlit as st

from src.ui import navigation
from src.ui.actions import show_queued_toasts
from src.ui.download_page import render_download_page
from src.ui.i18n import get_t
from src.ui.playlists_view import render_playlists_page
from src.ui.sidebar import render_sidebar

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
# Pages: the main download page and the playlist manager
# ---------------------------------------------------------------------------

download_page = st.Page(
    render_download_page, title=t["nav_download"], url_path="download", default=True,
)
playlists_page = st.Page(
    lambda: render_playlists_page(cfg), title=t["nav_playlists"], url_path=navigation.PLAYLISTS,
)
navigation.register(navigation.PLAYLISTS, playlists_page)
st.navigation([download_page, playlists_page], position="top").run()

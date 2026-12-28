"""Page navigation: the pages are declared in app.py, other modules switch to them by name."""

import streamlit as st

PLAYLISTS = "playlists"

# Playlists page state, set before switching to it
OPEN_FOLDER = "_pl_current"      # playlist shown in detail
LOAD_URL = "_pl_load_url_next"   # URL to load ("Customise…" from the main page)

_PAGES: dict[str, object] = {}


def register(name: str, page) -> None:
    _PAGES[name] = page


def open_playlist(folder: str) -> None:
    """Show the playlist *folder* in the Playlists page."""
    st.session_state[OPEN_FOLDER] = folder
    st.switch_page(_PAGES[PLAYLISTS])


def load_playlist_url(url: str) -> None:
    """Open the Playlists page with *url* ready to be loaded."""
    st.session_state.pop(OPEN_FOLDER, None)
    st.session_state[LOAD_URL] = url
    st.switch_page(_PAGES[PLAYLISTS])

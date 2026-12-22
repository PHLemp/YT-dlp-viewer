from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest


APP = """
from types import SimpleNamespace
from unittest.mock import patch
import streamlit as st
from src.config import DownloadConfig
from src.downloader import PlaylistProgress
from src.jobs import DONE, DOWNLOADING, Job
from src.ui import download_view

if "jobs" not in st.session_state:
    playlist = PlaylistProgress(total=8, errors=["First error"])
    job = Job("https://example.com/playlist", DownloadConfig(), id="playlist",
              status=DOWNLOADING, title="Playlist", playlist=playlist,
              cmd=["yt-dlp"], log=["First item"])
    other = Job("https://example.com/other", DownloadConfig(), id="other",
                status=DONE, log=["Other job"])
    st.session_state.jobs = [other, job]

job = st.session_state.jobs[-1]
if st.button("Next item"):
    job.playlist.current += 1
    job.playlist.current_title = "Next song"
    job.playlist.errors.append("Another error")
    job.log.append("Next item")
    job.pace = "slow"
if st.button("Remove other job"):
    st.session_state.jobs = [job]
if st.button("Finish"):
    job.status = DONE

manager = SimpleNamespace(
    jobs=lambda: st.session_state.jobs,
    has_active=lambda: any(j.active for j in st.session_state.jobs),
)

@st.fragment(run_every=1.0)
def show_jobs():
    with patch("src.ui.download_view.get_manager", return_value=manager):
        download_view._jobs_panel(DownloadConfig())

show_jobs()
"""


def test_expander_identity_survives_progress_layout_changes_and_completion(monkeypatch):
    expander_ids = []
    original_block = DeltaGenerator._block

    def capture_block(self, block_proto=None, **kwargs):
        if block_proto is not None and block_proto.HasField("expandable"):
            expander_ids.append(block_proto.id)
        return original_block(self, block_proto=block_proto, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "_block", capture_block)
    app = AppTest.from_string(APP).run()
    assert not app.exception
    other_id, errors_id, log_id = expander_ids
    assert len({other_id, errors_id, log_id}) == 3
    assert all(expander_ids)

    expander_ids.clear()
    app.button[0].click().run()
    assert not app.exception
    assert app.expander[1].label == "Erreurs (2)"
    assert "Another error" in app.expander[1].code[0].value
    assert expander_ids == [other_id, errors_id, log_id]

    expander_ids.clear()
    app.button[1].click().run()
    assert not app.exception
    assert expander_ids == [errors_id, log_id]

    expander_ids.clear()
    app.button[2].click().run()
    assert not app.exception
    assert expander_ids == [errors_id, log_id]

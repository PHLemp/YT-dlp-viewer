import json
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from src.config import DownloadConfig
from src.history import HistoryStore
from src.ui import actions
from src.ui.i18n.fr import STRINGS as T

APP = """
from unittest.mock import patch
import streamlit as st
from src.config import DownloadConfig
from src.history import HistoryStore
from src.ui import history_view

store = HistoryStore({path!r})
manager = st.session_state.setdefault("manager", __import__("types").SimpleNamespace(
    submitted=[], jobs=lambda: [],
    submit=lambda urls, cfg: (st.session_state.manager.submitted.append((urls, cfg)) or ([object()], None)),
))
with patch("src.ui.history_view.get_history_store", return_value=store), \\
     patch("src.ui.actions.get_manager", return_value=manager):
    history_view.render_history(DownloadConfig(quality="best", use_cookies=True))
"""


def _entry(i, status="✅", **extra):
    return {"id": f"e{i}", "date": f"2026-12-22 10:{i:02d}:00", "url": f"https://example.com/{i}",
            "title": f"Video {i}", "mode": "video", "format": "mp4", "status": status,
            "output": "line 1\nline 2", "output_dir": "", **extra}


def _app(tmp_path, entries):
    path = tmp_path / "history.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    return AppTest.from_string(APP.format(path=str(path))).run(), path


def test_history_shows_the_saved_outcome_with_collapsed_log(tmp_path):
    summary = {"returncode": 1, "error": "", "error_kinds": ["age_restricted"],
               "errors": ["ERROR: a", "ERROR: b"],
               "playlist": {"total": 5, "ok": 2, "skipped": 1, "unavailable": 0, "failed": 2, "rate_limited": False}}
    app, _ = _app(tmp_path, [_entry(1, "⚠️", summary=summary,
                                    config=DownloadConfig(quality="720p").to_dict())])
    assert not app.exception
    assert any("✅ 2 téléchargé(s)" in c.value and "❌ 2 en échec" in c.value for c in app.caption)
    assert any(w.value == T["playlist_partial"] for w in app.warning)
    assert any("limite d'âge" in i.value for i in app.info)  # st.info turns the leading emoji into an icon
    labels = [e.label for e in app.expander]
    assert labels[1:] == ["Erreurs (2)", T["job_log_expander"]]
    assert not app.expander[2].proto.expanded


def test_old_entries_without_summary_still_render(tmp_path):
    app, _ = _app(tmp_path, [_entry(1, "❌")])
    assert not app.exception
    assert not app.error
    assert [e.label for e in app.expander][1:] == [T["job_log_expander"]]
    assert any(c.value == T["relaunch_no_saved"] for c in app.caption)


def test_relaunch_with_same_or_current_settings(tmp_path):
    saved = DownloadConfig(quality="720p")
    app, _ = _app(tmp_path, [_entry(1, config=saved.to_dict())])
    markdown = " ".join(m.value for m in app.markdown)
    assert "720p maximum → Meilleure qualité (auto)" in markdown
    assert f"{T['use_cookies_label']}** : {T['value_off']} → {T['value_on']}" in markdown

    app.button(key="relaunch_e1_same").click().run()
    app.button(key="relaunch_e1_current").click().run()
    submitted = app.session_state["manager"].submitted
    assert submitted == [
        (["https://example.com/1"], saved),
        (["https://example.com/1"], DownloadConfig(quality="best", use_cookies=True)),
    ]


def _entries_shown(app):
    return [e for e in app.expander if e.label != T["job_log_expander"]]


def test_filter_pagination_and_confirmed_clear(tmp_path):
    entries = [_entry(i, "❌" if i % 5 == 0 else "✅") for i in range(25)]
    app, path = _app(tmp_path, entries)
    assert len(_entries_shown(app)) == 20
    assert _entries_shown(app)[0].label.startswith("✅ 🎬  Video 24")
    app.button(key="history_more").click().run()
    assert len(_entries_shown(app)) == 25

    app.button_group(key="history_filter").set_value("❌").run()
    assert len(_entries_shown(app)) == 5

    app.button(key="clear_history_confirm").click().run()
    assert HistoryStore(path).all() == []


def test_start_downloads_skips_duplicates_and_urls_already_queued(monkeypatch):
    submitted = []
    manager = SimpleNamespace(
        jobs=lambda: [SimpleNamespace(url="https://a", active=True), SimpleNamespace(url="https://b", active=False)],
        submit=lambda urls, cfg: (submitted.append(urls) or ([object()] * len(urls), None)),
    )
    session = {}
    monkeypatch.setattr(actions.st, "session_state", session)
    monkeypatch.setattr(actions, "get_manager", lambda: manager)
    actions.start_downloads(["https://a", "https://b", "https://b", "https://c"], DownloadConfig(), T)
    assert submitted == [["https://b", "https://c"]]
    assert session["_pending_toasts"] == [T["jobs_queued"].format(n=2), T["urls_duplicate"].format(n=1)]

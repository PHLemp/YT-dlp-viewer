from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.config import DownloadConfig
from src.history import HistoryStore
from src.jobs import DOWNLOADING, Job
from src.ui.i18n.fr import STRINGS as T


def _isolated_app(tmp_path, manager):
    """The real app with no settings file, no yt-dlp section and in-memory jobs/history."""
    return ExitStack(), [
        patch("src.ui.prefs.load_settings", return_value={}),
        patch("src.ui.prefs.save_settings"),
        patch("src.ui.sidebar._render_ytdlp_section"),
        patch("src.ui.actions.get_manager", return_value=manager),
        patch("src.ui.download_view.get_manager", return_value=manager),
        patch("src.ui.history_view.get_history_store", return_value=HistoryStore(tmp_path / "h.json")),
    ]


def _button(app, label):
    return next(b for b in app.button if b.label == label)


def test_download_clears_the_urls_and_reports_queued_and_duplicate_urls(tmp_path):
    submitted = []
    manager = SimpleNamespace(
        jobs=lambda: [Job("https://dup", DownloadConfig(), status=DOWNLOADING)],
        has_active=lambda: False,
        submit=lambda urls, cfg: (submitted.append(urls) or ([object()] * len(urls), None)),
    )
    stack, patches = _isolated_app(tmp_path, manager)
    with stack:
        for p in patches:
            stack.enter_context(p)
        app = AppTest.from_file("../app.py").run()
        app.text_area(key="url_input").input("https://new\nhttps://dup").run()
        _button(app, T["btn_download"]).click().run()

    assert not app.exception
    assert submitted == [["https://new"]]
    assert app.text_area(key="url_input").value == ""
    assert [toast.value for toast in app.toast] == [T["jobs_queued"].format(n=1), T["urls_duplicate"].format(n=1)]


def test_download_uses_the_format_chosen_on_the_page_and_the_sidebar_has_no_format(tmp_path):
    submitted = []
    manager = SimpleNamespace(
        jobs=lambda: [], has_active=lambda: False,
        submit=lambda urls, cfg: (submitted.append(cfg) or ([object()] * len(urls), None)),
    )
    stack, patches = _isolated_app(tmp_path, manager)
    with stack:
        for p in patches:
            stack.enter_context(p)
        app = AppTest.from_file("../app.py").run()
        app.radio(key="w_mode").set_value("audio").run()
        app.text_area(key="url_input").input("https://new").run()
        _button(app, T["btn_download"]).click().run()

    assert not app.exception
    assert [cfg.mode for cfg in submitted] == ["audio"]
    sidebar_keys = {w.key for w in [*app.sidebar.radio, *app.sidebar.selectbox, *app.sidebar.checkbox]}
    assert not sidebar_keys & {"w_mode", "w_quality", "w_audio_format", "w_embed_metadata", "w_no_playlist"}


def test_information_result_survives_reruns_until_cleared(tmp_path):
    manager = SimpleNamespace(jobs=lambda: [], has_active=lambda: False)
    info = {"_type": "video", "title": "My video", "id": "abc", "extractor_key": "Youtube"}
    stack, patches = _isolated_app(tmp_path, manager)
    with stack:
        for p in patches:
            stack.enter_context(p)
        fetch = stack.enter_context(patch("src.ui.info_view.fetch_video_info", return_value=(info, "")))
        app = AppTest.from_file("../app.py").run()
        app.text_area(key="url_input").input("https://video").run()
        _button(app, T["btn_info"]).click().run()
        app.run()  # e.g. the end of a download reruns the whole page
        shown_after_rerun = any("My video" in m.value for m in app.markdown)
        _button(app, "🗑️").click().run()

    assert shown_after_rerun and fetch.call_count == 1
    assert not any("My video" in m.value for m in app.markdown)


def test_changing_a_setting_does_not_refetch_but_flags_the_result_as_outdated(tmp_path):
    manager = SimpleNamespace(jobs=lambda: [], has_active=lambda: False)
    playlist = {"_type": "playlist", "title": "Rock", "playlist_count": 1, "entries": [{"title": "Song"}]}
    video = {"_type": "video", "title": "Single song", "id": "v"}
    stack, patches = _isolated_app(tmp_path, manager)
    with stack:
        for p in patches:
            stack.enter_context(p)
        stack.enter_context(patch("src.ui.prefs.load_settings", return_value={"no_playlist": False}))
        fetch = stack.enter_context(patch(
            "src.ui.info_view.fetch_video_info",
            side_effect=lambda url, cfg: ((video if cfg.no_playlist else playlist), ""),
        ))
        app = AppTest.from_file("../app.py").run()
        app.text_area(key="url_input").input("https://video&list=1").run()
        _button(app, T["btn_info"]).click().run()
        app.checkbox(key="w_no_playlist").check().run()
        app.run()
        calls_before_click = fetch.call_count
        outdated = [i.value for i in app.info]
        still_playlist = T["info_playlist_badge"].format(n=1) in " ".join(m.value for m in app.markdown)
        _button(app, T["btn_info"]).click().run()

    assert calls_before_click == 1 and still_playlist
    assert T["lookup_outdated"] in outdated
    assert [call.args[1].no_playlist for call in fetch.call_args_list] == [False, True]
    assert "Single song" in " ".join(m.value for m in app.markdown)
    assert T["lookup_outdated"] not in [i.value for i in app.info]

def test_old_audio_format_preference_moves_to_the_closest_one(tmp_path):
    manager = SimpleNamespace(jobs=lambda: [], has_active=lambda: False)
    stack, patches = _isolated_app(tmp_path, manager)
    with stack:
        for p in patches:
            stack.enter_context(p)
        stack.enter_context(patch("src.ui.prefs.load_settings", return_value={"mode": "audio", "audio_format": "vorbis"}))
        app = AppTest.from_file("../app.py").run()

    assert not app.exception
    assert app.selectbox(key="w_audio_format").value == "opus"
    assert app.selectbox(key="w_audio_quality").proto.disabled   # copied as is: the quality has no effect

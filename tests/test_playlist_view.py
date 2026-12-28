from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.config import DownloadConfig
from src.history import HistoryStore
from src.playlist import DONE, IGNORED, load_playlist, new_playlist, set_defaults, set_item_settings
from src.playlist_store import PlaylistStore
from src.ui.i18n.fr import STRINGS as T
from src.ui.format_info import size_estimate
from src.ui.playlist_detail import apply_grid_settings, grid_changes

APP = """
import os
from src.config import DownloadConfig
from src.ui.playlists_view import render_playlists_page
render_playlists_page(DownloadConfig(output_dir=os.environ["PL_TEST_OUT"], no_playlist=False))
"""


def _info(ids, pid="PL1", title="My list"):
    return {
        "_type": "playlist", "id": pid, "title": title, "extractor_key": "YoutubeTab",
        "webpage_url": f"https://www.youtube.com/playlist?list={pid}",
        "entries": [{"id": v, "ie_key": "Youtube", "title": f"Title {v}"} for v in ids],
    }


class _Env:
    """Playlists page with a temporary store, no network and a recording download manager."""

    def __init__(self, tmp_path, monkeypatch, fetch_result=None):
        self.out = tmp_path / "out"
        self.out.mkdir()
        monkeypatch.setenv("PL_TEST_OUT", str(self.out))
        self.store = PlaylistStore(tmp_path / "playlists.json")
        self.submitted = []
        manager = SimpleNamespace(
            active_playlist_job=lambda folder: None,
            submit_playlist=lambda folder, cfg, keys=None, force=False: self.submitted.append((keys, force)),
        )
        syncer = SimpleNamespace(start=lambda *a, **k: True, status=lambda folder: None)
        self.stack = ExitStack()
        for target in ("playlists_view", "playlist_detail", "playlist_labels"):
            self.stack.enter_context(patch(f"src.ui.{target}.get_playlist_store", return_value=self.store))
        self.stack.enter_context(patch("src.ui.playlist_detail.get_syncer", return_value=syncer))
        self.stack.enter_context(patch("src.ui.playlist_detail.get_manager", return_value=manager))
        history = HistoryStore(tmp_path / "h.json")
        self.stack.enter_context(patch("src.ui.playlists_view.get_history_store", return_value=history))
        self.stack.enter_context(patch("src.ui.playlist_detail.get_history_store", return_value=history))
        self.stack.enter_context(patch("src.ui.playlists_view.fetch_playlist", return_value=fetch_result))

    def __enter__(self):
        self.stack.__enter__()
        return self

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)


def _button(app, label):
    return next(b for b in app.button if b.label == label)


def test_grid_changes_map_row_positions_to_items():
    ids = ["youtube a", "youtube b", "youtube c"]
    edited = {0: {"sel": True}, "2": {"format": "mp3", "sel": False}, 7: {"sel": True}, 1: {"quality": None}}
    assert grid_changes(ids, edited) == (
        {"youtube a": True, "youtube c": False}, {"youtube c": {"format": "mp3"}},
    )
    # the editor keeps every edit: those already applied are not applied again
    later = {**edited, 1: {"quality": "720p"}}
    assert grid_changes(ids, later, previous=edited)[1] == {"youtube b": {"quality": "720p"}}


def test_quality_of_the_other_kind_is_refused_and_redraws_the_grid(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="mp3", audio_quality="2"),
                      _info(["a", "b"]))
    refused, refresh = apply_grid_settings(pl, {"youtube a": {"quality": "720p"}})
    assert (refused, refresh) == (["youtube a"], True)
    assert pl.effective(pl.items["youtube a"]) == ("mp3", "vbr2")      # unchanged
    assert apply_grid_settings(pl, {"youtube b": {"quality": "cbr320"}}) == ([], False)
    assert apply_grid_settings(pl, {"youtube b": {"format": "mkv"}}) == ([], True)   # audio -> video
    assert pl.effective(pl.items["youtube b"]) == ("mkv", "best")


def test_filters_matching_no_video_do_not_break_the_grid(tmp_path, monkeypatch):
    with _Env(tmp_path, monkeypatch) as env:
        env.store.create(env.out / "My list", DownloadConfig(mode="audio"), _info(["a"]))
        app = AppTest.from_string(APP, default_timeout=30).run()
        _button(app, T["pl_open_btn"]).click().run()
        search = next(w for w in app.text_input if w.label == T["pl_filter_search"])
        search.input("nothing matches").run()

    assert not app.exception
    assert T["pl_no_match"] in [i.value for i in app.info]


def test_open_a_playlist_select_missing_and_process_it(tmp_path, monkeypatch):
    with _Env(tmp_path, monkeypatch) as env:
        folder = env.out / "My list"
        env.store.create(folder, DownloadConfig(), _info(["a", "b", "c"]))
        env.store.update(folder, lambda pl: setattr(pl.items["youtube b"], "state", DONE))
        app = AppTest.from_string(APP, default_timeout=30).run()
        assert any("My list" in m.value for m in app.markdown)
        _button(app, T["pl_open_btn"]).click().run()
        assert not app.exception
        assert T["pl_dl_missing"].format(n=2) in [b.label for b in app.button]

        _button(app, T["pl_sel_missing"]).click().run()
        _button(app, T["pl_dl_selection"].format(n=2)).click().run()
        _button(app, T["pl_dl_missing"].format(n=2)).click().run()
        _button(app, T["pl_ignore_btn"]).click().run()

    assert not app.exception
    assert env.submitted == [(["youtube a", "youtube c"], False), (None, False)]
    assert load_playlist(folder).items["youtube c"].state == IGNORED


def test_load_online_playlist_links_an_old_format_folder(tmp_path, monkeypatch):
    with _Env(tmp_path, monkeypatch, fetch_result=(_info(["a", "b"]), "")) as env:
        old = env.out / "Old name"
        old.mkdir()
        (old / ".yt-dlp-archive-audio-2-mp3.txt").write_text("youtube a\n", encoding="utf-8")
        (old / "01 - Title a.mp3").write_text("x", encoding="utf-8")
        app = AppTest.from_string(APP, default_timeout=30).run()
        app.text_input(key="pl_load_url").input("https://www.youtube.com/playlist?list=PL1").run()
        _button(app, T["pl_load_btn"]).click().run()
        app.run()   # the listing was fetched in the background
        app.radio(key="pl_dest_mode").set_value("existing").run()
        app.selectbox(key="pl_dest_folder").set_value(str(old)).run()
        picker_shown = any(s.key == "pl_new_fmt" for s in app.selectbox)
        _button(app, T["pl_link_btn"]).click().run()

    assert not app.exception and not picker_shown   # an old-format folder keeps its own format
    pl = load_playlist(old)
    assert (pl.playlist_id, pl.default_format, pl.default_quality) == ("PL1", "mp3", "vbr2")
    assert pl.items["youtube a"].file == "01 - Title a.mp3" and pl.items["youtube b"].state == "missing"
    assert any(T["pl_dl_missing"].format(n=1) == b.label for b in app.button)


def test_new_playlist_takes_the_format_chosen_when_creating_it(tmp_path, monkeypatch):
    with _Env(tmp_path, monkeypatch, fetch_result=(_info(["a"]), "")) as env:
        app = AppTest.from_string(APP, default_timeout=30).run()
        app.text_input(key="pl_load_url").input("https://www.youtube.com/playlist?list=PL1").run()
        _button(app, T["pl_load_btn"]).click().run()
        app.run()
        prefilled = app.selectbox(key="pl_new_fmt").value
        app.selectbox(key="pl_new_fmt").set_value("mp3").run()
        app.selectbox(key="pl_new_q_audio").set_value("vbr2").run()
        _button(app, T["pl_create_btn"]).click().run()

    assert not app.exception and prefilled == DownloadConfig().video_container
    pl = load_playlist(env.out / "My list")
    assert (pl.default_format, pl.default_quality) == ("mp3", "vbr2")


def test_set_item_settings_follows_the_playlist_default(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="mp3"), _info(["a"]))
    set_item_settings(pl, "youtube a", fmt="mp4")
    assert (pl.items["youtube a"].format, pl.effective(pl.items["youtube a"])) == ("mp4", ("mp4", "best"))
    set_item_settings(pl, "youtube a", quality="720p")
    assert pl.items["youtube a"].quality == "720p"
    assert not set_item_settings(pl, "youtube a", quality="vbr2")   # audio quality on a video format
    assert pl.items["youtube a"].quality == "720p"
    set_item_settings(pl, "youtube a", fmt="mp3")      # back to the default kind and format
    assert (pl.items["youtube a"].format, pl.items["youtube a"].quality) == (None, None)


def test_pending_changes_are_listed_and_can_be_undone(tmp_path, monkeypatch):
    with _Env(tmp_path, monkeypatch) as env:
        folder = env.out / "My list"
        env.store.create(folder, DownloadConfig(mode="audio", audio_format="mp3"), _info(["a", "b"]))
        env.store.update(folder, lambda pl: set_item_settings(pl, "youtube a", fmt="mp4"))
        app = AppTest.from_string(APP, default_timeout=30).run()
        _button(app, T["pl_open_btn"]).click().run()
        assert any(e.label == T["pl_changes_header"].format(n=1) for e in app.expander)
        _button(app, T["pl_changes_undo_all"]).click().run()

    assert not app.exception
    item = load_playlist(folder).items["youtube a"]
    assert (item.format, item.previous) == (None, None)
    assert not any(e.label.startswith("📝") for e in app.expander)


def test_undo_all_after_a_default_change_restores_the_default(tmp_path, monkeypatch):
    def downloaded(pl):
        for item in pl.items.values():
            item.state, item.downloaded_with = DONE, {"format": "mp3", "quality": "vbr0"}

    with _Env(tmp_path, monkeypatch) as env:
        folder = env.out / "My list"
        env.store.create(folder, DownloadConfig(mode="audio", audio_format="mp3"), _info(["a", "b"]))
        env.store.update(folder, downloaded)
        env.store.update(folder, lambda pl: set_defaults(pl, "m4a", "vbr0", {}))
        app = AppTest.from_string(APP, default_timeout=30).run()
        _button(app, T["pl_open_btn"]).click().run()
        assert any(e.label == T["pl_changes_header"].format(n=2) for e in app.expander)
        _button(app, T["pl_changes_undo_all"]).click().run()

    assert not app.exception
    pl = load_playlist(folder)
    assert (pl.default_format, pl.previous_defaults) == ("mp3", None)
    assert all(i.format is None and i.quality is None for i in pl.items.values())   # no 📌 left


def test_audio_size_estimates():
    assert size_estimate("mp3", "cbr320", T) == "≈ 2,4 Mo/min"       # exact for a constant bitrate
    assert size_estimate("mp3", "vbr0", T) == "≈ 1,2–1,8 Mo/min"     # measured: speech to music
    assert size_estimate("mp3", "vbr9", T) == "≈ 0,35–0,5 Mo/min"
    assert size_estimate("opus", "vbr9", T) == "≈ 0,8–1,0 Mo/min"    # copied: the quality does not matter
    assert size_estimate("wav", "vbr0", T) == "≈ 11,5 Mo/min"
    assert size_estimate("mp4", "best", T) == "" and size_estimate("vorbis", "vbr0", T) == ""

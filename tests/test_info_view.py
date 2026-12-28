from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.config import DownloadConfig
from src.downloader import fetch_video_info
from src.ui.i18n.fr import STRINGS as T

APP = """
from src.config import DownloadConfig
from src.ui import info_view

info = {{"_type": "playlist", "title": "Music", "id": "PL1", "uploader": "Me", "extractor_key": "YoutubeTab",
         "webpage_url": "https://example.com/pl", "playlist_count": 2,
         "entries": [{{"title": "Song A", "duration": 65, "url": "https://example.com/a"}},
                     {{"title": "Song B", "duration": 120, "url": "https://example.com/b"}}]}}
info_view.render_info("https://example.com/pl", DownloadConfig(no_playlist={no_playlist}), (info, ""))
"""


def test_playlist_url_shows_count_total_duration_and_items():
    app = AppTest.from_string(APP.format(no_playlist=False)).run()
    assert not app.exception
    text = " ".join(m.value for m in app.markdown)
    assert T["info_playlist_badge"].format(n=2) in text
    assert "3m 05s" in text  # 65 s + 120 s
    assert any(c.value == T["info_playlist_download_hint"] for c in app.caption)
    assert app.expander[0].label == T["info_playlist_entries"].format(n=2)
    assert list(app.dataframe[0].value[T["info_title"]]) == ["Song A", "Song B"]


def test_playlist_only_link_warns_when_single_video_is_on():
    app = AppTest.from_string(APP.format(no_playlist=True)).run()
    assert any(c.value == T["info_playlist_no_playlist_hint"] for c in app.caption)


def test_info_lists_playlists_flat_and_follows_the_single_video_option():
    class Done:
        returncode, stdout, stderr = 0, '{"_type": "video"}', ""

    with patch("src.downloader._run", return_value=Done()) as run:
        fetch_video_info("u", DownloadConfig(no_playlist=False))
        fetch_video_info("u", DownloadConfig(no_playlist=True))
    playlist_args, video_args = (call.args[0] for call in run.call_args_list)
    assert "--flat-playlist" in playlist_args and "--no-playlist" not in playlist_args
    assert "--no-playlist" in video_args


def test_unreadable_playlist_is_flagged_and_explained():
    class FellBack:
        returncode, stdout = 0, '{"_type": "video", "title": "V"}'
        stderr = "WARNING: [youtube:tab] Unable to recognize playlist. Downloading just video QJJYpsA5tv8\n"

    with patch("src.downloader._run", return_value=FellBack()):
        info, _ = fetch_video_info("u", DownloadConfig(no_playlist=False))
    assert info["playlist_unreadable"]

    app = AppTest.from_string(
        "from src.config import DownloadConfig\n"
        "from src.ui import info_view\n"
        f"info = {{'_type': 'video', 'title': 'V', 'playlist_unreadable': True}}\n"
        "info_view.render_info('u', DownloadConfig(no_playlist=False), (info, ''))\n"
    ).run()
    assert not app.exception
    assert "privée, supprimée ou introuvable" in app.warning[0].value
    assert "cookies" in app.warning[0].value


def test_info_card_estimates_the_size_with_the_current_format():
    info = {"_type": "video", "title": "V", "id": "v", "duration": 600, "formats": [
        {"vcodec": "none", "acodec": "opus", "abr": 106, "filesize": 8_000_000},
        {"vcodec": "none", "acodec": "mp4a.40.2", "abr": 129, "filesize": 10_000_000},
        {"vcodec": "avc1.640028", "acodec": "none", "height": 1080, "fps": 30, "filesize": 250_000_000},
    ]}
    app = AppTest.from_string(
        "from src.config import DownloadConfig\nfrom src.ui import info_view\n"
        f"info = {info!r}\n"
        "info_view.render_info('u', DownloadConfig(), (info, ''), current=DownloadConfig(quality='1080p'))\n"
        "info_view.render_info('u', DownloadConfig(), (info, ''), "
        "current=DownloadConfig(mode='audio', audio_format='mp3', audio_quality='320K'))\n"
    ).run()
    text = " ".join(m.value for m in app.markdown)
    assert "mp4 1080p ≈ 260 Mo · mkv 1080p ≈ 258 Mo · webm —" in text
    assert "mp3 · 320 Kbps (CBR)) :** ≈ 24 Mo" in text       # 320 kbps × 10 min

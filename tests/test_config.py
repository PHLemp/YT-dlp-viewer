from src.config import DownloadConfig, changed_fields


def test_config_round_trips_through_history_and_ignores_bad_values():
    cfg = DownloadConfig(output_dir="D:/Music", mode="audio", audio_quality="128K", use_cookies=True)
    assert DownloadConfig.from_dict(cfg.to_dict()) == cfg
    assert "output_tpl" not in cfg.to_dict()
    damaged = DownloadConfig.from_dict({"mode": "karaoke", "quality": 720, "unknown": 1, "rate_limit": "2M"})
    assert damaged == DownloadConfig(rate_limit="2M")


def test_changed_fields_lists_only_settings_that_matter():
    video = DownloadConfig(quality="720p")
    # audio-only settings do not matter between two video downloads
    assert changed_fields(video, DownloadConfig(quality="best", audio_format="flac")) == ["quality"]
    assert changed_fields(video, video) == []
    with_cookies = DownloadConfig(quality="720p", use_cookies=True, cookies_browser="firefox")
    assert changed_fields(video, with_cookies) == ["use_cookies", "cookies_browser"]
    audio = DownloadConfig(mode="audio", audio_format="flac")
    assert set(changed_fields(video, audio)) == {"mode", "audio_format", "quality"}

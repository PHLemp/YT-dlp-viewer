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


def test_format_fallback_is_validated_and_only_matters_for_webm():
    assert DownloadConfig.from_dict({"format_fallback": "bogus"}).format_fallback == "fail"
    assert DownloadConfig.from_dict({"format_fallback": "container"}).format_fallback == "container"
    lenient = {"format_fallback": "container"}
    assert changed_fields(DownloadConfig(), DownloadConfig(**lenient)) == []
    webm = {"video_container": "webm"}
    assert changed_fields(DownloadConfig(**webm), DownloadConfig(**webm, **lenient)) == ["format_fallback"]


def test_old_audio_format_names_are_renamed():
    assert DownloadConfig.from_dict({"mode": "audio", "audio_format": "aac"}).audio_format == "m4a"
    assert DownloadConfig.from_dict({"mode": "audio", "audio_format": "vorbis"}).audio_format == "vorbis"

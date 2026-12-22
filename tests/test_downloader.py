from dataclasses import replace
from pathlib import Path

from src.config import DownloadConfig
from src.downloader import (
    AGE_RESTRICTED,
    COOKIES_FAILED,
    PlaylistProgress,
    ProbeResult,
    archive_path,
    build_download_cmd,
    classify_error,
    legacy_archive_path,
    list_formats_cmd,
    parse_progress,
    parse_site_wait,
    pending_indices,
    items_spec,
    playlist_args,
    resolve_output_path,
    unavailable_archive_id,
)
from src.utils import sanitize_dirname


def _probe(tmp_path: Path, name: str) -> ProbeResult:
    return ProbeResult(title="Video", filename=tmp_path / name)


def test_resolve_without_conflict_uses_default_template(tmp_path):
    cfg = DownloadConfig(output_dir=str(tmp_path))
    assert resolve_output_path(cfg, _probe(tmp_path, "Video.mp4")).endswith("%(title)s.%(ext)s")


def test_resolve_detects_merged_container_when_probe_reports_other_ext(tmp_path):
    (tmp_path / "Video.mp4").touch()
    cfg = DownloadConfig(output_dir=str(tmp_path), video_container="mp4")
    tpl = resolve_output_path(cfg, _probe(tmp_path, "Video.webm"))
    assert tpl.endswith("Video (1).%(ext)s")


def test_resolve_uses_real_audio_extension(tmp_path):
    (tmp_path / "Video.m4a").touch()
    cfg = DownloadConfig(output_dir=str(tmp_path), mode="audio", audio_format="aac")
    assert resolve_output_path(cfg, _probe(tmp_path, "Video.webm")).endswith("Video (1).%(ext)s")


def test_resolve_increments_counter(tmp_path):
    for name in ("Video.mp4", "Video (1).mp4", "Video (2).webm"):
        (tmp_path / name).touch()
    cfg = DownloadConfig(output_dir=str(tmp_path))
    assert resolve_output_path(cfg, _probe(tmp_path, "Video.webm")).endswith("Video (3).%(ext)s")


def test_resolve_escapes_percent_signs(tmp_path):
    (tmp_path / "100% fun.mp4").touch()
    cfg = DownloadConfig(output_dir=str(tmp_path))
    assert resolve_output_path(cfg, _probe(tmp_path, "100% fun.mp4")).endswith("100%% fun (1).%(ext)s")


def test_audio_cmd_ignores_subtitles_and_extracts_audio():
    cfg = DownloadConfig(mode="audio", audio_format="opus", write_subs=True, embed_subs=True)
    cmd = build_download_cmd("https://example.com/v", cfg)
    assert cmd[cmd.index("--audio-format") + 1] == "opus"
    assert "-x" in cmd
    assert "--write-subs" not in cmd and "--merge-output-format" not in cmd


def test_video_cmd_uses_output_template_and_container():
    cfg = DownloadConfig(video_container="mkv", output_tpl="X.%(ext)s", rate_limit=" 2M ")
    cmd = build_download_cmd("https://example.com/v", cfg)
    assert cmd[cmd.index("--merge-output-format") + 1] == "mkv"
    assert cmd[cmd.index("-o") + 1] == "X.%(ext)s"
    assert cmd[cmd.index("-r") + 1] == "2M"
    assert cmd[-1] == "https://example.com/v"
    assert cmd[cmd.index("--encoding") + 1] == "utf-8"


def test_parse_progress():
    assert parse_progress("[download]  42.5% of 10.00MiB at 1.00MiB/s ETA 00:05") == 42.5
    assert parse_progress("[Merger] Merging formats") is None


def test_sanitize_dirname():
    assert sanitize_dirname('My: "Playlist"?. ') == "My   Playlist"
    assert sanitize_dirname("???") == "Playlist"


def test_browser_cookies_only_when_enabled():
    on = DownloadConfig(use_cookies=True, cookies_browser="brave")
    off = DownloadConfig(use_cookies=False, cookies_browser="brave")
    for cmd in (build_download_cmd("u", on), list_formats_cmd("u", on)):
        assert cmd[cmd.index("--cookies-from-browser") + 1] == "brave"
    for cmd in (build_download_cmd("u", off), list_formats_cmd("u", off), list_formats_cmd("u")):
        assert "--cookies-from-browser" not in cmd


def test_classify_error():
    age = ("ERROR: [youtube] VK5EAkdUyhk: Sign in to confirm your age. This video may be inappropriate "
           "for some users. Use --cookies-from-browser or --cookies for the authentication.")
    assert classify_error(age) == AGE_RESTRICTED
    assert classify_error("ERROR: Could not copy Chrome cookie database. See …") == COOKIES_FAILED
    assert classify_error("ERROR: Failed to decrypt with DPAPI") == COOKIES_FAILED
    assert classify_error("ERROR: [youtube] x: Video unavailable") is None
    assert classify_error("WARNING: confirm your age") is None


def test_pending_indices_excludes_archived_entries():
    entries = [
        {"id": "a", "ie_key": "Youtube"},
        {"id": "b", "ie_key": "Youtube"},
        None,                               # deleted entry: kept, yt-dlp decides
        {"id": "d", "ie_key": "Youtube"},
    ]
    assert pending_indices(entries, 4, {"youtube a", "youtube d"}) == (2, 3)
    assert pending_indices([], 3, {"youtube a"}) == (1, 2, 3)


def test_items_spec_compresses_ranges():
    assert items_spec([3, 4, 5, 7, 9, 10]) == "3:5,7,9:10"
    assert items_spec([8]) == "8"


def test_parse_site_wait():
    assert parse_site_wait("[download] Sleeping 5.00 seconds as required by the site...") == 5.0
    assert parse_site_wait("[download] Sleeping 7.31 seconds ...") is None


def test_rate_limit_and_captcha_messages_count_as_throttling():
    p = PlaylistProgress()
    for i in range(1, 4):
        _feed(
            p,
            f"[download] Downloading item {i} of 9",
            "ERROR: [youtube] x: Video unavailable. This content isn't available, try again later."
            if i != 2 else "ERROR: [youtube] x: YouTube is requiring a captcha challenge before playback",
        )
    assert p.rate_limited and p.slowdown
    assert p.unavailable_ids == []


def test_playlist_args_use_per_format_archive_and_are_placed_before_url(tmp_path):
    cfg = DownloadConfig(output_dir=str(tmp_path), mode="audio", audio_format="aac")
    cmd = build_download_cmd("https://example.com/pl", cfg, playlist_args(cfg))
    archive = cmd[cmd.index("--download-archive") + 1]
    assert archive == str(tmp_path / ".yt-dlp-archive-audio-0-m4a.txt")
    assert "--force-overwrites" in cmd and "--sleep-interval" in cmd
    assert cmd[-1] == "https://example.com/pl"


def test_archive_depends_on_quality_so_a_better_quality_is_downloaded_again(tmp_path):
    video = DownloadConfig(output_dir=str(tmp_path), quality="720p")
    assert archive_path(video) != archive_path(replace(video, quality="best"))
    audio = DownloadConfig(output_dir=str(tmp_path), mode="audio", audio_quality="128K")
    assert archive_path(audio) != archive_path(replace(audio, audio_quality="0"))
    assert legacy_archive_path(video) == str(tmp_path / ".yt-dlp-archive-video-mp4.txt")


def _feed(progress: PlaylistProgress, *lines: str) -> None:
    for line in lines:
        progress.feed(line)


def test_playlist_progress_counts_items():
    p = PlaylistProgress()
    _feed(
        p,
        "[download] Downloading item 1 of 4",
        "[download] abc: has already been recorded in the archive",
        "[download] Downloading item 2 of 4",
        r"[download] Destination: C:\Music\Mix\02 - Song.webm",
        "[download]  50.0% of 3.00MiB",
    )
    assert (p.current, p.total, p.current_title) == (2, 4, "02 - Song")
    assert p.overall_percent(50.0) == 100 * 1.5 / 4
    _feed(
        p,
        "[download] Downloading item 3 of 4",
        "ERROR: [youtube] xyz: Requested format is not available",
        "[download] Downloading item 4 of 4",
    )
    p.finish()
    assert (p.ok, p.skipped, p.failed) == (2, 1, 1)
    assert p.errors == ["#3 ERROR: [youtube] xyz: Requested format is not available"]
    assert not p.rate_limited


def test_unavailable_archive_id():
    gone = (
        "ERROR: [youtube] hFMbuzHxOR4: Video unavailable. This video is not available",
        "ERROR: [youtube] a-b_c: Private video. Sign in if you've been granted access to this video",
        "ERROR: [youtube] abc: Video unavailable. This video has been removed by the uploader",
    )
    assert [unavailable_archive_id(line) for line in gone] == ["youtube hFMbuzHxOR4", "youtube a-b_c", "youtube abc"]
    for line in (
        "ERROR: [youtube] abc: Video unavailable. This content isn't available, try again later.",
        "ERROR: [youtube] abc: Video unavailable. The uploader has not made this video available in your country",
        "ERROR: [youtube] abc: Sign in to confirm your age.",
        "ERROR: [youtube] abc: Requested format is not available",
    ):
        assert unavailable_archive_id(line) is None


def test_playlist_progress_collects_unavailable_items():
    p = PlaylistProgress()
    _feed(
        p,
        "[download] Downloading item 1 of 3",
        "ERROR: [youtube] hFMbuzHxOR4: Video unavailable. This video is not available",
        "[download] Downloading item 2 of 3",
        "ERROR: [youtube] zzz: Video unavailable. This content isn't available, try again later.",
        "[download] Downloading item 3 of 3",
    )
    p.finish()
    assert (p.ok, p.unavailable, p.failed) == (1, 1, 1)
    assert p.unavailable_ids == ["youtube hFMbuzHxOR4"]


def test_playlist_progress_aborts_after_consecutive_throttled_items():
    p = PlaylistProgress()
    for i in range(1, 4):
        _feed(
            p,
            f"[download] Downloading item {i} of 9",
            "ERROR: [youtube] id: Sign in to confirm you’re not a bot.",
            "ERROR: [youtube] id: HTTP Error 429: Too Many Requests",
        )
        assert p.rate_limited == (i == 3)


def test_playlist_progress_successful_item_resets_throttle_streak():
    p = PlaylistProgress()
    _feed(
        p,
        "[download] Downloading item 1 of 9", "ERROR: HTTP Error 429",
        "[download] Downloading item 2 of 9", "ERROR: HTTP Error 429",
        "[download] Downloading item 3 of 9",
        "[download] Downloading item 4 of 9", "ERROR: HTTP Error 429",
    )
    assert not p.rate_limited

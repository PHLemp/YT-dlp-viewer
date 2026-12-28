from pathlib import Path

from src.config import DownloadConfig
from src.constants import FALLBACK_CONTAINER
from src.downloader import (
    AGE_RESTRICTED,
    COOKIES_FAILED,
    DONE_MARKER,
    FORMAT_UNAVAILABLE,
    OUTCOME_FAILED,
    OUTCOME_OK,
    OUTCOME_UNAVAILABLE,
    PlaylistProgress,
    ProbeResult,
    build_download_cmd,
    build_items_cmd,
    classify_error,
    list_formats_cmd,
    estimate_size,
    max_heights,
    parse_done,
    parse_progress,
    parse_site_wait,
    resolve_output_path,
    unavailable_archive_id,
)
from src.utils import sanitize_dirname


FILTERED = "[download] My video does not pass filter (ext=webm), skipping .."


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
    assert classify_error(FILTERED) == FORMAT_UNAVAILABLE
    assert classify_error("ERROR: [youtube] x: Requested format is not available. Use --list-formats") \
        == FORMAT_UNAVAILABLE


def test_webm_is_checked_before_downloading_and_may_fall_back_to_mkv():
    strict = build_download_cmd("u", DownloadConfig(video_container="webm", quality="1080p"))
    assert strict[strict.index("--merge-output-format") + 1] == "webm/mkv"
    assert strict[strict.index("--match-filters") + 1] == "ext=webm"
    lenient = build_download_cmd("u", DownloadConfig(video_container="webm", format_fallback=FALLBACK_CONTAINER))
    assert lenient[lenient.index("--merge-output-format") + 1] == "webm/mkv"
    assert "--match-filters" not in lenient
    mp4 = build_download_cmd("u", DownloadConfig(video_container="mp4"))
    assert mp4[mp4.index("-S") + 1] == "res,fps,vcodec:h264,acodec:aac" and "--match-filters" not in mp4


def test_thumbnail_is_only_embedded_in_formats_that_support_it():
    cases = [
        (DownloadConfig(), True), (DownloadConfig(video_container="webm"), False),
        (DownloadConfig(mode="audio", audio_format="wav"), False), (DownloadConfig(mode="audio", audio_format="aac"), True),
    ]
    for cfg, embedded in cases:
        cmd = build_download_cmd("u", DownloadConfig(**{**cfg.to_dict(), "embed_thumbnail": True}))
        assert ("--embed-thumbnail" in cmd) == embedded, cfg


def test_max_heights_per_container():
    formats = [
        {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none", "height": 180},
        {"format_id": "140", "vcodec": "none", "acodec": "mp4a.40.2"},
        {"format_id": "251", "vcodec": "none", "acodec": "opus"},
        {"format_id": "137", "vcodec": "avc1.640028", "acodec": "none", "height": 1080},
        {"format_id": "243", "vcodec": "vp9", "acodec": "none", "height": 360},
    ]
    assert max_heights(formats) == {"mp4": 1080, "mkv": 1080, "webm": 360}
    assert max_heights([f for f in formats if f["format_id"] != "251"])["webm"] == 0   # no Opus/Vorbis audio
    assert max_heights([]) == {"mp4": 0, "mkv": 0, "webm": 0}


def test_parse_site_wait():
    assert parse_site_wait("[download] Sleeping 5.00 seconds as required by the site...") == 5.0
    assert parse_site_wait("[download] Sleeping 7.31 seconds ...") is None


def _start(n: int) -> str:
    return f"[youtube] Extracting URL: https://y/{n}"


def test_rate_limit_and_captcha_messages_count_as_throttling():
    p = PlaylistProgress()
    for i in range(1, 4):
        _feed(
            p,
            _start(i),
            "ERROR: [youtube] x: Video unavailable. This content isn't available, try again later."
            if i != 2 else "ERROR: [youtube] x: YouTube is requiring a captcha challenge before playback",
        )
    assert p.rate_limited and p.slowdown
    assert p.unavailable == 0


def test_items_cmd_gives_the_urls_without_index_nor_archive(tmp_path):
    cfg = DownloadConfig(output_dir=str(tmp_path), mode="audio", audio_format="aac", no_playlist=False)
    cmd = build_items_cmd(["https://y/a", "https://y/b"], cfg)
    assert cmd[-2:] == ["https://y/a", "https://y/b"]
    assert cmd[cmd.index("-o") + 1] == str(tmp_path / "%(title)s.%(ext)s")
    assert "--no-playlist" in cmd and "--force-overwrites" in cmd and "--sleep-interval" in cmd
    assert "--download-archive" not in cmd and "--playlist-items" not in cmd
    assert cmd[cmd.index("--print") + 1].startswith(f"after_move:{DONE_MARKER} ")
    with_id = build_items_cmd(["u"], cfg, with_id=True)
    assert with_id[with_id.index("-o") + 1].endswith("%(title)s [%(id)s].%(ext)s")


def test_parse_done():
    assert parse_done(f"{DONE_MARKER} Youtube ab-c C:\\Music\\My song.mp3") == ("youtube ab-c", "C:\\Music\\My song.mp3")
    assert parse_done("[download] 100% of 1MiB") is None


def _feed(progress: PlaylistProgress, *lines: str) -> None:
    for line in lines:
        progress.feed(line)


def test_playlist_progress_tracks_items_by_url():
    p = PlaylistProgress(
        total=4, skipped=1, urls={f"https://y/{n}": f"youtube v{n}" for n in (2, 3, 4)},
        titles={"youtube v2": "Song two"},
    )
    _feed(
        p,
        _start(2),
        "[youtube] Extracting URL: https://other/redirect",   # nested extraction: same item
        "[download]  50.0% of 3.00MiB",
    )
    assert (p.current, p.current_key, p.current_title) == (2, "youtube v2", "Song two")
    assert p.overall_percent(50.0) == 100 * 1.5 / 4
    _feed(
        p,
        r"[download] Destination: C:\Music\Mix\Song two.webm",
        f"{DONE_MARKER} Youtube v2 C:\\Music\\Mix\\Song two.mp3",
        _start(3),
        "ERROR: [youtube] v3: Requested format is not available",
        _start(4),
    )
    p.finish()
    assert (p.ok, p.skipped, p.failed) == (2, 1, 1)
    assert p.errors == ["#3 ERROR: [youtube] v3: Requested format is not available"]
    results, files = p.take_results()
    assert results == {
        "youtube v2": (OUTCOME_OK, ""),
        "youtube v3": (OUTCOME_FAILED, "ERROR: [youtube] v3: Requested format is not available"),
        "youtube v4": (OUTCOME_OK, ""),
    }
    assert files == {"youtube v2": "C:\\Music\\Mix\\Song two.mp3"}
    assert p.take_results() == ({}, {})


def test_playlist_progress_counts_an_item_skipped_for_its_format_as_failed():
    p = PlaylistProgress(total=2, urls={f"https://y/{n}": f"youtube v{n}" for n in (1, 2)})
    _feed(p, _start(1), FILTERED, _start(2), f"{DONE_MARKER} Youtube v2 C:\\x\\v2.webm")
    p.finish()
    assert (p.ok, p.failed) == (1, 1)
    assert p.take_results()[0]["youtube v1"] == (OUTCOME_FAILED, FILTERED)
    assert p.errors == ["#1 " + FILTERED]


def test_playlist_progress_recognises_urls_shortened_by_ytdlp():
    url = "https://site.example/video/" + "x" * 150
    p = PlaylistProgress(urls={url: "site v1"})
    assert p.feed(f"[site] Extracting URL: {url[:97]}...{url[-20:]}")
    assert p.current_key == "site v1"


def test_unavailable_archive_id():
    gone = (
        "ERROR: [youtube] hFMbuzHxOR4: Video unavailable. This video is not available",
        "ERROR: [youtube] a-b_c: Private video. Sign in if you've been granted access to this video",
        "ERROR: [youtube] abc: Video unavailable. This video has been removed by the uploader",
        "ERROR: [youtube] AAAAAAAAAAA: This video is unavailable",
    )
    assert [unavailable_archive_id(line) for line in gone] == [
        "youtube hFMbuzHxOR4", "youtube a-b_c", "youtube abc", "youtube AAAAAAAAAAA",
    ]
    for line in (
        "ERROR: [youtube] abc: Video unavailable. This content isn't available, try again later.",
        "ERROR: [youtube] abc: Video unavailable. The uploader has not made this video available in your country",
        "ERROR: [youtube] abc: Sign in to confirm your age.",
        "ERROR: [youtube] abc: Requested format is not available",
    ):
        assert unavailable_archive_id(line) is None


def test_playlist_progress_collects_unavailable_items():
    p = PlaylistProgress(urls={f"https://y/{n}": f"youtube v{n}" for n in (1, 2, 3)})
    _feed(
        p,
        _start(1),
        "ERROR: [youtube] hFMbuzHxOR4: Video unavailable. This video is not available",
        _start(2),
        "ERROR: [youtube] zzz: Video unavailable. This content isn't available, try again later.",
        _start(3),
    )
    p.finish()
    assert (p.ok, p.unavailable, p.failed) == (1, 1, 1)
    assert p.take_results()[0]["youtube v1"][0] == OUTCOME_UNAVAILABLE


def test_playlist_progress_aborts_after_consecutive_throttled_items():
    p = PlaylistProgress()
    for i in range(1, 4):
        _feed(
            p,
            _start(i),
            "ERROR: [youtube] id: Sign in to confirm you’re not a bot.",
            "ERROR: [youtube] id: HTTP Error 429: Too Many Requests",
        )
        assert p.rate_limited == (i == 3)


def test_playlist_progress_successful_item_resets_throttle_streak():
    p = PlaylistProgress()
    _feed(
        p,
        _start(1), "ERROR: HTTP Error 429",
        _start(2), "ERROR: HTTP Error 429",
        _start(3),
        _start(4), "ERROR: HTTP Error 429",
    )
    assert not p.rate_limited


# Formats of a video offered in AV1, VP9 and H.264 (sizes in bytes)
_FORMATS = [
    {"vcodec": "none", "acodec": "mp4a.40.2", "abr": 129, "filesize": 10},
    {"vcodec": "none", "acodec": "opus", "abr": 106, "filesize": 8},
    {"vcodec": "avc1.640028", "acodec": "none", "height": 1080, "fps": 60, "filesize": 2500, "protocol": "https"},
    {"vcodec": "av01.0.09M.08", "acodec": "none", "height": 1080, "fps": 60, "filesize": 1200, "protocol": "https"},
    {"vcodec": "vp9", "acodec": "none", "height": 1080, "fps": 30, "filesize": 900, "protocol": "https"},
    {"vcodec": "avc1.4D401F", "acodec": "none", "height": 720, "fps": 30, "filesize": 800, "protocol": "https"},
]


def test_estimate_size_follows_the_codec_choice_of_each_container():
    assert estimate_size(_FORMATS, "mp4", None) == (1080, 2500 + 10)     # H.264 + AAC, 60 fps first
    assert estimate_size(_FORMATS, "mkv", None) == (1080, 1200 + 8)      # AV1 + Opus
    assert estimate_size(_FORMATS, "webm", None) == (1080, 1200 + 8)
    assert estimate_size(_FORMATS, "webm", 720) is None                  # only H.264 at 720p
    assert estimate_size(_FORMATS, "mp4", 720) == (720, 800 + 10)
    assert estimate_size([], "mp4", None) is None

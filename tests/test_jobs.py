import sys
import time

from src.config import DownloadConfig
from src.downloader import DownloadPlan
from src.history import HistoryStore
from src.constants import FAST_HOURLY_GUARD_GUEST
from src.jobs import CANCELLED, DONE, ERROR_YTDLP_MISSING, FAILED, PARTIAL, DownloadManager
from src.pacing import FAST, SLOW, AdaptivePacer

SUCCESS_SCRIPT = "print('[download]  50.0% of 1MiB'); print('[download] 100% of 1MiB')"
SLOW_SCRIPT = "import time\nprint('[download]   1.0% of 1MiB', flush=True)\ntime.sleep(30)"
PARTIAL_PLAYLIST_SCRIPT = (
    "import sys\n"
    "print('[download] Downloading item 1 of 2')\n"
    "print('[download] 100% of 1MiB')\n"
    "print('[download] Downloading item 2 of 2')\n"
    "print('ERROR: [youtube] x: Requested format is not available')\n"
    "sys.exit(1)"
)
UNAVAILABLE_PLAYLIST_SCRIPT = (
    "import sys\n"
    "print('[download] Downloading item 1 of 3')\n"
    "print('ERROR: [youtube] hFMbuzHxOR4: Video unavailable. This video is not available')\n"
    "print('[download] Downloading item 2 of 3')\n"
    "print('ERROR: [youtube] old: Private video. Sign in if you have been granted access')\n"
    "print('[download] Downloading item 3 of 3')\n"
    "print('[download] 100% of 1MiB')\n"
    "sys.exit(1)"
)
THROTTLED_PLAYLIST_SCRIPT = (
    "import time\n"
    "for i in range(1, 4):\n"
    "    print(f'[download] Downloading item {i} of 50', flush=True)\n"
    "    print('ERROR: [youtube] x: HTTP Error 429: Too Many Requests', flush=True)\n"
    "time.sleep(30)"
)


def _manager(tmp_path, cmd, playlist_count=0):
    def planner(url, cfg):
        return DownloadPlan(
            cmd=cmd, title="T", output_dir=str(tmp_path / "out"),
            playlist_name="P" if playlist_count else "", playlist_count=playlist_count,
            archive=str(tmp_path / "out" / "archive.txt") if playlist_count else "",
        )
    return DownloadManager(HistoryStore(tmp_path / "history.json"), planner=planner)


def _wait_finished(manager, timeout=15.0):
    deadline = time.monotonic() + timeout
    while manager.has_active():
        assert time.monotonic() < deadline, "job did not finish"
        time.sleep(0.05)


def test_successful_job_is_recorded(tmp_path):
    manager = _manager(tmp_path, [sys.executable, "-c", SUCCESS_SCRIPT])
    (job,), batch = manager.submit(["https://example.com/v"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert batch is None
    assert job.status == DONE and job.progress == 100.0
    assert (tmp_path / "out").is_dir()
    entry = HistoryStore(tmp_path / "history.json").all()[0]
    assert entry["status"] == "✅" and entry["id"] == job.id and "50.0%" in entry["output"]


def test_batch_uses_subfolder(tmp_path):
    manager = _manager(tmp_path, [sys.executable, "-c", "pass"])
    jobs, batch = manager.submit(["u1", "u2"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert batch and "Batch - " in batch
    assert all(job.cfg.output_dir == batch for job in jobs)


def test_running_job_can_be_cancelled(tmp_path):
    manager = _manager(tmp_path, [sys.executable, "-c", SLOW_SCRIPT])
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    deadline = time.monotonic() + 10
    while not job.log:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    manager.cancel(job.id)
    _wait_finished(manager)
    assert job.status == CANCELLED
    assert HistoryStore(tmp_path / "history.json").all()[0]["status"] == "⏹️"


def test_missing_binary_is_reported(tmp_path):
    manager = _manager(tmp_path, [str(tmp_path / "missing-yt-dlp.exe")])
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert job.status == FAILED and job.error == ERROR_YTDLP_MISSING


def test_playlist_with_failed_items_is_partial(tmp_path):
    manager = _manager(tmp_path, [sys.executable, "-c", PARTIAL_PLAYLIST_SCRIPT], playlist_count=2)
    cfg = DownloadConfig(output_dir=str(tmp_path), quality="720p", use_cookies=True)
    (job,), _ = manager.submit(["u"], cfg)
    _wait_finished(manager)
    assert job.status == PARTIAL
    assert (job.playlist.ok, job.playlist.failed) == (1, 1)
    entry = HistoryStore(tmp_path / "history.json").all()[0]
    assert entry["status"] == "⚠️"
    assert entry["summary"]["playlist"] == {
        "total": 2, "ok": 1, "skipped": 0, "unavailable": 0, "failed": 1, "rate_limited": False,
    }
    assert entry["summary"]["errors"] == ["#2 ERROR: [youtube] x: Requested format is not available"]
    assert DownloadConfig.from_dict(entry["config"]) == cfg


def test_failed_single_video_keeps_its_error_lines(tmp_path):
    script = "import sys\nprint('ERROR: [youtube] abc: Sign in to confirm your age')\nsys.exit(1)"
    manager = _manager(tmp_path, [sys.executable, "-c", script])
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    summary = HistoryStore(tmp_path / "history.json").all()[0]["summary"]
    assert job.status == FAILED and "playlist" not in summary
    assert summary["errors"] == ["ERROR: [youtube] abc: Sign in to confirm your age"]
    assert summary["returncode"] == 1 and summary["error_kinds"] == ["age_restricted"]


def test_legacy_archive_is_adopted_so_resuming_skips_finished_items(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    legacy, archive = out / "legacy.txt", out / "archive.txt"
    legacy.write_text("youtube done1\n", encoding="utf-8")
    script = f"print(open({str(archive)!r}, encoding='utf-8').read(), end='')"

    def planner(url, cfg):
        return DownloadPlan(
            cmd=[sys.executable, "-c", script], title="T", output_dir=str(out), playlist_name="P",
            playlist_count=1, archive=str(archive), legacy_archive=str(legacy),
        )

    manager = DownloadManager(HistoryStore(tmp_path / "history.json"), planner=planner)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert "youtube done1" in job.log  # yt-dlp saw the adopted archive
    assert legacy.exists()


def test_unavailable_items_are_archived_and_playlist_is_done(tmp_path):
    archive = tmp_path / "out" / "archive.txt"
    archive.parent.mkdir()
    archive.write_text("youtube done1\nyoutube old", encoding="utf-8")  # no trailing newline
    manager = _manager(tmp_path, [sys.executable, "-c", UNAVAILABLE_PLAYLIST_SCRIPT], playlist_count=3)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert job.status == DONE
    assert (job.playlist.ok, job.playlist.unavailable, job.playlist.failed) == (1, 2, 0)
    assert archive.read_text(encoding="utf-8").splitlines() == [
        "youtube done1", "youtube old", "youtube hFMbuzHxOR4",
    ]


def _fast_manager(tmp_path, calls, pending, total, throttled_index=None):
    """Manager whose chunks run a fake yt-dlp; *throttled_index* gets a 429 in fast bursts."""
    def chunk_cmd(pace, items):
        indices = [i for part in items.split(",") for i in (
            range(int(part.split(":")[0]), int(part.split(":")[1]) + 1) if ":" in part else [int(part)])]
        calls.append((pace, items))
        lines = []
        for n, index in enumerate(indices, start=1):
            lines.append(f"[download] Downloading item {n} of {len(indices)}")
            if pace == FAST and index == throttled_index:
                lines.append("WARNING: [download] Got error: HTTP Error 429: Too Many Requests")
                break
            lines.append("[download] 100% of 1MiB")
        script = f"import time\nfor l in {lines!r}: print(l, flush=True)\n"
        if pace == FAST and throttled_index in indices:
            script += "time.sleep(30)"  # must be killed by the manager
        return [sys.executable, "-c", script]

    def planner(url, cfg):
        return DownloadPlan(
            cmd=[], title="T", output_dir=str(tmp_path / "out"), playlist_name="P",
            playlist_count=total, chunk_cmd=chunk_cmd, pending=tuple(pending),
        )

    return DownloadManager(
        HistoryStore(tmp_path / "history.json"), planner=planner,
        pacer_factory=lambda n: AdaptivePacer(n, burst=4, calm=2, recovery=3, cooldown=0),
    )


def test_fast_download_skips_archived_items_and_slows_down_on_429(tmp_path):
    calls = []
    # items 1-2 already in the archive; 429 on playlist item 5 during a burst
    manager = _fast_manager(tmp_path, calls, pending=range(3, 11), total=10, throttled_index=5)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager, timeout=10)
    assert calls == [(FAST, "3:6"), (SLOW, "5:7"), (FAST, "8:10")]
    assert job.status == DONE
    assert (job.playlist.ok, job.playlist.skipped, job.playlist.failed) == (8, 2, 0)
    assert manager.videos_last_hour() == 9  # item 5 was requested twice


def test_fast_download_with_nothing_pending_does_not_run_ytdlp(tmp_path):
    calls = []
    manager = _fast_manager(tmp_path, calls, pending=(), total=5)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert calls == [] and job.status == DONE and job.playlist.skipped == 5


def test_hourly_guard_runs_bursts_at_calm_pace(tmp_path):
    calls = []
    manager = _fast_manager(tmp_path, calls, pending=range(1, 7), total=6)
    manager._note_videos(FAST_HOURLY_GUARD_GUEST)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    assert {pace for pace, _ in calls} == {SLOW}
    assert job.status == DONE and job.playlist.ok == 6


def test_throttled_playlist_is_stopped(tmp_path):
    manager = _manager(tmp_path, [sys.executable, "-c", THROTTLED_PLAYLIST_SCRIPT], playlist_count=50)
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager, timeout=10)
    assert job.status == FAILED and job.playlist.rate_limited
    assert job.playlist.failed == 3

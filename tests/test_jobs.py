import sys
import time

from src.config import DownloadConfig
from src.constants import FAST_HOURLY_GUARD_GUEST
from src.downloader import DONE_MARKER, DownloadPlan, classify_error
from src.history import HistoryStore
from src.jobs import AWAITING, CANCELLED, DONE, ERROR_YTDLP_MISSING, FAILED, PARTIAL, DownloadManager
from src.pacing import FAST, SLOW, AdaptivePacer
from src.playlist import DONE as ITEM_DONE
from src.playlist import FAILED as ITEM_FAILED
from src.playlist import MISSING, OUTDATED, UNAVAILABLE, container_fallback, load_playlist, set_defaults
from src.playlist_store import PlaylistStore

SUCCESS_SCRIPT = "print('[download]  50.0% of 1MiB'); print('[download] 100% of 1MiB')"
SLOW_SCRIPT = "import time\nprint('[download]   1.0% of 1MiB', flush=True)\ntime.sleep(30)"


def _manager(tmp_path, cmd):
    def planner(url, cfg):
        return DownloadPlan(cmd=cmd, title="T", output_dir=str(tmp_path / "out"))
    return DownloadManager(
        HistoryStore(tmp_path / "history.json"), planner=planner, playlists=PlaylistStore(tmp_path / "pl.json"),
    )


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


def test_failed_single_video_keeps_its_error_lines(tmp_path):
    script = "import sys\nprint('ERROR: [youtube] abc: Sign in to confirm your age')\nsys.exit(1)"
    manager = _manager(tmp_path, [sys.executable, "-c", script])
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path)))
    _wait_finished(manager)
    summary = HistoryStore(tmp_path / "history.json").all()[0]["summary"]
    assert job.status == FAILED and "playlist" not in summary
    assert summary["errors"] == ["ERROR: [youtube] abc: Sign in to confirm your age"]
    assert summary["returncode"] == 1 and summary["error_kinds"] == ["age_restricted"]


def test_single_video_skipped_for_its_format_fails(tmp_path):
    line = "[download] V does not pass filter (ext=webm), skipping .."
    manager = _manager(tmp_path, [sys.executable, "-c", f"print({line!r})"])   # yt-dlp exits with 0
    (job,), _ = manager.submit(["u"], DownloadConfig(output_dir=str(tmp_path), video_container="webm"))
    _wait_finished(manager)
    summary = HistoryStore(tmp_path / "history.json").all()[0]["summary"]
    assert job.status == FAILED
    assert summary["error_kinds"] == ["format_unavailable"] and summary["errors"] == [line]


def test_single_video_saved_in_another_container_is_reported(tmp_path):
    script = 'print(\'[Merger] Merging formats into "C:/out/V.mkv"\')'
    manager = _manager(tmp_path, [sys.executable, "-c", script])
    cfg = DownloadConfig(output_dir=str(tmp_path), video_container="webm", format_fallback="container")
    (job,), _ = manager.submit(["u"], cfg)
    _wait_finished(manager)
    assert job.status == DONE
    assert HistoryStore(tmp_path / "history.json").all()[0]["summary"]["fallback_exts"] == ["mkv"]


# ---------------------------------------------------------------------------
# Playlists
# ---------------------------------------------------------------------------

def _info(ids, title="My list", pid="PL1"):
    return {
        "_type": "playlist", "id": pid, "title": title, "extractor_key": "YoutubeTab",
        "webpage_url": f"https://www.youtube.com/playlist?list={pid}",
        "entries": [
            {"id": v, "ie_key": "Youtube", "title": f"Title {v}", "url": f"https://www.youtube.com/watch?v={v}"}
            for v in ids
        ],
    }


def _fake_items_cmd(calls, behaviour):
    """
    Fake yt-dlp for playlist items. *behaviour* maps a video id to "fail",
    "gone" (unavailable), "429" (throttled) or "429-fast" (throttled in fast
    bursts only, the process then hangs until killed); default: downloaded.
    """
    def items_cmd(urls, cfg, pace, with_id):
        ids = [url.rsplit("=", 1)[1] for url in urls]
        calls.append((pace, ids, cfg.final_ext))
        lines, failed, hang = [], False, False
        for url, vid in zip(urls, ids):
            lines.append(("print", f"[youtube] Extracting URL: {url}"))
            kind = behaviour.get(vid, "ok")
            if kind == "429-fast" and pace == FAST:
                lines.append(("print", "WARNING: [download] Got error: HTTP Error 429: Too Many Requests"))
                hang = True
                break
            if kind == "fail":
                lines.append(("print", f"ERROR: [youtube] {vid}: Requested format is not available"))
                failed = True
            elif kind == "gone":
                lines.append(("print", f"ERROR: [youtube] {vid}: Video unavailable. This video is not available"))
                failed = True
            elif kind == "429":
                lines.append(("print", f"ERROR: [youtube] {vid}: HTTP Error 429: Too Many Requests"))
                failed = True
            elif kind == "filtered":   # webm impossible: skipped by --match-filters, exit code 0
                lines.append(("print", f"[download] Title {vid} does not pass filter (ext=webm), skipping .."))
            else:
                path = f"{cfg.output_dir}/{vid}.{'mkv' if kind == 'mkv' else cfg.final_ext}"
                lines.append(("write", path))
                lines.append(("print", "[download] 100% of 1MiB"))
                lines.append(("print", f"{DONE_MARKER} Youtube {vid} {path}"))
        script = "import sys, time\n"
        for action, value in lines:
            script += (f"print({value!r}, flush=True)\n" if action == "print"
                       else f"open({value!r}, 'w').write('x')\n")
        if hang or all(behaviour.get(v) == "429" for v in ids):
            script += "time.sleep(30)\n"   # must be killed by the manager
        if failed:
            script += "sys.exit(1)\n"
        return [sys.executable, "-c", script]
    return items_cmd


def _playlist_manager(tmp_path, info, calls=None, behaviour=None, pacer_factory=AdaptivePacer):
    def planner(url, cfg):
        return DownloadPlan([], info["title"], cfg.output_dir, playlist_name=info["title"],
                            playlist_count=len(info["entries"]), playlist_info=info)
    return DownloadManager(
        HistoryStore(tmp_path / "history.json"), planner=planner,
        playlists=PlaylistStore(tmp_path / "playlists.json"),
        items_cmd=_fake_items_cmd([] if calls is None else calls, behaviour or {}),
        pacer_factory=pacer_factory,
    )


def _cfg(tmp_path, **kwargs):
    return DownloadConfig(output_dir=str(tmp_path / "out"), no_playlist=False, **kwargs)


def test_playlist_downloads_missing_items_and_records_them_in_the_manifest(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    folder = tmp_path / "out" / "My list"
    assert job.status == DONE and job.playlist_dir == str(folder)
    assert calls == [(SLOW, ["a", "b"], "mp4")]
    pl = load_playlist(folder)
    item = pl.items["youtube a"]
    assert (item.state, item.file, item.size) == (ITEM_DONE, "a.mp4", 1)
    assert item.downloaded_with == {"format": "mp4", "quality": "best"}
    assert HistoryStore(tmp_path / "history.json").all()[0]["playlist_dir"] == str(folder)

    # Relaunch: everything is there, yt-dlp is not run again
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    assert len(calls) == 1 and job.status == DONE and job.playlist.skipped == 2


def test_playlist_with_failed_items_is_partial(tmp_path):
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), behaviour={"b": "fail"})
    cfg = _cfg(tmp_path, quality="720p", use_cookies=True)
    (job,), _ = manager.submit(["u"], cfg)
    _wait_finished(manager)
    assert job.status == PARTIAL
    entry = HistoryStore(tmp_path / "history.json").all()[0]
    assert entry["status"] == "⚠️"
    assert entry["summary"]["playlist"] == {
        "total": 2, "ok": 1, "skipped": 0, "unavailable": 0, "failed": 1, "rate_limited": False,
    }
    assert entry["summary"]["errors"] == ["#2 ERROR: [youtube] b: Requested format is not available"]
    assert DownloadConfig.from_dict(entry["config"]) == cfg
    item = load_playlist(job.playlist_dir).items["youtube b"]
    assert item.state == ITEM_FAILED and "not available" in item.last_error


def test_unavailable_items_are_recorded_and_not_retried(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls, behaviour={"b": "gone"})
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    assert job.status == DONE
    assert (job.playlist.ok, job.playlist.unavailable, job.playlist.failed) == (1, 1, 0)
    assert load_playlist(job.playlist_dir).items["youtube b"].state == UNAVAILABLE
    manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    assert len(calls) == 1


def test_items_are_grouped_by_settings(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b", "c"]), calls)
    folder = tmp_path / "out" / "My list"
    manager.playlists.create(folder, _cfg(tmp_path), _info(["a", "b", "c"]))
    manager.playlists.update(folder, lambda pl: setattr(pl.items["youtube b"], "format", "mp3"))
    manager.submit_playlist(str(folder), _cfg(tmp_path))
    _wait_finished(manager)
    assert calls == [(SLOW, ["a", "c"], "mp4"), (SLOW, ["b"], "mp3")]
    assert load_playlist(folder).items["youtube b"].file == "b.mp3"


def test_format_change_replaces_the_previous_file(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    folder = tmp_path / "out" / "My list"
    manager.playlists.update(folder, lambda pl: setattr(pl.items["youtube a"], "format", "mp3"))
    assert manager.playlists.read(folder, lambda pl: pl.state_of(pl.items["youtube a"])) == OUTDATED

    manager.submit_playlist(str(folder), _cfg(tmp_path), keys=["youtube a", "youtube b"])
    _wait_finished(manager)
    assert calls[-1] == (SLOW, ["a"], "mp3")    # b is up to date: not processed
    assert (folder / "a.mp3").exists() and not (folder / "a.mp4").exists()
    item = load_playlist(folder).items["youtube a"]
    assert item.file == "a.mp3" and item.downloaded_with == {"format": "mp3", "quality": "vbr0"}
    assert item.previous is None   # the change is on disk: no longer pending

    manager.submit_playlist(str(folder), _cfg(tmp_path), keys=["youtube b"], force=True)
    _wait_finished(manager)
    assert calls[-1] == (SLOW, ["b"], "mp4")


def test_items_are_chosen_once_the_playlist_slot_is_free(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    manager.submit(["u"], _cfg(tmp_path))
    manager.submit(["u2"], _cfg(tmp_path))   # same playlist, queued while the first one runs
    _wait_finished(manager)
    assert calls == [(SLOW, ["a", "b"], "mp4")]


def test_files_removed_outside_the_app_are_downloaded_again(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    folder = tmp_path / "out" / "My list"
    (folder / "a.mp4").unlink()
    manager.submit_playlist(str(folder), _cfg(tmp_path))
    _wait_finished(manager)
    assert calls[-1] == (SLOW, ["a"], "mp4")


def test_several_copies_wait_for_the_destination(tmp_path):
    info = _info(["a"])
    manager = _playlist_manager(tmp_path, info)
    first, second = tmp_path / "out" / "My list", tmp_path / "out" / "My list (2)"
    manager.playlists.create(first, _cfg(tmp_path), info)
    manager.playlists.create(second, _cfg(tmp_path, mode="audio"), info)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    deadline = time.monotonic() + 10
    while job.status != AWAITING:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    assert job.destinations == [str(first), str(second)]  # same settings as the sidebar first
    manager.choose_destination(job.id, str(second))
    _wait_finished(manager)
    assert job.status == DONE and job.playlist_dir == str(second)
    assert (second / "a.mp3").exists()   # the copy keeps its own settings


def test_cancel_while_waiting_for_the_destination_records_nothing(tmp_path):
    info = _info(["a"])
    manager = _playlist_manager(tmp_path, info)
    manager.playlists.create(tmp_path / "out" / "My list", _cfg(tmp_path, mode="audio"), info)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    deadline = time.monotonic() + 10
    while job.status != AWAITING:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    manager.cancel(job.id)
    _wait_finished(manager)
    assert job.status == CANCELLED and HistoryStore(tmp_path / "history.json").all() == []


def test_old_folder_with_the_playlist_name_is_converted_and_completed(tmp_path):
    folder = tmp_path / "out" / "My list"
    folder.mkdir(parents=True)
    (folder / ".yt-dlp-archive-video-best-mp4.txt").write_text("youtube a\n", encoding="utf-8")
    (folder / "01 - Title a.mp4").write_text("x", encoding="utf-8")
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    assert job.status == DONE and job.playlist_dir == str(folder)
    assert calls == [(SLOW, ["b"], "mp4")]
    pl = load_playlist(folder)
    assert pl.playlist_id == "PL1" and pl.items["youtube a"].file == "01 - Title a.mp4"
    assert (folder / ".yt-dlp-archive-video-best-mp4.txt").exists()   # archives are kept


def _fast_pacer(n):
    return AdaptivePacer(n, burst=4, calm=2, recovery=3, cooldown=0)


def _with_done(manager, tmp_path, info, done):
    folder = tmp_path / "out" / info["title"]
    manager.playlists.create(folder, _cfg(tmp_path), info)

    def mark(pl):
        for vid in done:
            pl.items[f"youtube {vid}"].state = ITEM_DONE
    manager.playlists.update(folder, mark)


def test_fast_download_skips_downloaded_items_and_slows_down_on_429(tmp_path):
    calls = []
    ids = [f"v{n}" for n in range(1, 11)]
    info = _info(ids)
    manager = _playlist_manager(tmp_path, info, calls, behaviour={"v5": "429-fast"}, pacer_factory=_fast_pacer)
    _with_done(manager, tmp_path, info, ["v1", "v2"])
    (job,), _ = manager.submit(["u"], _cfg(tmp_path, fast_download=True))
    _wait_finished(manager, timeout=10)
    assert [(pace, items) for pace, items, _ in calls] == [
        (FAST, ["v3", "v4", "v5", "v6"]), (SLOW, ["v5", "v6", "v7"]), (FAST, ["v8", "v9", "v10"]),
    ]
    assert job.status == DONE
    assert (job.playlist.ok, job.playlist.skipped, job.playlist.failed) == (8, 2, 0)
    assert manager.videos_last_hour() == 9  # v5 was requested twice
    assert load_playlist(job.playlist_dir).items["youtube v5"].state == ITEM_DONE


def test_fast_download_with_nothing_pending_does_not_run_ytdlp(tmp_path):
    calls = []
    ids = [f"v{n}" for n in range(1, 6)]
    info = _info(ids)
    manager = _playlist_manager(tmp_path, info, calls, pacer_factory=_fast_pacer)
    _with_done(manager, tmp_path, info, ids)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path, fast_download=True))
    _wait_finished(manager)
    assert calls == [] and job.status == DONE and job.playlist.skipped == 5


def test_hourly_guard_runs_bursts_at_calm_pace(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info([f"v{n}" for n in range(1, 7)]), calls, pacer_factory=_fast_pacer)
    manager._note_videos(FAST_HOURLY_GUARD_GUEST)
    (job,), _ = manager.submit(["u"], _cfg(tmp_path, fast_download=True))
    _wait_finished(manager)
    assert {pace for pace, _, _ in calls} == {SLOW}
    assert job.status == DONE and job.playlist.ok == 6


def test_throttled_playlist_is_stopped(tmp_path):
    ids = [f"v{n}" for n in range(1, 51)]
    manager = _playlist_manager(tmp_path, _info(ids), behaviour=dict.fromkeys(ids, "429"))
    (job,), _ = manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager, timeout=10)
    assert job.status == FAILED and job.playlist.rate_limited
    assert job.playlist.failed == 3
    items = load_playlist(job.playlist_dir).items
    assert items["youtube v3"].state == ITEM_FAILED and items["youtube v4"].state == MISSING


def test_default_change_is_forgotten_once_its_videos_are_downloaded_again(tmp_path):
    calls = []
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), calls)
    manager.submit(["u"], _cfg(tmp_path))
    _wait_finished(manager)
    folder = tmp_path / "out" / "My list"
    manager.playlists.update(folder, lambda pl: set_defaults(pl, "mkv", "best", {}))
    assert manager.playlists.read(folder, lambda pl: pl.previous_defaults) == {"format": "mp4", "quality": "best"}
    manager.submit_playlist(str(folder), _cfg(tmp_path), keys=["youtube a", "youtube b"])   # "Validate"
    _wait_finished(manager)
    assert calls[-1] == (SLOW, ["a", "b"], "mkv")
    assert load_playlist(folder).previous_defaults is None


def test_webm_playlist_items_skipped_or_saved_as_mkv(tmp_path):
    manager = _playlist_manager(tmp_path, _info(["a", "b"]), behaviour={"a": "mkv", "b": "filtered"})
    (job,), _ = manager.submit(["u"], _cfg(tmp_path, video_container="webm"))
    _wait_finished(manager)
    assert job.status == PARTIAL   # yt-dlp exits with 0, but b was not downloaded
    pl = load_playlist(job.playlist_dir)
    a, b = pl.items["youtube a"], pl.items["youtube b"]
    assert pl.state_of(a) == ITEM_DONE and container_fallback(a) == "mkv"   # not to download again
    assert b.state == ITEM_FAILED and classify_error(b.last_error) == "format_unavailable"
    summary = HistoryStore(tmp_path / "history.json").all()[0]["summary"]
    assert summary["fallback_exts"] == ["mkv"] and summary["error_kinds"] == ["format_unavailable"]

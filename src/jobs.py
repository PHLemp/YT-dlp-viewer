"""Background download jobs.

Downloads run in worker threads, independently of Streamlit script reruns:
clicking anything in the UI never interrupts a download, a job can be cancelled,
and the history entry is always written when the job ends.
"""

import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from .config import DownloadConfig
from .constants import (
    FAST_HOURLY_GUARD_ACCOUNT,
    FAST_HOURLY_GUARD_GUEST,
    HISTORY_ERRORS_MAX,
    JOB_LOG_MAX_LINES,
    MAX_CONCURRENT_DOWNLOADS,
    MAX_CONCURRENT_PLAYLISTS,
)
from .downloader import (
    DownloadPlan,
    PlaylistProgress,
    classify_error,
    items_spec,
    parse_progress,
    parse_site_wait,
    prepare_download,
)
from .history import HistoryStore
from .pacing import FAST, SLOW, AdaptivePacer
from .ytdlp_binary import NO_WINDOW

QUEUED, PREPARING, DOWNLOADING = "queued", "preparing", "downloading"
DONE, PARTIAL, FAILED, CANCELLED = "done", "partial", "failed", "cancelled"
ACTIVE_STATUSES = frozenset({QUEUED, PREPARING, DOWNLOADING})
GUARD = "guard"                        # Job.pace: fast burst forced to calm by the hourly guard

ERROR_YTDLP_MISSING = "ytdlp_missing"

STATUS_ICONS = {DONE: "✅", PARTIAL: "⚠️", FAILED: "❌", CANCELLED: "⏹️"}

Planner = Callable[[str, DownloadConfig], DownloadPlan]


@dataclass
class Job:
    url: str
    cfg: DownloadConfig
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    status: str = QUEUED
    title: str = ""
    output_dir: str = ""
    playlist_name: str = ""
    playlist: PlaylistProgress | None = None
    waiting_slot: bool = False         # playlist waiting for another playlist to finish
    pace: str = ""                     # fast download: pace of the running chunk (or GUARD)
    pause_until: datetime | None = None  # fast download: cooldown in progress
    site_wait_until: datetime | None = None  # wait imposed by YouTube (pre-roll ad)
    hourly_count: int = 0              # videos requested over the last hour when GUARD engaged
    cmd: list[str] = field(default_factory=list)
    progress: float | None = None
    returncode: int | None = None
    error: str = ""
    error_kinds: set[str] = field(default_factory=set)   # see downloader.classify_error()
    log: list[str] = field(default_factory=list)
    cancel_requested: bool = False
    _cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _proc: subprocess.Popen | None = field(default=None, repr=False)

    @property
    def active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    @property
    def error_lines(self) -> list[str]:
        """yt-dlp ``ERROR`` lines: per playlist item, or from the log for a single video."""
        if self.playlist is not None:
            return list(self.playlist.errors)
        return [line for line in self.log if line.startswith("ERROR")]

    def summary(self) -> dict:
        """Outcome details shown in the queue and kept in the history entry."""
        summary = {
            "returncode": self.returncode,
            "error": self.error,
            "error_kinds": sorted(self.error_kinds),
            "errors": self.error_lines[-HISTORY_ERRORS_MAX:],
        }
        playlist = self.playlist
        if playlist is not None:
            summary["playlist"] = {
                "total": playlist.total, "ok": playlist.ok, "skipped": playlist.skipped,
                "unavailable": playlist.unavailable, "failed": playlist.failed,
                "rate_limited": playlist.rate_limited,
            }
        return summary

    def log_tail(self, n: int = 60) -> str:
        return "\n".join(self.log[-n:])


def _kill_tree(proc: subprocess.Popen) -> None:
    """Terminate yt-dlp and its children (ffmpeg, PyInstaller child process…)."""
    if proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            result = subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True, creationflags=NO_WINDOW,
            )
            if result.returncode != 0 and proc.poll() is None:
                proc.kill()
        else:
            os.killpg(proc.pid, signal.SIGTERM)
    except OSError:
        proc.kill()


class DownloadManager:
    def __init__(
        self,
        history: HistoryStore,
        planner: Planner = prepare_download,
        max_workers: int = MAX_CONCURRENT_DOWNLOADS,
        max_playlists: int = MAX_CONCURRENT_PLAYLISTS,
        pacer_factory: Callable[[int], AdaptivePacer] = AdaptivePacer,
    ):
        self._history = history
        self._planner = planner
        self._pacer_factory = pacer_factory
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._playlist_slots = threading.Semaphore(max_playlists)
        self._recent_videos: deque[float] = deque()   # monotonic times of videos requested from the site
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ytdlp-job")

    # ------------------------------------------------------------------ API

    def videos_last_hour(self) -> int:
        """Videos requested from the site over the last hour, all jobs together."""
        horizon = time.monotonic() - 3600
        with self._lock:
            while self._recent_videos and self._recent_videos[0] < horizon:
                self._recent_videos.popleft()
            return len(self._recent_videos)

    def _note_videos(self, n: int) -> None:
        now = time.monotonic()
        with self._lock:
            self._recent_videos.extend([now] * n)

    def submit(self, urls: list[str], cfg: DownloadConfig) -> tuple[list[Job], str | None]:
        """
        Queue one job per URL. For 2+ URLs, all files go to a timestamped
        ``Batch - <date>`` sub-folder.

        Returns:
            (created jobs, batch folder path or None)
        """
        batch_dir = None
        if len(urls) > 1:
            batch_dir = str(Path(cfg.output_dir) / f"Batch - {datetime.now():%Y-%m-%d %H-%M-%S}")
            cfg = replace(cfg, output_dir=batch_dir)

        jobs = [Job(url=url, cfg=cfg) for url in urls]
        with self._lock:
            for job in jobs:
                self._jobs[job.id] = job
        for job in jobs:
            self._executor.submit(self._run, job)
        return jobs, batch_dir

    def jobs(self) -> list[Job]:
        """Snapshot of all jobs, newest first."""
        with self._lock:
            return list(reversed(self._jobs.values()))

    def has_active(self) -> bool:
        with self._lock:
            return any(job.active for job in self._jobs.values())

    def cancel(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or not job.active:
                return
            job.cancel_requested = True
            job._cancel_event.set()
            if job.status == QUEUED:
                job.status = CANCELLED  # never started: nothing to kill nor record
            proc = job._proc
        if proc is not None:
            _kill_tree(proc)

    def clear_finished(self) -> None:
        with self._lock:
            self._jobs = {k: j for k, j in self._jobs.items() if j.active}

    # --------------------------------------------------------------- worker

    def _append_log(self, job: Job, line: str) -> None:
        job.log.append(line)
        if len(job.log) > JOB_LOG_MAX_LINES:
            del job.log[: len(job.log) - JOB_LOG_MAX_LINES]

    def _run(self, job: Job) -> None:
        with self._lock:
            if job.cancel_requested:
                job.status = CANCELLED
                return
            job.status = PREPARING
        try:
            plan = self._planner(job.url, job.cfg)
        except Exception as exc:  # unexpected planner failure: report it in the job
            self._finish(job, FAILED, error=str(exc))
            return
        job.title, job.output_dir, job.cmd = plan.title, plan.output_dir, plan.cmd
        job.playlist_name = plan.playlist_name
        if plan.playlist_name:
            job.playlist = PlaylistProgress(total=plan.playlist_count)

        if job.cancel_requested:
            self._finish(job, CANCELLED)
            return

        if job.playlist is None:
            self._execute(job, plan)
            return

        # One playlist at a time: parallel playlists double the request rate.
        job.waiting_slot = True
        while not self._playlist_slots.acquire(timeout=0.5):
            if job.cancel_requested:
                job.waiting_slot = False
                self._finish(job, CANCELLED)
                return
        job.waiting_slot = False
        try:
            self._execute(job, plan)
        finally:
            self._playlist_slots.release()

    def _execute(self, job: Job, plan: DownloadPlan) -> None:
        if job.cancel_requested:
            self._finish(job, CANCELLED)
            return
        try:
            Path(plan.output_dir).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._finish(job, FAILED, error=str(exc))
            return
        self._adopt_legacy_archive(job, plan)

        playlist = job.playlist
        if playlist is not None and plan.chunk_cmd is not None:
            returncode = self._run_adaptive(job, plan)
        else:
            returncode = self._stream(job, plan.cmd)
            if playlist is None and returncode is not None:
                self._note_videos(1)
        if returncode is None:
            return  # could not start yt-dlp: already reported

        job.returncode = returncode
        if playlist is not None:
            playlist.finish()
            self._record_unavailable(job, plan.archive, playlist.unavailable_ids)
            self._append_log(
                job,
                f"[app] Playlist: {playlist.ok} downloaded, {playlist.skipped} already present, "
                f"{playlist.unavailable} unavailable, {playlist.failed} failed / {playlist.total}",
            )
        # Unavailable items are archived and will never be retried: they do not
        # make the playlist incomplete, even though yt-dlp exits with an error.
        only_unavailable = (
            playlist is not None and playlist.unavailable > 0
            and playlist.failed == 0 and not playlist.rate_limited
        )
        if job.cancel_requested:
            self._finish(job, CANCELLED)
        elif (returncode == 0 and not (playlist and playlist.rate_limited)) or only_unavailable:
            job.progress = 100.0
            self._finish(job, DONE)
        elif playlist is not None and playlist.ok + playlist.skipped > 0:
            self._finish(job, PARTIAL)
        else:
            self._finish(job, FAILED)

    def _run_adaptive(self, job: Job, plan: DownloadPlan) -> int | None:
        """
        Fast download: run the items still to download (``plan.pending``)
        chunk by chunk with the pace chosen by the AdaptivePacer. Items already
        in the archive are counted as skipped up front and never consume a
        burst (nor a relaunch of yt-dlp). A fast chunk is stopped as soon as
        YouTube pushes back; the interrupted item is downloaded again by the
        next (calm) chunk. Past the hourly guard, fast chunks run at calm pace.
        Returns 0 when every completed chunk succeeded, 1 otherwise, ``None``
        if yt-dlp could not be started.
        """
        playlist = job.playlist
        assert playlist is not None and plan.chunk_cmd is not None
        playlist.chunked = True
        pending = list(plan.pending)
        playlist.skipped += max(0, playlist.total - len(pending))
        self._append_log(job, f"[app] {len(pending)} item(s) to download, "
                              f"{playlist.skipped} already in the archive")
        guard = FAST_HOURLY_GUARD_ACCOUNT if job.cfg.use_cookies else FAST_HOURLY_GUARD_GUEST
        pacer = self._pacer_factory(len(pending))
        all_ok = True
        while (chunk := pacer.next_chunk()) is not None:
            if chunk.pause_before and not self._pause(job, chunk.pause_before):
                break
            if job.cancel_requested:
                break
            job.pace = chunk.pace
            if chunk.pace == FAST:
                job.hourly_count = self.videos_last_hour()
                if job.hourly_count >= guard:
                    chunk = replace(chunk, pace=SLOW)
                    job.pace = GUARD
                    self._append_log(job, f"[app] Hourly guard: {job.hourly_count} videos in the last hour "
                                          f"(limit {guard}), burst run at calm pace")
            selection = pending[chunk.start - 1:chunk.end]
            playlist.index_map = selection
            playlist.item_in_chunk = 0
            playlist.slowdown = False
            returncode = self._stream(job, plan.chunk_cmd(chunk.pace, items_spec(selection)),
                                      stop_on_slowdown=chunk.pace == FAST)
            if returncode is None:
                return None
            if job.cancel_requested or playlist.rate_limited:
                all_ok = False
                break
            if chunk.pace == FAST and playlist.slowdown:
                stopped_at = chunk.start + max(playlist.item_in_chunk, 1) - 1
                playlist.abandon_item()
                pacer.report(chunk, stopped_at=stopped_at)
                self._append_log(
                    job, f"[app] YouTube slowdown at item {pending[stopped_at - 1]}: "
                         f"pause {pacer.cooldown:.0f}s, then calm pacing",
                )
            else:
                playlist.finish()
                all_ok = all_ok and returncode == 0
                pacer.report(chunk, slowed=playlist.slowdown)
        job.pace = ""
        return 0 if all_ok else 1

    def _pause(self, job: Job, seconds: float) -> bool:
        """Wait *seconds* (interrupted by a cancel). Returns False when cancelled."""
        job.pause_until = datetime.now() + timedelta(seconds=seconds)
        try:
            return not job._cancel_event.wait(seconds)
        finally:
            job.pause_until = None

    def _stream(self, job: Job, cmd: list[str], stop_on_slowdown: bool = False) -> int | None:
        """
        Run one yt-dlp process and feed its output to the job. Returns its exit
        code, or ``None`` when it could not be started (the job is then finished).
        """
        job.cmd = cmd
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
                start_new_session=sys.platform != "win32",
            )
        except FileNotFoundError:
            self._finish(job, FAILED, error=ERROR_YTDLP_MISSING)
            return None
        except OSError as exc:
            self._finish(job, FAILED, error=str(exc))
            return None

        with self._lock:
            job._proc = proc
            job.status = DOWNLOADING
            cancel_now = job.cancel_requested
        if cancel_now:
            _kill_tree(proc)

        assert proc.stdout is not None
        playlist = job.playlist
        requested = playlist.videos_requested() if playlist is not None else 0
        for raw in proc.stdout:
            line = raw.rstrip()
            if not line:
                continue
            self._append_log(job, line)
            kind = classify_error(line)
            if kind:
                job.error_kinds.add(kind)
            wait = parse_site_wait(line)
            if wait is not None:
                job.site_wait_until = datetime.now() + timedelta(seconds=wait)
            if playlist is not None:
                if playlist.feed(line):
                    job.progress = 0.0
                    job.site_wait_until = None
                now_requested = playlist.videos_requested()
                if now_requested > requested:
                    self._note_videos(now_requested - requested)
                    requested = now_requested
                reason = ""
                if playlist.rate_limited:
                    reason = "[app] YouTube rate limit detected: stopping the playlist"
                elif stop_on_slowdown and playlist.slowdown:
                    reason = "[app] YouTube slowdown detected: stopping the fast burst"
                if reason:
                    self._append_log(job, reason)
                    _kill_tree(proc)
                    break  # remaining output is irrelevant; do not wait for the pipe to close
            pct = parse_progress(line)
            if pct is not None:
                job.progress = pct
                job.site_wait_until = None
        proc.wait()
        proc.stdout.close()
        job.site_wait_until = None
        if playlist is not None:
            # the last item is closed later by finish(): count it now
            self._note_videos(max(0, playlist.videos_requested(include_open=True) - requested))
        with self._lock:
            job._proc = None
        return proc.returncode

    def _adopt_legacy_archive(self, job: Job, plan: DownloadPlan) -> None:
        """
        Archives used to be per mode/extension only: copy an old one to the
        current name so that resuming the playlist still skips finished items.
        """
        if not plan.archive or not plan.legacy_archive:
            return
        archive, legacy = Path(plan.archive), Path(plan.legacy_archive)
        if archive.exists() or not legacy.exists():
            return
        try:
            shutil.copyfile(legacy, archive)
        except OSError as exc:
            self._append_log(job, f"[app] Could not reuse the archive {legacy}: {exc}")

    def _record_unavailable(self, job: Job, archive: str, entries: list[str]) -> None:
        """
        Add permanently unavailable videos to the download archive so that a
        relaunch skips them. Done after yt-dlp exits: it reads the archive only
        at startup and appends to it while running.
        """
        if not archive or not entries:
            return
        try:
            path = Path(archive)
            content = path.read_text(encoding="utf-8") if path.exists() else ""
            existing = set(content.splitlines())
            new = [entry for entry in entries if entry not in existing]
            if not new:
                return
            prefix = "\n" if content and not content.endswith("\n") else ""
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(prefix + "".join(f"{entry}\n" for entry in new))
            self._append_log(job, f"[app] {len(new)} unavailable video(s) added to the archive: will be skipped")
        except OSError as exc:
            self._append_log(job, f"[app] Could not update the archive {archive}: {exc}")

    def _finish(self, job: Job, status: str, error: str = "") -> None:
        job.error = error
        if error and error != ERROR_YTDLP_MISSING:
            self._append_log(job, f"[ERROR] {error}")
        self._history.add({
            "id":         job.id,
            "date":       datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "url":        job.url,
            "title":      job.title or job.url,
            "mode":       job.cfg.mode,
            "format":     job.cfg.format_label,
            "status":     STATUS_ICONS[status],
            "output":     "\n".join(job.log),
            "output_dir": job.output_dir or job.cfg.output_dir,
            "summary":    job.summary(),
            "config":     job.cfg.to_dict(),
        })
        with self._lock:
            job._proc = None
            job.status = status

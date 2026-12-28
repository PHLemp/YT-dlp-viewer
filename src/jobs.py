"""Background download jobs.

Downloads run in worker threads, independently of Streamlit script reruns:
clicking anything in the UI never interrupts a download, a job can be cancelled,
and the history entry is always written when the job ends.

A playlist job works on a playlist folder and its manifest (src/playlist.py):
the items to download are given to yt-dlp by URL, grouped by settings, and the
outcome of every item is recorded in the manifest as soon as it is known.
"""

import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from itertools import groupby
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
    FORMAT_UNAVAILABLE,
    OUTCOME_FAILED,
    OUTCOME_UNAVAILABLE,
    DownloadPlan,
    PlaylistProgress,
    build_items_cmd,
    classify_error,
    is_error_line,
    merged_into,
    parse_progress,
    parse_site_wait,
    prepare_download,
)
from .history import HistoryStore
from .legacy import is_legacy_folder
from .pacing import FAST, SLOW, AdaptivePacer, Chunk
from .playlist import DONE as ITEM_DONE
from .playlist import FAILED as ITEM_FAILED
from .playlist import NEEDS_WORK, OUTDATED, PRESENT, TO_DOWNLOAD, Playlist, format_ext, prune_changes, settings_of
from .playlist import UNAVAILABLE as ITEM_UNAVAILABLE
from .playlist_store import PlaylistStore, new_folder
from .playlist_sync import apply_online, online_identity, same_playlist
from .utils import sanitize_dirname
from .ytdlp_binary import NO_WINDOW

QUEUED, PREPARING, AWAITING, DOWNLOADING = "queued", "preparing", "awaiting", "downloading"
DONE, PARTIAL, FAILED, CANCELLED = "done", "partial", "failed", "cancelled"
ACTIVE_STATUSES = frozenset({QUEUED, PREPARING, AWAITING, DOWNLOADING})
GUARD = "guard"                        # Job.pace: fast burst forced to calm by the hourly guard
NEW_COPY = ""                          # choose_destination(): download into a new copy of the playlist

ERROR_YTDLP_MISSING = "ytdlp_missing"

STATUS_ICONS = {DONE: "✅", PARTIAL: "⚠️", FAILED: "❌", CANCELLED: "⏹️"}

Planner = Callable[[str, DownloadConfig], DownloadPlan]
# (URLs, settings, pace, with_id) -> yt-dlp command for playlist items
ItemsCmd = Callable[[Sequence[str], DownloadConfig, str, bool], list[str]]


@dataclass
class Job:
    url: str
    cfg: DownloadConfig
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    status: str = QUEUED
    title: str = ""
    output_dir: str = ""
    root_dir: str = ""                 # download folder new playlist folders are created in
    playlist_name: str = ""
    playlist_dir: str = ""             # playlist jobs: the playlist folder (given or resolved)
    from_manifest: bool = False        # playlist page: items planned from the manifest, no online lookup
    item_keys: tuple[str, ...] | None = None  # playlist items to process (None: the missing ones)
    force: bool = False                # re-download the selected items whatever their state
    destinations: list[str] = field(default_factory=list)  # AWAITING: copies to choose from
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
    fallback_exts: set[str] = field(default_factory=set)  # containers used instead of the requested one
    log: list[str] = field(default_factory=list)
    cancel_requested: bool = False
    _cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _choice_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _destination: str = NEW_COPY
    _proc: subprocess.Popen | None = field(default=None, repr=False)

    @property
    def active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    @property
    def error_lines(self) -> list[str]:
        """yt-dlp ``ERROR`` lines: per playlist item, or from the log for a single video."""
        if self.playlist is not None:
            return list(self.playlist.errors)
        return [line for line in self.log if is_error_line(line)]

    def summary(self) -> dict:
        """Outcome details shown in the queue and kept in the history entry."""
        summary = {
            "returncode": self.returncode,
            "error": self.error,
            "error_kinds": sorted(self.error_kinds),
            "errors": self.error_lines[-HISTORY_ERRORS_MAX:],
        }
        if self.fallback_exts:
            summary["fallback_exts"] = sorted(self.fallback_exts)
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


@dataclass(frozen=True)
class _Group:
    """Items downloaded by the same yt-dlp command."""
    cfg: DownloadConfig
    with_id: bool
    settings: tuple[str, str]          # (format, quality) recorded in the manifest


@dataclass(frozen=True)
class _Task:
    key: str
    url: str
    group: int


@dataclass(frozen=True)
class PlaylistRun:
    folder: str
    name: str
    tasks: list[_Task]
    groups: list[_Group]
    skipped: int                       # items already downloaded (whole-playlist downloads)
    titles: dict[str, str]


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
        playlists: PlaylistStore | None = None,
        items_cmd: ItemsCmd = build_items_cmd,
    ):
        self._history = history
        self._planner = planner
        self._pacer_factory = pacer_factory
        self._playlists = playlists if playlists is not None else PlaylistStore()
        self._items_cmd = items_cmd
        self._lock = threading.Lock()
        self._destination_lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._playlist_slots = threading.Semaphore(max_playlists)
        self._recent_videos: deque[float] = deque()   # monotonic times of videos requested from the site
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ytdlp-job")

    # ------------------------------------------------------------------ API

    @property
    def playlists(self) -> PlaylistStore:
        return self._playlists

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

    def submit(self, urls: list[str], cfg: DownloadConfig, playlist_dir: str = "") -> tuple[list[Job], str | None]:
        """
        Queue one job per URL. For 2+ URLs, single videos go to a timestamped
        ``Batch - <date>`` sub-folder (playlists always get their own folder).
        *playlist_dir* forces the playlist folder (relaunch into the same copy).

        Returns:
            (created jobs, batch folder path or None)
        """
        root = cfg.output_dir
        batch_dir = None
        if len(urls) > 1:
            batch_dir = str(Path(cfg.output_dir) / f"Batch - {datetime.now():%Y-%m-%d %H-%M-%S}")
            cfg = replace(cfg, output_dir=batch_dir)

        jobs = [Job(url=url, cfg=cfg, root_dir=root, playlist_dir=playlist_dir) for url in urls]
        self._enqueue(jobs)
        return jobs, batch_dir

    def submit_playlist(
        self, folder: str, cfg: DownloadConfig, keys: Sequence[str] | None = None, force: bool = False,
    ) -> Job:
        """
        Queue the items *keys* of the playlist in *folder* (``None``: the
        missing ones). With *force*, selected items are downloaded again even
        when they are up to date.
        """
        url, name = self._playlists.read(folder, lambda pl: (pl.url, pl.name))
        job = Job(
            url=url or folder, cfg=cfg, title=name, root_dir=cfg.output_dir, playlist_dir=folder,
            from_manifest=True, item_keys=None if keys is None else tuple(keys), force=force,
        )
        self._enqueue([job])
        return job

    def _enqueue(self, jobs: list[Job]) -> None:
        with self._lock:
            for job in jobs:
                self._jobs[job.id] = job
        for job in jobs:
            self._executor.submit(self._run, job)

    def jobs(self) -> list[Job]:
        """Snapshot of all jobs, newest first."""
        with self._lock:
            return list(reversed(self._jobs.values()))

    def has_active(self) -> bool:
        with self._lock:
            return any(job.active for job in self._jobs.values())

    def active_playlist_job(self, folder: str) -> Job | None:
        """The active job working on the playlist *folder*, if any."""
        target = os.path.normcase(os.path.abspath(folder))
        with self._lock:
            for job in self._jobs.values():
                if job.active and job.playlist_dir and os.path.normcase(os.path.abspath(job.playlist_dir)) == target:
                    return job
        return None

    def cancel(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or not job.active:
                return
            job.cancel_requested = True
            job._cancel_event.set()
            job._choice_event.set()
            if job.status in (QUEUED, AWAITING):
                job.status = CANCELLED  # nothing downloaded: nothing to kill nor record
            proc = job._proc
        if proc is not None:
            _kill_tree(proc)

    def choose_destination(self, job_id: str, folder: str = NEW_COPY) -> None:
        """Answer a job waiting for the copy of the playlist to download into (``NEW_COPY``: a new one)."""
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.status != AWAITING:
                return
            job._destination = folder
            job._choice_event.set()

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
            if job.from_manifest:
                folder = job.playlist_dir
            else:
                plan = self._planner(job.url, job.cfg)
                if plan.playlist_info is None:
                    job.title, job.output_dir, job.cmd = plan.title, plan.output_dir, plan.cmd
                    if job.cancel_requested:
                        self._finish(job, CANCELLED)
                        return
                    self._execute(job, plan)
                    return
                job.title = plan.title
                folder = job.playlist_dir or self._resolve_destination(job, plan.playlist_info)
                if folder is None:
                    with self._lock:
                        job.status = CANCELLED  # cancelled before anything was downloaded: no history
                    return
                self._prepare_manifest(job, folder, plan.playlist_info)
            job.playlist_dir = job.output_dir = folder
            job.playlist_name = os.path.basename(folder)
        except Exception as exc:  # unexpected planner failure: report it in the job
            self._finish(job, FAILED, error=str(exc))
            return

        if job.cancel_requested:
            self._finish(job, CANCELLED)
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
            # Items are chosen only now: another job on the same playlist, or
            # edits made in the grid while waiting, are taken into account.
            try:
                run = self._plan_items(job, folder)
            except Exception as exc:
                self._finish(job, FAILED, error=str(exc))
                return
            self._execute_playlist(job, run)
        finally:
            self._playlist_slots.release()

    # ------------------------------------------------------- playlist folder

    def _resolve_destination(self, job: Job, info: dict) -> str | None:
        """
        Folder of the playlist *info* for a download from the main page:

        - an old-format folder named after the playlist is converted first;
        - no copy yet: a new folder named after the playlist;
        - a single copy with the same format and quality as the Download page: that one;
        - otherwise the job waits for the user to choose (``AWAITING``).

        Returns ``None`` when the job was cancelled meanwhile.
        """
        store = self._playlists
        root = job.root_dir or job.cfg.output_dir
        title = info.get("title") or "Playlist"

        def create_copy() -> str:
            folder = str(new_folder(root, title))
            store.create(folder, job.cfg, info)
            return folder

        # Decided under a lock: two jobs for a new playlist must not create two copies
        with self._destination_lock:
            same_name = os.path.join(root, sanitize_dirname(title, fallback="Playlist"))
            if is_legacy_folder(same_name):
                store.convert(same_name, job.cfg)
                store.update(same_name, lambda pl: apply_online(pl, info))
                self._append_log(job, f"[app] Old-format playlist folder converted: {same_name}")

            copies = store.find_copies(*online_identity(info), roots=[root])
            if not copies:
                return create_copy()
            wanted = settings_of(job.cfg)
            matching = [c for c in copies if store.read(c, lambda pl: (pl.default_format, pl.default_quality)) == wanted]
            if len(copies) == 1 and matching:
                return copies[0]

        job.destinations = matching + [c for c in copies if c not in matching]
        with self._lock:
            if job.cancel_requested:
                return None
            job.status = AWAITING
        while not job._choice_event.wait(0.5):
            pass
        if job.cancel_requested:
            return None
        with self._lock:
            job.status = PREPARING
        if job._destination:
            return job._destination
        with self._destination_lock:
            return create_copy()

    def _prepare_manifest(self, job: Job, folder: str, info: dict) -> None:
        """Create, convert or update the manifest of *folder* with the online listing *info*."""
        store = self._playlists
        if not store.exists(folder):
            if is_legacy_folder(folder):
                store.convert(folder, job.cfg)
            else:
                store.create(folder, job.cfg)
        if info is not None:
            if not same_playlist(store.read(folder, lambda pl: pl.identity), info):
                raise ValueError(f"{folder} holds another playlist")
            store.update(folder, lambda pl: apply_online(pl, info))
        store.mark_used(folder)

    def _plan_items(self, job: Job, folder: str) -> PlaylistRun:
        """List the items to download from the current state of the manifest."""
        def build(pl: Playlist) -> PlaylistRun:
            pl.refresh_files()  # files removed outside the app are downloaded again
            skipped = 0
            if job.item_keys is None:
                keys = pl.keys_in_state(TO_DOWNLOAD)
                skipped = sum(
                    1 for item in pl.items.values()
                    if item.online == PRESENT and pl.state_of(item) in (ITEM_DONE, OUTDATED)
                )
            elif job.force:
                keys = [k for k in job.item_keys if k in pl.items]
            else:
                keys = [k for k in job.item_keys if k in pl.items and pl.state_of(pl.items[k]) in NEEDS_WORK]
            groups: list[_Group] = []
            tasks: list[_Task] = []
            for (fmt, quality, with_id), group_keys in pl.download_groups(keys):
                groups.append(_Group(pl.item_config(job.cfg, fmt, quality), with_id, (fmt, quality)))
                tasks += [
                    _Task(key, pl.items[key].watch_url, len(groups) - 1)
                    for key in group_keys if pl.items[key].watch_url
                ]
            titles = {task.key: pl.items[task.key].title for task in tasks}
            return PlaylistRun(str(pl.folder), pl.name, tasks, groups, skipped, titles)

        run = self._playlists.read(folder, build)
        job.title, job.output_dir = run.name, run.folder
        job.playlist_dir, job.playlist_name = run.folder, os.path.basename(run.folder)
        job.playlist = PlaylistProgress(
            total=len(run.tasks) + run.skipped, skipped=run.skipped,
            urls={task.url: task.key for task in run.tasks}, titles=run.titles,
        )
        return run

    # ------------------------------------------------------------ execution

    def _execute(self, job: Job, plan: DownloadPlan) -> None:
        """Single video."""
        if job.cancel_requested:
            self._finish(job, CANCELLED)
            return
        try:
            Path(plan.output_dir).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._finish(job, FAILED, error=str(exc))
            return
        returncode = self._stream(job, plan.cmd)
        if returncode is None:
            return  # could not start yt-dlp: already reported
        self._note_videos(1)
        job.returncode = returncode
        if job.cancel_requested:
            self._finish(job, CANCELLED)
        elif returncode == 0 and FORMAT_UNAVAILABLE not in job.error_kinds:
            job.progress = 100.0
            self._finish(job, DONE)
        else:
            self._finish(job, FAILED)

    def _execute_playlist(self, job: Job, run: PlaylistRun) -> None:
        if job.cancel_requested:
            self._finish(job, CANCELLED)
            return
        playlist = job.playlist
        assert playlist is not None
        if not run.tasks:
            self._append_log(job, "[app] Nothing to download")
            job.returncode, job.progress = 0, 100.0
            self._finish(job, DONE)
            return
        returncode = self._run_items(job, run)
        if returncode is None:
            return  # could not start yt-dlp: already reported

        job.returncode = returncode
        self._append_log(
            job,
            f"[app] Playlist: {playlist.ok} downloaded, {playlist.skipped} already present, "
            f"{playlist.unavailable} unavailable, {playlist.failed} failed / {playlist.total}",
        )
        # Unavailable items are recorded as such and not retried: they do not
        # make the playlist incomplete, even though yt-dlp exits with an error.
        only_unavailable = playlist.unavailable > 0 and playlist.failed == 0 and not playlist.rate_limited
        if job.cancel_requested:
            self._finish(job, CANCELLED)
        elif (returncode == 0 and playlist.failed == 0 and not playlist.rate_limited) or only_unavailable:
            job.progress = 100.0
            self._finish(job, DONE)
        elif playlist.ok + playlist.skipped > 0:
            self._finish(job, PARTIAL)
        else:
            self._finish(job, FAILED)

    def _run_items(self, job: Job, run: PlaylistRun) -> int | None:
        """
        Download the items of *run*: one yt-dlp process per group of items with
        the same settings. With the fast download option, items run in chunks
        whose pace is chosen by the AdaptivePacer: a fast chunk is stopped as
        soon as YouTube pushes back and the interrupted item is downloaded again
        by the next (calm) chunk; past the hourly guard, fast chunks run at calm
        pace. Returns 0 when every process succeeded, 1 otherwise, ``None`` if
        yt-dlp could not be started.
        """
        playlist = job.playlist
        assert playlist is not None
        tasks = run.tasks
        self._append_log(job, f"[app] {len(tasks)} item(s) to download, {playlist.skipped} already downloaded")
        fast = job.cfg.fast_download
        pacer = self._pacer_factory(len(tasks)) if fast else None
        guard = FAST_HOURLY_GUARD_ACCOUNT if job.cfg.use_cookies else FAST_HOURLY_GUARD_GUEST
        all_ok = True
        chunk: Chunk | None = Chunk(1, len(tasks), SLOW, 0.0)
        while True:
            if pacer is not None:
                chunk = pacer.next_chunk()
            if chunk is None:
                break
            if chunk.pause_before and not self._pause(job, chunk.pause_before):
                break
            if job.cancel_requested:
                break
            pace = chunk.pace
            job.pace = pace if fast else ""
            if pace == FAST:
                job.hourly_count = self.videos_last_hour()
                if job.hourly_count >= guard:
                    pace, job.pace = SLOW, GUARD
                    self._append_log(job, f"[app] Hourly guard: {job.hourly_count} videos in the last hour "
                                          f"(limit {guard}), burst run at calm pace")
            playlist.item_in_chunk = 0
            playlist.slowdown = False
            stopped_at = None
            for group, items in groupby(tasks[chunk.start - 1:chunk.end], key=lambda task: task.group):
                spec = run.groups[group]
                cmd = self._items_cmd([task.url for task in items], spec.cfg, pace, spec.with_id)
                returncode = self._stream(job, cmd, stop_on_slowdown=pace == FAST,
                                          on_item=lambda: self._record(job, run))
                if returncode is None:
                    return None
                if job.cancel_requested:
                    playlist.abandon_item()
                    break
                if playlist.rate_limited:
                    playlist.finish()
                    break
                if pace == FAST and playlist.slowdown:
                    stopped_at = chunk.start + max(playlist.item_in_chunk, 1) - 1
                    playlist.abandon_item()
                    break
                playlist.finish()
                self._record(job, run)
                all_ok = all_ok and returncode == 0
            self._record(job, run)
            if job.cancel_requested or playlist.rate_limited:
                all_ok = False
                break
            if pacer is None:
                break
            if stopped_at is not None:
                pacer.report(chunk, stopped_at=stopped_at)
                self._append_log(job, f"[app] YouTube slowdown at item {stopped_at}: "
                                      f"pause {pacer.cooldown:.0f}s, then calm pacing")
            else:
                pacer.report(chunk, slowed=playlist.slowdown)
        job.pace = ""
        return 0 if all_ok else 1

    def _record(self, job: Job, run: PlaylistRun) -> None:
        """Write the outcome of the items finished since the last call to the manifest."""
        playlist = job.playlist
        if playlist is None:
            return
        results, files = playlist.take_results()
        if not results:
            return
        settings = {task.key: run.groups[task.group].settings for task in run.tasks}
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def apply(pl: Playlist) -> None:
            pl.refresh_files()
            for key, (outcome, error) in results.items():
                item = pl.items.get(key)
                if item is None:
                    continue
                has_file = bool(item.file) and item.file in (pl.files or ())
                if outcome == OUTCOME_FAILED or outcome == OUTCOME_UNAVAILABLE:
                    item.last_error = error
                    if not (item.state == ITEM_DONE and has_file):
                        item.state = ITEM_UNAVAILABLE if outcome == OUTCOME_UNAVAILABLE else ITEM_FAILED
                    continue
                path = files.get(key)
                if path:
                    new = pl.relative(path)
                    if item.file and os.path.normcase(item.file) != os.path.normcase(new):
                        self._delete_replaced(job, pl.folder / item.file)
                    item.file = new
                    try:
                        item.size = Path(path).stat().st_size
                    except OSError:
                        item.size = None
                fmt, quality = settings.get(key, pl.effective(item))
                ext = Path(path or "").suffix.lstrip(".").lower()
                if ext and ext != format_ext(fmt):
                    job.fallback_exts.add(ext)
                item.state, item.last_error, item.downloaded_at = ITEM_DONE, "", now
                item.downloaded_with = {"format": fmt, "quality": quality}
                item.previous = None  # the change is now on disk
            pl.refresh_files()
            prune_changes(pl)

        try:
            self._playlists.update(run.folder, apply)
        except Exception as exc:  # never lose the download because of the manifest
            self._append_log(job, f"[app] Could not update the playlist manifest: {exc}")

    def _delete_replaced(self, job: Job, path: Path) -> None:
        """Remove the file of an item downloaded again in another format (after the new one succeeded)."""
        try:
            if path.is_file():
                path.unlink()
                self._append_log(job, f"[app] Replaced file removed: {path.name}")
        except OSError as exc:
            self._append_log(job, f"[app] Could not remove the replaced file {path}: {exc}")

    def _pause(self, job: Job, seconds: float) -> bool:
        """Wait *seconds* (interrupted by a cancel). Returns False when cancelled."""
        job.pause_until = datetime.now() + timedelta(seconds=seconds)
        try:
            return not job._cancel_event.wait(seconds)
        finally:
            job.pause_until = None

    def _stream(
        self, job: Job, cmd: list[str], stop_on_slowdown: bool = False,
        on_item: Callable[[], None] | None = None,
    ) -> int | None:
        """
        Run one yt-dlp process and feed its output to the job. Returns its exit
        code, or ``None`` when it could not be started (the job is then finished).
        *on_item* is called whenever playlist items have finished.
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
            merged = merged_into(line) if playlist is None else None
            if merged:
                ext = Path(merged).suffix.lstrip(".").lower()
                if ext and ext != job.cfg.final_ext:
                    job.fallback_exts.add(ext)
            wait = parse_site_wait(line)
            if wait is not None:
                job.site_wait_until = datetime.now() + timedelta(seconds=wait)
            if playlist is not None:
                if playlist.feed(line):
                    job.progress = 0.0
                    job.site_wait_until = None
                if playlist.results and on_item is not None:
                    on_item()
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

    def _finish(self, job: Job, status: str, error: str = "") -> None:
        job.error = error
        if error and error != ERROR_YTDLP_MISSING:
            self._append_log(job, f"[ERROR] {error}")
        self._history.add({
            "id":           job.id,
            "date":         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "url":          job.url,
            "title":        job.title or job.url,
            "mode":         job.cfg.mode,
            "format":       job.cfg.format_label,
            "status":       STATUS_ICONS[status],
            "output":       "\n".join(job.log),
            "output_dir":   job.output_dir or job.cfg.output_dir,
            "playlist_dir": job.playlist_dir,
            "summary":      job.summary(),
            "config":       job.cfg.to_dict(),
        })
        with self._lock:
            job._proc = None
            job.status = status

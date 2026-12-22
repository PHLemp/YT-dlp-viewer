"""yt-dlp command building and metadata probing.

Functions here never touch the file system (no folder creation): the job
manager is responsible for that right before a download starts.
"""

import json
import os
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from .config import DownloadConfig
from .constants import (
    FAST_SLEEP_MAX,
    FAST_SLEEP_MIN,
    FAST_SLEEP_REQUESTS,
    PLAYLIST_ERRORS_MAX,
    PLAYLIST_EXTRACTOR_RETRIES,
    PLAYLIST_RATE_LIMIT_ABORT,
    PLAYLIST_RETRY_SLEEP,
    PLAYLIST_SLEEP_MAX,
    PLAYLIST_SLEEP_MIN,
    PLAYLIST_SLEEP_REQUESTS,
    QUALITY_OPTIONS,
)
from .pacing import FAST, SLOW
from .utils import sanitize_dirname
from .ytdlp_binary import NO_WINDOW, ytdlp_cmd

_PROGRESS_RE = re.compile(r"^\[download\]\s+(\d+(?:\.\d+)?)%")
_ITEM_RE = re.compile(r"^\[download\] Downloading (?:item|video) (\d+) of (\d+)")
_DEST_RE = re.compile(r"^\[download\] Destination: (.+)$")
_ALREADY_DONE_RE = re.compile(r"^\[download\] (.+?):? has already been (?:recorded in the archive|downloaded)")
_THROTTLED_RE = re.compile(
    r"HTTP Error 429|Too Many Requests|rate-limited|confirm you.re not a bot"
    r"|try again later|captcha",
    re.IGNORECASE,
)
# Any sign that YouTube is pushing back (warnings included): fast bursts stop on it.
_SLOWDOWN_RE = re.compile(_THROTTLED_RE.pattern + r"|timed out", re.IGNORECASE)
# Wait imposed by YouTube until the pre-roll ad would have finished (yt-dlp "available_at").
_SITE_WAIT_RE = re.compile(r"^\[download\] Sleeping (\d+(?:\.\d+)?) seconds as required by the site")
# The URL names a playlist yt-dlp cannot read (private, deleted…): it falls back to the video.
_PLAYLIST_UNREADABLE_RE = re.compile(r"Unable to recognize playlist\. Downloading just video")
_ERROR_ID_RE = re.compile(r"^ERROR: \[([\w]+)\] ([\w-]+): ")
# Permanent unavailability (deleted, private, terminated account): worth archiving.
_UNAVAILABLE_RE = re.compile(
    r"Video unavailable|Private video|This video has been removed|no longer available"
    r"|account associated with this video has been terminated",
    re.IGNORECASE,
)
# Temporary or fixable conditions that must be retried later.
_NOT_PERMANENT_RE = re.compile(
    r"try again later|in your country|confirm your age|members.only|Join this channel", re.IGNORECASE,
)
_AGE_RESTRICTED_RE = re.compile(r"confirm your age|age.restricted|inappropriate for some users", re.IGNORECASE)
_COOKIE_ERROR_RE = re.compile(r"cookies? database|decrypt", re.IGNORECASE)

AGE_RESTRICTED, COOKIES_FAILED = "age_restricted", "cookies_failed"


def classify_error(line: str) -> str | None:
    """Recognise yt-dlp errors that deserve a dedicated hint in the UI."""
    if not line.startswith("ERROR"):
        return None
    if _COOKIE_ERROR_RE.search(line):
        return COOKIES_FAILED
    if _AGE_RESTRICTED_RE.search(line):
        return AGE_RESTRICTED
    return None


@dataclass(frozen=True)
class ProbeResult:
    title: str = ""
    filename: Path | None = None


@dataclass(frozen=True)
class DownloadPlan:
    cmd: list[str]
    title: str
    output_dir: str
    playlist_name: str = ""
    playlist_count: int = 0
    archive: str = ""                  # download archive of a playlist
    legacy_archive: str = ""           # pre-quality archive name, adopted by the job when *archive* is missing
    # Fast download: builds the command of one chunk -> (pace, --playlist-items selection)
    chunk_cmd: Callable[[str, str], list[str]] | None = None
    pending: tuple[int, ...] = ()      # fast download: playlist indices not in the archive yet


def escape_tpl(text: str) -> str:
    """Escape literal ``%`` so yt-dlp does not interpret them in an output template."""
    return text.replace("%", "%%")


def _run(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        ytdlp_cmd(*args),
        capture_output=True, text=True, timeout=timeout,
        encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
    )


def _error_tail(stderr: str, max_lines: int = 5) -> str:
    lines = [ln for ln in stderr.strip().splitlines() if ln.strip()]
    errors = [ln for ln in lines if ln.startswith("ERROR")]
    return "\n".join((errors or lines)[-max_lines:])


# ---------------------------------------------------------------------------
# Format arguments — shared by the probe and the real download so that the
# planned filename matches the file actually written.
# ---------------------------------------------------------------------------

def format_args(cfg: DownloadConfig) -> list[str]:
    if cfg.is_audio:
        return ["-f", "bestaudio/best"]
    fmt = QUALITY_OPTIONS.get(cfg.quality, QUALITY_OPTIONS["best"])
    return ["-f", fmt, "--merge-output-format", cfg.video_container]


def auth_args(cfg: DownloadConfig | None) -> list[str]:
    """Browser cookies, only when the option is enabled. Used by every yt-dlp call."""
    if cfg is None or not cfg.use_cookies:
        return []
    return ["--cookies-from-browser", cfg.cookies_browser]


def default_template(output_dir: str, name: str = "%(title)s.%(ext)s") -> str:
    return os.path.join(escape_tpl(output_dir), name)


# ---------------------------------------------------------------------------
# Probing & filename deduplication
# ---------------------------------------------------------------------------

def probe_info(url: str, cfg: DownloadConfig) -> ProbeResult:
    """Get the title and planned output filename without downloading anything."""
    args = [
        "--print", "%(title)s",
        "--print", "filename",
        "--no-playlist",
        "--no-warnings",
        "-o", default_template(cfg.output_dir),
        *format_args(cfg),
        *auth_args(cfg),
        url,
    ]
    try:
        result = _run(args, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return ProbeResult()
    lines = [ln.strip() for ln in result.stdout.splitlines() if ln.strip()]
    if result.returncode != 0 or not lines:
        return ProbeResult()
    if len(lines) >= 2:
        return ProbeResult(title=lines[-2], filename=Path(lines[-1]))
    return ProbeResult(title=lines[0])


def resolve_output_path(cfg: DownloadConfig, probe: ProbeResult) -> str:
    """
    Return the ``-o`` template for yt-dlp.

    If a file with the planned name already exists in the destination folder,
    an incremental counter is appended: ``Video.mp4`` → ``Video (1).mp4`` …

    Both the extension planned by yt-dlp and the final post-processed
    extension (merge container / extracted audio format) are checked.
    """
    default_tpl = default_template(cfg.output_dir)
    if not probe.filename:
        return default_tpl

    out_dir = Path(cfg.output_dir)
    stem = probe.filename.stem
    exts = {probe.filename.suffix.lstrip("."), cfg.final_ext} - {""}

    def taken(candidate: str) -> bool:
        return any((out_dir / f"{candidate}.{ext}").exists() for ext in exts)

    if not taken(stem):
        return default_tpl

    counter = 1
    while taken(f"{stem} ({counter})"):
        counter += 1
    # %(ext)s is still needed for the intermediate files yt-dlp creates
    return default_template(cfg.output_dir, f"{escape_tpl(stem)} ({counter}).%(ext)s")


# ---------------------------------------------------------------------------
# Command builders
# ---------------------------------------------------------------------------

def build_download_cmd(url: str, cfg: DownloadConfig, extra_args: Sequence[str] = ()) -> list[str]:
    """Assemble the full yt-dlp command list from the configuration."""
    cmd: list[str] = ytdlp_cmd(*format_args(cfg), *auth_args(cfg))

    if cfg.is_audio:
        cmd += ["-x", "--audio-format", cfg.audio_format, "--audio-quality", cfg.audio_quality]
        if cfg.audio_normalize:
            cmd += ["--postprocessor-args", "ffmpeg:-af loudnorm"]

    cmd += ["-o", cfg.output_tpl or default_template(cfg.output_dir)]

    if cfg.embed_metadata:
        cmd.append("--embed-metadata")
    if cfg.embed_thumbnail:
        cmd.append("--embed-thumbnail")

    if not cfg.is_audio and (cfg.embed_subs or cfg.write_subs):
        if cfg.sub_langs.strip():
            cmd += ["--sub-langs", cfg.sub_langs.strip()]
        if cfg.embed_subs:
            cmd.append("--embed-subs")
        if cfg.write_subs:
            cmd.append("--write-subs")

    if cfg.no_playlist:
        cmd.append("--no-playlist")

    if cfg.rate_limit.strip():
        cmd += ["-r", cfg.rate_limit.strip()]

    cmd += [*extra_args, "--newline", url]
    return cmd


def archive_path(cfg: DownloadConfig) -> str:
    """
    Download archive of a playlist folder. One file per mode/quality/extension
    so that downloading the same playlist in another format or quality is not
    skipped.
    """
    quality = cfg.audio_quality if cfg.is_audio else cfg.quality
    return os.path.join(cfg.output_dir, f".yt-dlp-archive-{cfg.mode}-{quality}-{cfg.final_ext}.txt")


def legacy_archive_path(cfg: DownloadConfig) -> str:
    """Archive name used before the quality was part of it (per mode/extension only)."""
    return os.path.join(cfg.output_dir, f".yt-dlp-archive-{cfg.mode}-{cfg.final_ext}.txt")


def playlist_args(cfg: DownloadConfig, pace: str = SLOW, items: str = "") -> list[str]:
    """
    Extra flags for playlist downloads:

    - pacing (random pause between items, pause between requests, exponential
      retry backoff) to reduce the risk of YouTube rate limiting / bot checks.
      ``pace=FAST`` uses short pauses (fast download bursts, see src/pacing.py);
    - ``--download-archive``: yt-dlp records an item only once it is fully
      downloaded *and* post-processed, so a relaunch skips it without even
      contacting YouTube;
    - ``--force-overwrites``: any file not in the archive is incomplete (e.g.
      interrupted during conversion) and is downloaded again from scratch;
    - ``items``: optional ``--playlist-items`` selection (``"start:end"``).
    """
    fast = pace == FAST
    args = [
        "--download-archive", archive_path(cfg),
        "--force-overwrites",
        "--sleep-requests", str(FAST_SLEEP_REQUESTS if fast else PLAYLIST_SLEEP_REQUESTS),
        "--sleep-interval", str(FAST_SLEEP_MIN if fast else PLAYLIST_SLEEP_MIN),
        "--max-sleep-interval", str(FAST_SLEEP_MAX if fast else PLAYLIST_SLEEP_MAX),
        "--retry-sleep", f"http:{PLAYLIST_RETRY_SLEEP}",
        "--retry-sleep", f"fragment:{PLAYLIST_RETRY_SLEEP}",
        "--extractor-retries", str(PLAYLIST_EXTRACTOR_RETRIES),
    ]
    if items:
        args += ["--playlist-items", items]
    return args


def list_formats_cmd(url: str, cfg: DownloadConfig | None = None) -> list[str]:
    return ytdlp_cmd("--list-formats", "--no-playlist", *auth_args(cfg), url)


def list_formats(url: str, cfg: DownloadConfig | None = None) -> tuple[int, str]:
    """Run :func:`list_formats_cmd`. Returns ``(returncode, stdout + stderr)``."""
    try:
        result = subprocess.run(
            list_formats_cmd(url, cfg), capture_output=True, text=True, timeout=180,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, str(exc)
    return result.returncode, "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())


def read_archive(path: str) -> set[str]:
    """Entries (``"<extractor> <id>"``) of a download archive; empty if missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return {line.strip() for line in fh if line.strip()}
    except OSError:
        return set()


def pending_indices(entries: list, count: int, archived: set[str]) -> tuple[int, ...]:
    """
    1-based playlist indices still to download: entries whose archive key
    (yt-dlp's ``ie_key`` lowercased + id) is not in *archived*. Entries without
    an id or extractor key are kept (yt-dlp decides). Without entries, all
    *count* indices are pending.
    """
    if not entries:
        return tuple(range(1, count + 1))
    pending = []
    for index, entry in enumerate(entries, start=1):
        entry = entry or {}
        key = (entry.get("ie_key") or entry.get("extractor_key") or "").lower()
        if not (key and entry.get("id")) or f"{key} {entry['id']}" not in archived:
            pending.append(index)
    return tuple(pending)


def items_spec(indices: Sequence[int]) -> str:
    """``--playlist-items`` selection for sorted *indices*: ``[1, 2, 3, 7]`` → ``"1:3,7"``."""
    parts: list[str] = []
    i = 0
    while i < len(indices):
        j = i
        while j + 1 < len(indices) and indices[j + 1] == indices[j] + 1:
            j += 1
        parts.append(str(indices[i]) if i == j else f"{indices[i]}:{indices[j]}")
        i = j + 1
    return ",".join(parts)


def parse_site_wait(line: str) -> float | None:
    """Seconds of a wait imposed by YouTube before the download (pre-roll ad duration)."""
    match = _SITE_WAIT_RE.match(line)
    return float(match.group(1)) if match else None


def parse_progress(line: str) -> float | None:
    """Extract the percentage from a ``[download]  42.0% of …`` line."""
    match = _PROGRESS_RE.match(line)
    return float(match.group(1)) if match else None


_OK, _SKIPPED, _UNAVAILABLE, _FAILED = "ok", "skipped", "unavailable", "failed"


def unavailable_archive_id(line: str) -> str | None:
    """
    Download-archive entry (``"<extractor> <id>"``, yt-dlp's format) for an
    ``ERROR`` line reporting a video that is permanently gone (deleted,
    private, terminated account), ``None`` otherwise.
    """
    match = _ERROR_ID_RE.match(line)
    if not match or not _UNAVAILABLE_RE.search(line) or _NOT_PERMANENT_RE.search(line):
        return None
    return f"{match.group(1).lower()} {match.group(2)}"


@dataclass
class PlaylistProgress:
    """Per-item tracking of a playlist download, fed with yt-dlp output lines."""

    total: int = 0
    current: int = 0
    current_title: str = ""
    ok: int = 0
    skipped: int = 0
    unavailable: int = 0
    failed: int = 0
    rate_limited: bool = False
    errors: list[str] = field(default_factory=list)
    unavailable_ids: list[str] = field(default_factory=list)  # archive entries to record
    chunked: bool = False              # fast download: yt-dlp numbers items per chunk
    index_map: list[int] = field(default_factory=list)  # chunk item number -> playlist index
    item_in_chunk: int = 0             # yt-dlp item number within the current chunk
    slowdown: bool = False             # 429 / bot check / timeout seen (reset per chunk)
    _outcome: str | None = None        # outcome of the item being processed
    _item_archive_id: str | None = None
    _item_throttled: bool = False
    _throttled_streak: int = 0

    @property
    def finished(self) -> int:
        return self.ok + self.skipped + self.unavailable + self.failed

    def videos_requested(self, include_open: bool = False) -> int:
        """
        Items that contacted the site (archive skips excluded). The item being
        processed is counted only with *include_open* (its outcome may still
        turn into an archive skip while yt-dlp runs).
        """
        count = self.ok + self.unavailable + self.failed
        if include_open and self._outcome not in (None, _SKIPPED):
            count += 1
        return count

    @property
    def should_abort(self) -> bool:
        """YouTube keeps refusing: continuing would only extend the block."""
        return self._throttled_streak >= PLAYLIST_RATE_LIMIT_ABORT

    def feed(self, line: str) -> bool:
        """Update the state from one output line. Returns True when a new item starts."""
        if _SLOWDOWN_RE.search(line):
            self.slowdown = True
        if match := _ITEM_RE.match(line):
            self._close_item()
            number = int(match.group(1))
            if self.chunked:
                self.item_in_chunk = number
                if number <= len(self.index_map):
                    self.current = self.index_map[number - 1]
            else:
                self.current, self.total = number, int(match.group(2))
            self.current_title = ""
            self._outcome = _OK
            return True
        if match := _DEST_RE.match(line):
            self.current_title = Path(match.group(1).strip()).stem
        elif match := _ALREADY_DONE_RE.match(line):
            if self._outcome == _OK:
                self._outcome = _SKIPPED
        elif line.startswith("ERROR"):
            archive_id = unavailable_archive_id(line)
            if archive_id and self._outcome in (_OK, _UNAVAILABLE):
                self._outcome, self._item_archive_id = _UNAVAILABLE, archive_id
            elif self._outcome is not None:
                self._outcome = _FAILED
            if len(self.errors) < PLAYLIST_ERRORS_MAX:
                prefix = f"#{self.current} " if self.current else ""
                self.errors.append(prefix + line)
            if _THROTTLED_RE.search(line) and not self._item_throttled:
                self._item_throttled = True
                self._throttled_streak += 1
                if self.should_abort:
                    self.rate_limited = True
        return False

    def finish(self) -> None:
        """Close the last item once yt-dlp has exited."""
        self._close_item()

    def abandon_item(self) -> None:
        """Forget the item being processed: it was interrupted and will be downloaded again."""
        self._outcome = None
        self._item_archive_id = None
        self._item_throttled = False

    def overall_percent(self, item_percent: float | None) -> float:
        if not self.total:
            return 0.0
        done = self.finished
        if self._outcome == _OK and item_percent:
            done += item_percent / 100
        return min(100.0, 100.0 * done / self.total)

    def _close_item(self) -> None:
        if self._outcome is None:
            return
        if self._outcome == _OK:
            self.ok += 1
        elif self._outcome == _SKIPPED:
            self.skipped += 1
        elif self._outcome == _UNAVAILABLE:
            self.unavailable += 1
            if self._item_archive_id not in self.unavailable_ids:
                self.unavailable_ids.append(self._item_archive_id)
        else:
            self.failed += 1
        if self._outcome != _FAILED:
            self._throttled_streak = 0
        self._outcome = None
        self._item_archive_id = None
        self._item_throttled = False


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def fetch_video_info(url: str, cfg: DownloadConfig | None = None) -> tuple[dict | None, str]:
    """
    Fetch the metadata of *url* via ``yt-dlp --dump-single-json --flat-playlist``.

    A video gives its full metadata. A playlist (one that the download would
    treat as such) gives ``_type == "playlist"`` with flat ``entries``: the
    items are listed without extracting each video, so it stays fast. When the
    URL names a playlist that yt-dlp cannot read (private, deleted…), it falls
    back to the video and ``playlist_unreadable`` is set.

    Returns:
        (info dict or None, error message — empty on success)
    """
    args = ["--dump-single-json", "--flat-playlist"]
    if cfg is None or cfg.no_playlist:
        args.append("--no-playlist")
    try:
        result = _run([*args, *auth_args(cfg), url], timeout=180)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    if result.returncode == 0 and result.stdout.strip():
        try:
            info = json.loads(result.stdout.strip().splitlines()[-1])
        except json.JSONDecodeError as exc:
            return None, str(exc)
        if _PLAYLIST_UNREADABLE_RE.search(result.stderr):
            info["playlist_unreadable"] = True
        return info, ""
    return None, _error_tail(result.stderr)


def fetch_playlist_info(url: str, cfg: DownloadConfig | None = None) -> dict | None:
    """
    Return flat playlist metadata (title, entries…) when *url* is a playlist,
    ``None`` for single videos or on error.
    """
    try:
        result = _run(
            ["--flat-playlist", "--dump-single-json", "--no-warnings", *auth_args(cfg), url],
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    for line in reversed(result.stdout.strip().splitlines()):
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        return data if data.get("_type") == "playlist" else None
    return None


# ---------------------------------------------------------------------------
# Download planning (probe + dedupe / playlist folder)
# ---------------------------------------------------------------------------

def prepare_download(url: str, cfg: DownloadConfig) -> DownloadPlan:
    """
    Decide where and how *url* will be downloaded.

    - Playlist mode (``no_playlist=False``) and *url* is a playlist: files go
      to a sub-folder named after the playlist, prefixed with their index.
      Paced and resumable (see :func:`playlist_args`).
    - Otherwise: single-video flow with automatic ``(n)`` deduplication.
    """
    if not cfg.no_playlist:
        playlist = fetch_playlist_info(url, cfg)
        if playlist:
            name = sanitize_dirname(playlist.get("title") or "", fallback="Playlist")
            out_dir = str(Path(cfg.output_dir) / name)
            tpl = default_template(out_dir, "%(playlist_index)s - %(title)s.%(ext)s")
            plan_cfg = replace(cfg, output_dir=out_dir, output_tpl=tpl)
            count = playlist.get("playlist_count") or len(playlist.get("entries") or [])
            archive, legacy = archive_path(plan_cfg), legacy_archive_path(plan_cfg)
            chunk_cmd, pending = None, ()
            if cfg.fast_download and count:
                # The job adopts the legacy archive before running yt-dlp
                known = read_archive(archive if os.path.exists(archive) else legacy)
                pending = pending_indices(playlist.get("entries") or [], count, known)

                def chunk_cmd(pace: str, items: str) -> list[str]:
                    return build_download_cmd(url, plan_cfg, playlist_args(plan_cfg, pace, items))
            return DownloadPlan(
                build_download_cmd(url, plan_cfg, playlist_args(plan_cfg)),
                name, out_dir, playlist_name=name, playlist_count=count,
                archive=archive, legacy_archive=legacy, chunk_cmd=chunk_cmd, pending=pending,
            )

    probe = probe_info(url, cfg)
    plan_cfg = replace(cfg, output_tpl=resolve_output_path(cfg, probe))
    return DownloadPlan(build_download_cmd(url, plan_cfg), probe.title or url, cfg.output_dir)

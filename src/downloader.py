"""yt-dlp command building and metadata probing.

Functions here never touch the file system (no folder creation): the job
manager is responsible for that right before a download starts.
"""

import json
import os
import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from .config import DownloadConfig
from .constants import (
    CONTAINER_CODEC_SORT,
    FALLBACK_CONTAINER,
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
from .ytdlp_binary import NO_WINDOW, ytdlp_cmd

_PROGRESS_RE = re.compile(r"^\[download\]\s+(\d+(?:\.\d+)?)%")
# First line yt-dlp prints for each URL it is given: marks the start of a playlist item
_START_RE = re.compile(r"^\[([\w:]+)\] Extracting URL: (.+)$")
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
    r"Video unavailable|video is unavailable|Private video|This video has been removed|no longer available"
    r"|account associated with this video has been terminated",
    re.IGNORECASE,
)
# Temporary or fixable conditions that must be retried later.
_NOT_PERMANENT_RE = re.compile(
    r"try again later|in your country|confirm your age|members.only|Join this channel", re.IGNORECASE,
)
_AGE_RESTRICTED_RE = re.compile(r"confirm your age|age.restricted|inappropriate for some users", re.IGNORECASE)
_COOKIE_ERROR_RE = re.compile(r"cookies? database|decrypt", re.IGNORECASE)
# The video was skipped by --match-filters (see format_args): nothing was downloaded
_FILTERED_RE = re.compile(r"^\[download\] .+ does not pass filter \(")
_FORMAT_UNAVAILABLE_RE = re.compile(r"Requested format is not available", re.IGNORECASE)
_MERGER_RE = re.compile(r'^\[Merger\] Merging formats into "(.+)"$')

AGE_RESTRICTED, COOKIES_FAILED, FORMAT_UNAVAILABLE = "age_restricted", "cookies_failed", "format_unavailable"

# Printed by yt-dlp once a playlist item is fully processed (see playlist_args)
DONE_MARKER = "@@YTDLP-GUI-DONE"


def is_error_line(line: str) -> bool:
    """yt-dlp ``ERROR`` line, or a video skipped because its format is not available."""
    return line.startswith("ERROR") or bool(_FILTERED_RE.match(line))


def classify_error(line: str) -> str | None:
    """Recognise yt-dlp errors that deserve a dedicated hint in the UI."""
    if _FILTERED_RE.match(line):
        return FORMAT_UNAVAILABLE
    if not line.startswith("ERROR"):
        return None
    if _COOKIE_ERROR_RE.search(line):
        return COOKIES_FAILED
    if _AGE_RESTRICTED_RE.search(line):
        return AGE_RESTRICTED
    if _FORMAT_UNAVAILABLE_RE.search(line):
        return FORMAT_UNAVAILABLE
    return None


def merged_into(line: str) -> str | None:
    """File yt-dlp merges the video and audio streams into (``[Merger]`` line)."""
    match = _MERGER_RE.match(line)
    return match.group(1) if match else None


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
    # Flat listing when the URL is a playlist: the job manager resolves its
    # folder and manifest, and builds the commands from it (``cmd`` is empty).
    playlist_info: dict | None = None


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
    """
    Format selection. webm only holds VP8/VP9/AV1 + Opus/Vorbis: yt-dlp merges
    into mkv when the best streams of the requested quality do not fit, and the
    ``ext=webm`` filter then skips the video before anything is downloaded,
    unless the user accepts the other container (``FALLBACK_CONTAINER``).
    """
    if cfg.is_audio:
        return ["-f", "bestaudio/best"]
    args = ["-f", QUALITY_OPTIONS.get(cfg.quality, QUALITY_OPTIONS["best"])]
    container = cfg.video_container
    if container == "webm":
        args += ["--merge-output-format", "webm/mkv"]
        if cfg.format_fallback != FALLBACK_CONTAINER:
            args += ["--match-filters", "ext=webm"]
        return args
    if container in CONTAINER_CODEC_SORT:
        args += ["-S", CONTAINER_CODEC_SORT[container]]
    return [*args, "--merge-output-format", container]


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

def build_download_cmd(
    urls: str | Sequence[str], cfg: DownloadConfig, extra_args: Sequence[str] = (),
) -> list[str]:
    """Assemble the full yt-dlp command list for one URL or several (playlist items)."""
    cmd: list[str] = ytdlp_cmd(*format_args(cfg), *auth_args(cfg))

    if cfg.is_audio:
        cmd += ["-x", "--audio-format", cfg.audio_format, "--audio-quality", cfg.audio_quality]
        if cfg.audio_normalize:
            cmd += ["--postprocessor-args", "ffmpeg:-af loudnorm"]

    cmd += ["-o", cfg.output_tpl or default_template(cfg.output_dir)]

    if cfg.embed_metadata:
        cmd.append("--embed-metadata")
    if cfg.embed_thumbnail and cfg.thumbnail_supported:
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

    cmd += [*extra_args, "--newline", *([urls] if isinstance(urls, str) else urls)]
    return cmd


def playlist_args(pace: str = SLOW) -> list[str]:
    """
    Extra flags for playlist items:

    - pacing (random pause between items, pause between requests, exponential
      retry backoff) to reduce the risk of YouTube rate limiting / bot checks.
      ``pace=FAST`` uses short pauses (fast download bursts, see src/pacing.py);
    - ``--force-overwrites``: only items to (re)download are given to yt-dlp,
      so an existing file is outdated or incomplete and is replaced;
    - a line marking the final file of each item (:func:`parse_done`).
    """
    fast = pace == FAST
    return [
        "--force-overwrites",
        "--sleep-requests", str(FAST_SLEEP_REQUESTS if fast else PLAYLIST_SLEEP_REQUESTS),
        "--sleep-interval", str(FAST_SLEEP_MIN if fast else PLAYLIST_SLEEP_MIN),
        "--max-sleep-interval", str(FAST_SLEEP_MAX if fast else PLAYLIST_SLEEP_MAX),
        "--retry-sleep", f"http:{PLAYLIST_RETRY_SLEEP}",
        "--retry-sleep", f"fragment:{PLAYLIST_RETRY_SLEEP}",
        "--extractor-retries", str(PLAYLIST_EXTRACTOR_RETRIES),
        # --print implies --quiet: --no-quiet keeps the progress lines
        "--print", f"after_move:{DONE_MARKER} %(extractor_key)s %(id)s %(filepath)s", "--no-quiet",
    ]


def item_template(folder: str, with_id: bool = False) -> str:
    """Output template of playlist items: no index, `` [id]`` only for titles shared by several videos."""
    return default_template(folder, "%(title)s [%(id)s].%(ext)s" if with_id else "%(title)s.%(ext)s")


def build_items_cmd(urls: Sequence[str], cfg: DownloadConfig, pace: str = SLOW, with_id: bool = False) -> list[str]:
    """One yt-dlp process for several playlist items that share the same settings."""
    item_cfg = replace(cfg, no_playlist=True, output_tpl=item_template(cfg.output_dir, with_id))
    return build_download_cmd(list(urls), item_cfg, playlist_args(pace))


def parse_done(line: str) -> tuple[str, str] | None:
    """``(item key, final file path)`` from the line printed once an item is fully processed."""
    if not line.startswith(DONE_MARKER + " "):
        return None
    parts = line[len(DONE_MARKER) + 1:].split(" ", 2)
    if len(parts) != 3:
        return None
    extractor, video_id, path = parts
    return f"{extractor.lower()} {video_id}", path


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


def parse_site_wait(line: str) -> float | None:
    """Seconds of a wait imposed by YouTube before the download (pre-roll ad duration)."""
    match = _SITE_WAIT_RE.match(line)
    return float(match.group(1)) if match else None


def parse_progress(line: str) -> float | None:
    """Extract the percentage from a ``[download]  42.0% of …`` line."""
    match = _PROGRESS_RE.match(line)
    return float(match.group(1)) if match else None


OUTCOME_OK, OUTCOME_SKIPPED, OUTCOME_UNAVAILABLE, OUTCOME_FAILED = "ok", "skipped", "unavailable", "failed"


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
    """
    Per-item tracking of a playlist download, fed with yt-dlp output lines.

    yt-dlp is given the URLs of the items to download (one process per group
    of items sharing the same settings): an item starts with its
    ``Extracting URL`` line and its final file is reported by the line printed
    by :func:`playlist_args`. The outcome of every finished item is kept in
    ``results`` until the job manager records it in the playlist manifest.
    """

    total: int = 0                     # items of the job + already downloaded ones (skipped)
    current: int = 0                   # 1-based number of the item being processed
    current_title: str = ""
    current_key: str | None = None
    ok: int = 0
    skipped: int = 0
    unavailable: int = 0
    failed: int = 0
    rate_limited: bool = False
    errors: list[str] = field(default_factory=list)
    urls: dict[str, str] = field(default_factory=dict)     # URL given to yt-dlp -> item key
    titles: dict[str, str] = field(default_factory=dict)   # item key -> title (display)
    results: dict[str, tuple[str, str]] = field(default_factory=dict)  # key -> (outcome, last error), not recorded yet
    files: dict[str, str] = field(default_factory=dict)    # key -> final file path, not recorded yet
    item_in_chunk: int = 0             # items started since the last reset (fast download chunk)
    slowdown: bool = False             # 429 / bot check / timeout seen (reset per chunk)
    _outcome: str | None = None        # outcome of the item being processed
    _item_error: str = ""
    _item_throttled: bool = False
    _throttled_streak: int = 0

    def __post_init__(self) -> None:
        # yt-dlp shortens long URLs in "Extracting URL" lines (truncate_string(url, 100, 20))
        for url, key in list(self.urls.items()):
            if len(url) > 120:
                self.urls.setdefault(url[:97] + "..." + url[-20:], key)

    @property
    def finished(self) -> int:
        return self.ok + self.skipped + self.unavailable + self.failed

    def videos_requested(self, include_open: bool = False) -> int:
        """
        Items that contacted the site (already downloaded ones excluded). The
        item being processed is counted only with *include_open*.
        """
        count = self.ok + self.unavailable + self.failed
        if include_open and self._outcome not in (None, OUTCOME_SKIPPED):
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
        if match := _START_RE.match(line):
            url = match.group(2).strip()
            if self.urls and url not in self.urls:
                return False  # nested extraction (redirect…) of the current item
            self._close_item()
            self.current_key = self.urls.get(url)
            self.current = self.finished + 1
            self.current_title = self.titles.get(self.current_key or "", "")
            self.item_in_chunk += 1
            self._outcome = OUTCOME_OK
            return True
        if done := parse_done(line):
            key, path = done
            self.files[key] = path
        elif match := _DEST_RE.match(line):
            self.current_title = Path(match.group(1).strip()).stem
        elif match := _ALREADY_DONE_RE.match(line):
            if self._outcome == OUTCOME_OK:
                self._outcome = OUTCOME_SKIPPED
        elif is_error_line(line):
            if unavailable_archive_id(line) and self._outcome in (OUTCOME_OK, OUTCOME_UNAVAILABLE):
                self._outcome = OUTCOME_UNAVAILABLE
            elif self._outcome is not None:
                self._outcome = OUTCOME_FAILED
            self._item_error = line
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
        self._item_error = ""
        self._item_throttled = False
        if self.current_key:
            self.files.pop(self.current_key, None)
        self.current_key = None

    def overall_percent(self, item_percent: float | None) -> float:
        if not self.total:
            return 0.0
        done = self.finished
        if self._outcome == OUTCOME_OK and item_percent:
            done += item_percent / 100
        return min(100.0, 100.0 * done / self.total)

    def take_results(self) -> tuple[dict[str, tuple[str, str]], dict[str, str]]:
        """Outcomes and files of the items finished since the last call."""
        results, self.results = self.results, {}
        files = {key: self.files.pop(key) for key in list(self.files) if key in results}
        return results, files

    def _close_item(self) -> None:
        if self._outcome is None:
            return
        if self._outcome == OUTCOME_OK:
            self.ok += 1
        elif self._outcome == OUTCOME_SKIPPED:
            self.skipped += 1
        elif self._outcome == OUTCOME_UNAVAILABLE:
            self.unavailable += 1
        else:
            self.failed += 1
        if self._outcome != OUTCOME_FAILED:
            self._throttled_streak = 0
        if self.current_key:
            self.results[self.current_key] = (self._outcome, self._item_error)
        self._outcome = None
        self._item_error = ""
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


_WEBM_VCODEC_RE = re.compile(r"^(vp0?[89]|av0?1)", re.IGNORECASE)
_WEBM_ACODEC_RE = re.compile(r"^(opus|vorbis)", re.IGNORECASE)


def _has_codec(value: str | None) -> bool:
    return bool(value) and value != "none"


def max_heights(formats: list[dict]) -> dict[str, int]:
    """
    Best resolution each video container can get from the formats of a video
    (``yt-dlp -J``): mp4 and mkv hold every codec, webm only VP8/VP9/AV1 with
    Opus/Vorbis audio. 0 when the container cannot be produced.
    """
    videos = [f for f in formats if _has_codec(f.get("vcodec")) and isinstance(f.get("height"), int)]
    webm_audio = any(_WEBM_ACODEC_RE.match(f.get("acodec") or "") for f in formats)
    best = max((f["height"] for f in videos), default=0)
    webm = max((
        f["height"] for f in videos
        if _WEBM_VCODEC_RE.match(f["vcodec"])
        and (webm_audio if not _has_codec(f.get("acodec")) else _WEBM_ACODEC_RE.match(f["acodec"]))
    ), default=0)
    return {"mp4": best, "mkv": best, "webm": webm}


def _codec_family(fmt: dict) -> str:
    codec = (fmt.get("vcodec") or "").lower()
    for family, prefixes in (("av1", ("av01",)), ("vp9", ("vp9", "vp09")), ("vp8", ("vp8",)),
                             ("h264", ("avc1", "h264")), ("h265", ("hev1", "hvc1", "h265"))):
        if codec.startswith(prefixes):
            return family
    return codec


# Video codec order of the format selection per container (format_args): mp4 prefers H.264
# (CONTAINER_CODEC_SORT); mkv and webm keep yt-dlp's default order, AV1 first
_CODEC_ORDER = {"mp4": ("h264", "av1", "vp9", "h265"), "mkv": ("av1", "vp9", "h265", "h264"),
                "webm": ("av1", "vp9", "vp8")}
_WEBM_FAMILIES = frozenset({"av1", "vp9", "vp8"})


def _file_size(fmt: dict) -> int:
    return fmt.get("filesize") or fmt.get("filesize_approx") or 0


def estimate_size(formats: list[dict], container: str, max_height: int | None) -> tuple[int, int] | None:
    """
    ``(height, bytes)`` of the streams a video download would select (best
    resolution up to *max_height*, then frame rate, then the container's codec
    order, plus the best audio), from the sizes yt-dlp reports; ``None`` when
    the container cannot be produced or the sizes are unknown.
    """
    videos = [
        f for f in formats
        if _has_codec(f.get("vcodec")) and isinstance(f.get("height"), int) and _file_size(f)
        and (max_height is None or f["height"] <= max_height)
    ]
    if not videos:
        return None
    height = max(f["height"] for f in videos)
    fps = max(f.get("fps") or 0 for f in videos if f["height"] == height)
    order = _CODEC_ORDER.get(container, _CODEC_ORDER["mkv"])
    video = min(
        (f for f in videos if f["height"] == height and (f.get("fps") or 0) == fps),
        key=lambda f: (order.index(_codec_family(f)) if _codec_family(f) in order else len(order),
                       f.get("protocol") != "https"),
    )
    if container == "webm" and _codec_family(video) not in _WEBM_FAMILIES:
        return None
    if _has_codec(video.get("acodec")):
        return height, _file_size(video)
    audios = [f for f in formats if not _has_codec(f.get("vcodec")) and _has_codec(f.get("acodec")) and _file_size(f)]
    wanted = "mp4a" if container == "mp4" else "opus"
    audio = max(audios, key=lambda f: ((f.get("acodec") or "").startswith(wanted), f.get("abr") or 0), default=None)
    return height, _file_size(video) + (_file_size(audio) if audio else 0)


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
    Decide how *url* will be downloaded.

    - Playlist mode (``no_playlist=False``) and *url* is a playlist: the plan
      carries the flat listing; the job manager resolves the playlist folder
      and its manifest, then downloads the missing items (see src/jobs.py).
    - Otherwise: single-video flow with automatic ``(n)`` deduplication.
    """
    if not cfg.no_playlist:
        playlist = fetch_playlist_info(url, cfg)
        if playlist:
            name = playlist.get("title") or "Playlist"
            count = playlist.get("playlist_count") or len(playlist.get("entries") or [])
            return DownloadPlan(
                [], name, cfg.output_dir, playlist_name=name, playlist_count=count, playlist_info=playlist,
            )

    probe = probe_info(url, cfg)
    plan_cfg = replace(cfg, output_tpl=resolve_output_path(cfg, probe))
    return DownloadPlan(build_download_cmd(url, plan_cfg), probe.title or url, cfg.output_dir)

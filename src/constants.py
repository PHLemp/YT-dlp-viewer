import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

APP_DIR: Path = Path(__file__).resolve().parent.parent

# The app always uses the yt-dlp binary shipped next to app.py.
if sys.platform == "win32":
    YTDLP_EXE: Path = APP_DIR / "yt-dlp.exe"
    YTDLP_DOWNLOAD_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
elif sys.platform == "darwin":
    YTDLP_EXE = APP_DIR / "yt-dlp"
    YTDLP_DOWNLOAD_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos"
else:
    YTDLP_EXE = APP_DIR / "yt-dlp"
    YTDLP_DOWNLOAD_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"

HISTORY_FILE: Path = APP_DIR / "history.json"
SETTINGS_FILE: Path = APP_DIR / "settings.json"
PLAYLISTS_FILE: Path = APP_DIR / "playlists.json"   # index of the playlist folders the app knows

# Manifest stored in every playlist folder: everything needed to use the folder elsewhere
PLAYLIST_MANIFEST: str = "yt-dlp-playlist.json"

DEFAULT_OUTPUT_DIR: str = str(Path.home() / "Downloads")
DEFAULT_SUB_LANGS: str = "fr,en"

# ---------------------------------------------------------------------------
# Authentication — cookies read by yt-dlp from the user's browser
# ---------------------------------------------------------------------------

COOKIE_BROWSERS: list[str] = ["brave", "chrome", "edge", "firefox", "opera", "vivaldi", "chromium"]
DEFAULT_COOKIE_BROWSER: str = "brave"

# JavaScript runtimes yt-dlp needs to solve YouTube challenges (mandatory with
# account cookies). yt-dlp only enables "deno" by default; these are added when on PATH.
EXTRA_JS_RUNTIMES: tuple[str, ...] = ("node", "bun")
ALL_JS_RUNTIMES: tuple[str, ...] = ("deno", *EXTRA_JS_RUNTIMES)

# ---------------------------------------------------------------------------
# Video quality presets (yt-dlp format selectors)
# ---------------------------------------------------------------------------

QUALITY_OPTIONS: dict[str, str] = {
    "best":  "bestvideo+bestaudio/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p":  "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p":  "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "360p":  "bestvideo[height<=360]+bestaudio/best[height<=360]",
}
DEFAULT_QUALITY: str = "best"

# ---------------------------------------------------------------------------
# Format lists
# ---------------------------------------------------------------------------

VIDEO_CONTAINERS: list[str] = ["mp4", "mkv", "webm"]

# Codec preferences (yt-dlp -S) at the chosen resolution, so that the streams suit
# the container: H.264/AAC play everywhere in mp4. webm keeps yt-dlp's default
# order, which already prefers AV1/VP9 and Opus; mkv accepts every codec.
CONTAINER_CODEC_SORT: dict[str, str] = {"mp4": "res,fps,vcodec:h264,acodec:aac"}

# When the container cannot hold the streams of the requested quality (webm only
# takes VP8/VP9/AV1 + Opus/Vorbis): fail before downloading, or save as mkv.
FALLBACK_FAIL, FALLBACK_CONTAINER = "fail", "container"
FORMAT_FALLBACKS: list[str] = [FALLBACK_FAIL, FALLBACK_CONTAINER]

# Extensions yt-dlp can embed a thumbnail into (yt_dlp/postprocessor/embedthumbnail.py)
THUMBNAIL_EXTS: frozenset[str] = frozenset({"mp3", "mkv", "mka", "ogg", "opus", "flac", "m4a", "mp4", "m4v", "mov"})

AUDIO_FORMATS: list[str] = ["mp3", "m4a", "opus", "flac", "wav"]

# Formats no longer offered but still valid in existing playlists and history entries
LEGACY_AUDIO_FORMATS: list[str] = ["vorbis"]

# Old names read from settings, manifests and history: "aac" gave the same .m4a file as
# "m4a" (but raw ADTS when the source was already AAC)
FORMAT_ALIASES: dict[str, str] = {"aac": "m4a"}

# File extension actually produced by `yt-dlp -x --audio-format <fmt>` when it differs
AUDIO_FORMAT_EXT: dict[str, str] = {"aac": "m4a", "vorbis": "ogg"}

# Audio formats where --audio-quality has no effect: lossless ones, and opus (yt-dlp
# ignores VBR values for it, and copies YouTube's Opus audio without converting it)
FIXED_QUALITY_FORMATS: frozenset[str] = frozenset({"flac", "wav", "opus"})

AUDIO_QUALITIES: dict[str, str] = {
    "vbr0":   "0",
    "vbr2":   "2",
    "vbr5":   "5",
    "vbr9":   "9",
    "cbr128": "128K",
    "cbr192": "192K",
    "cbr256": "256K",
    "cbr320": "320K",
}

# ---------------------------------------------------------------------------
# Downloads & history
# ---------------------------------------------------------------------------

MAX_CONCURRENT_DOWNLOADS: int = 2
JOB_LOG_MAX_LINES: int = 500      # lines kept in memory per running job
HISTORY_MAX: int = 500            # entries kept in history.json
HISTORY_LOG_MAX_CHARS: int = 8000  # tail of the yt-dlp log stored per history entry
HISTORY_ERRORS_MAX: int = 200     # error lines stored per history entry
HISTORY_PAGE_SIZE: int = 20       # history entries shown at once ("Show more" adds as many)

# ---------------------------------------------------------------------------
# Playlists — pacing to limit YouTube rate limiting / bot checks
# ---------------------------------------------------------------------------

MAX_CONCURRENT_PLAYLISTS: int = 1      # playlists never download in parallel
PLAYLIST_SLEEP_REQUESTS: int = 1       # seconds between metadata requests
PLAYLIST_SLEEP_MIN: int = 4            # random pause between two items (seconds)
PLAYLIST_SLEEP_MAX: int = 10
PLAYLIST_RETRY_SLEEP: str = "exp=2:60"  # backoff between HTTP/fragment retries
PLAYLIST_EXTRACTOR_RETRIES: int = 5
PLAYLIST_RATE_LIMIT_ABORT: int = 3     # consecutive throttled items before stopping the job
PLAYLIST_ERRORS_MAX: int = 200         # error lines kept per playlist job

# "Fast download" option (playlists): fast bursts alternating with calm chunks,
# back to calm pacing as soon as YouTube pushes back (see src/pacing.py).
FAST_SLEEP_REQUESTS: float = 0.5
FAST_SLEEP_MIN: int = 1
FAST_SLEEP_MAX: int = 3
FAST_BURST_ITEMS: int = 10             # items per fast burst
FAST_CALM_ITEMS: int = 5               # items at normal pacing after each burst
FAST_COOLDOWN_SECONDS: int = 120       # pause after a slowdown signal (429, bot check, timeout)
FAST_RECOVERY_ITEMS: int = 30          # items at normal pacing before trying a burst again
FAST_MAX_DOWNGRADES: int = 2           # after that many slowdowns, the rest stays calm
# Hourly quota guard (YouTube: ~300 videos/h for guest sessions, ~2000/h for accounts).
# Past these counts over the last hour (all jobs), fast bursts run at calm pace.
FAST_HOURLY_GUARD_GUEST: int = 200
FAST_HOURLY_GUARD_ACCOUNT: int = 1300

# YT-DLP GUI

Streamlit-based graphical interface for [yt-dlp](https://github.com/yt-dlp/yt-dlp).
Supports YouTube, Vimeo, Twitch, SoundCloud, and [hundreds of other sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).

The app is meant to run **locally**, for **one user at a time**. The server is bound to `localhost` only.

---

## Project structure

```
YT-dlp-viewer/
├── app.py                     # Entry point — page config, URL input, action buttons
├── run.bat / run.sh           # Launchers: create .venv, install requirements, start the app
├── README.md                  # User-facing install and usage guide
├── LICENSE                    # MIT
├── requirements.txt           # Runtime dependency (streamlit)
├── requirements-dev.txt       # + pytest
├── yt-dlp.exe                 # yt-dlp binary — the ONLY one used by the app (not in Git, downloaded on first launch)
├── history.json               # Auto-generated download history (not in Git)
├── settings.json              # Auto-generated user preferences (sidebar, not in Git)
│
├── .streamlit/config.toml     # Theme (dark, red accent) + server bound to localhost:8501
├── .vscode/launch.json        # VS Code Run/Debug configuration
│
├── src/                       # Business logic — no Streamlit imports outside src/ui/
│   ├── __init__.py            # Public re-exports
│   ├── constants.py           # Paths, quality presets, format lists, limits
│   ├── config.py              # DownloadConfig (frozen dataclass)
│   ├── ytdlp_binary.py        # Bundled binary: path, version, update, ytdlp_cmd()
│   ├── downloader.py          # Pure command building, probing, progress parsing
│   ├── jobs.py                # DownloadManager — background download queue
│   ├── pacing.py              # AdaptivePacer — fast/calm chunks for the fast download option
│   ├── history.py             # HistoryStore — thread-safe, atomic JSON persistence
│   ├── settings.py            # load_settings() / save_settings()
│   ├── utils.py               # sanitize_dirname, open_folder, format_duration
│   └── ui/                    # Streamlit rendering only
│       ├── __init__.py
│       ├── state.py           # Process-wide singletons (st.cache_resource) + cached yt-dlp version
│       ├── sidebar.py         # render_sidebar() → DownloadConfig; yt-dlp/FFmpeg section
│       ├── download_view.py   # render_jobs(cfg) — live download queue (st.fragment) + render_outcome()
│       ├── info_view.py       # start_lookup() / render_lookup() — Info & Formats in a background thread
│       ├── history_view.py    # render_history(cfg) — filter, pagination, saved outcome
│       ├── actions.py         # start_downloads() (dedupe) + "Relaunch" menu + toasts kept across st.rerun()
│       └── i18n/              # Translations (see Internationalisation)
│
└── tests/                     # pytest suite (no network, no real yt-dlp)
    ├── test_app.py
    ├── test_config.py
    ├── test_download_view.py
    ├── test_downloader.py
    ├── test_history.py
    ├── test_history_view.py
    ├── test_i18n.py
    ├── test_info_view.py
    ├── test_jobs.py
    └── test_pacing.py
```

---

## Architecture

- **`app.py`** is thin: it renders the sidebar, the URL input and the buttons, then delegates.
  - **Download**: `get_manager().submit(urls, cfg)`. It returns immediately and the page stays responsive.
  - **Info** and **Formats**: `start_lookup()` runs them in a background thread, started only by the button click; results are kept in the session until 🗑️ or the next click. Every rerun only displays them, or waits for those still running: it never starts a request. This matters with Chromium cookies: the `yt-dlp-ChromeCookieUnlock` plugin restarts the browser's network process, so the page reconnects (and reruns) in the middle of the request. Changing a setting that affects the result (`result_settings()`: « single video », cookies) only shows a notice to click again.
- **`src/`** (outside `ui/`) contains all logic and is unit-tested without Streamlit.
- **`src/ui/`** only renders. Shared state lives in process-wide singletons (`src/ui/state.py`):
  - `get_history_store()` → `HistoryStore`
  - `get_manager()` → `DownloadManager`
  
  Downloads and history therefore survive reruns, page reloads and multiple tabs.
- **`DownloadConfig`** (`src/config.py`) is the single data contract. `render_sidebar()` builds it and passes it to every action. It is immutable: use `dataclasses.replace()` to derive a variant (for example to set `output_dir` for a batch, or `output_tpl`).

### yt-dlp binary

- The app **always** uses the binary next to `app.py`:
  - `yt-dlp.exe` on Windows
  - `yt-dlp` on macOS and Linux
  
  It never looks in `PATH` and never uses the pip package. The binary is not tracked by Git (`.gitignore`).
- **First launch**: when the binary is missing, the sidebar downloads it automatically, once per process (`claim_ytdlp_auto_install()` in `src/ui/state.py`), so an offline start does not retry on every rerun. The button below remains available to retry.
- `ytdlp_cmd(*args)` builds every command and always adds `--encoding utf-8`. Without it, yt-dlp.exe writes to pipes in the ANSI codepage on Windows, which corrupts accented titles and breaks dedupe. It also adds `--js-runtimes node` / `bun` when they are on `PATH` (`available_js_runtimes()`; yt-dlp only enables deno by default).
- The sidebar **🔄 Update** button calls `update_ytdlp()`:
  - If the binary exists, it runs `yt-dlp -U`.
  - If the binary is missing, it downloads the latest GitHub release.
  
  The button is disabled while downloads are active, because the exe is locked on Windows.
- **FFmpeg** must be installed and on `PATH`. yt-dlp needs it to merge video and audio, extract audio, and embed metadata, thumbnails and subtitles. The sidebar shows whether FFmpeg was detected.
- A **JavaScript runtime** (Node.js, Deno or Bun) is needed to solve YouTube challenges. It is mandatory with account cookies: without it only image formats are returned. The sidebar warns when cookies are enabled and none is found.

### Download pipeline (`src/jobs.py`)

`DownloadManager.submit(urls, cfg)` creates one `Job` per URL. With 2+ URLs, the jobs go into a `Batch - <date>` subfolder. Jobs run in a `ThreadPoolExecutor` with up to `MAX_CONCURRENT_DOWNLOADS` (2) in parallel.

Each job goes through these steps:

1. **preparing**: `prepare_download()` probes the URL.
   - Playlist (when `no_playlist` is off): it gets a sub-folder named after the playlist, and `playlist_args()` is added to the command (see *Playlists* below).
   - Single video: `resolve_output_path()` appends ` (1)`, ` (2)`… if the final file already exists.
   - The probe uses the same format flags as the real download (including `--merge-output-format`), so the planned extension matches the final one.
2. **downloading**: `build_download_cmd()` builds the command and the yt-dlp process is streamed. The progress percentage is parsed from the output and the log is capped at `JOB_LOG_MAX_LINES`.
3. **done / partial / failed / cancelled**: an entry is added to the history. `partial` (⚠️) is used for a playlist where some items failed but others succeeded.

Notes:

- **Cancel**:
  - A queued job is dropped and no history entry is written.
  - A running job has its whole process tree killed (`taskkill /T` on Windows, `killpg` on POSIX) and gets the history status ⏹️.
- **Missing binary**: the job fails with `error="ytdlp_missing"`, which is translated in the UI.
- **Live UI**: `render_jobs()` is an `@st.fragment(run_every=1s)` while jobs are active. When the last job ends, it triggers a full rerun to refresh the history.
- **Clearing finished jobs**: `clear_finished()` removes them from the panel. The history keeps them.
- **Submitting**: `start_downloads()` skips duplicate URLs and URLs already queued or downloading, then clears the URL field.
- **Relaunch** (finished job or history entry): a menu offers the original settings (`Job.cfg`, or `config` in the history entry) or the current sidebar settings, listing only the settings that differ (`changed_fields()` in `src/config.py`).

### Playlists

Long playlists (100+ items) are paced and resumable, to limit YouTube rate limiting and bot checks:

- **Pacing** (`playlist_args()`, values in `src/constants.py` → `PLAYLIST_*`): random pause between items (`--sleep-interval` / `--max-sleep-interval`), pause between requests (`--sleep-requests`), exponential backoff on retries (`--retry-sleep`), more `--extractor-retries`.
- **One playlist at a time** (`MAX_CONCURRENT_PLAYLISTS`): a second playlist waits in *preparing* (`Job.waiting_slot`) and can still be cancelled.
- **Resume**: `--download-archive <playlist folder>/.yt-dlp-archive-<mode>-<quality>-<ext>.txt`. yt-dlp records an item only once it is downloaded **and** post-processed, so relaunching the same URL skips finished items without contacting YouTube. `--force-overwrites` redoes any file that is not in the archive (for example one interrupted during conversion). The archive is per mode, quality and extension, so the same playlist in another format or quality is downloaded again. An older `.yt-dlp-archive-<mode>-<ext>.txt` is copied to the new name before the first run (`DownloadManager._adopt_legacy_archive()`), so playlists started before this change still resume.
- **Progress**: `PlaylistProgress` (`src/downloader.py`) is fed every output line. It tracks item X/N, the current title, and the downloaded / already present / unavailable / failed counters plus the error lines. The UI shows an overall bar and a bar for the current item.
- **Unavailable videos**: an `ERROR: [youtube] <id>: …` line meaning the video is permanently gone (deleted, private, terminated account — `unavailable_archive_id()`) counts as *unavailable*, not *failed*. Once yt-dlp exits, `DownloadManager._record_unavailable()` appends `youtube <id>` to the playlist archive (yt-dlp reads the archive only at startup), so relaunches skip it. Temporary or fixable errors are never archived: "try again later", geo-blocking, age restriction, members-only. A playlist whose only errors are unavailable videos ends as ✅ even though yt-dlp exits with code 1.
- **Rate-limit stop**: after `PLAYLIST_RATE_LIMIT_ABORT` (3) consecutive items fail with a throttling error (HTTP 429, bot check, captcha, or "This content isn't available, try again later", which is YouTube's hourly quota), the process is killed (`rate_limited`), because continuing only extends the block. The UI tells the user to wait and relaunch.
- **YouTube's own wait**: `[download] Sleeping X seconds as required by the site` is not rate limiting. Since 2025, YouTube refuses to serve media before the pre-roll ad would have finished. yt-dlp computes that time (`available_at`) and waits. This wait replaces our pause when it is longer, it is not added to it. The UI shows it (`parse_site_wait()`, `Job.site_wait_until`). YouTube's quota (yt-dlp wiki): ~300 videos/h for guest sessions, ~2000/h for accounts.
- **Fast download** (`fast_download`, off by default): the items still to download run in chunks, one yt-dlp process each (`--playlist-items`, `DownloadPlan.chunk_cmd(pace, items)`).
  - **Pending items**: before starting, the flat playlist entries are compared with the archive (`pending_indices()`, key `ie_key.lower() + " " + id`). Archived items are counted as skipped up front, so they never consume a burst or a relaunch. If nothing is pending, yt-dlp is not run. Chunks select only pending indices (`items_spec()`, e.g. `3:6,9`). yt-dlp numbers items per chunk, so `PlaylistProgress.index_map` / `chunked` keep the X/N display absolute.
  - **Pacing**: `AdaptivePacer` (`src/pacing.py`) alternates fast bursts (`FAST_BURST_ITEMS`, short `FAST_SLEEP_*` pauses) with calm chunks (`FAST_CALM_ITEMS`, normal pacing).
  - **Slowdown**: on the first slowdown signal of a burst (throttling or `timed out`, warnings included — `PlaylistProgress.slowdown`), the burst process is killed and the interrupted item is forgotten (`abandon_item()`). It is retried after a `FAST_COOLDOWN_SECONDS` pause, at calm pacing for `FAST_RECOVERY_ITEMS` items. After `FAST_MAX_DOWNGRADES` slowdowns, the rest stays calm.
  - **Hourly guard**: `DownloadManager.videos_last_hour()` counts the videos requested from the site in the last hour, across all jobs and excluding archive skips. The count lives in memory and resets when the app restarts. Past `FAST_HOURLY_GUARD_GUEST` (200), or `FAST_HOURLY_GUARD_ACCOUNT` (1300) with cookies, bursts run at calm pace (`Job.pace == "guard"`).
  - **Cancel and UI**: the pause can be interrupted by Cancel (`Job._cancel_event`). The UI shows the current pace (`Job.pace`) and the cooldown (`Job.pause_until`).
  - **No parallelism**: downloads are deliberately never parallelised, because two streams double the request rate seen by YouTube.

### Key functions — `src/downloader.py`

All functions are pure apart from the yt-dlp subprocess calls. None of them creates folders.

| Function | Description |
|---|---|
| `format_args(cfg)` | Format and post-processing flags shared by the probe and the download |
| `escape_tpl(text)` | Escapes `%` in output templates (`%%`) |
| `probe_info(url, cfg)` → `ProbeResult` | `--print` (no download): title, planned filename, playlist title |
| `resolve_output_path(cfg, probe)` → `str` | `-o` template with dedupe counter |
| `build_download_cmd(url, cfg, extra_args=())` → `list[str]` | Full yt-dlp command (`extra_args` inserted before the URL) |
| `playlist_args(cfg, pace=SLOW, items="")` → `list[str]` | Pacing (calm or fast) + download-archive flags for playlists, optional `--playlist-items` |
| `list_formats_cmd(url)` | `-F` command |
| `parse_progress(line)` → `float \| None` | Percentage from a `[download]` line |
| `PlaylistProgress.feed(line)` | Per-item playlist tracking (X/N, counters, errors, rate limit) |
| `pending_indices(entries, count, archived)` / `items_spec(indices)` | Fast download: playlist indices not in the archive, and their `--playlist-items` selection |
| `read_archive(path)` | Entries of a download archive |
| `parse_site_wait(line)` | Seconds of a wait imposed by YouTube (pre-roll ad) |
| `fetch_video_info(url, cfg=None)` → `(info, error)` | `--dump-single-json --flat-playlist` metadata: a video, or a playlist (`_type == "playlist"`, flat `entries`, no per-video request) unless `no_playlist` is on; `playlist_unreadable` is set when yt-dlp falls back to the video because the playlist is private or gone; or an error message |
| `auth_args(cfg)` | `--cookies-from-browser <browser>` when `use_cookies` is on, otherwise nothing. Added to every yt-dlp call (probe, playlist info, download, info, formats) |
| `classify_error(line)` | `age_restricted` / `cookies_failed` for `ERROR` lines that get a translated hint in the UI (`Job.error_kinds`) |
| `prepare_download(url, cfg)` → `DownloadPlan` | Probe + output path resolution |

---

## DownloadConfig fields

| Field | Type | Description |
|---|---|---|
| `output_dir` | `str` | Download folder, created by the job when it runs |
| `mode` | `"video"` \| `"audio"` | Download mode |
| `audio_format` | `str` | `mp3`, `m4a`, `opus`, `flac`, `wav`, `aac`, `vorbis` |
| `audio_quality` | `str` | yt-dlp `--audio-quality` value (`0`–`9` or `128K`…) |
| `audio_normalize` | `bool` | FFmpeg loudnorm filter |
| `quality` | `str` | Key into `QUALITY_OPTIONS` (video mode only) |
| `video_container` | `str` | `mp4`, `mkv`, `webm` |
| `embed_metadata` | `bool` | `--embed-metadata` |
| `embed_thumbnail` | `bool` | `--embed-thumbnail` |
| `write_subs` | `bool` | `--write-subs` |
| `embed_subs` | `bool` | `--embed-subs` |
| `sub_langs` | `str` | Comma-separated language codes |
| `no_playlist` | `bool` | `--no-playlist` |
| `rate_limit` | `str` | e.g. `2M`, `500K` |
| `use_cookies` | `bool` | Read cookies from the browser (`--cookies-from-browser`). Off: no cookies at all |
| `cookies_browser` | `str` | One of `COOKIE_BROWSERS` (default `brave`) |
| `fast_download` | `bool` | Playlists: adaptive fast/calm pacing (see *Playlists*) |
| `output_tpl` | `str` | Internal: resolved `-o` template, set by the job manager |

Derived properties:

- `is_audio`
- `final_ext`: the extension actually produced. For example `aac` gives `m4a` and `vorbis` gives `ogg` (see `AUDIO_FORMAT_EXT`).
- `format_label`

Browser cookies are optional and off by default. Enable them only for content that needs an account, such as age-restricted videos. yt-dlp reads them from the default profile of the chosen browser, so the user must be signed in to YouTube there. Notes:

- Chromium browsers lock their cookie database while running. The `yt-dlp-ChromeCookieUnlock` plugin (`%APPDATA%\yt-dlp\plugins`) works around that, otherwise the browser must be closed.
- Chrome and Edge use app-bound encryption, which yt-dlp often cannot decrypt. Brave and Firefox work.
- Downloads made with cookies are tied to the Google account.

---

## Persistence

### `settings.json`

The sidebar preferences are written atomically whenever a value changes:

- the language code
- every `DownloadConfig` field except `output_tpl`
- `audio_quality`, stored as a key of `AUDIO_QUALITIES` (for example `vbr0`)

Invalid or missing values fall back to the defaults.

### `history.json`

The file holds a JSON array, oldest entry first:

```json
{
  "id":         "uuid4 string",
  "date":       "YYYY-MM-DD HH:MM:SS",
  "url":        "https://...",
  "title":      "Video title",
  "mode":       "video | audio",
  "format":     "mp4 | mp3 | ...",
  "status":     "✅ | ⚠️ | ❌ | ⏹️",
  "output":     "tail of the yt-dlp log",
  "output_dir": "absolute path to the download folder",
  "summary":    {"returncode": 1, "error": "", "error_kinds": ["age_restricted"], "errors": ["ERROR: ..."],
                 "playlist": {"total": 8, "ok": 5, "skipped": 1, "unavailable": 0, "failed": 2, "rate_limited": false}},
  "config":     {"output_dir": "...", "mode": "video", "quality": "best", "...": "DownloadConfig.to_dict()"}
}
```

`⚠️` means a playlist completed with some failed items. `⏹️` means cancelled. `summary` (`Job.summary()`) and `config` let the history show the outcome and relaunch with the original settings; `playlist` is present only for playlists. Entries written before these fields existed have neither and only show their log.

`HistoryStore` behaviour:

- It is thread-safe (lock) and keeps the history in memory.
- Writes are atomic: temp file, then `fsync`, then `os.replace`.
- It keeps the `HISTORY_MAX` (500) most recent entries.
- The `output` log is truncated to its last `HISTORY_LOG_MAX_CHARS` (8000) characters.
- An unreadable file is renamed to `history.corrupt-<timestamp>.json` and is never overwritten.
- Edit `history.json` by hand only while the app is stopped. The running app keeps the history in memory and would overwrite your changes.

---

## Running the app

Double-click `run.bat` (Windows) or run `sh run.sh` (macOS / Linux). On first run the launcher creates `.venv` and installs `requirements.txt`. It reinstalls them whenever `requirements.txt` changes, comparing it with the copy kept in `.venv/requirements.installed`.

Manually:

```powershell
.\.venv\Scripts\streamlit run app.py
```

Or press **F5** in VS Code (configuration: `▶ Lancer YT-DLP GUI`). The app is available at **http://localhost:8501**.

## Tests

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

The tests mock yt-dlp, so they need neither network access nor the binary. They cover:

- dedupe and extension prediction, and `%` escaping
- command building
- progress parsing, including playlist item tracking and rate-limit detection
- history: rotation, corrupt-file backup, truncation
- the job manager: success, batch, cancel, missing binary, partial playlist, rate-limit stop, archiving of unavailable videos, fast download (archived items skipped up front, switch to calm pace on 429, hourly guard), outcome and settings saved in the history, adoption of a legacy archive
- the adaptive pacer: burst/calm alternation, cooldown and recovery, permanent calm after repeated slowdowns
- the UI (Streamlit `AppTest`): panels keep their open state while the queue refreshes, history outcome/filter/pagination/clear confirmation, relaunch, URL submission (duplicates, cleared field)

---

## Dependencies

| Dependency | Role |
|---|---|
| Python 3.12+ | Runtime (local `.venv/`) |
| `streamlit >= 1.57` | UI framework (`st.fragment`, keyed expanders preserve open state) |
| yt-dlp binary | Media downloader backend, downloaded on first launch and updated from the sidebar |
| FFmpeg (system `PATH`) | Merge, audio extraction, embedding |

Install: `.\.venv\Scripts\pip install -r requirements.txt`

---

## Modifying the app

| Goal | File to edit |
|---|---|
| Add a sidebar option | `src/config.py` (field) + `src/ui/sidebar.py` (widget via `_widget()`; it is persisted automatically) + `src/downloader.py` (`format_args` / `build_download_cmd`; options needed by every call, like cookies, go in `auth_args`) |
| Change yt-dlp flags | `src/downloader.py`. Flags that change the output file go in `format_args()`, so that the probe stays consistent with the download |
| Change the info card | `src/ui/info_view.py` → `render_info()` |
| Change the live download panel | `src/ui/download_view.py` → `_render_job()` |
| Add a history field | `src/jobs.py` → `DownloadManager._finish()` + `src/ui/history_view.py` |
| Change concurrency or limits | `src/constants.py` (`MAX_CONCURRENT_DOWNLOADS`, `MAX_CONCURRENT_PLAYLISTS`, `HISTORY_MAX`, …) |
| Change playlist pacing | `src/constants.py` → `PLAYLIST_*` (calm) and `FAST_*` (fast download) |
| Add a video quality preset | `src/constants.py` → `QUALITY_OPTIONS` + a `quality_<key>` translation in every language file |
| Add an audio quality | `src/constants.py` → `AUDIO_QUALITIES` + an `aq_<key>` translation in every language file |
| Add an audio format | `src/constants.py` → `AUDIO_FORMATS` (+ `AUDIO_FORMAT_EXT` if yt-dlp produces another extension) |
| Change the theme or port | `.streamlit/config.toml` |
| Add or edit a translation | `src/ui/i18n/<lang>.py` |

---

## Internationalisation

The UI is fully translated into **Français, English, Español, 中文简体, Deutsch, Nederlands, Русский**.

Translation strings live in `src/ui/i18n/<code>.py`. Each file exports a single `STRINGS: dict[str, str]` of 157 keys. `fr.py` is the reference: every key defined there must exist in every other file. User-facing errors (for example a missing binary) are translated keys too, never hard-coded strings.

### Adding a new language

1. Copy `src/ui/i18n/fr.py` to `src/ui/i18n/<code>.py` and translate all values.
2. In `src/ui/i18n/__init__.py`:
   - Import the module: `from .<code> import STRINGS as _<code>`
   - Add an entry to `LANGUAGES`: `"Display name": "<code>"`
   - Register it in `_CATALOG`: `"<code>": _<code>`

No other file needs to change.

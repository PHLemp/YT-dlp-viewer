# YT-DLP GUI

Streamlit-based graphical interface for [yt-dlp](https://github.com/yt-dlp/yt-dlp).
Supports YouTube, Vimeo, Twitch, SoundCloud, and [hundreds of other sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).

The app is meant to run **locally**, for **one user at a time**. The server is bound to `localhost` only.

---

## Project structure

```
YT-dlp-viewer/
├── app.py                     # Entry point — page config, sidebar, page navigation (Download / My playlists)
├── run.bat / run.sh           # Launchers: create .venv, install requirements, start the app
├── README.md                  # User-facing install and usage guide
├── LICENSE                    # MIT
├── requirements.txt           # Runtime dependency (streamlit)
├── requirements-dev.txt       # + pytest
├── yt-dlp.exe                 # yt-dlp binary — the ONLY one used by the app (not in Git, downloaded on first launch)
├── history.json               # Auto-generated download history (not in Git)
├── settings.json              # Auto-generated user preferences (sidebar + format panel, not in Git)
├── playlists.json             # Auto-generated index of the playlist folders the app knows (not in Git)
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
│   ├── playlist.py            # Playlist manifest (yt-dlp-playlist.json): model, online merge, file matching, edits
│   ├── playlist_store.py      # PlaylistStore — locked in-memory manifests + playlists.json index
│   ├── playlist_sync.py       # PlaylistSyncer — background online synchronisation
│   ├── legacy.py              # Conversion of old-format playlist folders (download archives)
│   ├── history.py             # HistoryStore — thread-safe, atomic JSON persistence
│   ├── settings.py            # load_settings() / save_settings()
│   ├── utils.py               # sanitize_dirname, open_folder, format_duration
│   └── ui/                    # Streamlit rendering only
│       ├── __init__.py
│       ├── state.py           # Process-wide singletons (st.cache_resource) + cached yt-dlp version
│       ├── navigation.py      # Page registry + open_playlist() / load_playlist_url()
│       ├── prefs.py           # Preferences bound to settings.json: bound_widget(), build_config()
│       ├── sidebar.py         # render_sidebar() → DownloadConfig; shared settings + yt-dlp/FFmpeg section
│       ├── format_panel.py    # Download page format panel (mode, format, quality, embedding)
│       ├── format_info.py     # Format descriptions, audio size estimates, pick_format_quality()
│       ├── download_page.py   # Main page: URL input, buttons, results, queue, history
│       ├── download_view.py   # render_jobs(cfg) — live download queue (st.fragment) + render_outcome()
│       ├── info_view.py       # start_lookup() / render_lookup() — Info & Formats in a background thread
│       ├── history_view.py    # render_history(cfg) — filter, pagination, saved outcome
│       ├── actions.py         # start_downloads() (dedupe) + "Relaunch" menu + toasts kept across st.rerun()
│       ├── playlists_view.py  # "My playlists" page: known playlists, load an online playlist, import / search
│       ├── playlist_detail.py # Playlist page: header, sync, defaults, filters, grid (st.data_editor), actions
│       ├── playlist_labels.py # Shared labels (states, formats, qualities, copies)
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
    ├── test_pacing.py
    ├── test_playlist.py
    ├── test_playlist_store.py
    └── test_playlist_view.py
```

---

## Architecture

- **`app.py`** is thin: it renders the sidebar and runs `st.navigation` with two pages (`position="top"`):
  - **⬇️ Download** (`src/ui/download_page.py`, default page): URL input, the format panel (`format_panel.py`) and buttons.
    - **Download**: `get_manager().submit(urls, cfg)`. It returns immediately and the page stays responsive.
    - **⚙️ Customise…**: opens the first URL in *My playlists*, ready to be loaded (`navigation.load_playlist_url()`).
    - **Info** and **Formats**: `start_lookup()` runs them in a background thread, started only by the button click; results are kept in the session until 🗑️ or the next click. Every rerun only displays them, or waits for those still running: it never starts a request. This matters with Chromium cookies: the `yt-dlp-ChromeCookieUnlock` plugin restarts the browser's network process, so the page reconnects (and reruns) in the middle of the request. Changing a setting that affects the result (`result_settings()`: « single video », cookies) only shows a notice to click again.
  - **📚 My playlists** (`src/ui/playlists_view.py` + `playlist_detail.py`): see *Playlist manager* below. Other modules switch to it with `navigation.open_playlist(folder)`.
- **`src/`** (outside `ui/`) contains all logic and is unit-tested without Streamlit.
- **`src/ui/`** only renders. Shared state lives in process-wide singletons (`src/ui/state.py`):
  - `get_history_store()` → `HistoryStore`
  - `get_playlist_store()` → `PlaylistStore`
  - `get_syncer()` → `PlaylistSyncer`
  - `get_manager()` → `DownloadManager` (uses the playlist store)
  
  Downloads, history and playlists therefore survive reruns, page reloads and multiple tabs.
- **`DownloadConfig`** (`src/config.py`) is the single data contract, built from the saved preferences (`src/ui/prefs.py` → `build_config()`):
  - the **sidebar** only holds settings shared by both pages: language, download folder, fast download, rate limit, cookies, yt-dlp/FFmpeg;
  - the **format panel** of the Download page (collapsed, its title sums up the format) holds mode, format, quality, embedding, subtitles and « single video ». `render_format_panel()` returns the config used by that page. The playlist manager does not show them: a playlist uses its own defaults, and a new one picks its format when it is created (pre-filled with the panel's).

  It is passed to every action. It is immutable: use `dataclasses.replace()` to derive a variant (for example to set `output_dir` for a batch, or `output_tpl`).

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
- **Format availability**: a container cannot hold every codec. webm only takes VP8/VP9/AV1 video and Opus/Vorbis audio, so webm at a quality where the site only offers H.264 cannot be produced. `format_args()` handles it with no extra request:
  - mp4: `-S res,fps,vcodec:h264,acodec:aac` (`CONTAINER_CODEC_SORT`) prefers the most compatible codecs at the requested resolution; mkv accepts everything;
  - webm: `--merge-output-format webm/mkv` (yt-dlp merges into mkv when the selected streams do not fit) and, with `format_fallback == "fail"` (default, sidebar setting), `--match-filters ext=webm`: the video is skipped **before** anything is downloaded and yt-dlp prints `[download] <title> does not pass filter (ext=webm), skipping ..` with exit code 0. `is_error_line()` / `classify_error()` turn that line (and `Requested format is not available`) into an error of kind `format_unavailable`, with a translated hint; a single video job then fails, a playlist item is failed;
  - with `format_fallback == "container"` the file is saved as mkv at the requested quality. The job lists it in `Job.fallback_exts` (from the `[Merger]` line of a single video, or the final file of a playlist item) and the UI warns; the playlist item stays downloaded (its `downloaded_with` is the requested format, `container_fallback()` gives the real extension, shown 📦 in the grid). Lowering the quality instead is deliberately not offered.
  - **Thumbnail**: yt-dlp only embeds it in mp3, mkv/mka, ogg/opus/flac, m4a/mp4/m4v/mov (`THUMBNAIL_EXTS`): `--embed-thumbnail` is left out for webm and wav (`DownloadConfig.thumbnail_supported`), and the checkbox of the format panel is disabled for them.
  - The **Information** card shows the best resolution per container (`max_heights()`), computed from the formats already returned.
- **Format help** (`src/ui/format_info.py`), wherever a format is chosen (format panel, new playlist, playlist defaults, bulk edit; the grid column only gets the tooltip): a tooltip comparing the formats (compatibility stars `COMPATIBILITY`, `fmt_short_<fmt>`, audio size at the chosen quality), and below the field two lines: the compatibility level and the devices (`compat_<n>`, `fmt_compat_<fmt>`), then quality, use and weight (`fmt_info_<fmt>`) with, for audio, the estimated size per minute (`audio_mb_per_min()` / `size_estimate()`: exact for CBR, measured speech–music ranges for mp3/m4a VBR, fixed for opus/flac/wav). Video size depends too much on the content for a generic estimate: the descriptions give the relative weight (mp4 prefers H.264, the heaviest; mkv/webm take AV1 when it exists, up to 2× lighter), and the **Information** card estimates the size of that video per container at the current quality (`estimate_size()`, same codec order as `format_args()`, from the sizes yt-dlp reports), or of the audio file.
- **Audio quality without effect** (`FIXED_QUALITY_FORMATS`, field disabled with an explanation): flac and wav are lossless (FFmpeg ignores any bitrate, checked byte for byte); for opus yt-dlp ignores VBR values and copies YouTube's Opus audio without converting it. yt-dlp only passes VBR values to mp3, m4a/aac and vorbis, CBR values to every encoder, and never when the source already has the requested codec (copy).
- A **JavaScript runtime** (Node.js, Deno or Bun) is needed to solve YouTube challenges. It is mandatory with account cookies: without it only image formats are returned. The sidebar warns when cookies are enabled and none is found.

### Download pipeline (`src/jobs.py`)

`DownloadManager.submit(urls, cfg)` creates one `Job` per URL. With 2+ URLs, single videos go into a `Batch - <date>` subfolder; playlists always get their own folder (`Job.root_dir` keeps the original download folder). Jobs run in a `ThreadPoolExecutor` with up to `MAX_CONCURRENT_DOWNLOADS` (2) in parallel. `submit(urls, cfg, playlist_dir=...)` forces the playlist folder (relaunch into the same copy). `submit_playlist(folder, cfg, keys=None, force=False)` queues items of a playlist from its manifest (playlist page): `keys=None` downloads the missing ones, otherwise the selected items that need work, or all of them with `force`.

Each job goes through these steps:

1. **preparing**: `prepare_download()` probes the URL.
   - Playlist (when `no_playlist` is off): the plan carries the flat listing (`DownloadPlan.playlist_info`); the manager resolves the playlist folder (`_resolve_destination()`, under a lock so that two jobs never create two copies) and creates/converts/updates its manifest (`_prepare_manifest()`). The items to download are listed only once the playlist slot is acquired (`_plan_items()`, after a disk check), so a second job on the same playlist, or grid edits made while waiting, are taken into account (see *Playlists* below).
   - Single video: `resolve_output_path()` appends ` (1)`, ` (2)`… if the final file already exists.
   - The probe uses the same format flags as the real download (including `--merge-output-format`), so the planned extension matches the final one.
   - **awaiting** (playlists only): several local copies of the playlist exist and none is the obvious choice; the job waits for `choose_destination(job_id, folder)` (`NEW_COPY` = new folder). The queue panel shows the choice. Cancelling it writes no history entry.
2. **downloading**: `build_download_cmd()` (single video) or `build_items_cmd()` (playlist items) builds the command and the yt-dlp process is streamed. The progress percentage is parsed from the output and the log is capped at `JOB_LOG_MAX_LINES`.
3. **done / partial / failed / cancelled**: an entry is added to the history. `partial` (⚠️) is used for a playlist where some items failed but others succeeded.

Notes:

- **Cancel**:
  - A queued job is dropped and no history entry is written.
  - A running job has its whole process tree killed (`taskkill /T` on Windows, `killpg` on POSIX) and gets the history status ⏹️.
- **Missing binary**: the job fails with `error="ytdlp_missing"`, which is translated in the UI.
- **Live UI**: `render_jobs()` is an `@st.fragment(run_every=1s)` while jobs are active. When the last job ends, it triggers a full rerun to refresh the history.
- **Clearing finished jobs**: `clear_finished()` removes them from the panel. The history keeps them.
- **Submitting**: `start_downloads()` skips duplicate URLs and URLs already queued or downloading, then clears the URL field.
- **Relaunch** (finished job or history entry): a menu offers the original settings (`Job.cfg`, or `config` in the history entry) or the current Download page settings, listing only the settings that differ (`changed_fields()` in `src/config.py`). A playlist is relaunched into the same folder (`playlist_dir` of the job / history entry), with the playlist's own formats.

### Playlists

A playlist is a **self-contained folder**: its files plus the manifest `yt-dlp-playlist.json` (`PLAYLIST_MANIFEST`), the source of truth. A folder copied to another computer, or received from someone else, works as is (file paths are relative).

- **Manifest** (`src/playlist.py`): identity (`extractor`, `playlist_id`, `url`), online `title`, user `alias` (display name only, the folder is never renamed), default settings (`default_format`, `default_quality`, playlist-level `options`: normalisation, metadata, thumbnail, subtitles) and one `PlaylistItem` per video, keyed by `"<extractor> <id>"` (yt-dlp's archive key):
  - online metadata: `url`, `title`, `channel`, `duration`, `thumbnail`, `position` (informative), `online` (`present` / `removed`);
  - per-video `format` / `quality` (`None` = playlist default; switching between audio and video resets the quality — `set_item_settings()`); formats are `VIDEO_CONTAINERS` + `AUDIO_FORMATS` (`FORMATS`, offered) plus `LEGACY_AUDIO_FORMATS` (`KNOWN_FORMATS`: vorbis, still valid in existing manifests and only offered where already used — `format_choices()`); old names are renamed on load (`known_format()`: `aac` → `m4a`, also in `downloaded_with` / `previous`, so nothing is to download again), qualities are `QUALITY_OPTIONS` keys (video) or `AUDIO_QUALITIES` keys (audio);
  - stored `state`: `missing`, `done`, `failed`, `unavailable`, `ignored`; `file` (relative path), `size`, `downloaded_with` (format and quality of the file on disk), `last_error`.
  - `previous`: the effective `{"format", "quality"}` before the first pending change of the item's **own** settings (`_note_change()`, called by `set_item_settings()` and `reset_item_settings()`); cleared when the item is back to it, by `undo_changes()`, or when its file matches the new settings (`prune_changes()`, called after each download by `DownloadManager._record()`).
  - Two levels of settings, two icons in the grid: 📌 `is_custom()` — the item has its own settings (it does not follow the defaults, by choice; permanent); ✏️ `change_pending()` — a change not applied to the file yet, to validate (download again) or undo: either the item's own change (`item_change_pending()`) or a change of the playlist defaults it follows (`follows_default_change()`). A downloaded file already in the new settings is never pending.
  - Playlist `previous_defaults`: the defaults before a pending change of them (`set_defaults()`), shown as **one** change (`default_change()`: before, after, affected keys) and undone with `undo_default_change()`, which restores the defaults (no item gets its own settings). `set_defaults(..., keep_downloaded=True)` gives the downloaded items affected (`default_change_impact()`) their file's settings as own settings 📌, so only the others follow the new defaults. Own settings equal to the defaults are dropped (`_normalize()`).
  - Derived states (`Playlist.state_of()`, never stored): `outdated` (UI: "To download again" — downloaded with other settings than the current ones: only redone on request) and `file_missing` (the file was removed outside the app).
  - `TO_DOWNLOAD` (missing, failed, file missing) is what "Download missing" and the main page process; `NEEDS_WORK` adds `outdated` ("Process selection").
  - Writes are atomic; an unreadable manifest is renamed to `yt-dlp-playlist.corrupt-<timestamp>.json`.
- **Store** (`src/playlist_store.py`): `PlaylistStore` keeps manifests in memory behind one lock (`read(folder, fn)` / `update(folder, fn)` — `update` saves); a manifest changed on disk is reloaded (mtime). `version(folder)` changes on every change (the UI caches its grid data on it). `playlists.json` is only an index of known folders (`known()`, `scan(roots)`, `find_copies(extractor, playlist_id, roots)`); it can be rebuilt by scanning the download folder. `new_folder(root, title)` gives `root/<title>`, or `<title> (2)`… when the name is taken by anything but an empty folder.
- **Online synchronisation** (`src/playlist_sync.py`): `PlaylistSyncer.start(folder, cfg, url="")` fetches the flat listing (`--flat-playlist`, no request per video) in a thread, at most one per playlist, and merges it by key (`apply_online()`: `merge_online()` adds new videos as missing, marks the others removed — their file is kept —, updates titles; then `match_files()`; then a disk check). A listing of another playlist is refused (`ERROR_OTHER_PLAYLIST`). The playlist page starts it once per session when a playlist is opened; the grid is shown from the manifest right away.
- **No numbering**: items are downloaded as `%(title)s.%(ext)s` (`item_template()`); titles shared by several videos of the playlist get `%(title)s [%(id)s].%(ext)s` (`Playlist.colliding_keys()`).
- **Old-format folders** (`src/legacy.py`): a folder with `.yt-dlp-archive-<mode>-<quality>-<ext>.txt` (or the older `-<mode>-<ext>`) and no manifest. `convert_legacy()` creates one `done` item per archived video with the settings encoded in the archive name; the most complete archive gives the playlist defaults (one file per video: other formats keep their files, reported as unmatched). Files keep their names (`NN - Title.ext`, never renamed) and are linked to their video by title after the first synchronisation (`match_files()`: index prefix removed, NFKC + casefold so that yt-dlp's full-width replacements such as `？` match). Archived unavailable videos (`[Private video]` / `[Deleted video]` titles) become `unavailable`. Archives are never modified. Conversion happens when the user links the folder while loading the online playlist, imports or converts it from *My playlists*, or downloads from the main page a playlist whose name matches the folder.
- **Destination from the main page** (`DownloadManager._resolve_destination()`): an old-format folder named after the playlist is converted first. No copy → new folder. A single copy whose default settings equal the Download page's → that copy. Otherwise the job waits (**awaiting**) for the user to choose a copy or a new one; matching copies are listed first. A copy always keeps its own settings: the Download page only sets the defaults of a new copy.
- **Execution** (`_plan_items()` + `_run_items()`): the items are grouped by settings (`Playlist.download_groups()`: format, quality, ` [id]` naming) and given to yt-dlp **by URL**, one process per group (`build_items_cmd()` → `--no-playlist`, `playlist_args()`, `item_template()`). The outcome of each finished item is written to the manifest as soon as it is known (`DownloadManager._record()`): `done` with the final file reported by the `--print after_move:` marker line (`DONE_MARKER`, `parse_done()`; `--no-quiet` keeps the progress lines), `failed` (an item that still has its file stays `done`, with `last_error`) or `unavailable`. When a format changed, the previous file is deleted only after the new one succeeded (`_delete_replaced()`).
- **Pacing** (`playlist_args()`, values in `src/constants.py` → `PLAYLIST_*`): random pause between items (`--sleep-interval` / `--max-sleep-interval`), pause between requests (`--sleep-requests`), exponential backoff on retries (`--retry-sleep`), more `--extractor-retries`. `--force-overwrites`: only items to (re)download are given to yt-dlp.
- **One playlist at a time** (`MAX_CONCURRENT_PLAYLISTS`): a second playlist waits in *preparing* (`Job.waiting_slot`) and can still be cancelled.
- **Progress**: `PlaylistProgress` (`src/downloader.py`) is fed every output line. An item starts with yt-dlp's `[<extractor>] Extracting URL: <url>` line (mapped to its key with `urls`, which also holds the shortened form yt-dlp prints for URLs over 120 characters; nested extractions of other URLs are ignored). It tracks item X/N (already downloaded items are counted as skipped up front), the current title, the downloaded / already present / unavailable / failed counters plus the error lines, and keeps per-item `results` / `files` until `take_results()`. The UI shows an overall bar and a bar for the current item.
- **Unavailable videos**: an `ERROR: [youtube] <id>: …` line meaning the video is permanently gone (deleted, private, terminated account — `unavailable_archive_id()`) counts as *unavailable*, not *failed*, and the item becomes `unavailable` in the manifest, so it is not retried. Temporary or fixable errors are never treated so: "try again later", geo-blocking, age restriction, members-only. A playlist whose only errors are unavailable videos ends as ✅ even though yt-dlp exits with code 1.
- **Rate-limit stop**: after `PLAYLIST_RATE_LIMIT_ABORT` (3) consecutive items fail with a throttling error (HTTP 429, bot check, captcha, or "This content isn't available, try again later", which is YouTube's hourly quota), the process is killed (`rate_limited`), because continuing only extends the block. The UI tells the user to wait and relaunch.
- **YouTube's own wait**: `[download] Sleeping X seconds as required by the site` is not rate limiting. Since 2025, YouTube refuses to serve media before the pre-roll ad would have finished. yt-dlp computes that time (`available_at`) and waits. This wait replaces our pause when it is longer, it is not added to it. The UI shows it (`parse_site_wait()`, `Job.site_wait_until`). YouTube's quota (yt-dlp wiki): ~300 videos/h for guest sessions, ~2000/h for accounts.
- **Fast download** (`fast_download`, off by default): the items to download run in chunks (positions in the item list), split by settings group, one yt-dlp process each.
  - **Pacing**: `AdaptivePacer` (`src/pacing.py`) alternates fast bursts (`FAST_BURST_ITEMS`, short `FAST_SLEEP_*` pauses) with calm chunks (`FAST_CALM_ITEMS`, normal pacing). Without the option, all the items run as one calm chunk.
  - **Slowdown**: on the first slowdown signal of a burst (throttling or `timed out`, warnings included — `PlaylistProgress.slowdown`), the burst process is killed and the interrupted item is forgotten (`abandon_item()`). It is retried after a `FAST_COOLDOWN_SECONDS` pause, at calm pacing for `FAST_RECOVERY_ITEMS` items. After `FAST_MAX_DOWNGRADES` slowdowns, the rest stays calm.
  - **Hourly guard**: `DownloadManager.videos_last_hour()` counts the videos requested from the site in the last hour, across all jobs and excluding already downloaded items. The count lives in memory and resets when the app restarts. Past `FAST_HOURLY_GUARD_GUEST` (200), or `FAST_HOURLY_GUARD_ACCOUNT` (1300) with cookies, bursts run at calm pace (`Job.pace == "guard"`).
  - **Cancel and UI**: the pause can be interrupted by Cancel (`Job._cancel_event`). The UI shows the current pace (`Job.pace`) and the cooldown (`Job.pause_until`).
  - **No parallelism**: downloads are deliberately never parallelised, because two streams double the request rate seen by YouTube.

### Playlist manager (UI)

- **My playlists** (`playlists_view.py`): the known playlists (counts, last sync, Open / Remove from the list), **Load an online playlist** (URL fetched in a thread — `fetch_playlist()` —, existing local copies, then *New folder* or *Existing folder* (a new manifest takes the format and quality picked there — `_pick_settings()`, pre-filled from the Download page; an old-format or existing playlist folder keeps its own): suggestions from the history, the folder named after the playlist and old-format folders, or any path typed — `accept_new_options`), **Import a folder** and **Search** in the download folder (registers manifests, lists old-format folders to convert).
- **Playlist page** (`playlist_detail.py`): alias, URL (asked for when a converted playlist has none, pre-filled from the history), open folder, sync status, default settings (form), a live panel for the running job of this playlist (fragment; "🔄 Table" refreshes the grid), then the grid section (fragment):
  - filters above the grid (state pills with counts, video/audio, text search, hide removed videos) — `st.data_editor` has no per-column filters;
  - quick selection (All / None / Invert on the shown rows, Missing = `TO_DOWNLOAD`) and a ✔ checkbox column: the selection is per session and per playlist (`_pl_selection`);
  - the grid (`st.data_editor`, index = item key): sorting, search, column menu, copy/paste and fill handle are native. Only ✔, Format and Quality are editable. Every committed edit is saved at once (`on_change=_on_edit` → `grid_changes()` maps row positions to keys with the ids stored next to the editor key, and skips the edits already applied at the previous callback — the editor keeps them all);
  - a `SelectboxColumn` has the same options on every row, so Quality lists both kinds (labels prefixed 🎬 / 🎵). `apply_grid_settings()` refuses a quality that does not apply to the item's format (`set_item_settings()` returns `False`, a toast explains it) and redraws the grid after a refusal or an audio ↔ video switch, so that it never shows a value that was not saved;
  - an empty filtered view shows a notice instead of the grid (an empty ✔ column would not be boolean);
  - **📝 Pending changes** (`_render_changes()`, above the grid): the ✏️ changes, before → after — one line for a change of the defaults (with the number of videos it affects), one line per item changed on its own — with Validate (downloads the affected videos again: `submit_playlist()`), Undo selection / Undo all (`undo_changes()`, `undo_default_change()`; undoing the defaults reruns the whole page and resets the defaults form) and Select in the table;
  - default settings form: when the new defaults would affect downloaded videos, a choice "apply to every video" / "only to videos not downloaded" (`keep_downloaded`) is shown before saving;
  - the editor key contains a nonce and a hash of the shown ids: programmatic changes (selection buttons, bulk edits, defaults) bump the nonce (`_reset_grid()`), otherwise the edits the editor keeps would be applied again on top of them. The grid is not refreshed by a timer, so that typing is never interrupted;
  - the grid data is cached per manifest version and language (`_frame()`);
  - actions: Download missing, Process selection (`NEEDS_WORK`), Download selection again (`force`), Format / quality for the selection (popover), Default settings, Ignore / Stop ignoring, Delete files (confirmation dialog, then the items become missing or ignored — `delete_files()`). Download actions are disabled while a job runs for the playlist.

### Key functions — `src/downloader.py`

All functions are pure apart from the yt-dlp subprocess calls. None of them creates folders.

| Function | Description |
|---|---|
| `format_args(cfg)` | Format and post-processing flags shared by the probe and the download |
| `escape_tpl(text)` | Escapes `%` in output templates (`%%`) |
| `probe_info(url, cfg)` → `ProbeResult` | `--print` (no download): title, planned filename, playlist title |
| `resolve_output_path(cfg, probe)` → `str` | `-o` template with dedupe counter |
| `build_download_cmd(urls, cfg, extra_args=())` → `list[str]` | Full yt-dlp command for one URL or several (`extra_args` inserted before the URLs) |
| `build_items_cmd(urls, cfg, pace=SLOW, with_id=False)` → `list[str]` | Playlist items of one settings group: `--no-playlist`, `item_template()`, `playlist_args()` |
| `playlist_args(pace=SLOW)` → `list[str]` | Pacing (calm or fast), `--force-overwrites` and the final-file marker (`--print after_move:` + `--no-quiet`) |
| `item_template(folder, with_id=False)` | `%(title)s.%(ext)s`, or `%(title)s [%(id)s].%(ext)s` for shared titles |
| `parse_done(line)` → `(key, path) \| None` | Final file of an item, from the `DONE_MARKER` line |
| `list_formats_cmd(url)` | `-F` command |
| `parse_progress(line)` → `float \| None` | Percentage from a `[download]` line |
| `PlaylistProgress.feed(line)` | Per-item playlist tracking (X/N, item key, counters, errors, rate limit, final files) |
| `parse_site_wait(line)` | Seconds of a wait imposed by YouTube (pre-roll ad) |
| `fetch_video_info(url, cfg=None)` → `(info, error)` | `--dump-single-json --flat-playlist` metadata: a video, or a playlist (`_type == "playlist"`, flat `entries`, no per-video request) unless `no_playlist` is on; `playlist_unreadable` is set when yt-dlp falls back to the video because the playlist is private or gone; or an error message |
| `auth_args(cfg)` | `--cookies-from-browser <browser>` when `use_cookies` is on, otherwise nothing. Added to every yt-dlp call (probe, playlist info, download, info, formats) |
| `classify_error(line)` | `age_restricted` / `cookies_failed` / `format_unavailable` for lines that get a translated hint in the UI (`Job.error_kinds`) |
| `is_error_line(line)` | `ERROR` line, or a video skipped by `--match-filters` (format not available) |
| `merged_into(line)` | File of a `[Merger] Merging formats into "…"` line |
| `max_heights(formats)` | Best resolution per video container (mp4, mkv, webm) from `yt-dlp -J` formats |
| `estimate_size(formats, container, max_height)` | `(height, bytes)` of the streams a download would select for a container, from the sizes yt-dlp reports |
| `prepare_download(url, cfg)` → `DownloadPlan` | Single video: probe + output path resolution. Playlist: flat listing in `playlist_info` |

---

## DownloadConfig fields

| Field | Type | Description |
|---|---|---|
| `output_dir` | `str` | Download folder, created by the job when it runs |
| `mode` | `"video"` \| `"audio"` | Download mode |
| `audio_format` | `str` | `mp3`, `m4a`, `opus`, `flac`, `wav` (`AUDIO_FORMATS`). `vorbis` is still accepted from old history entries; `aac` is renamed `m4a` by `from_dict()`, and the saved preference moves `aac` → `m4a`, `vorbis` → `opus` |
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
| `format_fallback` | `str` | `fail` (default) or `container`: what to do when the container cannot hold the requested quality (see *Format availability*) |
| `output_tpl` | `str` | Internal: resolved `-o` template, set by the job manager |

Derived properties:

- `is_audio`
- `final_ext`: the extension actually produced. For example `vorbis` gives `ogg` (see `AUDIO_FORMAT_EXT`).
- `format_label`

Browser cookies are optional and off by default. Enable them only for content that needs an account, such as age-restricted videos. yt-dlp reads them from the default profile of the chosen browser, so the user must be signed in to YouTube there. Notes:

- Chromium browsers lock their cookie database while running. The `yt-dlp-ChromeCookieUnlock` plugin (`%APPDATA%\yt-dlp\plugins`) works around that, otherwise the browser must be closed.
- Chrome and Edge use app-bound encryption, which yt-dlp often cannot decrypt. Brave and Firefox work.
- Downloads made with cookies are tied to the Google account.

---

## Persistence

### `settings.json`

The preferences (sidebar and format panel) are written atomically whenever a value changes (`bound_widget()` in `src/ui/prefs.py`):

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
  "playlist_dir": "playlist folder (playlists only, \"\" otherwise)",
  "summary":    {"returncode": 1, "error": "", "error_kinds": ["age_restricted"], "errors": ["ERROR: ..."], "fallback_exts": ["mkv"],
                 "playlist": {"total": 8, "ok": 5, "skipped": 1, "unavailable": 0, "failed": 2, "rate_limited": false}},
  "config":     {"output_dir": "...", "mode": "video", "quality": "best", "...": "DownloadConfig.to_dict()"}
}
```

`⚠️` means a playlist completed with some failed items. `⏹️` means cancelled. `summary` (`Job.summary()`) and `config` let the history show the outcome and relaunch with the original settings; `playlist` is present only for playlists, `fallback_exts` only when files were saved in another container. Entries written before these fields existed have neither and only show their log.

`HistoryStore` behaviour:

- It is thread-safe (lock) and keeps the history in memory.
- Writes are atomic: temp file, then `fsync`, then `os.replace`.
- It keeps the `HISTORY_MAX` (500) most recent entries.
- The `output` log is truncated to its last `HISTORY_LOG_MAX_CHARS` (8000) characters.
- An unreadable file is renamed to `history.corrupt-<timestamp>.json` and is never overwritten.
- Edit `history.json` by hand only while the app is stopped. The running app keeps the history in memory and would overwrite your changes.

### `yt-dlp-playlist.json` (in every playlist folder) and `playlists.json`

```json
{
  "schema_version": 1,
  "extractor": "YoutubeTab", "playlist_id": "PL…", "url": "https://…", "title": "Online title", "alias": "",
  "created_at": "…", "updated_at": "…", "last_sync": "…",
  "defaults": {"format": "mp3", "quality": "vbr2", "audio_normalize": false, "embed_metadata": true, "...": "OPTION_FIELDS"},
  "previous_defaults": null,
  "items": [
    {"key": "youtube abc", "id": "abc", "url": "https://…", "title": "…", "channel": "…", "duration": 215,
     "thumbnail": "https://…", "position": 12, "online": "present", "format": null, "quality": null,
     "state": "done", "file": "Title.mp3", "size": 5242880, "downloaded_with": {"format": "mp3", "quality": "vbr2"},
     "downloaded_at": "…", "last_error": "", "added_at": "…", "previous": null}
  ]
}
```

Same guarantees as the history: atomic writes, invalid values fall back to the defaults, an unreadable file is backed up. Edit a manifest by hand only while the app is stopped, or let the app reload it (it checks the file's modification time). `playlists.json` (next to `history.json`) only lists the known folders (`path`, `extractor`, `playlist_id`, `title`, `last_used`).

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
- command building (single video, playlist items by URL without index nor archive)
- progress parsing, including per-item playlist tracking by URL, final-file marker and rate-limit detection
- history: rotation, corrupt-file backup, truncation
- the job manager: success, batch, cancel, missing binary, partial playlist, rate-limit stop, unavailable videos recorded and not retried, items grouped by settings, format change replacing the previous file, forced re-download, choice between several copies (and cancel while waiting), conversion of an old-format folder named after the playlist, fast download (downloaded items skipped up front, switch to calm pace on 429, hourly guard), webm not available (skipped single video or playlist item, mkv fallback reported), outcome and settings saved in the history
- playlists: online merge (added / removed / renamed / unavailable placeholders), derived states, settings per video, ` [id]` naming of shared titles, manifest round trip and corrupt backup, matching of old numbered files, archive names, legacy conversion, store index / copies / external changes, background synchronisation (and refusal of another playlist's listing)
- the adaptive pacer: burst/calm alternation, cooldown and recovery, permanent calm after repeated slowdowns
- the UI (Streamlit `AppTest`): panels keep their open state while the queue refreshes, history outcome/filter/pagination/clear confirmation, relaunch, URL submission (duplicates, cleared field), playlist page (open, quick selection, process selection, download missing, ignore), loading an online playlist into an old-format folder, grid edits mapped to items
- translations: every language has the keys and format fields of `fr.py`

---

## Dependencies

| Dependency | Role |
|---|---|
| Python 3.12+ | Runtime (local `.venv/`) |
| `streamlit >= 1.69` | UI framework (`st.fragment`, `st.navigation`, `st.data_editor` with `SelectboxColumn(format_func=…)`, `st.dialog`, keyed expanders preserve open state) |
| yt-dlp binary | Media downloader backend, downloaded on first launch and updated from the sidebar |
| FFmpeg (system `PATH`) | Merge, audio extraction, embedding |

Install: `.\.venv\Scripts\pip install -r requirements.txt`

---

## Modifying the app

| Goal | File to edit |
|---|---|
| Add a download option | `src/config.py` (field) + `src/ui/format_panel.py` (format option) or `src/ui/sidebar.py` (shared setting), widget via `bound_widget()` (persisted automatically) + `build_config()` in `src/ui/prefs.py` + `src/downloader.py` (`format_args` / `build_download_cmd`; options needed by every call, like cookies, go in `auth_args`) |
| Change yt-dlp flags | `src/downloader.py`. Flags that change the output file go in `format_args()`, so that the probe stays consistent with the download |
| Change the info card | `src/ui/info_view.py` → `render_info()` |
| Change the live download panel | `src/ui/download_view.py` → `_render_job()` |
| Add a history field | `src/jobs.py` → `DownloadManager._finish()` + `src/ui/history_view.py` |
| Add a field to the playlist manifest | `src/playlist.py` → `PlaylistItem` / `Playlist` (`to_dict` / `from_dict`; optional fields typed in `_OPTIONAL_TYPES`) + `merge_online()` if it comes from the online listing |
| Add a column or an action to the playlist grid | `src/ui/playlist_detail.py` → `_frame()` (data), `_grid_section()` (column config; editable columns in `_EDITABLE`), `_render_actions()` |
| Change what a playlist download processes | `src/playlist.py` → `TO_DOWNLOAD` / `NEEDS_WORK`, `src/jobs.py` → `_plan_items()` |
| Change concurrency or limits | `src/constants.py` (`MAX_CONCURRENT_DOWNLOADS`, `MAX_CONCURRENT_PLAYLISTS`, `HISTORY_MAX`, …) |
| Change playlist pacing | `src/constants.py` → `PLAYLIST_*` (calm) and `FAST_*` (fast download) |
| Add a video quality preset | `src/constants.py` → `QUALITY_OPTIONS` + a `quality_<key>` translation in every language file |
| Add an audio quality | `src/constants.py` → `AUDIO_QUALITIES` + an `aq_<key>` translation in every language file |
| Add an audio format | `src/constants.py` → `AUDIO_FORMATS` (+ `AUDIO_FORMAT_EXT` if yt-dlp produces another extension, `FIXED_QUALITY_FORMATS` if `--audio-quality` has no effect, `THUMBNAIL_EXTS`) + `fmt_info_<fmt>` / `fmt_short_<fmt>` translations + size in `src/ui/format_info.py` |
| Change the theme or port | `.streamlit/config.toml` |
| Add or edit a translation | `src/ui/i18n/<lang>.py` |

---

## Internationalisation

The UI is fully translated into **Français, English, Español, 中文简体, Deutsch, Nederlands, Русский**.

Translation strings live in `src/ui/i18n/<code>.py`. Each file exports a single `STRINGS: dict[str, str]` of 349 keys. `fr.py` is the reference: every key defined there must exist in every other file, with the same `{fields}` (checked by `tests/test_i18n.py`). User-facing errors (for example a missing binary) are translated keys too, never hard-coded strings.

### Adding a new language

1. Copy `src/ui/i18n/fr.py` to `src/ui/i18n/<code>.py` and translate all values.
2. In `src/ui/i18n/__init__.py`:
   - Import the module: `from .<code> import STRINGS as _<code>`
   - Add an entry to `LANGUAGES`: `"Display name": "<code>"`
   - Register it in `_CATALOG`: `"<code>": _<code>`

No other file needs to change.

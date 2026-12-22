"""English translations."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "Graphical interface for [yt-dlp](https://github.com/yt-dlp/yt-dlp) — "
        "Supports YouTube, Vimeo, Twitch, SoundCloud and "
        "[hundreds of other sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)."
    ),
    "url_input_label":       "🔗 URL(s) to process",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  (one URL per line for batch downloading)"
    ),
    "btn_download":   "⬇️ Download",
    "btn_info":       "ℹ️ Information",
    "btn_formats":    "📋 Available formats",
    "btn_clear_help": "Clear output",
    "warn_no_url":    "⚠️ Please enter at least one URL.",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ Configuration",
    "output_dir_label":      "📁 Destination folder",
    "output_dir_help":       "Absolute path to the download folder",
    "section_format":        "🎥 Format",
    "dl_mode_label":         "Download mode",
    "mode_video":            "🎬 Video",
    "mode_audio":            "🎵 Audio only",
    "audio_format_label":    "Audio format",
    "audio_quality_label":   "Audio quality",
    "audio_quality_help":    (
        "VBR 0 = best variable quality. "
        "Kbps values set a constant bitrate (CBR)."
    ),
    "normalize_label":       "Normalize volume (loudnorm)",
    "normalize_help":        (
        "Equalizes volume via FFmpeg (loudnorm filter). "
        "Requires FFmpeg to be installed."
    ),
    "video_quality_label":   "Video quality",
    "video_container_label": "Video format",
    "section_options":       "📋 Options",
    "embed_metadata_label":  "Embed metadata",
    "embed_thumbnail_label": "Embed thumbnail",
    "subs_expander":         "🗒️ Subtitles",
    "write_subs_label":      "Download subtitles",
    "embed_subs_label":      "Embed subtitles",
    "sub_langs_label":       "Languages",
    "sub_langs_help":        "Comma-separated ISO codes. E.g.: en,fr,de",
    "no_playlist_label":     "Single video (ignore playlist)",
    "no_playlist_help":      "If the URL belongs to a playlist, download only this video",
    "section_advanced":      "🔧 Advanced",
    "rate_limit_label":       "Rate limit",
    "rate_limit_placeholder": "e.g.: 2M, 500K",
    "rate_limit_help":        "Limits download speed. K = KB/s, M = MB/s",
    "debug_expander":  "🛠️ Debug",
    "debug_pid":       "PID: `{pid}`",
    "stop_btn":        "⏹️ Stop application",
    "stopping":        "Stopping server…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "Best quality (auto)",
    "quality_1080p": "1080p maximum",
    "quality_720p":  "720p maximum",
    "quality_480p":  "480p maximum",
    "quality_360p":  "360p maximum",
    # Audio quality labels
    "aq_vbr0":   "Best (VBR 0)",
    "aq_vbr2":   "High (VBR 2)",
    "aq_vbr5":   "Medium (VBR 5)",
    "aq_vbr9":   "Low (VBR 9)",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 Playlist: **{name}**",
    "batch_folder_info":   "📁 Batch folder: `{name}`",
    "expander_cmd":        "Executed command",
    "dl_error":            "❌ Error (return code: {code})",
    "open_folder_btn":     "📂 Open folder",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "Fetching information…",
    "info_error":         "❌ Could not retrieve information. Check the URL.",
    "info_title":         "Title",
    "info_uploader":      "Uploader",
    "info_duration":      "Duration",
    "info_views":         "Views",
    "info_likes":         "Likes",
    "info_upload_date":   "Upload date",
    "info_site":          "Site",
    "info_id":            "ID",
    "info_link":          "Link",
    "info_description":   "Description",
    "info_formats":       "Available formats ({n})",
    "fmt_col_res":        "Resolution",
    "fmt_col_size":       "Size (MB)",
    "info_formats_error": "❌ Error (return code: {code})",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 History",
    "history_count":       "{n} entry/entries — saved in `history.json`",
    "history_empty":       "No downloads yet.",
    "history_clear_btn":   "Clear all",
    "history_url":         "URL",
    "history_date":        "Date",
    "history_format":      "Format",
    "history_open_btn":    "📂 Folder",
    "history_delete_btn":  "🗑️ Delete",
    "history_delete_help": "Remove this entry from history",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "yt-dlp not found ❌",
    "ytdlp_update_btn":       "🔄 Update yt-dlp",
    "ytdlp_install_btn":      "⬇️ Download yt-dlp",
    "ytdlp_updating":         "Updating yt-dlp…",
    "ytdlp_auto_installing":  "First launch: downloading yt-dlp…",
    "ytdlp_update_busy":      "Unavailable while a download is running",
    "ytdlp_update_ok":        "✅ yt-dlp is up to date.",
    "ytdlp_update_fail":      "❌ yt-dlp update failed.",
    "ffmpeg_ok":              "FFmpeg found ✅",
    "ffmpeg_missing":         "⚠️ FFmpeg not found: audio/video merging, audio conversion and embedded thumbnails will not work.",
    "ytdlp_missing_err":      "yt-dlp not found. Use the “Download yt-dlp” button in the sidebar.",
    "jobs_header":            "📥 Downloads",
    "jobs_queued":            "{n} download(s) added to the queue.",
    "jobs_clear_btn":         "Remove finished",
    "job_cancel_btn":         "⏹️ Cancel",
    "job_log_expander":       "Log",
    "job_status_queued":      "⏳ Queued",
    "job_status_preparing":   "🔍 Analysing…",
    "job_status_downloading": "⬇️ Downloading",
    "job_status_done":        "✅ Done",
    "job_status_failed":      "❌ Failed",
    "job_status_cancelled":   "⏹️ Cancelled",
    "job_status_partial":     "⚠️ Completed with errors",
    "playlist_progress":      "Item {current} / {total} — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ {ok} downloaded · ⏭️ {skipped} already present · 🚫 {unavailable} unavailable, skipped from now on · ❌ {failed} failed",
    "playlist_waiting":       "⏳ Waiting for the other playlist to finish (one at a time to avoid a YouTube block)…",
    "playlist_partial":       "Some items failed. Run the same URL again: items already completed will be skipped.",
    "playlist_rate_limited":  "🛑 YouTube is rate-limiting downloads: the playlist was stopped to avoid making the block worse. Wait (often 1 hour or more), then run the same URL again: items already completed will be skipped.",
    "playlist_errors_expander": "Errors ({n})",
    "fast_download_label":    "⚡ Fast download (playlists)",
    "fast_download_help":     "Alternates fast bursts (short pauses) and calm phases. At the first sign of a YouTube block (429 error, bot check, timeout), the burst stops, the app pauses and switches back to calm pacing. After 2 alerts, the rest of the playlist stays calm.",
    "pace_fast":              "⚡ Fast pace",
    "pace_slow":              "🐢 Calm pace",
    "pace_cooldown":          "⏸️ YouTube is slowing down: anti-block pause, resuming at calm pace in {s} s",
    "pace_guard":             "🛡️ Calm pace enforced: {n} videos requested in the last hour, close to the YouTube quota",
    "site_wait":              "📺 Wait imposed by YouTube (ad duration): {s} s",
    "use_cookies_label":      "🍪 Use browser cookies",
    "use_cookies_help":       "Automatically reuses your YouTube session from the selected browser (default profile, signed in to YouTube). Required for age-restricted videos. Unchecked: no cookies are used at all. Downloads are then tied to your Google account.",
    "cookies_browser_label":  "Browser",
    "cookies_browser_help":   "Browser in which you are signed in to YouTube.",
    "js_runtime_missing":     "⚠️ No JavaScript runtime (Node.js, Deno or Bun) found. With cookies, YouTube requires a JavaScript challenge: without a runtime only limited formats will be available. Install Node.js (nodejs.org) and restart the app.",
    "cookies_failed_hint":    "🍪 Could not read the {browser} cookies. Fully close {browser} and try again, and make sure you are signed in to YouTube there. Chrome and Edge encrypt their cookies in a way yt-dlp cannot always read: prefer Brave or Firefox.",
    "age_restricted_hint":    "🔞 Age-restricted video: YouTube requires you to be signed in. Tick “Use browser cookies” in the sidebar (while signed in to YouTube in {browser}), then try again.",
    "age_restricted_cookies_hint": "🔞 Age-restricted video, refused despite the {browser} cookies. Make sure you are signed in to YouTube in {browser} with an adult account, then try again.",
    "process_error":          "Error: {error}",
}

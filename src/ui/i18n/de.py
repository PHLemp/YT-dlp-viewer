"""German (Deutsch) translations."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "Grafische Oberfläche für [yt-dlp](https://github.com/yt-dlp/yt-dlp) — "
        "Unterstützt YouTube, Vimeo, Twitch, SoundCloud und "
        "[Hunderte anderer Seiten](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)."
    ),
    "url_input_label":       "🔗 Zu verarbeitende URL(s)",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  (eine URL pro Zeile für Stapel-Downloads)"
    ),
    "btn_download":   "⬇️ Herunterladen",
    "btn_info":       "ℹ️ Informationen",
    "btn_formats":    "📋 Verfügbare Formate",
    "btn_clear_help": "URLs und angezeigte Ergebnisse leeren",
    "warn_no_url":    "⚠️ Bitte mindestens eine URL eingeben.",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ Konfiguration",
    "output_dir_label":      "📁 Zielordner",
    "output_dir_help":       "Absoluter Pfad zum Download-Ordner",
    "section_format":        "🎥 Format",
    "dl_mode_label":         "Download-Modus",
    "mode_video":            "🎬 Video",
    "mode_audio":            "🎵 Nur Audio",
    "audio_format_label":    "Audioformat",
    "audio_quality_label":   "Audioqualität",
    "audio_quality_help":    (
        "VBR 0 = beste variable Qualität. "
        "Kbps-Werte setzen eine konstante Bitrate (CBR)."
    ),
    "normalize_label":       "Lautstärke normalisieren (loudnorm)",
    "normalize_help":        (
        "Gleicht die Lautstärke über FFmpeg aus (loudnorm-Filter). "
        "Erfordert eine FFmpeg-Installation."
    ),
    "video_quality_label":   "Videoqualität",
    "video_container_label": "Videoformat",
    "section_options":       "📋 Optionen",
    "embed_metadata_label":  "Metadaten einbetten",
    "embed_metadata_help":   "Schreibt Titel, Autor, Datum, Beschreibung und Quell-URL in die Tags der Datei, sichtbar in Mediaplayern und im Datei-Explorer",
    "embed_thumbnail_label": "Vorschaubild einbetten",
    "subs_expander":         "🗒️ Untertitel",
    "write_subs_label":      "Untertitel herunterladen",
    "embed_subs_label":      "Untertitel einbetten",
    "embed_subs_help":       "Legt die Untertitel in die Videodatei, wie bei einer DVD: Sie schalten sie im Player ein oder aus (z. B. VLC → Untertitel). „Untertitel herunterladen“ speichert sie dagegen als separate Datei (.vtt) neben dem Video. Von YouTube automatisch erzeugte Untertitel sind nicht enthalten",
    "sub_langs_label":       "Sprachen",
    "sub_langs_help":        "ISO-Codes, durch Kommas getrennt. Z. B.: de,en,fr",
    "no_playlist_label":     "Einzelnes Video (Playlist ignorieren)",
    "no_playlist_help":      "Falls die URL zu einer Playlist gehört, nur dieses Video herunterladen",
    "section_advanced":      "🔧 Erweitert",
    "rate_limit_label":       "Geschwindigkeitsbegrenzung",
    "rate_limit_placeholder": "z. B.: 2M, 500K",
    "rate_limit_help":        "Begrenzt die Download-Geschwindigkeit. K = KB/s, M = MB/s",
    "debug_expander":  "🛠️ Debug",
    "debug_pid":       "PID: `{pid}`",
    "stop_btn":        "⏹️ Anwendung beenden",
    "stopping":        "Server wird beendet…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "Beste Qualität (auto)",
    "quality_1080p": "1080p maximal",
    "quality_720p":  "720p maximal",
    "quality_480p":  "480p maximal",
    "quality_360p":  "360p maximal",
    # Audio quality labels
    "aq_vbr0":   "Beste (VBR 0)",
    "aq_vbr2":   "Hoch (VBR 2)",
    "aq_vbr5":   "Mittel (VBR 5)",
    "aq_vbr9":   "Niedrig (VBR 9)",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 Playlist: **{name}**",
    "batch_folder_info":   "📁 Batch-Ordner: `{name}`",
    "expander_cmd":        "Ausgeführter Befehl",
    "dl_error":            "❌ Fehler (Rückgabecode: {code})",
    "open_folder_btn":     "📂 Ordner öffnen",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "Informationen werden abgerufen…",
    "lookup_outdated":    "Die Einstellungen haben sich seit dieser Abfrage geändert: Klicken Sie erneut auf die Schaltfläche, um zu aktualisieren.",
    "info_error":         "❌ Informationen konnten nicht abgerufen werden. URL prüfen.",
    "info_title":         "Titel",
    "info_uploader":      "Hochgeladen von",
    "info_duration":      "Dauer",
    "info_views":         "Aufrufe",
    "info_likes":         "Likes",
    "info_upload_date":   "Hochgeladen am",
    "info_site":          "Webseite",
    "info_id":            "ID",
    "info_link":          "Link",
    "info_description":   "Beschreibung",
    "info_formats":       "Verfügbare Formate ({n})",
    "fmt_col_res":        "Auflösung",
    "fmt_col_size":       "Größe (MB)",
    "info_formats_error": "❌ Fehler (Rückgabecode: {code})",
    "info_playlist_badge":   "📃 Playlist — {n} Element(e)",
    "info_playlist_download_hint": "Die gesamte Playlist wird heruntergeladen, in einen nach ihr benannten Unterordner.",
    "info_playlist_no_playlist_hint": "„Einzelnes Video“ ist aktiviert, aber dieser Link verweist nur auf eine Playlist: Alle ihre Videos werden heruntergeladen.",
    "info_total_duration":   "Gesamtdauer",
    "info_playlist_entries": "Inhalt der Playlist ({n})",
    "info_playlist_unreadable": "⚠️ Dieser Link enthält eine Playlist, die YouTube nicht zugänglich macht (privat, gelöscht oder nicht gefunden): Nur dieses Video wird heruntergeladen.",
    "info_playlist_unreadable_cookies": "Handelt es sich um eine private Playlist Ihres Kontos, aktivieren Sie „🍪 Browser-Cookies verwenden“.",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 Verlauf",
    "history_count":       "{n} Eintrag/Einträge",
    "history_empty":       "Noch keine Downloads.",
    "history_clear_btn":   "Alles löschen",
    "history_url":         "URL",
    "history_date":        "Datum",
    "history_format":      "Format",
    "history_open_btn":    "📂 Ordner",
    "history_delete_btn":  "🗑️ Löschen",
    "history_delete_help": "Diesen Eintrag aus dem Verlauf entfernen",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "yt-dlp nicht gefunden ❌",
    "ytdlp_update_btn":       "🔄 yt-dlp aktualisieren",
    "ytdlp_install_btn":      "⬇️ yt-dlp herunterladen",
    "ytdlp_updating":         "yt-dlp wird aktualisiert…",
    "ytdlp_auto_installing":  "Erster Start: yt-dlp wird heruntergeladen…",
    "ytdlp_update_busy":      "Während eines Downloads nicht verfügbar",
    "ytdlp_update_ok":        "✅ yt-dlp ist aktuell.",
    "ytdlp_update_fail":      "❌ Aktualisierung von yt-dlp fehlgeschlagen.",
    "ffmpeg_ok":              "FFmpeg gefunden ✅",
    "ffmpeg_missing":         "⚠️ FFmpeg nicht gefunden: Zusammenführen von Audio/Video, Audiokonvertierung und eingebettete Vorschaubilder funktionieren nicht.",
    "ytdlp_missing_err":      "yt-dlp nicht gefunden. Verwenden Sie die Schaltfläche „yt-dlp herunterladen“ in der Seitenleiste.",
    "jobs_header":            "📥 Downloads",
    "jobs_queued":            "{n} Download(s) zur Warteschlange hinzugefügt.",
    "jobs_clear_btn":         "Abgeschlossene entfernen",
    "job_cancel_btn":         "⏹️ Abbrechen",
    "job_log_expander":       "Protokoll",
    "job_status_queued":      "⏳ Wartend",
    "job_status_preparing":   "🔍 Analyse…",
    "job_status_downloading": "⬇️ Wird heruntergeladen",
    "job_status_done":        "✅ Fertig",
    "job_status_failed":      "❌ Fehlgeschlagen",
    "job_status_cancelled":   "⏹️ Abgebrochen",
    "job_status_partial":     "⚠️ Mit Fehlern abgeschlossen",
    "playlist_progress":      "Element {current} / {total} — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ {ok} heruntergeladen · ⏭️ {skipped} bereits vorhanden · 🚫 {unavailable} nicht verfügbar, künftig übersprungen · ❌ {failed} fehlgeschlagen",
    "playlist_waiting":       "⏳ Warte auf das Ende der anderen Playlist (nur eine gleichzeitig, um eine YouTube-Sperre zu vermeiden)…",
    "playlist_partial":       "Einige Elemente sind fehlgeschlagen. Dieselbe URL erneut starten: bereits fertige Elemente werden übersprungen.",
    "playlist_rate_limited":  "🛑 YouTube drosselt die Downloads: Die Playlist wurde gestoppt, um die Sperre nicht zu verschlimmern. Warten Sie (oft 1 Stunde oder länger) und starten Sie dieselbe URL erneut: bereits fertige Elemente werden übersprungen.",
    "playlist_errors_expander": "Fehler ({n})",
    "fast_download_label":    "⚡ Schneller Download (Playlists)",
    "fast_download_help":     "Wechselt zwischen schnellen Schüben (kurze Pausen) und ruhigen Phasen. Beim ersten Anzeichen einer YouTube-Sperre (Fehler 429, Bot-Prüfung, Zeitüberschreitung) wird der Schub gestoppt, die App pausiert und kehrt zum ruhigen Tempo zurück. Nach 2 Warnungen bleibt der Rest der Playlist ruhig.",
    "pace_fast":              "⚡ Schnelles Tempo",
    "pace_slow":              "🐢 Ruhiges Tempo",
    "pace_cooldown":          "⏸️ YouTube bremst: Anti-Sperr-Pause, Fortsetzung im ruhigen Tempo in {s} s",
    "pace_guard":             "🛡️ Ruhiges Tempo erzwungen: {n} Videos in der letzten Stunde angefragt, nahe am YouTube-Kontingent",
    "site_wait":              "📺 Von YouTube erzwungene Wartezeit (Werbedauer): {s} s",
    "use_cookies_label":      "🍪 Browser-Cookies verwenden",
    "use_cookies_help":       "Übernimmt automatisch Ihre YouTube-Sitzung aus dem gewählten Browser (Standardprofil, bei YouTube angemeldet). Erforderlich für altersbeschränkte Videos. Deaktiviert: Es werden keinerlei Cookies verwendet. Downloads sind dann mit Ihrem Google-Konto verknüpft.",
    "cookies_browser_label":  "Browser",
    "cookies_browser_help":   "Browser, in dem Sie bei YouTube angemeldet sind.",
    "js_runtime_missing":     "⚠️ Keine JavaScript-Laufzeit (Node.js, Deno oder Bun) gefunden. Mit Cookies verlangt YouTube eine JavaScript-Challenge: Ohne Laufzeit sind nur eingeschränkte Formate verfügbar. Installieren Sie Node.js (nodejs.org) und starten Sie die App neu.",
    "cookies_failed_hint":    "🍪 Die Cookies von {browser} konnten nicht gelesen werden. Schließen Sie {browser} vollständig, versuchen Sie es erneut und prüfen Sie, ob Sie dort bei YouTube angemeldet sind. Chrome und Edge verschlüsseln ihre Cookies so, dass yt-dlp sie nicht immer lesen kann: Brave oder Firefox sind vorzuziehen.",
    "age_restricted_hint":    "🔞 Altersbeschränktes Video: YouTube verlangt eine Anmeldung. Aktivieren Sie „Browser-Cookies verwenden“ in der Seitenleiste (bei YouTube in {browser} angemeldet) und versuchen Sie es erneut.",
    "age_restricted_cookies_hint": "🔞 Altersbeschränktes Video, trotz der Cookies von {browser} abgelehnt. Prüfen Sie, ob Sie in {browser} mit einem volljährigen Konto bei YouTube angemeldet sind, und versuchen Sie es erneut.",
    "process_error":          "Fehler: {error}",
    # -------------------------------------------------------------------------
    # History, relaunch & URL submission
    # -------------------------------------------------------------------------
    "history_clear_confirm":      "Alle {n} Verlaufseinträge endgültig löschen?",
    "history_clear_confirm_btn":  "🗑️ Löschen bestätigen",
    "history_filter_label":       "Nach Status filtern",
    "history_filter_all":         "Alle",
    "history_more_btn":           "Mehr anzeigen ({n} verbleibend)",
    "relaunch_btn":               "🔁 Erneut starten",
    "relaunch_same_btn":          "Gleiche Einstellungen",
    "relaunch_current_btn":       "Aktuelle Einstellungen",
    "relaunch_no_change":         "Identisch mit den ursprünglichen Einstellungen.",
    "relaunch_no_saved":          "Die ursprünglichen Einstellungen wurden für diesen Eintrag nicht gespeichert.",
    "relaunch_no_cookies":        "ohne Cookies",
    "relaunch_cookies_hint":      "🔞 Dieses Video erfordert Cookies: Aktivieren Sie „🍪 Browser-Cookies verwenden“ in der Seitenleiste, bevor Sie es erneut starten.",
    "value_on":                   "ja",
    "value_off":                  "nein",
    "urls_duplicate":             "{n} URL(s) bereits in der Warteschlange, übersprungen.",
}

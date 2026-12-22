"""Dutch (Nederlands) translations."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "Grafische interface voor [yt-dlp](https://github.com/yt-dlp/yt-dlp) — "
        "Ondersteunt YouTube, Vimeo, Twitch, SoundCloud en "
        "[honderden andere sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)."
    ),
    "url_input_label":       "🔗 Te verwerken URL('s)",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  (één URL per regel voor batch-downloads)"
    ),
    "btn_download":   "⬇️ Downloaden",
    "btn_info":       "ℹ️ Informatie",
    "btn_formats":    "📋 Beschikbare formaten",
    "btn_clear_help": "URL's en weergegeven resultaten wissen",
    "warn_no_url":    "⚠️ Voer minimaal één URL in.",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ Configuratie",
    "output_dir_label":      "📁 Doelmap",
    "output_dir_help":       "Absoluut pad naar de downloadmap",
    "section_format":        "🎥 Formaat",
    "dl_mode_label":         "Downloadmodus",
    "mode_video":            "🎬 Video",
    "mode_audio":            "🎵 Alleen audio",
    "audio_format_label":    "Audioformaat",
    "audio_quality_label":   "Audiokwaliteit",
    "audio_quality_help":    (
        "VBR 0 = beste variabele kwaliteit. "
        "Kbps-waarden stellen een constante bitrate in (CBR)."
    ),
    "normalize_label":       "Volume normaliseren (loudnorm)",
    "normalize_help":        (
        "Egaliseer het volume via FFmpeg (loudnorm-filter). "
        "Vereist dat FFmpeg is geïnstalleerd."
    ),
    "video_quality_label":   "Videokwaliteit",
    "video_container_label": "Videoformaat",
    "section_options":       "📋 Opties",
    "embed_metadata_label":  "Metadata insluiten",
    "embed_metadata_help":   "Schrijft de titel, auteur, datum, beschrijving en bron-URL in de tags van het bestand, zichtbaar in mediaspelers en de verkenner",
    "embed_thumbnail_label": "Miniatuur insluiten",
    "subs_expander":         "🗒️ Ondertitels",
    "write_subs_label":      "Ondertitels downloaden",
    "embed_subs_label":      "Ondertitels insluiten",
    "embed_subs_help":       "Plaatst de ondertitels in het videobestand, zoals op een dvd: je zet ze aan of uit in de speler (bijv. VLC → Ondertiteling). „Ondertitels downloaden” slaat ze daarentegen op als apart bestand (.vtt) naast de video. Door YouTube automatisch gegenereerde ondertitels worden niet meegenomen",
    "sub_langs_label":       "Talen",
    "sub_langs_help":        "ISO-codes gescheiden door komma's. Bijv.: nl,en,fr",
    "no_playlist_label":     "Enkele video (afspeellijst negeren)",
    "no_playlist_help":      "Als de URL tot een afspeellijst behoort, alleen deze video downloaden",
    "section_advanced":      "🔧 Geavanceerd",
    "rate_limit_label":       "Snelheidslimiet",
    "rate_limit_placeholder": "bijv.: 2M, 500K",
    "rate_limit_help":        "Beperkt de downloadsnelheid. K = KB/s, M = MB/s",
    "debug_expander":  "🛠️ Debug",
    "debug_pid":       "PID: `{pid}`",
    "stop_btn":        "⏹️ Applicatie stoppen",
    "stopping":        "Server wordt gestopt…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "Beste kwaliteit (auto)",
    "quality_1080p": "1080p maximaal",
    "quality_720p":  "720p maximaal",
    "quality_480p":  "480p maximaal",
    "quality_360p":  "360p maximaal",
    # Audio quality labels
    "aq_vbr0":   "Beste (VBR 0)",
    "aq_vbr2":   "Hoog (VBR 2)",
    "aq_vbr5":   "Gemiddeld (VBR 5)",
    "aq_vbr9":   "Laag (VBR 9)",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 Afspeellijst: **{name}**",
    "batch_folder_info":   "📁 Batch-map: `{name}`",
    "expander_cmd":        "Uitgevoerd commando",
    "dl_error":            "❌ Fout (retourcode: {code})",
    "open_folder_btn":     "📂 Map openen",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "Informatie ophalen…",
    "lookup_outdated":    "De instellingen zijn sinds deze opvraging gewijzigd: klik opnieuw op de knop om te vernieuwen.",
    "info_error":         "❌ Informatie kon niet worden opgehaald. Controleer de URL.",
    "info_title":         "Titel",
    "info_uploader":      "Uploader",
    "info_duration":      "Duur",
    "info_views":         "Weergaven",
    "info_likes":         "Likes",
    "info_upload_date":   "Uploaddatum",
    "info_site":          "Site",
    "info_id":            "ID",
    "info_link":          "Link",
    "info_description":   "Beschrijving",
    "info_formats":       "Beschikbare formaten ({n})",
    "fmt_col_res":        "Resolutie",
    "fmt_col_size":       "Grootte (MB)",
    "info_formats_error": "❌ Fout (retourcode: {code})",
    "info_playlist_badge":   "📃 Afspeellijst — {n} item(s)",
    "info_playlist_download_hint": "De hele afspeellijst wordt gedownload, in een submap met haar naam.",
    "info_playlist_no_playlist_hint": "„Enkele video” staat aan, maar deze link verwijst alleen naar een afspeellijst: al haar video's worden gedownload.",
    "info_total_duration":   "Totale duur",
    "info_playlist_entries": "Inhoud van de afspeellijst ({n})",
    "info_playlist_unreadable": "⚠️ Deze link bevat een afspeellijst die YouTube niet toegankelijk maakt (privé, verwijderd of niet gevonden): alleen deze video wordt gedownload.",
    "info_playlist_unreadable_cookies": "Is het een privé-afspeellijst van je account, vink dan „🍪 Browsercookies gebruiken” aan.",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 Geschiedenis",
    "history_count":       "{n} item(s)",
    "history_empty":       "Nog geen downloads.",
    "history_clear_btn":   "Alles wissen",
    "history_url":         "URL",
    "history_date":        "Datum",
    "history_format":      "Formaat",
    "history_open_btn":    "📂 Map",
    "history_delete_btn":  "🗑️ Verwijderen",
    "history_delete_help": "Dit item uit de geschiedenis verwijderen",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "yt-dlp niet gevonden ❌",
    "ytdlp_update_btn":       "🔄 yt-dlp bijwerken",
    "ytdlp_install_btn":      "⬇️ yt-dlp downloaden",
    "ytdlp_updating":         "yt-dlp wordt bijgewerkt…",
    "ytdlp_auto_installing":  "Eerste start: yt-dlp wordt gedownload…",
    "ytdlp_update_busy":      "Niet beschikbaar tijdens een download",
    "ytdlp_update_ok":        "✅ yt-dlp is up-to-date.",
    "ytdlp_update_fail":      "❌ Bijwerken van yt-dlp mislukt.",
    "ffmpeg_ok":              "FFmpeg gevonden ✅",
    "ffmpeg_missing":         "⚠️ FFmpeg niet gevonden: samenvoegen van audio/video, audioconversie en ingesloten miniaturen werken niet.",
    "ytdlp_missing_err":      "yt-dlp niet gevonden. Gebruik de knop ‘yt-dlp downloaden’ in de zijbalk.",
    "jobs_header":            "📥 Downloads",
    "jobs_queued":            "{n} download(s) aan de wachtrij toegevoegd.",
    "jobs_clear_btn":         "Voltooide verwijderen",
    "job_cancel_btn":         "⏹️ Annuleren",
    "job_log_expander":       "Logboek",
    "job_status_queued":      "⏳ In wachtrij",
    "job_status_preparing":   "🔍 Analyseren…",
    "job_status_downloading": "⬇️ Bezig met downloaden",
    "job_status_done":        "✅ Voltooid",
    "job_status_failed":      "❌ Mislukt",
    "job_status_cancelled":   "⏹️ Geannuleerd",
    "job_status_partial":     "⚠️ Voltooid met fouten",
    "playlist_progress":      "Item {current} / {total} — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ {ok} gedownload · ⏭️ {skipped} al aanwezig · 🚫 {unavailable} niet beschikbaar, voortaan overgeslagen · ❌ {failed} mislukt",
    "playlist_waiting":       "⏳ Wachten tot de andere afspeellijst klaar is (één tegelijk om een YouTube-blokkade te voorkomen)…",
    "playlist_partial":       "Sommige items zijn mislukt. Start dezelfde URL opnieuw: al voltooide items worden overgeslagen.",
    "playlist_rate_limited":  "🛑 YouTube beperkt de downloads: de afspeellijst is gestopt om de blokkade niet te verergeren. Wacht (vaak 1 uur of langer) en start dezelfde URL opnieuw: al voltooide items worden overgeslagen.",
    "playlist_errors_expander": "Fouten ({n})",
    "fast_download_label":    "⚡ Snel downloaden (afspeellijsten)",
    "fast_download_help":     "Wisselt snelle reeksen (korte pauzes) af met rustige fases. Bij het eerste teken van een YouTube-blokkade (fout 429, botcontrole, time-out) stopt de reeks, pauzeert de app en schakelt terug naar een rustig tempo. Na 2 waarschuwingen blijft de rest van de afspeellijst rustig.",
    "pace_fast":              "⚡ Snel tempo",
    "pace_slow":              "🐢 Rustig tempo",
    "pace_cooldown":          "⏸️ YouTube remt af: anti-blokkadepauze, hervat in rustig tempo over {s} s",
    "pace_guard":             "🛡️ Rustig tempo afgedwongen: {n} video's aangevraagd in het afgelopen uur, dicht bij het YouTube-quotum",
    "site_wait":              "📺 Door YouTube opgelegde wachttijd (duur van de advertentie): {s} s",
    "use_cookies_label":      "🍪 Browsercookies gebruiken",
    "use_cookies_help":       "Hergebruikt automatisch je YouTube-sessie uit de gekozen browser (standaardprofiel, ingelogd bij YouTube). Nodig voor video's met leeftijdsbeperking. Uitgevinkt: er worden helemaal geen cookies gebruikt. Downloads zijn dan gekoppeld aan je Google-account.",
    "cookies_browser_label":  "Browser",
    "cookies_browser_help":   "Browser waarin je bij YouTube bent ingelogd.",
    "js_runtime_missing":     "⚠️ Geen JavaScript-runtime (Node.js, Deno of Bun) gevonden. Met cookies vereist YouTube een JavaScript-uitdaging: zonder runtime zijn alleen beperkte formaten beschikbaar. Installeer Node.js (nodejs.org) en herstart de app.",
    "cookies_failed_hint":    "🍪 De cookies van {browser} konden niet worden gelezen. Sluit {browser} volledig af, probeer het opnieuw en controleer of je daar bij YouTube bent ingelogd. Chrome en Edge versleutelen hun cookies op een manier die yt-dlp niet altijd kan lezen: kies liever Brave of Firefox.",
    "age_restricted_hint":    "🔞 Video met leeftijdsbeperking: YouTube vereist dat je bent ingelogd. Vink „Browsercookies gebruiken” aan in de zijbalk (ingelogd bij YouTube in {browser}) en probeer het opnieuw.",
    "age_restricted_cookies_hint": "🔞 Video met leeftijdsbeperking, geweigerd ondanks de cookies van {browser}. Controleer of je in {browser} met een volwassen account bij YouTube bent ingelogd en probeer het opnieuw.",
    "process_error":          "Fout: {error}",
    # -------------------------------------------------------------------------
    # History, relaunch & URL submission
    # -------------------------------------------------------------------------
    "history_clear_confirm":      "Alle {n} items definitief uit de geschiedenis verwijderen?",
    "history_clear_confirm_btn":  "🗑️ Verwijderen bevestigen",
    "history_filter_label":       "Filteren op status",
    "history_filter_all":         "Alle",
    "history_more_btn":           "Meer tonen (nog {n})",
    "relaunch_btn":               "🔁 Opnieuw starten",
    "relaunch_same_btn":          "Zelfde instellingen",
    "relaunch_current_btn":       "Huidige instellingen",
    "relaunch_no_change":         "Gelijk aan de oorspronkelijke instellingen.",
    "relaunch_no_saved":          "De oorspronkelijke instellingen zijn voor dit item niet opgeslagen.",
    "relaunch_no_cookies":        "zonder cookies",
    "relaunch_cookies_hint":      "🔞 Deze video vereist cookies: vink „🍪 Browsercookies gebruiken” aan in de zijbalk voordat je opnieuw start.",
    "value_on":                   "ja",
    "value_off":                  "nee",
    "urls_duplicate":             "{n} URL('s) al in de wachtrij, overgeslagen.",
}

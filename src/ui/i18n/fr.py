"""French (Français) translations — reference language."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "Interface graphique pour [yt-dlp](https://github.com/yt-dlp/yt-dlp) — "
        "Supporte YouTube, Vimeo, Twitch, SoundCloud et "
        "[des centaines d'autres sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)."
    ),
    "url_input_label":       "🔗 URL(s) à traiter",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  (une URL par ligne pour le téléchargement par lots)"
    ),
    "btn_download":   "⬇️ Télécharger",
    "btn_info":       "ℹ️ Informations",
    "btn_formats":    "📋 Formats disponibles",
    "btn_clear_help": "Effacer les URL et les résultats affichés",
    "warn_no_url":    "⚠️ Veuillez entrer au moins une URL.",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ Configuration",
    "output_dir_label":      "📁 Dossier de destination",
    "output_dir_help":       "Chemin absolu vers le dossier de téléchargement",
    "section_format":        "🎥 Format",
    "dl_mode_label":         "Mode de téléchargement",
    "mode_video":            "🎬 Vidéo",
    "mode_audio":            "🎵 Audio uniquement",
    "audio_format_label":    "Format audio",
    "audio_quality_label":   "Qualité audio",
    "audio_quality_help":    (
        "VBR 0 = meilleure qualité variable. "
        "Les valeurs Kbps fixent un débit constant (CBR)."
    ),
    "normalize_label":       "Normaliser le volume (loudnorm)",
    "normalize_help":        (
        "Égalise le volume via FFmpeg (filtre loudnorm). "
        "Nécessite que FFmpeg soit installé."
    ),
    "video_quality_label":   "Qualité vidéo",
    "video_container_label": "Format vidéo",
    "section_options":       "📋 Options",
    "embed_metadata_label":  "Intégrer les métadonnées",
    "embed_metadata_help":   "Écrit le titre, l'auteur, la date, la description et l'URL source dans les tags du fichier, visibles dans les lecteurs et l'explorateur de fichiers",
    "embed_thumbnail_label": "Intégrer la miniature",
    "subs_expander":         "🗒️ Sous-titres",
    "write_subs_label":      "Télécharger les sous-titres",
    "embed_subs_label":      "Intégrer les sous-titres",
    "embed_subs_help":       "Place les sous-titres à l'intérieur du fichier vidéo, comme sur un DVD : vous les affichez ou les masquez depuis le lecteur (ex. VLC → Sous-titres). À l'inverse, « Télécharger les sous-titres » les enregistre dans un fichier séparé (.vtt) à côté de la vidéo. Les sous-titres générés automatiquement par YouTube ne sont pas inclus",
    "sub_langs_label":       "Langues",
    "sub_langs_help":        "Codes ISO séparés par des virgules. Ex : fr,en,de",
    "no_playlist_label":     "Vidéo seule (ignorer la playlist)",
    "no_playlist_help":      "Si l'URL appartient à une playlist, télécharge uniquement cette vidéo",
    "section_advanced":      "🔧 Avancé",
    "rate_limit_label":       "Limite de débit",
    "rate_limit_placeholder": "ex : 2M, 500K",
    "rate_limit_help":        "Limite la vitesse de téléchargement. K = Ko/s, M = Mo/s",
    "debug_expander":  "🛠️ Debug",
    "debug_pid":       "PID : `{pid}`",
    "stop_btn":        "⏹️ Arrêter l'application",
    "stopping":        "Arrêt du serveur…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "Meilleure qualité (auto)",
    "quality_1080p": "1080p maximum",
    "quality_720p":  "720p maximum",
    "quality_480p":  "480p maximum",
    "quality_360p":  "360p maximum",
    # Audio quality labels
    "aq_vbr0":   "Meilleure (VBR 0)",
    "aq_vbr2":   "Haute (VBR 2)",
    "aq_vbr5":   "Moyenne (VBR 5)",
    "aq_vbr9":   "Basse (VBR 9)",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 Playlist : **{name}**",
    "batch_folder_info":   "📁 Dossier batch : `{name}`",
    "expander_cmd":        "Commande exécutée",
    "dl_error":            "❌ Erreur (code de retour : {code})",
    "open_folder_btn":     "📂 Ouvrir le dossier",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "Récupération des informations…",
    "lookup_outdated":    "Les réglages ont changé depuis cette recherche : cliquez de nouveau sur le bouton pour actualiser.",
    "info_error":         "❌ Impossible de récupérer les informations. Vérifiez l'URL.",
    "info_title":         "Titre",
    "info_uploader":      "Uploader",
    "info_duration":      "Durée",
    "info_views":         "Vues",
    "info_likes":         "Likes",
    "info_upload_date":   "Date de mise en ligne",
    "info_site":          "Site",
    "info_id":            "ID",
    "info_link":          "Lien",
    "info_description":   "Description",
    "info_formats":       "Formats disponibles ({n})",
    "fmt_col_res":        "Résolution",
    "fmt_col_size":       "Taille (Mo)",
    "info_formats_error": "❌ Erreur (code de retour : {code})",
    "info_playlist_badge":   "📃 Playlist — {n} élément(s)",
    "info_playlist_download_hint": "Toute la playlist sera téléchargée, dans un sous-dossier à son nom.",
    "info_playlist_no_playlist_hint": "« Vidéo seule » est activée, mais ce lien désigne uniquement une playlist : toutes ses vidéos seront téléchargées.",
    "info_total_duration":   "Durée totale",
    "info_playlist_entries": "Contenu de la playlist ({n})",
    "info_playlist_unreadable": "⚠️ Ce lien contient une playlist que YouTube ne rend pas accessible (privée, supprimée ou introuvable) : seule cette vidéo sera téléchargée.",
    "info_playlist_unreadable_cookies": "S'il s'agit d'une playlist privée de votre compte, cochez « 🍪 Utiliser les cookies du navigateur ».",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 Historique",
    "history_count":       "{n} entrée(s)",
    "history_empty":       "Aucun téléchargement effectué pour l'instant.",
    "history_clear_btn":   "Tout effacer",
    "history_url":         "URL",
    "history_date":        "Date",
    "history_format":      "Format",
    "history_open_btn":    "📂 Dossier",
    "history_delete_btn":  "🗑️ Supprimer",
    "history_delete_help": "Retirer cette entrée de l'historique",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "yt-dlp introuvable ❌",
    "ytdlp_update_btn":       "🔄 Mettre à jour yt-dlp",
    "ytdlp_install_btn":      "⬇️ Télécharger yt-dlp",
    "ytdlp_updating":         "Mise à jour de yt-dlp…",
    "ytdlp_auto_installing":  "Premier lancement : téléchargement de yt-dlp…",
    "ytdlp_update_busy":      "Indisponible pendant un téléchargement",
    "ytdlp_update_ok":        "✅ yt-dlp est à jour.",
    "ytdlp_update_fail":      "❌ Échec de la mise à jour de yt-dlp.",
    "ffmpeg_ok":              "FFmpeg détecté ✅",
    "ffmpeg_missing":         "⚠️ FFmpeg introuvable : la fusion audio/vidéo, la conversion audio et l'intégration des miniatures ne fonctionneront pas.",
    "ytdlp_missing_err":      "yt-dlp introuvable. Utilisez le bouton « Télécharger yt-dlp » dans la barre latérale.",
    "jobs_header":            "📥 Téléchargements",
    "jobs_queued":            "{n} téléchargement(s) ajouté(s) à la file.",
    "jobs_clear_btn":         "Retirer les terminés",
    "job_cancel_btn":         "⏹️ Annuler",
    "job_log_expander":       "Journal",
    "job_status_queued":      "⏳ En attente",
    "job_status_preparing":   "🔍 Analyse…",
    "job_status_downloading": "⬇️ En cours",
    "job_status_done":        "✅ Terminé",
    "job_status_failed":      "❌ Échec",
    "job_status_cancelled":   "⏹️ Annulé",
    "job_status_partial":     "⚠️ Terminé avec erreurs",
    "playlist_progress":      "Élément {current} / {total} — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ {ok} téléchargé(s) · ⏭️ {skipped} déjà présent(s) · 🚫 {unavailable} indisponible(s), ignoré(s) à l'avenir · ❌ {failed} en échec",
    "playlist_waiting":       "⏳ En attente de la fin de l'autre playlist (une seule à la fois pour éviter un blocage YouTube)…",
    "playlist_partial":       "Certains éléments ont échoué. Relancez la même URL : les éléments déjà terminés seront ignorés.",
    "playlist_rate_limited":  "🛑 YouTube limite les téléchargements : la playlist a été arrêtée pour ne pas aggraver le blocage. Patientez (souvent 1 h ou plus), puis relancez la même URL : les éléments déjà terminés seront ignorés.",
    "playlist_errors_expander": "Erreurs ({n})",
    "fast_download_label":    "⚡ Téléchargement rapide (playlists)",
    "fast_download_help":     "Alterne des rafales rapides (pauses courtes) et des phases calmes. Au premier signe de blocage YouTube (erreur 429, contrôle anti-robot, délai dépassé), la rafale s'arrête, l'application marque une pause puis repasse au rythme calme. Après 2 alertes, le reste de la playlist reste calme.",
    "pace_fast":              "⚡ Rythme rapide",
    "pace_slow":              "🐢 Rythme calme",
    "pace_cooldown":          "⏸️ YouTube ralentit : pause anti-blocage, reprise au rythme calme dans {s} s",
    "pace_guard":             "🛡️ Rythme calme forcé : {n} vidéos demandées sur la dernière heure, proche du quota YouTube",
    "site_wait":              "📺 Attente imposée par YouTube (durée de la publicité) : {s} s",
    "use_cookies_label":      "🍪 Utiliser les cookies du navigateur",
    "use_cookies_help":       "Récupère automatiquement votre session YouTube depuis le navigateur choisi (profil par défaut, connecté à YouTube). Nécessaire pour les vidéos soumises à une limite d'âge. Décoché : aucun cookie n'est utilisé. Les téléchargements sont alors associés à votre compte Google.",
    "cookies_browser_label":  "Navigateur",
    "cookies_browser_help":   "Navigateur dans lequel vous êtes connecté à YouTube.",
    "js_runtime_missing":     "⚠️ Aucun moteur JavaScript (Node.js, Deno ou Bun) détecté. Avec des cookies, YouTube impose un défi JavaScript : sans moteur, seuls des formats limités seront disponibles. Installez Node.js (nodejs.org) puis redémarrez l'application.",
    "cookies_failed_hint":    "🍪 Impossible de lire les cookies de {browser}. Fermez complètement {browser} puis relancez, et vérifiez que vous y êtes connecté à YouTube. Chrome et Edge chiffrent leurs cookies d'une façon que yt-dlp ne sait pas toujours lire : préférez Brave ou Firefox.",
    "age_restricted_hint":    "🔞 Vidéo soumise à une limite d'âge : YouTube exige d'être connecté. Cochez « Utiliser les cookies du navigateur » dans la barre latérale (en étant connecté à YouTube dans {browser}), puis relancez.",
    "age_restricted_cookies_hint": "🔞 Vidéo soumise à une limite d'âge, refusée malgré les cookies de {browser}. Vérifiez que vous êtes connecté à YouTube dans {browser} avec un compte majeur, puis relancez.",
    "process_error":          "Erreur : {error}",
    # -------------------------------------------------------------------------
    # History, relaunch & URL submission
    # -------------------------------------------------------------------------
    "history_clear_confirm":      "Supprimer définitivement les {n} entrées de l'historique ?",
    "history_clear_confirm_btn":  "🗑️ Confirmer la suppression",
    "history_filter_label":       "Filtrer par statut",
    "history_filter_all":         "Tous",
    "history_more_btn":           "Afficher plus ({n} restante(s))",
    "relaunch_btn":               "🔁 Relancer",
    "relaunch_same_btn":          "Mêmes réglages",
    "relaunch_current_btn":       "Réglages actuels",
    "relaunch_no_change":         "Identiques aux réglages d'origine.",
    "relaunch_no_saved":          "Réglages d'origine non enregistrés pour cette entrée.",
    "relaunch_no_cookies":        "sans cookies",
    "relaunch_cookies_hint":      "🔞 Cette vidéo demande les cookies : cochez « 🍪 Utiliser les cookies du navigateur » dans la barre latérale avant de relancer.",
    "value_on":                   "oui",
    "value_off":                  "non",
    "urls_duplicate":             "{n} URL déjà dans la file, ignorée(s).",
}

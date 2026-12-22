"""Spanish (Español) translations."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "Interfaz gráfica para [yt-dlp](https://github.com/yt-dlp/yt-dlp) — "
        "Compatible con YouTube, Vimeo, Twitch, SoundCloud y "
        "[cientos de otros sitios](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)."
    ),
    "url_input_label":       "🔗 URL(s) a procesar",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  (una URL por línea para descarga por lotes)"
    ),
    "btn_download":   "⬇️ Descargar",
    "btn_info":       "ℹ️ Información",
    "btn_formats":    "📋 Formatos disponibles",
    "btn_clear_help": "Borrar las URL y los resultados mostrados",
    "warn_no_url":    "⚠️ Por favor, introduce al menos una URL.",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ Configuración",
    "output_dir_label":      "📁 Carpeta de destino",
    "output_dir_help":       "Ruta absoluta a la carpeta de descarga",
    "section_format":        "🎥 Formato",
    "dl_mode_label":         "Modo de descarga",
    "mode_video":            "🎬 Vídeo",
    "mode_audio":            "🎵 Solo audio",
    "audio_format_label":    "Formato de audio",
    "audio_quality_label":   "Calidad de audio",
    "audio_quality_help":    (
        "VBR 0 = mejor calidad variable. "
        "Los valores en Kbps establecen una tasa de bits constante (CBR)."
    ),
    "normalize_label":       "Normalizar volumen (loudnorm)",
    "normalize_help":        (
        "Ecualiza el volumen con FFmpeg (filtro loudnorm). "
        "Requiere que FFmpeg esté instalado."
    ),
    "video_quality_label":   "Calidad de vídeo",
    "video_container_label": "Formato de vídeo",
    "section_options":       "📋 Opciones",
    "embed_metadata_label":  "Incrustar metadatos",
    "embed_metadata_help":   "Escribe el título, el autor, la fecha, la descripción y la URL de origen en las etiquetas del archivo, visibles en reproductores y exploradores de archivos",
    "embed_thumbnail_label": "Incrustar miniatura",
    "subs_expander":         "🗒️ Subtítulos",
    "write_subs_label":      "Descargar subtítulos",
    "embed_subs_label":      "Incrustar subtítulos",
    "embed_subs_help":       "Coloca los subtítulos dentro del archivo de vídeo, como en un DVD: los activas o desactivas desde el reproductor (p. ej. VLC → Subtítulos). En cambio, «Descargar subtítulos» los guarda en un archivo aparte (.vtt) junto al vídeo. Los subtítulos generados automáticamente por YouTube no se incluyen",
    "sub_langs_label":       "Idiomas",
    "sub_langs_help":        "Códigos ISO separados por comas. Ej.: es,en,fr",
    "no_playlist_label":     "Vídeo individual (ignorar lista)",
    "no_playlist_help":      "Si la URL pertenece a una lista, descarga solo este vídeo",
    "section_advanced":      "🔧 Avanzado",
    "rate_limit_label":       "Límite de velocidad",
    "rate_limit_placeholder": "ej.: 2M, 500K",
    "rate_limit_help":        "Limita la velocidad de descarga. K = KB/s, M = MB/s",
    "debug_expander":  "🛠️ Debug",
    "debug_pid":       "PID: `{pid}`",
    "stop_btn":        "⏹️ Detener aplicación",
    "stopping":        "Deteniendo servidor…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "Mejor calidad (auto)",
    "quality_1080p": "1080p máximo",
    "quality_720p":  "720p máximo",
    "quality_480p":  "480p máximo",
    "quality_360p":  "360p máximo",
    # Audio quality labels
    "aq_vbr0":   "Mejor (VBR 0)",
    "aq_vbr2":   "Alta (VBR 2)",
    "aq_vbr5":   "Media (VBR 5)",
    "aq_vbr9":   "Baja (VBR 9)",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 Lista: **{name}**",
    "batch_folder_info":   "📁 Carpeta de lote: `{name}`",
    "expander_cmd":        "Comando ejecutado",
    "dl_error":            "❌ Error (código de retorno: {code})",
    "open_folder_btn":     "📂 Abrir carpeta",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "Obteniendo información…",
    "lookup_outdated":    "Los ajustes han cambiado desde esta consulta: vuelve a pulsar el botón para actualizar.",
    "info_error":         "❌ No se pudo obtener información. Comprueba la URL.",
    "info_title":         "Título",
    "info_uploader":      "Subidor",
    "info_duration":      "Duración",
    "info_views":         "Vistas",
    "info_likes":         "Likes",
    "info_upload_date":   "Fecha de subida",
    "info_site":          "Sitio",
    "info_id":            "ID",
    "info_link":          "Enlace",
    "info_description":   "Descripción",
    "info_formats":       "Formatos disponibles ({n})",
    "fmt_col_res":        "Resolución",
    "fmt_col_size":       "Tamaño (MB)",
    "info_formats_error": "❌ Error (código de retorno: {code})",
    "info_playlist_badge":   "📃 Lista de reproducción — {n} elemento(s)",
    "info_playlist_download_hint": "Se descargará toda la lista, en una subcarpeta con su nombre.",
    "info_playlist_no_playlist_hint": "«Vídeo individual» está activado, pero este enlace solo apunta a una lista: se descargarán todos sus vídeos.",
    "info_total_duration":   "Duración total",
    "info_playlist_entries": "Contenido de la lista ({n})",
    "info_playlist_unreadable": "⚠️ Este enlace contiene una lista a la que YouTube no da acceso (privada, eliminada o no encontrada): solo se descargará este vídeo.",
    "info_playlist_unreadable_cookies": "Si es una lista privada de tu cuenta, marca «🍪 Usar las cookies del navegador».",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 Historial",
    "history_count":       "{n} entrada(s)",
    "history_empty":       "No hay descargas aún.",
    "history_clear_btn":   "Borrar todo",
    "history_url":         "URL",
    "history_date":        "Fecha",
    "history_format":      "Formato",
    "history_open_btn":    "📂 Carpeta",
    "history_delete_btn":  "🗑️ Eliminar",
    "history_delete_help": "Eliminar esta entrada del historial",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "yt-dlp no encontrado ❌",
    "ytdlp_update_btn":       "🔄 Actualizar yt-dlp",
    "ytdlp_install_btn":      "⬇️ Descargar yt-dlp",
    "ytdlp_updating":         "Actualizando yt-dlp…",
    "ytdlp_auto_installing":  "Primer inicio: descargando yt-dlp…",
    "ytdlp_update_busy":      "No disponible durante una descarga",
    "ytdlp_update_ok":        "✅ yt-dlp está actualizado.",
    "ytdlp_update_fail":      "❌ Error al actualizar yt-dlp.",
    "ffmpeg_ok":              "FFmpeg detectado ✅",
    "ffmpeg_missing":         "⚠️ FFmpeg no encontrado: la fusión de audio/vídeo, la conversión de audio y las miniaturas integradas no funcionarán.",
    "ytdlp_missing_err":      "yt-dlp no encontrado. Use el botón «Descargar yt-dlp» de la barra lateral.",
    "jobs_header":            "📥 Descargas",
    "jobs_queued":            "{n} descarga(s) añadida(s) a la cola.",
    "jobs_clear_btn":         "Quitar las terminadas",
    "job_cancel_btn":         "⏹️ Cancelar",
    "job_log_expander":       "Registro",
    "job_status_queued":      "⏳ En espera",
    "job_status_preparing":   "🔍 Analizando…",
    "job_status_downloading": "⬇️ Descargando",
    "job_status_done":        "✅ Terminado",
    "job_status_failed":      "❌ Error",
    "job_status_cancelled":   "⏹️ Cancelado",
    "job_status_partial":     "⚠️ Terminado con errores",
    "playlist_progress":      "Elemento {current} / {total} — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ {ok} descargado(s) · ⏭️ {skipped} ya presente(s) · 🚫 {unavailable} no disponible(s), se omitirán en adelante · ❌ {failed} con error",
    "playlist_waiting":       "⏳ Esperando a que termine la otra lista (una a la vez para evitar un bloqueo de YouTube)…",
    "playlist_partial":       "Algunos elementos fallaron. Vuelve a lanzar la misma URL: los elementos ya completados se omitirán.",
    "playlist_rate_limited":  "🛑 YouTube está limitando las descargas: la lista se detuvo para no agravar el bloqueo. Espera (a menudo 1 hora o más) y vuelve a lanzar la misma URL: los elementos ya completados se omitirán.",
    "playlist_errors_expander": "Errores ({n})",
    "fast_download_label":    "⚡ Descarga rápida (listas)",
    "fast_download_help":     "Alterna ráfagas rápidas (pausas cortas) y fases tranquilas. A la primera señal de bloqueo de YouTube (error 429, control antibot, tiempo de espera agotado), la ráfaga se detiene, la aplicación hace una pausa y vuelve al ritmo tranquilo. Tras 2 alertas, el resto de la lista sigue a ritmo tranquilo.",
    "pace_fast":              "⚡ Ritmo rápido",
    "pace_slow":              "🐢 Ritmo tranquilo",
    "pace_cooldown":          "⏸️ YouTube está frenando: pausa antibloqueo, se reanuda a ritmo tranquilo en {s} s",
    "pace_guard":             "🛡️ Ritmo tranquilo forzado: {n} vídeos solicitados en la última hora, cerca de la cuota de YouTube",
    "site_wait":              "📺 Espera impuesta por YouTube (duración del anuncio): {s} s",
    "use_cookies_label":      "🍪 Usar las cookies del navegador",
    "use_cookies_help":       "Reutiliza automáticamente tu sesión de YouTube del navegador elegido (perfil predeterminado, con sesión iniciada en YouTube). Necesario para vídeos con restricción de edad. Desmarcado: no se usa ninguna cookie. Las descargas quedan asociadas a tu cuenta de Google.",
    "cookies_browser_label":  "Navegador",
    "cookies_browser_help":   "Navegador en el que tienes la sesión de YouTube iniciada.",
    "js_runtime_missing":     "⚠️ No se encontró ningún motor JavaScript (Node.js, Deno o Bun). Con cookies, YouTube exige un desafío JavaScript: sin motor solo habrá formatos limitados. Instala Node.js (nodejs.org) y reinicia la aplicación.",
    "cookies_failed_hint":    "🍪 No se pudieron leer las cookies de {browser}. Cierra {browser} por completo y vuelve a intentarlo, y comprueba que tienes la sesión de YouTube iniciada. Chrome y Edge cifran sus cookies de una forma que yt-dlp no siempre puede leer: es preferible Brave o Firefox.",
    "age_restricted_hint":    "🔞 Vídeo con restricción de edad: YouTube exige iniciar sesión. Marca «Usar las cookies del navegador» en la barra lateral (con la sesión de YouTube iniciada en {browser}) y vuelve a intentarlo.",
    "age_restricted_cookies_hint": "🔞 Vídeo con restricción de edad, rechazado pese a las cookies de {browser}. Comprueba que tienes la sesión de YouTube iniciada en {browser} con una cuenta de adulto y vuelve a intentarlo.",
    "process_error":          "Error: {error}",
    # -------------------------------------------------------------------------
    # History, relaunch & URL submission
    # -------------------------------------------------------------------------
    "history_clear_confirm":      "¿Eliminar definitivamente las {n} entradas del historial?",
    "history_clear_confirm_btn":  "🗑️ Confirmar la eliminación",
    "history_filter_label":       "Filtrar por estado",
    "history_filter_all":         "Todos",
    "history_more_btn":           "Mostrar más ({n} restante(s))",
    "relaunch_btn":               "🔁 Relanzar",
    "relaunch_same_btn":          "Mismos ajustes",
    "relaunch_current_btn":       "Ajustes actuales",
    "relaunch_no_change":         "Idénticos a los ajustes originales.",
    "relaunch_no_saved":          "Los ajustes originales no se guardaron para esta entrada.",
    "relaunch_no_cookies":        "sin cookies",
    "relaunch_cookies_hint":      "🔞 Este vídeo requiere cookies: marca «🍪 Usar las cookies del navegador» en la barra lateral antes de relanzar.",
    "value_on":                   "sí",
    "value_off":                  "no",
    "urls_duplicate":             "{n} URL ya en la cola, ignorada(s).",
}

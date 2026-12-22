"""Simplified Chinese (中文简体) translations."""

STRINGS: dict[str, str] = {
    # -------------------------------------------------------------------------
    # App
    # -------------------------------------------------------------------------
    "app_caption": (
        "[yt-dlp](https://github.com/yt-dlp/yt-dlp) 图形界面 — "
        "支持 YouTube、Vimeo、Twitch、SoundCloud 及"
        "[数百个其他网站](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)。"
    ),
    "url_input_label":       "🔗 待处理 URL",
    "url_input_placeholder": (
        "https://www.youtube.com/watch?v=...\n"
        "https://vimeo.com/...  （每行一个 URL，支持批量下载）"
    ),
    "btn_download":   "⬇️ 下载",
    "btn_info":       "ℹ️ 信息",
    "btn_formats":    "📋 可用格式",
    "btn_clear_help": "清除输出",
    "warn_no_url":    "⚠️ 请至少输入一个 URL。",
    # -------------------------------------------------------------------------
    # Sidebar
    # -------------------------------------------------------------------------
    "sidebar_header":        "⚙️ 配置",
    "output_dir_label":      "📁 下载目录",
    "output_dir_help":       "下载文件夹的绝对路径",
    "section_format":        "🎥 格式",
    "dl_mode_label":         "下载模式",
    "mode_video":            "🎬 视频",
    "mode_audio":            "🎵 仅音频",
    "audio_format_label":    "音频格式",
    "audio_quality_label":   "音频质量",
    "audio_quality_help":    "VBR 0 = 最佳可变质量。Kbps 值设置恒定码率（CBR）。",
    "normalize_label":       "音量标准化 (loudnorm)",
    "normalize_help":        "通过 FFmpeg 均衡音量（loudnorm 滤镜）。需要安装 FFmpeg。",
    "video_quality_label":   "视频质量",
    "video_container_label": "视频格式",
    "section_options":       "📋 选项",
    "embed_metadata_label":  "嵌入元数据",
    "embed_metadata_help":   "将标题、作者、日期、简介和来源网址写入文件标签，可在播放器和文件管理器中查看",
    "embed_thumbnail_label": "嵌入缩略图",
    "subs_expander":         "🗒️ 字幕",
    "write_subs_label":      "下载字幕",
    "embed_subs_label":      "嵌入字幕",
    "embed_subs_help":       "将字幕放入视频文件内部，就像 DVD 一样：可在播放器中开启或关闭（例如 VLC → 字幕）。而“下载字幕”会将字幕另存为视频旁的单独文件（.vtt）。不包含 YouTube 自动生成的字幕",
    "sub_langs_label":       "语言",
    "sub_langs_help":        "逗号分隔的 ISO 代码，例如：zh,en,fr",
    "no_playlist_label":     "单个视频（忽略播放列表）",
    "no_playlist_help":      "若 URL 属于播放列表，仅下载该视频",
    "section_advanced":      "🔧 高级",
    "rate_limit_label":       "限速",
    "rate_limit_placeholder": "例如：2M、500K",
    "rate_limit_help":        "限制下载速度。K = KB/s，M = MB/s",
    "debug_expander":  "🛠️ 调试",
    "debug_pid":       "PID：`{pid}`",
    "stop_btn":        "⏹️ 停止应用",
    "stopping":        "正在停止服务器…",
    # -------------------------------------------------------------------------
    # Quality presets (video)
    # -------------------------------------------------------------------------
    "quality_best":  "最佳质量（自动）",
    "quality_1080p": "1080p 最高",
    "quality_720p":  "720p 最高",
    "quality_480p":  "480p 最高",
    "quality_360p":  "360p 最高",
    # Audio quality labels
    "aq_vbr0":   "最佳（VBR 0）",
    "aq_vbr2":   "高（VBR 2）",
    "aq_vbr5":   "中（VBR 5）",
    "aq_vbr9":   "低（VBR 9）",
    "aq_cbr128": "128 Kbps (CBR)",
    "aq_cbr192": "192 Kbps (CBR)",
    "aq_cbr256": "256 Kbps (CBR)",
    "aq_cbr320": "320 Kbps (CBR)",
    # -------------------------------------------------------------------------
    # Download view
    # -------------------------------------------------------------------------
    "playlist_folder_info": "📁 播放列表：**{name}**",
    "batch_folder_info":   "📁 批量文件夹：`{name}`",
    "expander_cmd":        "已执行命令",
    "dl_error":            "❌ 错误（返回码：{code}）",
    "open_folder_btn":     "📂 打开文件夹",
    # -------------------------------------------------------------------------
    # Info view
    # -------------------------------------------------------------------------
    "spinner_info":       "正在获取信息…",
    "info_error":         "❌ 无法获取信息，请检查 URL。",
    "info_title":         "标题",
    "info_uploader":      "上传者",
    "info_duration":      "时长",
    "info_views":         "观看次数",
    "info_likes":         "点赞数",
    "info_upload_date":   "上传日期",
    "info_site":          "网站",
    "info_id":            "ID",
    "info_link":          "链接",
    "info_description":   "描述",
    "info_formats":       "可用格式（{n}）",
    "fmt_col_res":        "分辨率",
    "fmt_col_size":       "大小 (MB)",
    "info_formats_error": "❌ 错误（返回码：{code}）",
    # -------------------------------------------------------------------------
    # History view
    # -------------------------------------------------------------------------
    "history_header":      "📜 历史记录",
    "history_count":       "{n} 条记录 — 已保存至 `history.json`",
    "history_empty":       "暂无下载记录。",
    "history_clear_btn":   "清除全部",
    "history_url":         "URL",
    "history_date":        "日期",
    "history_format":      "格式",
    "history_open_btn":    "📂 文件夹",
    "history_delete_btn":  "🗑️ 删除",
    "history_delete_help": "从历史记录中移除此条目",
    # -------------------------------------------------------------------------
    # yt-dlp binary, FFmpeg & download queue
    # -------------------------------------------------------------------------
    "section_ytdlp":          "🧩 yt-dlp",
    "ytdlp_version":          "yt-dlp {version} ✅",
    "ytdlp_missing":          "未找到 yt-dlp ❌",
    "ytdlp_update_btn":       "🔄 更新 yt-dlp",
    "ytdlp_install_btn":      "⬇️ 下载 yt-dlp",
    "ytdlp_updating":         "正在更新 yt-dlp…",
    "ytdlp_auto_installing":  "首次启动：正在下载 yt-dlp…",
    "ytdlp_update_busy":      "下载进行中，暂不可用",
    "ytdlp_update_ok":        "✅ yt-dlp 已是最新版本。",
    "ytdlp_update_fail":      "❌ yt-dlp 更新失败。",
    "ffmpeg_ok":              "已检测到 FFmpeg ✅",
    "ffmpeg_missing":         "⚠️ 未找到 FFmpeg：音视频合并、音频转换和嵌入缩略图将无法使用。",
    "ytdlp_missing_err":      "未找到 yt-dlp。请使用侧边栏中的“下载 yt-dlp”按钮。",
    "jobs_header":            "📥 下载任务",
    "jobs_queued":            "已将 {n} 个下载加入队列。",
    "jobs_clear_btn":         "移除已完成",
    "job_cancel_btn":         "⏹️ 取消",
    "job_log_expander":       "日志",
    "job_status_queued":      "⏳ 排队中",
    "job_status_preparing":   "🔍 分析中…",
    "job_status_downloading": "⬇️ 下载中",
    "job_status_done":        "✅ 已完成",
    "job_status_failed":      "❌ 失败",
    "job_status_cancelled":   "⏹️ 已取消",
    "job_status_partial":     "⚠️ 已完成（有错误）",
    "playlist_progress":      "第 {current} / {total} 项 — {pct:.0f} %",
    "playlist_current":       "🎵 {title}",
    "playlist_counts":        "✅ 已下载 {ok} · ⏭️ 已存在 {skipped} · 🚫 不可用 {unavailable}（今后跳过） · ❌ 失败 {failed}",
    "playlist_waiting":       "⏳ 正在等待另一个播放列表完成（每次只下载一个，以免被 YouTube 封锁）…",
    "playlist_partial":       "部分项目下载失败。重新提交相同的 URL：已完成的项目将被跳过。",
    "playlist_rate_limited":  "🛑 YouTube 正在限制下载：已停止该播放列表以免加重封锁。请等待（通常 1 小时或更久）后重新提交相同的 URL：已完成的项目将被跳过。",
    "playlist_errors_expander": "错误（{n}）",
    "fast_download_label":    "⚡ 快速下载（播放列表）",
    "fast_download_help":     "快速批次（短暂停）与平缓阶段交替进行。一旦出现 YouTube 封锁迹象（429 错误、机器人验证、超时），立即停止快速批次，暂停一段时间后恢复平缓节奏。出现 2 次警告后，播放列表剩余部分保持平缓节奏。",
    "pace_fast":              "⚡ 快速节奏",
    "pace_slow":              "🐢 平缓节奏",
    "pace_cooldown":          "⏸️ YouTube 正在限速：防封锁暂停，{s} 秒后以平缓节奏继续",
    "pace_guard":             "🛡️ 已强制平缓节奏：过去一小时已请求 {n} 个视频，接近 YouTube 配额",
    "site_wait":              "📺 YouTube 强制等待（广告时长）：{s} 秒",
    "use_cookies_label":      "🍪 使用浏览器 Cookie",
    "use_cookies_help":       "自动从所选浏览器（默认配置文件，已登录 YouTube）获取您的 YouTube 会话。年龄限制视频需要此选项。取消勾选：完全不使用任何 Cookie。下载将与您的 Google 账号关联。",
    "cookies_browser_label":  "浏览器",
    "cookies_browser_help":   "您已登录 YouTube 的浏览器。",
    "js_runtime_missing":     "⚠️ 未检测到 JavaScript 运行时（Node.js、Deno 或 Bun）。使用 Cookie 时 YouTube 要求完成 JavaScript 验证：没有运行时只能获取有限的格式。请安装 Node.js（nodejs.org）并重启应用。",
    "cookies_failed_hint":    "🍪 无法读取 {browser} 的 Cookie。请完全关闭 {browser} 后重试，并确认已在其中登录 YouTube。Chrome 和 Edge 的 Cookie 加密方式 yt-dlp 不一定能读取：建议使用 Brave 或 Firefox。",
    "age_restricted_hint":    "🔞 年龄限制视频：YouTube 要求登录。请在侧边栏勾选“使用浏览器 Cookie”（并在 {browser} 中登录 YouTube），然后重试。",
    "age_restricted_cookies_hint": "🔞 年龄限制视频，即使使用了 {browser} 的 Cookie 仍被拒绝。请确认已在 {browser} 中使用成年账号登录 YouTube，然后重试。",
    "process_error":          "错误：{error}",
}

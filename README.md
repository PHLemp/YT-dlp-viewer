# 🎬 YT-DLP GUI

A simple local web interface for [yt-dlp](https://github.com/yt-dlp/yt-dlp), built with [Streamlit](https://streamlit.io).
Download videos or audio from YouTube, Vimeo, Twitch, SoundCloud and
[hundreds of other sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) without typing a single command.

- Video (quality presets, MP4 / MKV / WebM) or audio (MP3, M4A, Opus, FLAC, WAV…)
- Batch downloads (one URL per line) and playlists, with pacing and resume to avoid YouTube rate limits
- Live download queue, cancel button, download history
- Metadata, thumbnails and subtitles embedding
- Optional browser cookies for age-restricted content
- Interface in Français, English, Español, 中文简体, Deutsch, Nederlands, Русский

The app runs **locally**, for a single user, and is only reachable from your own computer (`localhost`).

---

## Requirements

| Tool | Why | Install |
|---|---|---|
| [Python 3.12+](https://www.python.org/downloads/) | Runs the app | Windows: tick *Add python.exe to PATH* in the installer |
| [FFmpeg](https://ffmpeg.org/download.html) | Merges video and audio, converts audio, embeds metadata | Windows: `winget install Gyan.FFmpeg` · macOS: `brew install ffmpeg` · Debian/Ubuntu: `sudo apt install ffmpeg` |
| [Deno](https://deno.com) (or Node.js / Bun) | Solves YouTube challenges. Required when cookies are enabled | Windows: `winget install DenoLand.Deno` · macOS: `brew install deno` · Linux: `curl -fsSL https://deno.land/install.sh \| sh` |

Restart your terminal after installing FFmpeg or Deno so that they are found on `PATH`.

yt-dlp itself does **not** need to be installed: the app downloads its own copy on first launch.

---

## Quick start

```sh
git clone https://github.com/PHLemp/YT-dlp-viewer.git
cd YT-dlp-viewer
```

Then start the launcher:

- **Windows**: double-click `run.bat` (or run `.\run.bat`)
- **macOS / Linux**: `sh run.sh`

On the first run, the launcher creates a virtual environment (`.venv`), installs the dependencies and starts the app.
Your browser opens at **http://localhost:8501**, and the app downloads the latest yt-dlp release into its folder.
The following runs start immediately. Press `Ctrl+C` in the terminal to stop the app.

> On Debian/Ubuntu, creating the virtual environment may require `sudo apt install python3-venv`.

### Manual install

<details>
<summary>Windows (PowerShell)</summary>

```powershell
py -3 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\streamlit run app.py
```
</details>

<details>
<summary>macOS / Linux</summary>

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```
</details>

---

## Usage

Choose your interface language using the selector at the top of the sidebar.

1. Pick your options in the sidebar (mode, quality, format, destination folder…). They are saved automatically.
2. Paste one or more URLs (one per line).
3. Click **⬇️ Download**. Downloads run in the background, so you can keep using the page.

**ℹ️ Information** shows the video details, **📋 Available formats** lists every format offered by the site.

### Updating yt-dlp

Sites change often, and an outdated yt-dlp is the most common cause of failed downloads.
Click **🔄 Update yt-dlp** in the sidebar to update it.

### Cookies (age-restricted videos)

Tick **🍪 Use browser cookies** in the sidebar only when a video requires a signed-in account.
yt-dlp then reads the cookies of the selected browser (default profile, signed in to YouTube).
Brave and Firefox work best: Chrome and Edge encrypt their cookies in a way yt-dlp often cannot read.

---

## Local files

The app stores everything next to `app.py`. None of these files are tracked by Git:

| File | Content |
|---|---|
| `yt-dlp.exe` / `yt-dlp` | yt-dlp binary used by the app |
| `settings.json` | Sidebar preferences |
| `history.json` | Download history |

---

## Development

```sh
pip install -r requirements-dev.txt   # inside the virtual environment
python -m pytest -q
```

The tests need neither network access nor yt-dlp.
See [AGENTS.md](AGENTS.md) for the architecture and conventions.

---

## Disclaimer

This project is a graphical front-end for yt-dlp. Only download content you have the right to download,
and respect the terms of service of the sites you use.

## License

[MIT](LICENSE)

# 🎬 YT-DLP GUI

A simple local web interface for [yt-dlp](https://github.com/yt-dlp/yt-dlp), built with [Streamlit](https://streamlit.io).
Download videos or audio from YouTube, Vimeo, Twitch, SoundCloud and
[hundreds of other sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) without typing a single command.

- Video (quality presets, MP4 / MKV / WebM) or audio (MP3, M4A, Opus, FLAC, WAV…)
- Batch downloads (one URL per line) and playlists, with pacing and resume to avoid YouTube rate limits
- **Playlist manager**: a spreadsheet-like view of each playlist to pick the videos, set a format and quality per video, download what is missing, re-download or delete files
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

1. Paste one or more URLs (one per line).
2. Pick the format in the **🎥 Format** panel under the URLs (mode, quality, embedding…). The destination folder, cookies and other shared settings are in the sidebar. Everything is saved automatically.
3. Click **⬇️ Download**. Downloads run in the background, so you can keep using the page.

**ℹ️ Information** shows the video or playlist details, **📋 Available formats** lists every format offered by the site.
For a video, Information also gives the best quality per container (e.g. `mp4 1080p · mkv 1080p · webm 360p`).

A container cannot hold every codec: webm only takes VP9/AV1 video, so webm at 1080p is impossible when the site
only offers H.264 at that quality. This is detected **before** downloading: by default the video fails with an
explanation; with **🎞️ Format not available → 📦 Save as mkv** in the sidebar, it is saved as mkv at the requested quality.
**Embed thumbnail** is not available for webm and wav.

Each format field shows how widely the format plays (★★★★ = everywhere) and what to expect (quality, use, weight) and,
for audio, the estimated file size per minute. For a video, **ℹ️ Information** also estimates the file size per
container at the chosen quality: mkv and webm are often much lighter than mp4 when the video exists in AV1. The audio quality has no effect for opus (YouTube's original audio is copied without conversion),
flac and wav (lossless): the field is disabled for them.

### Playlists

Paste a playlist URL and click **⬇️ Download**: every video is downloaded into a folder named after the playlist,
with the format chosen on the page. Click it again later to download only what is missing (new videos, failed ones).
Files are named after the video title, without a number, so they stay correct when the playlist changes.

Each playlist folder is self-contained: next to the files, `yt-dlp-playlist.json` describes the playlist and every video.
You can copy the folder or send it to someone else, then add it with **📚 My playlists → Import a folder**.

The **📚 My playlists** page (or **⚙️ Customise…** on the main page) lists the playlists the app knows and opens a
playlist in a spreadsheet-like table:

- filter by state, type or text, sort by any column, select videos with the ✔ column or the quick buttons;
- change the format and quality of one video in its cell, or of the whole selection at once;
- **Download missing**, **Process selection**, **Download selection again**, **Ignore**, **Delete files**;
- the playlist is synchronised with its online version in the background: new videos appear as missing,
  removed ones are marked (their files are kept). Give it an alias to rename it in the app.

If the same playlist exists in several folders (for example once in MP3 and once in MP4), the app asks which copy to use.

Playlists downloaded with an older version of the app (a folder with `.yt-dlp-archive-….txt` files) are converted
automatically: load the playlist URL in **My playlists** and choose the existing folder, or simply download the same
playlist again from the main page. Existing files are kept with their names and recognised by their title.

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
| `settings.json` | Preferences (sidebar and format panel) |
| `history.json` | Download history |
| `playlists.json` | List of the playlist folders the app knows (rebuilt by *My playlists → Search*) |

Each playlist folder also holds its own `yt-dlp-playlist.json`.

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

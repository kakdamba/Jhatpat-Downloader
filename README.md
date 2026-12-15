<div align="center">
  <img width="160" height="160" alt="Jhatpat Downloader" src="logo.png" />

  # Jhatpat Downloader

  Fast Windows download manager with a browser extension — built on `aria2c`, `yt-dlp`, and `FFmpeg`.

  [![Latest Release](https://img.shields.io/github/v/release/kakdamba/Jhatpat-Downloader?style=flat-square&color=FF9F1A&label=Release)](https://github.com/kakdamba/Jhatpat-Downloader/releases/latest)
  [![Platform](https://img.shields.io/badge/Platform-Windows%20x64-161B22?style=flat-square)](https://github.com/kakdamba/Jhatpat-Downloader/releases/latest)
  [![Python](https://img.shields.io/badge/Python-3.x%20%7C%20CustomTkinter-161B22?style=flat-square)](#tech-stack)
</div>

---

## Features

| Area | What it does |
|---|---|
| **Web Files & AI Models** | Multi-connection downloads via `aria2c` with auto-sorted folders (`Programs`, `Archives`, `Documents`, `Disk Images`, `Models` for `.gguf` / `.safetensors` / `.onnx`, `Videos`, `Audio`, `Images`). |
| **Smart Duplicate Handling** | Checks both your download folder and history (matching URL + filename) and lets you choose **Overwrite**, **Rename**, or **Skip**. |
| **Protected Host Fallback** | Falls back from `HEAD` to 1-byte `Range` probes and uses `curl_cffi` browser TLS impersonation when `aria2c` hits anti-bot checks, surfacing real HTTP errors. |
| **Video & Audio (`yt-dlp` + `FFmpeg`)** | Download up to 4K video (`MP4`, `MOV`, `MKV`) or extract `320kbps MP3` / `WAV` audio, plus built-in **Convert Video** and **Extract Audio** tools for local files. |
| **Torrents & Magnets** | Native `.torrent` and `magnet:` downloads with pause/resume and shutdown state recovery (`torrents_state.json`). |
| **Jhatpat Scout** | Companion Manifest V3 extension for Chrome, Brave, and Edge that intercepts browser downloads and scans pages for videos, audio, images, and subtitles. |
| **In-App Updates** | Checks GitHub Releases on launch for silent background updates, plus a 1-click `yt-dlp` engine patcher inside **Settings** so YouTube fixes don't require reinstalling. |

---

## Download & Install

1. Download the latest **`JhatpatDownloader_*_Setup.exe`** installer from [**GitHub Releases**](https://github.com/kakdamba/Jhatpat-Downloader/releases/latest).
2. Run the installer — it bundles the desktop app, `aria2c`, `FFmpeg`, and `Jhatpat_Scout`.
3. **(Optional) Install the Jhatpat Scout browser extension:**
   - Open `chrome://extensions` (or `edge://extensions` / `brave://extensions`).
   - Enable **Developer mode** (top right).
   - Click **Load unpacked** and select the `Jhatpat_Scout` folder inside your installation directory (`C:\Program Files\Jhatpat Downloader\Jhatpat_Scout`).

---

## Usage

- **Browser Downloads:** Click any downloadable file in Chrome/Edge/Brave and Jhatpat Scout hands it off to the app automatically (falling back to the browser if the app isn't running).
- **Page Media & Images:** Click the **Jhatpat Scout** toolbar icon on a webpage to list detected videos, audio, images, or subtitles and send them to the app with your active cookies and referer.
- **Paste URL / Clipboard:** Paste any video link, direct file URL, or `magnet:` link into the app to choose quality, format, or start downloading immediately.

---

## Tech Stack

- **Desktop App:** Python 3, CustomTkinter, Flask (`127.0.0.1:5001` local bridge), `pystray`
- **Engines:** `aria2c` (`1.37.0`), `yt-dlp`, `FFmpeg` (`8.1.1`), `curl_cffi`
- **Browser Extension:** Manifest V3 (`Jhatpat_Scout/`)
- **Packaging:** PyInstaller + Inno Setup

---

## Build From Source

```powershell
# 1. Run from source
python main.py

# 2. Build standalone executable (bundles curl_cffi native DLLs)
python -m PyInstaller --noconfirm JhatpatDownloader_v<version>.spec

# 3. Build Windows installer (requires Inno Setup 6)
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" setup_v<version>.iss
```

See [CHANGELOG.md](CHANGELOG.md) for the full version history.

---

<div align="center">
  Built by <a href="https://github.com/kakdamba">Kakdamba</a>
</div>

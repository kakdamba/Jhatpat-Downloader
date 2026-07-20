<div align="center">
  <img width="250" height="250" alt="logo" src="https://github.com/user-attachments/assets/28eb35f7-1e88-4e88-9a41-28f59be31446" />
  <br>
  <img width="400" alt="text_logo" src="https://github.com/user-attachments/assets/5cad00a6-198b-4631-bcf0-d679aa1557e4" />
</div>

# ⚡ Jhatpat Downloader v7.0

Welcome to **Jhatpat Downloader**, a blazingly fast, highly integrated media and file downloading powerhouse. Designed with a stunning dark-mode UI and seamless browser integration, Jhatpat takes the friction out of downloading videos, audio, torrents, and direct files.

---

## ✨ Key Features

- **Jhatpat Scout (Browser Extension):** A beautifully redesigned browser extension that seamlessly detects video/audio media and direct files on any webpage in real-time.
- **Smart Cookie & Referrer Stealing:** Automatically utilizes your active browser cookies and referrers to effortlessly bypass strict anti-bot protections and strict firewalls on protected websites.
- **True Generic Downloads:** Intercepts raw file links directly from your browser and passes them to our high-speed engine, bypassing unnecessary metadata checks.
- **Floating Download Popup:** Get instant, non-intrusive visual feedback whenever a download starts, keeping your workflow completely uninterrupted.
- **Full Torrent Support:** Natively handles Magnet links and `.torrent` files with automatic state-saving—so your torrents resume exactly where they left off if you close the app.
- **Multi-Format Media Extraction:** Download stunning 4K, 1080p, or 720p videos, or extract crisp 320kbps MP3 audio seamlessly.
- **Rock-Solid Threading:** A fully thread-safe queue worker ensures that UI prompts (like "Overwrite File?") pause gracefully without deadlocking the background download engine.

---

## 🛠️ Technology Stack

Jhatpat Downloader is built using a modern, robust stack designed for maximum speed and reliability:

- **Frontend UI:** Python 3 with **CustomTkinter** (delivering a premium, modern dark-mode experience).
- **Download Engines:** 
  - **`aria2c`**: Used for lightning-fast multi-connection generic downloads and robust Torrent handling.
  - **`yt-dlp`**: The industry standard for extracting video/audio metadata and media from thousands of platforms.
  - **`FFmpeg`**: Powers on-the-fly video/audio merging and high-quality MP3 extraction.
- **Browser Integration:** Vanilla **JavaScript, HTML, and CSS** utilizing modern browser extension APIs.
- **Build & Deployment:** 
  - **PyInstaller** for compiling the app into a seamless, standalone executable.
  - **Inno Setup (ISCC)** for generating the professional Windows installer.

---

## 🚀 How to Use

1. **Install the App:**
   - Download and run the `JhatpatDownloader_v7.0_Setup.exe` installer. This will set up the app, engines, and create your desktop shortcuts.
2. **Install Jhatpat Scout:**
   - Open your browser's extension settings.
   - Enable **Developer mode**.
   - Click **Load unpacked** and select the `Jhatpat_Scout` folder to install the browser extension.
3. **Start Downloading!**
   - **Through the Browser:** Navigate to any supported webpage. Click the Jhatpat Scout extension icon to detect media, and click Download. The link (along with your cookies) will be instantly fired to the desktop app!
   - **Via Clipboard:** Simply copy a direct file link, video URL, or Magnet link to your Windows clipboard. Jhatpat will automatically detect it and prompt you to download.
   - **Manual Queue:** Open the Jhatpat desktop app and manually paste your links directly into the queue.

---

<div align="center">
  <b>Built by Kakdamba</b>
</div>

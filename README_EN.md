<div align="center">

<img src="docs/assets/banner.png" alt="BilibiliDownloader Banner" width="100%">

# BilibiliDownloader

**A Bilibili content downloader desktop app built with PySide6 + qfluentwidgets · Fluent / WinUI style**

[简体中文](README.md) · [English](README_EN.md)

[![version](https://img.shields.io/badge/version-v2.2.0-f07090?style=for-the-badge)](https://github.com/colever-Beep/BilibiliDownloader/releases/latest)
[![license](https://img.shields.io/badge/license-GPL--3.0-3776AB?style=for-the-badge)](LICENSE)
[![stars](https://img.shields.io/github/stars/colever-Beep/BilibiliDownloader?style=for-the-badge&color=f07090)](https://github.com/colever-Beep/BilibiliDownloader/stargazers)
[![downloads](https://img.shields.io/github/downloads/colever-Beep/BilibiliDownloader/total?style=for-the-badge&color=f07090)](https://github.com/colever-Beep/BilibiliDownloader/releases)
[![python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](requirements.txt)
[![platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-2ea44f?style=for-the-badge)](#requirements)
[![CI](https://github.com/colever-Beep/BilibiliDownloader/actions/workflows/build-unix.yml/badge.svg?branch=main)](https://github.com/colever-Beep/BilibiliDownloader/actions/workflows/build-unix.yml)

</div>

> Note: This project's parsing logic and UI implementation are based on the open-source project **bili23** on GitHub. It is an independently maintained derivative work named **BilibiliDownloader**.

> For learning and technical research only. Please comply with Bilibili's Terms of Service and relevant laws. Do not use this tool for any infringement or commercial purposes.

---

## Release Notes

Current version: **v2.2.0**.

This is a **UI rebuild release** (the entire GUI was rebuilt with PySide6 + QFluentWidgets), smoother and more modern than the 1.0.0 version that used CustomTkinter. Version 2.1.0 moved Favorites, Watch Later, History, Following and Bilibili follows to inline tabs in the main window. The default build is the **full edition** (including the "Discover" page and "Toolbox" entertainment features); the `slim` branch offers a leaner experience. Supported systems: Windows 10 / 11, macOS, and Linux.

---

## Features

- **Multi-type parsing**: Videos / anime / live streams / audio / playlists / favorites / UP master spaces / collections / courses.
- **Paginated browsing**: Favorites, history, watch later, UP master spaces and other paginated sources use a unified page selector with "Page N / M" display and jump-to-page (auto-clamped).
- **Batch parsing**: Paste multiple links at once; paginated sources each show a unified page selector.
- **Live recording**: Supports original / 4K / Dolby quality, `copy` direct recording or `h264/h265` real-time transcoding, auto-reconnect on stream drop with segmented saving.
- **Rich download options**: Quality, container format (mp4/mkv/...), video codec (H.264/H.265), audio only, danmaku (xml/ass/json), subtitles (srt/ass/...), cover (jpg/png/webp/avif), metadata.
- **Auto organization**: Optionally save into subfolders by content type under the download directory (`create_folder`).
- **"Open in browser" on list items**: Each list item has a jump button that derives the corresponding Bilibili page (video / profile / anime / episode, etc.).
- **Themes and accent color**: Light / dark themes, customizable accent color or follow the Windows system accent; debounced switching keeps the color picker smooth.
- **Multi-language**: Simplified Chinese / Traditional Chinese / English / Japanese (switch in Settings, gettext-based).
- **Login enhancement**: Place `cookies.txt` to improve parsing success, unlock higher quality, and avoid some rate limits.
- **High DPI support**: DPI awareness enabled on Windows for crisp display on high-resolution screens.

---

## Requirements

- **OS**: Windows 10 / 11, macOS, or Linux.
- **Python**: 3.10+ (verified on 3.13 / 3.14).
- **FFmpeg**: Used for audio/video merging and transcoding. **Automatically downloaded from official builds on first use and cached in `bin/`**; you can also place `ffmpeg.exe` manually in the `bin/` folder next to the app (highest priority).

---

## Quick Start (from source)

1. Clone the repository:

   ```bash
   git clone https://github.com/colever-Beep/BilibiliDownloader.git
   cd BilibiliDownloader
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run:

   ```bash
   python main.py
   ```

### Optional: Login state (cookies)

If some videos report restrictions or low quality, export your Bilibili `SESSDATA` and other cookies from the browser to `cookies.txt` in the project root (Netscape format or one `key=value` per line). The app reads it automatically, or you can scan a QR code to log in (stored locally only).

---

## Building Executables

Build dependencies: [`auto-py-to-exe`](https://pypi.org/project/auto-py-to-exe/) (PyInstaller under the hood):

```bash
pip install auto-py-to-exe
```

- **Installer (Setup.exe)**:

  ```bash
  # Requires Inno Setup 6 (https://jrsoftware.org/isdl.php) with ISCC.exe in PATH
  ./installer/build_installer.ps1
  ```

  Output: `dist/BilibiliDownloader-Setup-<version>.exe` (wizard install, FFmpeg bundled, works offline).

- **Portable (folder)**:

  ```bash
  python build_portable.py
  ```

  Output: `dist/BilibiliDownloader/` (ready to run, great for zipped distribution; FFmpeg auto-downloaded on first use).

- **Linux AppImage** (build on Linux):

  ```bash
  pip install pyinstaller
  python build_linux_appimage.py
  ```

  Output: `dist/BilibiliDownloader-<arch>.AppImage` (`arch` is `x86_64` or `aarch64`, depending on the build machine; single file, run after `chmod +x`).

- **macOS DMG** (build on macOS):

  ```bash
  pip install pyinstaller
  python build_macos_dmg.py
  ```

  Output: `dist/BilibiliDownloader-macos-<arch>.dmg` and `dist/BilibiliDownloader-macos-<arch>.app.zip`
  (`arch` is `arm64` or `x86_64`; ad-hoc signed, drag to Applications to install;
  signing is mandatory to run on Apple Silicon).

> You can also use the included workflow `.github/workflows/build-unix.yml` to build with one click: trigger it manually in the Actions page (or push a `v*` tag). Ubuntu / macOS runners produce AppImage and DMG builds as downloadable artifacts.

> The above builds do **not** bundle FFmpeg (to keep size down). The app auto-downloads the right version for the current platform at runtime (zip on Windows, tar.xz on Linux/macOS, from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases)). Portable / regular onedir builds write to `bin/` next to the exe; macOS `.app` (read-only signed bundle) and AppImage (read-only mount) write to the user data directory to avoid write failures. Place FFmpeg manually in offline environments.

---

## Configuration

Config is stored in `settings.json` in the app directory; most options can be edited in the Settings UI. Common fields:

| Field | Description |
| --- | --- |
| `download_path` | Download directory. If an old path becomes invalid on another computer, it falls back to the current user's Videos folder. |
| `create_folder` | Whether to save into subfolders by content type (video / anime / live / audio / ...). |
| `quality` | Default quality: `8K / 4K / 1080p / 720p / 480p / 360p`. |
| `merge_format` | Container format: `mp4` / `mkv`, etc. |
| `audio_only` | Download audio only (no video stream). |
| `download_danmaku` / `danmaku_format` | Download danmaku and its format (xml / ass / json). |
| `download_subtitle` / `subtitle_format` / `subtitle_lang` | Download subtitles, format and language range. |
| `download_cover` / `embed_cover` / `cover_type` | Download cover, embed cover, cover format. |
| `file_conflict_resolution` | Same-name handling: `auto_rename` / `overwrite`. |
| `max_workers` | Number of concurrent downloads. |
| `proxy_type` / `proxy_host` / `proxy_port` / `proxy_user` / `proxy_pass` | HTTP / SOCKS proxy. |
| `appearance` | Theme: `dark` / `light`. |
| `accent_color` | Accent color (`#RRGGBB`, or `"system"` to follow Windows). |
| `language` | UI language: `zh_CN` / `zh_TW` / `en` / `ja`. |
| `list_layout` | List density: `detailed` / `compact`. |
| `close_behavior` | Close behavior: `tray` (minimize to tray) / `quit`. |
| `live_record_*` | Live recording: quality `live_record_qn`, codec `live_record_codec`, format `live_record_format`, auto-reconnect `live_record_auto_reconnect`, etc. |

`settings.json` uses a "defaults + user overrides" merge strategy, so new fields won't break old configs.

---

## Project Structure (main)

```
BilibiliDownloader/
├── main.py                 # Entry point
├── build_portable.py       # Portable build driver
├── config.py               # Default config and I/O
├── bili_api.py             # Bilibili API wrapper
├── download_engine.py      # yt-dlp based download engine
├── live_recorder.py        # Live recording
├── ui/                     # UI (PySide6 + qfluentwidgets)
│   ├── main_window.py
│   ├── sidebar.py
│   ├── select_dialog.py    # Pagination selection dialog
│   ├── select_list_view.py # List (with "Open in browser" button)
│   ├── settings_window.py
│   ├── theme.py            # Theme / accent color (with debounce)
│   └── ...
├── utils/                  # Utilities (i18n, cookie, ffmpeg, log, etc.)
│   ├── qfw_compat.py       # qfluentwidgets crash patch for Python 3.14
│   ├── bili_classify.py    # Download auto organization
│   ├── ffmpeg_provider.py  # FFmpeg auto download / location
│   └── ...
├── scripts/i18n_tools.py   # Translation baking (auto before build)
├── translations/           # gettext .po translation files
├── res/                    # Icons / resources
└── bin/                    # FFmpeg (auto-downloaded or manually placed at runtime)
```

---

## FAQ

**Q: Download fails / quality is only 360p?**
Usually not logged in or login expired. Retry with a valid `cookies.txt`. Some content (e.g. anime) requires a premium membership for higher quality.

**Q: Merge error / "decoder not supported"?**
Live recording defaults to `copy` container; Bilibili HD streams are often HEVC/AV1. Set `live_record_codec` to `h264` for real-time transcoding, or use `mkv` container.

**Q: Switching theme / accent color is slow?**
A 140ms debounce is built in; dragging the picker won't trigger repeated redraws. A single switch may still feel slow due to inherent Qt stylesheet reset cost — not a bug.

**Q: How to switch UI language?**
Settings → Language → choose `zh_CN / zh_TW / en / ja`. Takes effect after restart (some dynamic text refreshes immediately).

---

## Disclaimer

This is an open-source learning tool. All downloaded content copyright belongs to the original creators and Bilibili. Users bear all legal responsibilities and risks arising from using this tool.

---

## Support the Author (voluntary)

If this project helped you, feel free to buy the author a coffee ☕. **All support is voluntary and given as a gift — it does not correspond to any extra features or services and is not a purchase.**

<div align="center">

<img src="ui/assets/brand/reward_qrcode.png" alt="Reward QR code" width="240">

</div>

> The reward code is collected via the author's family account, and all proceeds go to project development. Any amount is appreciated; not supporting has no effect on any feature.

---

## License

This project is a derivative work of **[Bili23-Downloader](https://github.com/ScottSloan/Bili23-Downloader)** by Scott Sloan (GPL-3.0). **As a derivative of GPL-3.0, this project is also released under GPL-3.0**. See the [`LICENSE`](LICENSE) file in the repository root for the full text.

- Upstream author copyright: Copyright (C) Scott Sloan
- This modified version copyright: Copyright (C) 2026 colever-Beep
- Attribution and original author statement: see [`NOTICE`](NOTICE)

> **GPL-3.0 is a strong copyleft license**: any public distribution (including public source) must retain the original author's copyright and license notice and provide complete source (already satisfied), and **must not relicense derivatives under a more permissive license (such as MIT / Apache)**. If the upstream license changes later, this derivative remains bound by GPL-3.0 compatibility constraints.

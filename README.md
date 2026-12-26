<p align="center">
  <img src="Loader/ui_dist/icon.png" alt="Wolf Mod Ecosystem Logo" width="128" />
</p>

<h1 align="center">Wolf Mod Ecosystem (WMS &amp; WML)</h1>

<p align="center">
  <strong>Visual Modding Studio &amp; Non-Destructive Mod Loader for Unreal Engine 5.8 (Drunken Goddess Reflux)</strong><br/>
  Created by <strong>Minekcio</strong> · Discord: <code>minekcio</code>
</p>

<p align="center">
  <a href="https://github.com/Minekcio/wolf-mod-ecosystem/releases"><img src="https://img.shields.io/badge/Releases-Download%20EXE-E59A3C?style=for-the-badge" alt="Download Releases" /></a>
  <a href="https://www.nexusmods.com/drunkengoddessreflux/mods/141"><img src="https://img.shields.io/badge/NexusMods-Wolf%20Mod%20Studio-DA8E35?style=for-the-badge" alt="WMS on NexusMods" /></a>
  <a href="https://www.nexusmods.com/drunkengoddessreflux/mods/142"><img src="https://img.shields.io/badge/NexusMods-Wolf%20Mod%20Loader-8E5B32?style=for-the-badge" alt="WML on NexusMods" /></a>
</p>

---

## Overview

**Wolf Mod Ecosystem** consists of two companion desktop applications built with Python + Edge WebView2:

| Application | Target Audience | What It Does |
|---|---|---|
| **Wolf Mod Studio (WMS)** | **Mod Creators** | Visual workshop to extract `.pak`/`.utoc`/`.ucas` assets, compare 2D textures A/B, deduplicate & rebuild 24 FPS MP4 animations, compare modded voices (RVC/Applio) with automatic `% Match Score`, edit dialogues (`.uasset`/`.locres` + live UE4SS rules), and export portable `.wolfmod` packages. |
| **Wolf Mod Loader (WML)** | **Players & Testers** | Clean, non-destructive `.wolfmod` mod manager with load order, Mod Profiles, guided 3-step UE4SS setup, 1-click `mods.txt` anti-crash repair, live WolfRuntime deployment, and **1-click Vanilla restore** without touching base game files. |

Both apps start in **English** by default and include a 1-click **EN / PL** language toggle in the top bar.

---

### Appearance

Use the palette menu next to PL / EN in either app. **GitHub** uses the near-black sidebar background (`#010409`) with the blue and orange colors of the GitHub Dark Colorblind (Beta) VS Code theme and is the default. **Office** pairs white panels and blue controls with Segoe UI. **Classic** restores the original palette. Both desktop apps read the same preference from `%LOCALAPPDATA%\WolfModEcosystem\theme.txt` on startup and when refocused. Texture data and exported assets keep their original colors.

On Windows, drag empty header space to move the window or double-click to maximize and restore. Use the buttons at the right to minimize, restore or maximize, and close. Launch either executable with `--native-titlebar` to keep the standard Windows caption. The standard caption is also used if the WebView2 runtime lacks native drag support.

## Screenshots

### Wolf Mod Studio (WMS) - Extractor, 2D Gallery & AudioSwap A/B

| Game Asset Extractor | 2D Texture Gallery (PNG) |
|---|---|
| ![Wolf Mod Studio Extractor](docs/screenshots/wms_overview.png) | ![Wolf Mod Studio 2D Gallery](docs/screenshots/wms_gallery.png) |

**AudioSwap A/B Voice Comparison (`% Match Score` - Timing & Intonation):**

![Wolf Mod Studio AudioSwap A/B](docs/screenshots/wms_audioswap.png)

### Wolf Mod Loader (WML) - Library & Guided UE4SS Environment

| Mod Library & Profiles | Guided UE4SS Setup & Runtime Rules |
|---|---|
| ![Wolf Mod Loader Library](docs/screenshots/wml_library.png) | ![Wolf Mod Loader Environment](docs/screenshots/wml_environment.png) |

---

## Installation

### Option 1: Ready-to-Run `.EXE` (Recommended for Most Users)
1. Download the latest pre-built `.zip` archives from **[GitHub Releases](https://github.com/Minekcio/wolf-mod-ecosystem/releases)** or **NexusMods**.
2. Extract to any folder outside `Program Files` and outside the game directory.
3. Run `WolfLoader.exe` or `WolfStudio.exe` - no Python installation required.

**VirusTotal Scans (v1.0.0 - 0 detections):**
- **WolfStudio.exe (`0 / 70`):** [VirusTotal EXE Report](https://www.virustotal.com/gui/file/7c28ab292336bc65912b374326cb566ee6d186a981b049850c9a4318e6f28d09) · **Release ZIP (`0 / 66`):** [VirusTotal ZIP Report](https://www.virustotal.com/gui/file/9c3647e97cddb073881370ac7efd0e3be75a0a0d6d868848d5a35364dceab434)
- **WolfLoader.exe (`0 / 69`):** [VirusTotal EXE Report](https://www.virustotal.com/gui/file/cfb64503394a27145d341d943fb9a1da91add61f63bcd259145c4e348a96597d) · **Release ZIP (`0 / 66`):** [VirusTotal ZIP Report](https://www.virustotal.com/gui/file/7c0834275933a047adb3590f796090f4cbdfda6492fc35439335767144ccdd81)

### Option 2: Build From Source (For Transparency / Advanced Users)
If you prefer to inspect the code and compile the executables yourself:
1. Install **Python 3.10+** (with **Add Python to PATH** checked).
2. Clone or download this repository.
3. Run `Zbuduj_Aplikacje.bat` and choose:
   - `[1] Wolf Mod Studio`, `[2] Wolf Mod Loader`, or `[3] Both apps`
   - Build mode `[1] PyInstaller` (~25s) or `[2] Nuitka` (native C/C++ build, cleanest antivirus/VirusTotal results).

---

Build from a Git checkout or extract the complete GitHub source ZIP before running the batch file. Outputs go to `Wolf Mod Studio` and `Wolf Mod Loader`. The build keeps the source tree and Git metadata. Close any running copy in the target folder before rebuilding.

### Importing mods

In the desktop Loader, choose **Import** or drag in a `.wolfmod` or `.zip`. ZIPs may contain a root `wolfmod.json`, a package inside a wrapper directory, or up to 100 individual `.wolfmod` files. Raw assets alone need a manifest. Import replaces packages with matching filenames after validation. The archive limits are 50,000 files, 8 GiB uncompressed per archive and 8 MiB per manifest.

The Loader stages completed overlays in a temporary folder inside `Content/Paks/~mods`. When the game and Loader use different drives, allow space on both drives. Studio checks Steam's `libraryfolders.vdf` and can use `Data/tools/repak.exe` for Oodle-compressed PAK entries when native decompression fails. The tool still needs access to a compatible Oodle runtime.

## External Requirements

- **Windows 10 / 11 (64-bit)** with Microsoft Edge WebView2 Runtime (pre-installed on Windows 10/11).
- **UE4SS (`experimental-latest`, NOT `zDEV`)** - Required by WML for live 2D, MP4 & dialogue overrides. Use WML's built-in 3-step installer (`1. Download UE4SS (GitHub)` -> `2. Install from Downloads` -> `Fix mods.txt`).
- **FFmpeg (separate download)** - Required by WMS (video/audio features) and by WML only when deploying `.wolfmod` packs containing custom audio. **One single copy works for both WMS and WML** (shared automatically):
  - **Recommended (works on every Windows PC):** Download `ffmpeg-release-essentials.zip` from **[gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/)**, extract `bin\ffmpeg.exe`, and place it next to `WolfStudio.exe` / `WolfLoader.exe` (or inside `Data\`). Restart the app.
  - **Optional (Windows 11 / WinGet):** Run `winget install Gyan.FFmpeg` in Terminal and restart the app.
- **`oo2core_9_win64.dll` (Oodle)** - Not bundled for copyright compliance. WMS automatically detects `oo2core_9_win64.dll` from Steam UE games / FModel / shared cache, or falls back automatically to sibling `retoc.exe` from Wolf Mod Loader.

---

## Integrity Verification & Official Releases

Both **Wolf Mod Studio** and **Wolf Mod Loader** include built-in **SHA-256 file integrity verification** at startup.
- If any core script or UI bundle has been tampered with compared to the official release by **Minekcio**, a warning dialog will appear on launch.
- Always download official builds exclusively from this GitHub repository or the official NexusMods pages.
- Found an unofficial mirror or modified copy? Report it on Discord: **`minekcio`**.

---

## In-Game Hotkeys (UE4SS / WolfRuntime)

| Key | Action |
|---|---|
| `F8` | Toggle 2D texture & live text overrides on/off |
| `F9` | Hot-reload textures and live text rules |
| `F11` | Rescan MP4 movies and visible UI texts |

---

## Author, Support & License

- **Author:** Minekcio
- **Discord (Support & Bug Reports):** `minekcio` *(when reporting an issue, please attach your log file or error screenshot so it can be resolved faster)*
- **Third-Party Credits:** See [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md)
- **License:** See [LICENSE](LICENSE) (Copyright © 2026 Minekcio)

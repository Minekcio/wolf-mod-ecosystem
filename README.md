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
  <a href="https://github.com/Minekcio/wolf-mod-ecosystem/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Minekcio/wolf-mod-ecosystem/ci.yml?branch=main&style=for-the-badge&label=CI%20Tests" alt="CI Tests" /></a>
  <a href="https://www.nexusmods.com/drunkengoddessreflux/mods/141"><img src="https://img.shields.io/badge/NexusMods-Wolf%20Mod%20Studio-DA8E35?style=for-the-badge" alt="WMS on NexusMods" /></a>
  <a href="https://www.nexusmods.com/drunkengoddessreflux/mods/142"><img src="https://img.shields.io/badge/NexusMods-Wolf%20Mod%20Loader-8E5B32?style=for-the-badge" alt="WML on NexusMods" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0-E8C47C?style=for-the-badge" alt="License GPL-3.0" /></a>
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
   - *First launch note: Windows SmartScreen may show an "Unknown publisher" prompt because this is an indie open-source build without a paid code-signing certificate. Click **More info -> Run anyway**.*

**VirusTotal Scans (v1.0.2 - 0 detections):**
- **WolfStudio.exe (`0 / 69`):** [VirusTotal EXE Report](https://www.virustotal.com/gui/file/14f3ea87aaaee1e24b47f694bf2c74ac3e46ba7c09b60ff6cdfa7394fb0d997c) · **Release ZIP (`0 / 61`):** [VirusTotal ZIP Report](https://www.virustotal.com/gui/file/c49bc4487418042810e0d77dac78614a23931c2ae1267b159f9c873421a54174)
- **WolfLoader.exe (`0 / 70`):** [VirusTotal EXE Report](https://www.virustotal.com/gui/file/33bdc31c50e7cf18c2d0ec9884a35838809a8d1e3e039129dfb8ced9a0c074c8) · **Release ZIP (`0 / 61`):** [VirusTotal ZIP Report](https://www.virustotal.com/gui/file/9730f4cc50e885f5715e0c2844a202c904ddb5c379819266cd58898980c4b9a5)

### Option 2: Build From Source (For Transparency / Advanced Users)
If you prefer to inspect the code and compile the executables yourself:
1. Install **Python 3.10+** (with **Add Python to PATH** checked).
2. Clone or download this repository.
3. Run `Zbuduj_Aplikacje.bat` and choose:
   - `[1] Wolf Mod Studio`, `[2] Wolf Mod Loader`, or `[3] Both apps`
   - Build mode `[1] PyInstaller` (~25s) or `[2] Nuitka` (native C/C++ build, cleanest antivirus/VirusTotal results).

---

Build from a Git checkout or extract the complete GitHub source ZIP before running the batch file. Outputs go to `Wolf Mod Studio` and `Wolf Mod Loader`. Inside a Git checkout, the source tree and `.git` are always preserved; when building from an extracted GitHub source ZIP (no `.git`), you can let the installer clean up source files after build so only the clean application folders remain. Close any running copy in the target folder before rebuilding.

### Importing mods

In the desktop Loader, choose **Import** or drag in a `.wolfmod`, `.senkomod`, or `.zip`. WML supports:
- Native `.wolfmod` packages (or `.zip` archives containing a root `wolfmod.json`, a package inside a wrapper directory, or 1-100 bundled `.wolfmod` files).
- **Senko Workshop `.senkomod` packages** (direct `.senkomod` files or `.zip` archives containing `.senkomod`): WML reads `manifest.json`, restores all original Unreal Engine asset filenames (`movies/`, `textures/`, `audio/`), applies optional `character_name` rules, and converts them into native `.wolfmod` packages automatically.
- **Third-party mod `.zip` archives** (for example NexusMods downloads containing `.pak`/`.utoc`/`.ucas` files in `~mods`, loose `.mp4` clips, 2D `.png` textures, `.wav`/`.ogg`/`.mp3` audio, or `.locres` files): WML automatically generates a `wolfmod.json` manifest, converts them into portable `.wolfmod` packages inside your library, tracks them in profiles/conflicts, and removes them cleanly on 1-click **Restore Vanilla**.

Import replaces packages with matching filenames only after full validation (including zip-slip and reserved-archive checks). The archive limits are 50,000 files, 8 GiB uncompressed per archive and 8 MiB per manifest.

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

<details>
<summary><strong>Development &amp; Testing (For Contributors)</strong></summary>

```powershell
# Run offline unit and integrity checks
python -B -m unittest discover -s tests -v

# Optional UI smoke tests (requires Node + Playwright)
node tests/ui.cjs
```

</details>

---

## Author, Support & License

- **Author:** Minekcio
- **Discord (Support & Bug Reports):** `minekcio` *(when reporting an issue, please attach your log file or error screenshot so it can be resolved faster)*
- **Third-Party Credits:** See [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md)
- **License:** GNU General Public License v3.0 (GPL-3.0) - see [LICENSE](LICENSE) (Copyright (c) 2026 Minekcio)

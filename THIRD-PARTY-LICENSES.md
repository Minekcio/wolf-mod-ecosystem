# Third-Party Notices & Licenses

Wolf Mod Ecosystem (Wolf Mod Studio & Wolf Mod Loader) is created by **Minekcio** and uses or integrates with the following third-party open-source tools:

| Component | Usage | License / Source |
|---|---|---|
| **retoc** (`Loader/tools/retoc.exe`) | Unreal Engine IoStore (`.utoc`/`.ucas`) container unpacking & packing | Open-source (MIT / Apache-2.0) — [github.com/trumank/retoc](https://github.com/trumank/retoc) |
| **repak** (`Loader/tools/repak.exe`) | Unreal Engine `.pak` archive listing & packing | Open-source (MIT / Apache-2.0) — [github.com/trumank/repak](https://github.com/trumank/repak) |
| **ispc_texcomp** (`Loader/tools/ispc_texcomp/`) | BC7/BCn texture compression (Python 3.11+) | Open-source (MIT) — Intel ISPC Texture Compressor |
| **etcpak** (`Loader/tools/_etcpak_none.pyd`) | BC7/BC3/BC1 texture compression (Python 3.7+ abi3) | Open-source (BSD-3-Clause) — [github.com/K0lb3/etcpak](https://github.com/K0lb3/etcpak) |
| **binka.dll** (`Loader/tools/binka.dll`) | Open-source `prism_encode_binka` audio encoder | Open-source community wrapper |
| **pywebview** | Native Windows Edge WebView2 desktop host | BSD-3-Clause — [github.com/r0x0r/pywebview](https://github.com/r0x0r/pywebview) |
| **Pillow (PIL)** | Image processing and icon/texture handling | HPND / MIT-CMU — [python-pillow.org](https://python-pillow.org) |
| **React / Vite / Tailwind CSS** | Desktop UI frontend | MIT License |

## External Tools (Not Bundled)

- **UE4SS (RE-UE4SS):** Downloaded separately by the user from the official repository ([github.com/UE4SS-RE/RE-UE4SS](https://github.com/UE4SS-RE/RE-UE4SS)).
- **FFmpeg:** Installed separately by the user (e.g., `winget install Gyan.FFmpeg` or [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/)).
- **Oodle (`oo2core_9_win64.dll`):** Not redistributed in this repository for copyright compliance. Auto-detected locally from user folders or fetched at runtime by `retoc.exe`.

## GitHub Dark Colorblind (Beta) palette

Colors adapted from [GitHub Theme for VS Code](https://github.com/primer/github-vscode-theme), version 6.8.0.

MIT License

Copyright (c) 2020 Primer

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

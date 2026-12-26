#!/usr/bin/env python3
"""
WolfStudio.py — Wolf Mod Studio desktop launcher (PyWebView / Edge WebView2)
Copyright (c) 2026 Minekcio — Wolf Mod Ecosystem
"""

import array
import base64
import ctypes
import hashlib
import importlib.util
import json
import math
import mimetypes
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import webview

try:
    from PIL import Image, PngImagePlugin  # noqa: F401
except Exception:
    Image = None
    PngImagePlugin = None

# Keep stdlib & runtime references alive for standalone Nuitka / PyInstaller bundling
_RUNTIME_REFS = (
    array,
    base64,
    ctypes,
    hashlib,
    json,
    math,
    mimetypes,
    re,
    secrets,
    shutil,
    struct,
    subprocess,
    tempfile,
    threading,
    time,
    unicodedata,
    zipfile,
    zlib,
    BaseHTTPRequestHandler,
    ThreadingHTTPServer,
    parse_qs,
    quote,
    unquote,
    urlparse,
    webview,
    Image,
    PngImagePlugin,
)


def _is_packaged() -> bool:
    return bool(getattr(sys, "frozen", False) or "__compiled__" in globals())


def _get_exe_dir() -> Path:
    if os.name == "nt":
        try:
            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.windll.kernel32.GetModuleFileNameW(None, buf, len(buf))
            if n > 0:
                p = Path(buf.value)
                if p.is_file():
                    return p.resolve().parent
        except Exception:
            pass
    return Path(sys.executable).resolve().parent


def _find_core_module() -> Path | None:
    candidates: list[Path] = []
    if _is_packaged():
        exe_dir = _get_exe_dir()
        candidates.append(exe_dir / "Data" / "wolf_studio_core.py")
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "wolf_studio_core.py")
        candidates.append(exe_dir / "wolf_studio_core.py")
    here = Path(__file__).resolve().parent
    candidates.append(here / "wolf_studio_core.py")
    candidates.append(here / "Data" / "wolf_studio_core.py")

    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def _show_fatal_error(title: str, text: str) -> None:
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x10)
            return
        except Exception:
            pass
    sys.stderr.write(f"{title}: {text}\n")


_OFFICIAL_INTEGRITY_HASHES = {
    "wolf_studio_core.py": "1703e1ac3222c65a92ffac2a8b39e5385d5d01950b0017f26e57b8e22fba1fe6",
    "ui_dist/index.html": "68404ea68e04b24505807a07be2ab4cac3b35a242e8f3214c7015a5da2b3c55d",
    "ui_dist/assets/index-BGh5pZPM.js": "69e495f2f8d829a44ffb74138a4c36cfd8c4205f8b0cf7c331e2166ed3f4c264",
    "ui_dist/assets/index-zAgTD-yr.css": "10d9f10c63d154482ea2e67342e076b3095f5c2ae304a4fd6ef24de052594764",
}


def _hash_normalized_file(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _verify_studio_integrity(core_path: Path) -> dict:
    modified: list[str] = []
    search_bases = [core_path.parent]
    if _is_packaged():
        exe_dir = _get_exe_dir()
        search_bases.extend([exe_dir / "Data", exe_dir])
        if hasattr(sys, "_MEIPASS"):
            search_bases.append(Path(sys._MEIPASS))
    search_bases.append(Path(__file__).resolve().parent)

    for rel, expected in _OFFICIAL_INTEGRITY_HASHES.items():
        if not expected:
            continue
        found = core_path if rel == "wolf_studio_core.py" and core_path.is_file() else None
        if found is None:
            for base in search_bases:
                cand = base / Path(rel)
                if cand.is_file():
                    found = cand
                    break
        if found is None:
            modified.append(f"{rel} (missing)")
            continue
        try:
            if _hash_normalized_file(found).lower() != expected.lower():
                modified.append(rel)
        except OSError:
            modified.append(f"{rel} (unreadable)")
    verified = len(modified) == 0
    return {
        "ok": verified,
        "verified": verified,
        "modifiedFiles": modified,
        "appName": "Wolf Mod Studio",
        "author": "Minekcio",
        "discord": "minekcio",
    }


def main() -> None:
    if _is_packaged():
        os.environ["WOLF_STUDIO_PACKAGED"] = "1"

    core_path = _find_core_module()
    if core_path is None:
        _show_fatal_error(
            "Missing Wolf Mod Studio Module",
            "Could not find Data\\wolf_studio_core.py next to WolfStudio.exe.\n"
            "Make sure the Data\\ folder is in the same directory as WolfStudio.exe.",
        )
        sys.exit(1)

    integrity_result = _verify_studio_integrity(core_path)

    spec = importlib.util.spec_from_file_location("wolf_studio_core", str(core_path))
    if spec is None or spec.loader is None:
        _show_fatal_error(
            "Wolf Mod Studio Load Error",
            f"Failed to load module:\n{core_path}",
        )
        sys.exit(1)

    module = importlib.util.module_from_spec(spec)
    module._LAUNCHER_INTEGRITY_RESULT = integrity_result
    sys.modules["wolf_studio_core"] = module
    spec.loader.exec_module(module)
    module.main()


if __name__ == "__main__":
    main()

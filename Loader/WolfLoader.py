#!/usr/bin/env python3
"""
WolfLoader.py — Wolf Mod Loader thin desktop launcher (PyWebView / Edge WebView2)
Copyright (c) 2026 Minekcio — Wolf Mod Ecosystem
"""

import base64
import ctypes
import errno
import hashlib
import importlib.util
import json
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
import zipfile
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import webview

try:
    import winreg  # noqa: F401
except Exception:
    winreg = None

try:
    from PIL import Image  # noqa: F401
except Exception:
    Image = None

# Keep stdlib & worker runtime references alive for standalone Nuitka / PyInstaller bundling
_RUNTIME_REFS = (
    base64,
    ctypes,
    errno,
    hashlib,
    json,
    mimetypes,
    re,
    secrets,
    shutil,
    struct,
    subprocess,
    tempfile,
    threading,
    time,
    winreg,
    zipfile,
    defaultdict,
    deque,
    ThreadPoolExecutor,
    datetime,
    timezone,
    BaseHTTPRequestHandler,
    ThreadingHTTPServer,
    parse_qs,
    quote,
    unquote,
    urlparse,
    webview,
    Image,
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
        candidates.append(exe_dir / "Data" / "wolf_loader_core.py")
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "wolf_loader_core.py")
        candidates.append(exe_dir / "wolf_loader_core.py")
    here = Path(__file__).resolve().parent
    candidates.append(here / "wolf_loader_core.py")
    candidates.append(here / "Data" / "wolf_loader_core.py")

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
    "wolf_loader_core.py": "5a533ceaaa9b1e6ceaf5ea820767d6917f747725a111ec7fe7aa6432cf431215",
    "WolfMedia.py": "a9df1d2eafcf3aa745a585c88297ccb3299f84df2ecd45cee0101c7e03e7b15e",
    "WolfRuntime_main.lua": "d9a561ab808053fa2fff0c242700a0c7734bdb70be65747ac68f8071c247cfbb",
    "ui_dist/index.html": "75a984918030b3357a5225a64b5e193a6a2907b1b162d011beb51a3b722553c3",
    "ui_dist/assets/index-DgttNs1X.js": "a038c935cf33c8ae9771bf142f797747a1cd68acb9fea4f5c579d64195b51941",
    "ui_dist/assets/index-yKhu_zo8.css": "de0491b6851f2e4394b1372180564fef93a7a116dfa3938b0b0b5066a39c6abf",
}


def _hash_normalized_file(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _verify_loader_integrity(core_path: Path) -> dict:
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
        found = core_path if rel == "wolf_loader_core.py" and core_path.is_file() else None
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
        "appName": "Wolf Mod Loader",
        "author": "Minekcio",
        "discord": "minekcio",
    }


def _run_wolfmedia_worker() -> None:
    job = Path(sys.argv[2]).resolve()
    if len(sys.argv) >= 4:
        wpy = Path(sys.argv[3]).resolve()
    else:
        exe_dir = _get_exe_dir() if _is_packaged() else Path(__file__).resolve().parent
        wpy = exe_dir / "Data" / "WolfMedia.py"
        if not wpy.is_file():
            wpy = exe_dir / "WolfMedia.py"
    spec = importlib.util.spec_from_file_location("WolfMedia", str(wpy))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load WolfMedia worker: {wpy}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main(job)


def main() -> None:
    if _is_packaged():
        os.environ["WOLF_LOADER_PACKAGED"] = "1"

    core_path = _find_core_module()
    if core_path is None:
        _show_fatal_error(
            "Missing Wolf Mod Loader Module",
            "Could not find Data\\wolf_loader_core.py next to WolfLoader.exe.\n"
            "Make sure the Data\\ folder is in the same directory as WolfLoader.exe.",
        )
        sys.exit(1)

    integrity_result = _verify_loader_integrity(core_path)

    spec = importlib.util.spec_from_file_location("wolf_loader_core", str(core_path))
    if spec is None or spec.loader is None:
        _show_fatal_error(
            "Wolf Mod Loader Load Error",
            f"Failed to load module:\n{core_path}",
        )
        sys.exit(1)

    module = importlib.util.module_from_spec(spec)
    module._LAUNCHER_INTEGRITY_RESULT = integrity_result
    sys.modules["wolf_loader_core"] = module
    spec.loader.exec_module(module)
    module.main()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--wolfmedia-worker":
        _run_wolfmedia_worker()
        sys.exit(0)
    main()

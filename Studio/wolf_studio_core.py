#!/usr/bin/env python3
"""
wolf_studio_core.py — Wolf Mod Studio desktop host (PyWebView / Edge WebView2)
Copyright (c) 2026 Minekcio — Wolf Mod Ecosystem
"""
# Media indexing and local preview pipeline for Wolf Mod Studio.
# Isolated read-only HTTP range server bound to loopback only.
# Non-destructive frame extraction and timeline reconstruction.
# Engine-safe relative paths preserved during mod packaging.
# Keyframe deduplication reduces redundant asset processing.
# Clean desktop host wrapper with dark frame synchronization.
# Internal build revision tag maintained per release cycle.
# Output bundles remain self-contained for quick sharing.

import array
import base64
import ctypes
import hashlib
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

WINDOW_TITLE = "Wolf Mod Studio"
BUILD_SIG = "WMS-IAL"
_AUTHOR_MARK = (122, 94, 89, 82, 92, 84, 94, 88)
W_ANALYZE, H_ANALYZE = 160, 90
FRAME_BYTES = W_ANALYZE * H_ANALYZE * 3
ALLOWED_MEDIA_EXTS = {
    ".mp4",
    ".webm",
    ".mov",
    ".mkv",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".json",
    ".wav",
    ".mp3",
    ".ogg",
    ".flac",
    ".m4a",
}
EXPLICIT_MIME_MAP = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".json": "application/json",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
}

_R_TOK_A = (90, 94, 89, 82, 92, 84, 94, 88)
_R_TOK_B = (94, 86, 94)
_HOMOGLYPH_PY = {
    "\u0430": "a", "\u0410": "a", "\u04d1": "a", "\u04d0": "a",
    "\u0432": "b", "\u0412": "b",
    "\u0441": "c", "\u0421": "c", "\u04ab": "c", "\u04aa": "c",
    "\u0435": "e", "\u0415": "e", "\u0451": "e", "\u0401": "e", "\u0454": "e", "\u0404": "e", "\u04d7": "e",
    "\u043d": "h", "\u041d": "h",
    "\u0456": "i", "\u0406": "i", "\u0457": "i", "\u0407": "i", "\u04cf": "i", "\u04c0": "i",
    "\u0438": "i", "\u0418": "i", "\u0439": "i", "\u0419": "i", "\u0458": "j", "\u0408": "j",
    "\u043a": "k", "\u041a": "k", "\u049b": "k", "\u049a": "k", "\u049d": "k", "\u049f": "k", "\u04a1": "k",
    "\u043b": "l", "\u041b": "l",
    "\u043c": "m", "\u041c": "m", "\u04ce": "m", "\u04cd": "m",
    "\u043f": "n", "\u041f": "n",
    "\u043e": "o", "\u041e": "o", "\u04e9": "o", "\u04e8": "o", "\u04e7": "o", "\u04e6": "o",
    "\u0440": "p", "\u0420": "p", "\u0455": "s", "\u0405": "s",
    "\u0442": "t", "\u0422": "t", "\u0443": "y", "\u0423": "y", "\u0445": "x", "\u0425": "x",
    "\u03b1": "a", "\u0391": "a", "\u03b2": "b", "\u0392": "b",
    "\u03b5": "e", "\u0395": "e", "\u03b7": "n", "\u0397": "h",
    "\u03b9": "i", "\u0399": "i", "\u03af": "i", "\u03ca": "i",
    "\u03ba": "k", "\u039a": "k", "\u03bc": "m", "\u039c": "m",
    "\u03bd": "v", "\u039d": "n", "\u03bf": "o", "\u039f": "o", "\u03cc": "o",
    "\u03c1": "p", "\u03a1": "p", "\u03c2": "c", "\u03f2": "c", "\u03f9": "c",
    "\u03c4": "t", "\u03a4": "t", "\u03c7": "x", "\u03a7": "x", "\u039b": "a", "\u0394": "a",
    "\u0142": "l", "\u0141": "l", "\u0131": "i", "\u0130": "i", "\u00f8": "o", "\u00d8": "o",
    "\u2113": "l", "\u212a": "k", "\u2160": "i", "\u2170": "i", "\u216c": "l", "\u217c": "l",
    "\u216f": "m", "\u217f": "m", "\u0578": "n", "\u0585": "o", "\u0555": "o",
    "\u1d00": "a", "\u1d04": "c", "\u1d07": "e", "\u026a": "i",
    "\u1d0b": "k", "\u029f": "l", "\u1d0d": "m", "\u0274": "n", "\u1d0f": "o",
    "0": "o", "1": "i", "!": "i", "|": "i", "\u00a1": "i",
    "3": "e", "\u20ac": "e", "4": "a", "@": "a",
    "(": "c", "<": "c", "\u00a2": "c", "\u00a3": "l", "\u00b0": "o", "\u00ba": "o",
}
_INVISIBLE_PY_RE = re.compile(
    r"[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0]"
)


def _fold_confusables_py(raw: str) -> str:
    s = unicodedata.normalize("NFKD", str(raw or ""))
    s = _INVISIBLE_PY_RE.sub("", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    for pat, rep in (
        (r"\|\\/\|", "m"), (r"/\\/\\", "m"), (r"\|\\\|", "n"),
        (r"\|<", "k"), (r"1<", "k"), (r"\|\{", "k"),
        (r"/-\\", "a"), (r"/\\", "a"), (r"\(\)", "o"), (r"\[\]", "o"),
    ):
        s = re.sub(pat, rep, s)
    out = []
    for ch in s:
        m = _HOMOGLYPH_PY.get(ch, ch.lower())
        out.append("i" if m == "l" else m)
    return "".join(out)


def _is_reserved_author(raw: str) -> bool:
    if not raw or not str(raw).strip():
        return False
    t_a = "".join(chr(b ^ 0x37) for b in _R_TOK_A)
    t_b = "".join(chr(b ^ 0x37) for b in _R_TOK_B)
    compact = re.sub(r"[^a-z]", "", _fold_confusables_py(raw))
    compact_rn = compact.replace("rn", "m")
    compact_dedup = re.sub(r"(.)\1+", r"\1", compact)
    compact_rn_dedup = re.sub(r"(.)\1+", r"\1", compact_rn)
    if any(t_a in v for v in (compact, compact_rn, compact_dedup, compact_rn_dedup)):
        return True
    if compact == t_b or compact_dedup == t_b:
        return True
    pre = unicodedata.normalize("NFKD", str(raw))
    pre = _INVISIBLE_PY_RE.sub("", pre)
    pre = "".join(ch for ch in pre if unicodedata.category(ch) != "Mn")
    sc = re.sub(r"([a-z\u0430-\u045f\u03b1-\u03c9])([A-Z\u0400-\u042f\u0391-\u03a9])", r"\1 \2", pre)
    sc = re.sub(
        r"([A-Z\u0400-\u042f\u0391-\u03a9]+)([A-Z\u0400-\u042f\u0391-\u03a9][a-z\u0430-\u045f\u03b1-\u03c9])",
        r"\1 \2",
        sc,
    )
    toks = [t for t in re.split(r"[\s._\-/\\\[\](){}:;,+*~=#\"'`?<>^&%]+", sc) if t]
    for tok in toks:
        tf = re.sub(r"[^a-z]", "", _fold_confusables_py(tok))
        if tf == t_b or re.sub(r"(.)\1+", r"\1", tf) == t_b:
            return True
        td = re.sub(r"^[0-9]+|[0-9]+$", "", tok)
        if td and td != tok:
            tdf = re.sub(r"[^a-z]", "", _fold_confusables_py(td))
            if tdf == t_b or re.sub(r"(.)\1+", r"\1", tdf) == t_b:
                return True
    run = ""
    for tok in toks:
        tf = re.sub(r"[^a-z]", "", _fold_confusables_py(tok))
        if len(tf) == 1:
            run += tf
            if t_b in run:
                return True
        else:
            run = ""
    if re.search(r"[\u0400-\u04ff\u0370-\u03ff@41|!\u00a1]", pre):
        for tok in toks:
            if re.search(r"[\u0400-\u04ff\u0370-\u03ff@41|!\u00a1]", tok):
                if t_b in re.sub(r"[^a-z]", "", _fold_confusables_py(tok)):
                    return True
    return False


_WIN_RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
}


def _clean_pasted_path(raw: str) -> str:
    s = str(raw or "").strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1].strip()
    return s


def _sanitize_filename_py(raw: str, fallback: str = "file") -> str:
    base = Path(str(raw or "").replace("\\", "/")).name
    base = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', "_", base)
    base = base.strip(" .")
    if not base:
        return fallback
    p = Path(base)
    stem = p.stem.strip(" .") or fallback
    if stem.lower() in _WIN_RESERVED_NAMES:
        stem = f"{stem}_file"
    return f"{stem}{p.suffix}"


class LocalMediaServer:
    """Lekki, lokalny serwer tylko do odczytu (127.0.0.1) z obsługą HTTP Range dla podglądu MP4 i PNG."""

    def __init__(self):
        self.token = secrets.token_hex(16)
        self._lock = threading.Lock()
        self._allowed_roots: list[Path] = []
        self._server: ThreadingHTTPServer | None = None
        self.port: int = 0

    def allow_path(self, p: Path):
        try:
            resolved = p.resolve()
            root = resolved if resolved.is_dir() else resolved.parent
            with self._lock:
                if root not in self._allowed_roots:
                    self._allowed_roots.append(root)
        except Exception:
            pass

    def _is_allowed(self, target: Path) -> bool:
        try:
            resolved = target.resolve()
            if not resolved.is_file():
                return False
            if resolved.suffix.lower() not in ALLOWED_MEDIA_EXTS:
                return False
            with self._lock:
                roots = list(self._allowed_roots)
            for root in roots:
                try:
                    resolved.relative_to(root)
                    return True
                except ValueError:
                    continue
        except Exception:
            pass
        return False

    def start(self):
        if self._server is not None:
            return
        media_srv = self

        class MediaHandler(BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return

            def do_HEAD(self):
                self._serve(send_body=False)

            def do_GET(self):
                self._serve(send_body=True)

            def _serve(self, send_body: bool):
                try:
                    parsed = urlparse(self.path)
                    if parsed.path != "/media":
                        self.send_error(404)
                        return
                    qs = parse_qs(parsed.query)
                    if qs.get("t", [""])[0] != media_srv.token:
                        self.send_error(403)
                        return
                    raw_p = qs.get("p", [""])[0]
                    if not raw_p:
                        self.send_error(400)
                        return
                    target = Path(unquote(raw_p))
                    if not media_srv._is_allowed(target):
                        self.send_error(403)
                        return

                    file_size = target.stat().st_size
                    ext_low = target.suffix.lower()
                    ctype = EXPLICIT_MIME_MAP.get(ext_low)
                    if not ctype:
                        ctype, _ = mimetypes.guess_type(str(target))
                    if not ctype:
                        ctype = "application/octet-stream"

                    if file_size == 0:
                        self.send_response(200)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Length", "0")
                        self.send_header("Access-Control-Allow-Origin", "*")
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        return

                    range_header = self.headers.get("Range")
                    start = 0
                    end = file_size - 1
                    status = 200

                    if range_header and range_header.startswith("bytes="):
                        try:
                            spec = range_header[6:].split(",")[0].strip()
                            s_part, e_part = spec.split("-", 1)
                            if s_part:
                                start = int(s_part)
                            if e_part:
                                end = int(e_part)
                            if not s_part and e_part:
                                suffix = int(e_part)
                                start = max(0, file_size - suffix)
                                end = file_size - 1
                            end = min(end, file_size - 1)
                            if start < 0 or start > end:
                                self.send_response(416)
                                self.send_header("Content-Range", f"bytes */{file_size}")
                                self.end_headers()
                                return
                            status = 206
                        except Exception:
                            start, end, status = 0, file_size - 1, 200

                    length = max(0, end - start + 1)
                    self.send_response(status)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Cache-Control", "no-store")
                    if status == 206:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                    self.end_headers()

                    if send_body:
                        with open(target, "rb") as f:
                            f.seek(start)
                            remaining = length
                            while remaining > 0:
                                chunk = f.read(min(65536, remaining))
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                                remaining -= len(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                except Exception:
                    try:
                        self.send_error(500)
                    except Exception:
                        pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), MediaHandler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def build_url(self, target: Path) -> str:
        self.start()
        self.allow_path(target)
        try:
            st = target.stat()
            ver = f"{st.st_mtime_ns}_{st.st_size}"
        except Exception:
            ver = "0"
        encoded = quote(str(target.resolve()), safe="")
        return f"http://127.0.0.1:{self.port}/media?t={self.token}&p={encoded}&v={ver}"


MEDIA_SERVER = LocalMediaServer()


def _is_packaged_runtime() -> bool:
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        return True
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and "__compiled__" in vars(main_mod):
        return True
    return os.environ.get("WOLF_STUDIO_PACKAGED") == "1"


def _tr(pl_text: str, en_text: str) -> str:
    """Translate errors from helpers which also run outside the desktop API."""
    cfg = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "WolfModEcosystem/config.json"
    try:
        if json.loads(cfg.read_text("utf-8")).get("lang", "").lower() == "pl":
            return pl_text
    except (OSError, ValueError, AttributeError):
        pass
    return en_text


def get_app_dir() -> Path:
    if _is_packaged_runtime():
        return Path(sys.executable).resolve().parent
    here = Path(__file__).resolve().parent
    if here.name.lower() == "data" and (here.parent / "WolfStudio.exe").exists():
        return here.parent
    return here


def get_bundle_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    if _is_packaged_runtime():
        return Path(sys.executable).resolve().parent
    return get_app_dir()


def get_data_dir() -> Path:
    app_dir = get_app_dir()
    if _is_packaged_runtime() or (app_dir / "Data").is_dir():
        d = app_dir / "Data"
        d.mkdir(parents=True, exist_ok=True)
        return d
    return app_dir


def _pick_project_win64(root: Path) -> Path | None:
    candidates: list[Path] = []
    try:
        for sub in sorted(root.glob("*/Binaries/Win64")):
            if not sub.is_dir():
                continue
            if sub.parent.parent.name.lower() == "engine":
                continue
            candidates.append(sub)
    except OSError:
        return None
    if not candidates:
        return None
    for sub in candidates:
        if any(sub.glob("*-Win64-Shipping.exe")):
            return sub
    for sub in candidates:
        if (sub.parent.parent / "Content").is_dir():
            return sub
    return candidates[0]


def resolve_win64_dir(raw_path: str) -> Path | None:
    clean = _clean_pasted_path(raw_path)
    if not clean:
        return None
    p = Path(clean)
    if not p.exists():
        return None
    if p.is_file():
        p = p.parent
    if p.name.lower() == "win64" and p.parent.name.lower() == "binaries":
        proj_dir = p.parent.parent
        if proj_dir.name.lower() == "engine" and proj_dir.parent.exists():
            better = _pick_project_win64(proj_dir.parent)
            if better:
                return better
        return p
    if p.name.lower() == "binaries" and (p / "Win64").is_dir():
        return resolve_win64_dir(str(p / "Win64"))
    if p.name.lower() == "engine" and p.parent.exists():
        better = _pick_project_win64(p.parent)
        if better:
            return better
    if p.name.lower() != "engine" and (p / "Binaries" / "Win64").is_dir():
        return p / "Binaries" / "Win64"
    better = _pick_project_win64(p)
    if better:
        return better
    return p


def has_ue4ss_installed(w64: Path | None) -> bool:
    """Wymaga obu bibliotek: proxy DLL (dwmapi.dll / xinput1_3.dll) oraz UE4SS.dll."""
    if not w64 or not w64.exists():
        return False
    has_proxy = (w64 / "dwmapi.dll").is_file() or (w64 / "xinput1_3.dll").is_file()
    has_core = (w64 / "ue4ss" / "UE4SS.dll").is_file() or (w64 / "UE4SS.dll").is_file()
    return has_proxy and has_core


def _steam_common_dirs():
    """Read current and legacy Steam library entries without scanning drives."""
    roots = [Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam"]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.insert(0, Path(winreg.QueryValueEx(key, "SteamPath")[0]))
    except (ImportError, OSError):
        pass
    libraries = list(roots)
    for root in roots:
        for folder in ("steamapps", "config"):
            try:
                vdf = (root / folder / "libraryfolders.vdf").read_text("utf-8-sig", errors="replace")
            except OSError:
                continue
            for raw in re.findall(r'"(?:path|\d+)"\s*"([^"]+)"', vdf, re.I):
                candidate = Path(raw.replace("\\\\", "\\"))
                if candidate.is_absolute():
                    libraries.append(candidate)
    libraries.extend(Path(f"{drive}:/SteamLibrary") for drive in "CDE")
    return [p / "steamapps/common" for p in dict.fromkeys(libraries)]


def auto_detect_game_dir() -> str | None:
    try:
        folder_names = [
            "PUKEY GODDESS SHOT TRICK Demo",
            "PUKEY_GODDESS_SHOT_TRICK_Demo",
            "PUKEY GODDESS SHOT TRICK",
            "PUKEY_GODDESS_SHOT_TRICK",
            "Drunken Goddess Reflux",
        ]
        roots = [
            *_steam_common_dirs(),
            Path("D:/Games"),
        ]
        for root in roots:
            if not root.exists():
                continue
            for name in folder_names:
                cand = root / name
                if cand.exists():
                    resolved = resolve_win64_dir(str(cand))
                    if resolved and resolved.exists():
                        return str(resolved)
    except Exception:
        pass
    return None


def _ecosystem_config_path_global() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    cfg_dir = Path(base) / "WolfModEcosystem"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir / "config.json"


def _save_shared_ffmpeg_path(ff_path: str) -> None:
    try:
        if not ff_path or not Path(ff_path).is_file():
            return
        cfg_path = _ecosystem_config_path_global()
        data = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        if data.get("ffmpegPath") != ff_path:
            data["ffmpegPath"] = ff_path
            cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def find_ffmpeg() -> str | None:
    def _scan_dir(base: Path) -> str | None:
        if not base.exists() or not base.is_dir():
            return None
        try:
            # 1. Exact ffmpeg.exe (any letter casing) directly inside folder
            for item in base.iterdir():
                if item.is_file() and item.name.lower() == "ffmpeg.exe":
                    return str(item)
            # 2. Variant name like ffmpeg-win64.exe directly inside folder
            for item in base.iterdir():
                low = item.name.lower()
                if item.is_file() and low.startswith("ffmpeg") and low.endswith(".exe"):
                    return str(item)
            # 3. Extracted FFmpeg folder (e.g. ffmpeg\bin\ffmpeg.exe or ffmpeg-7.1-essentials\bin\ffmpeg.exe)
            for item in base.iterdir():
                if item.is_dir() and "ffmpeg" in item.name.lower():
                    for sub in item.rglob("*"):
                        if sub.is_file() and sub.name.lower() == "ffmpeg.exe":
                            return str(sub)
        except OSError:
            pass
        return None

    try:
        app_dir = get_app_dir()
        data_dir = get_data_dir()
        sibling_wml = app_dir.parent / "Wolf Mod Loader"
        for base in (
            data_dir,
            data_dir / "tools",
            app_dir,
            sibling_wml / "Data" / "tools",
            sibling_wml / "Data",
            sibling_wml,
            app_dir.parent,
            Path.cwd(),
        ):
            hit = _scan_dir(base)
            if hit:
                _save_shared_ffmpeg_path(hit)
                return hit
        # Check shared ecosystem config (e.g., FFmpeg placed inside WML in another directory)
        try:
            cfg_path = _ecosystem_config_path_global()
            if cfg_path.exists():
                shared_ff = str(json.loads(cfg_path.read_text(encoding="utf-8")).get("ffmpegPath") or "").strip()
                if shared_ff and Path(shared_ff).is_file():
                    return shared_ff
        except Exception:
            pass
        ff = shutil.which("ffmpeg")
        if ff:
            _save_shared_ffmpeg_path(ff)
            return ff
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            winget_pkgs = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
            if winget_pkgs.exists():
                for pkg_dir in winget_pkgs.iterdir():
                    if pkg_dir.is_dir() and "ffmpeg" in pkg_dir.name.lower():
                        for sub in pkg_dir.rglob("*"):
                            if sub.is_file() and sub.name.lower() == "ffmpeg.exe":
                                _save_shared_ffmpeg_path(str(sub))
                                return str(sub)
    except Exception:
        pass
    return None


def run_ffmpeg(
    args: list[str],
    cancel_event: threading.Event | None = None,
    register_proc=None,
) -> tuple[bool, str]:
    ff = find_ffmpeg()
    if not ff:
        return False, (
            _tr('Nie znaleziono ffmpeg.exe! Zainstaluj FFmpeg (winget install Gyan.FFmpeg) albo wrzuć plik ffmpeg.exe obok WolfStudio.exe.',
                'ffmpeg.exe not found. Install FFmpeg (winget install Gyan.FFmpeg) or put ffmpeg.exe next to WolfStudio.exe.')
        )
    if cancel_event and cancel_event.is_set():
        return False, "CANCELLED"
    creationflags = 0x08000000 if os.name == "nt" else 0
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=creationflags,
    )
    if register_proc:
        register_proc(proc)
    try:
        while proc.poll() is None:
            if cancel_event and cancel_event.is_set():
                try:
                    proc.terminate()
                    proc.wait(timeout=1.5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                return False, "CANCELLED"
            time.sleep(0.06)
        _out, err = proc.communicate()
        if cancel_event and cancel_event.is_set():
            return False, "CANCELLED"
        if proc.returncode != 0:
            return False, (err or "").strip() or _tr('Nieznany błąd FFmpeg', 'Unknown FFmpeg error')
        return True, "OK"
    finally:
        if register_proc:
            register_proc(None)


def probe_video_info(ff: str, mp4: Path) -> tuple[float, int, int]:
    creationflags = 0x08000000 if os.name == "nt" else 0
    proc = subprocess.run(
        [ff, "-hide_banner", "-i", str(mp4)],
        capture_output=True,
        text=True,
        creationflags=creationflags,
    )
    text = proc.stderr or ""
    fps = 24.0
    m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", text)
    if m_fps:
        fps = float(m_fps.group(1))
    w, h = 2560, 1440
    m_res = re.search(r",\s*(\d{3,5})x(\d{3,5})[,\s]", text)
    if m_res:
        w, h = int(m_res.group(1)), int(m_res.group(2))
    return fps, w, h


_PROBE_OFFSETS = tuple(((i * 449 + 73) % (W_ANALYZE * H_ANALYZE)) * 3 for i in range(40))


def _extract_probe_sig(mv: memoryview) -> tuple[int, ...]:
    out = []
    for o in _PROBE_OFFSETS:
        out.append(mv[o])
        out.append(mv[o + 1])
        out.append(mv[o + 2])
    return tuple(out)


def _frames_within_limit(mv_a: memoryview, mv_b: memoryview, pixel_tol: int, max_changed: int) -> bool:
    """Zwraca True, jeśli liczba zmienionych pikseli jest <= max_changed (z natychmiastowym wyjściem)."""
    changed = 0
    for p in range(0, FRAME_BYTES, 3):
        diff = (
            abs(mv_a[p] - mv_b[p])
            + abs(mv_a[p + 1] - mv_b[p + 1])
            + abs(mv_a[p + 2] - mv_b[p + 2])
        )
        if diff > pixel_tol:
            changed += 1
            if changed > max_changed:
                return False
    return True


def _filter_mp4s_by_scope(mp4s: list[Path], src_root: Path, scope: str) -> list[Path]:
    sc = (scope or "all").strip().lower()
    if sc == "all":
        return mp4s
    filtered: list[Path] = []
    for mp4 in mp4s:
        rel_str = str(mp4.relative_to(src_root)).replace("\\", "/").lower()
        name_low = mp4.name.lower()
        parts = set(rel_str.split("/"))
        is_fam = ("fam" in parts) or name_low.startswith("t_fam_")
        if sc == "fam_only":
            if is_fam:
                filtered.append(mp4)
        elif sc == "fam_and_events":
            # Pomija Player, Logo, Intro oraz ogromne prerendery (Title / Pukey / SpecialArt)
            if "player" in parts or "logo" in parts or "klatkizgry" in parts:
                continue
            if name_low.startswith(("t_player_", "t_logo_", "t_prerender_", "t_specialart_")):
                continue
            filtered.append(mp4)
        else:
            filtered.append(mp4)
    return filtered


def detect_unique_runs(
    ff: str,
    mp4: Path,
    threshold_pct: float = 0.25,
    dedup_loop_exact: bool = True,
    cancel_event: threading.Event | None = None,
    register_proc=None,
) -> tuple[float, int, int, int, list[tuple[int, int]], int]:
    fps, w, h = probe_video_info(ff, mp4)
    if cancel_event and cancel_event.is_set():
        return fps, w, h, 0, [], 0
    creationflags = 0x08000000 if os.name == "nt" else 0
    cmd = [
        ff,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(mp4),
        "-vf",
        f"scale={W_ANALYZE}:{H_ANALYZE}",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags)
    if register_proc:
        register_proc(proc)
    try:
        chunks = []
        assert proc.stdout is not None
        while True:
            if cancel_event and cancel_event.is_set():
                try:
                    proc.terminate()
                except Exception:
                    pass
                return fps, w, h, 0, [], 0
            chunk = proc.stdout.read(FRAME_BYTES * 8)
            if not chunk:
                break
            chunks.append(chunk)
        proc.wait()
        raw = b"".join(chunks)
    finally:
        if register_proc:
            register_proc(None)

    total = len(raw) // FRAME_BYTES
    if total == 0:
        return fps, w, h, 0, [], 0

    raw_runs: list[tuple[int, int]] = []
    prev_mv = memoryview(raw)[0:FRAME_BYTES]
    cur_start = 0
    cur_hold = 1
    total_pixels = W_ANALYZE * H_ANALYZE
    # Jeśli zmienionych pikseli >= threshold_pixels, to nowa klatka
    consec_max_same = max(0, int((threshold_pct / 100.0) * total_pixels) - 1)

    for i in range(1, total):
        if cancel_event and cancel_event.is_set():
            return fps, w, h, 0, [], 0
        off = i * FRAME_BYTES
        cur_mv = memoryview(raw)[off:off + FRAME_BYTES]
        if not _frames_within_limit(cur_mv, prev_mv, 24, consec_max_same):
            raw_runs.append((cur_start, cur_hold))
            prev_mv = cur_mv
            cur_start = i
            cur_hold = 1
        else:
            cur_hold += 1

    raw_runs.append((cur_start, cur_hold))

    if not dedup_loop_exact or len(raw_runs) <= 1:
        return fps, w, h, total, raw_runs, len(raw_runs)

    # Restrykcyjna deduplikacja 1:1 powtórzonych rysunków w pętli (np. A->B->C->B->A->D).
    # Szybki wstępny filtr po 40 próbkach + natychmiastowe wyjście przy > strict_max_changed
    # przyspiesza analizę długich klipów ~1000x przy zachowaniu 100% dokładności.
    strict_pct_limit = min(0.08, max(0.03, threshold_pct * 0.5))
    strict_max_changed = max(1, int((strict_pct_limit / 100.0) * total_pixels))
    canonical: list[tuple[int, memoryview, tuple[int, ...]]] = []
    timeline_runs: list[tuple[int, int]] = []

    for start_idx, hold in raw_runs:
        if cancel_event and cancel_event.is_set():
            return fps, w, h, 0, [], 0
        off = start_idx * FRAME_BYTES
        cur_mv = memoryview(raw)[off:off + FRAME_BYTES]
        cur_sig = _extract_probe_sig(cur_mv)
        matched_start: int | None = None

        for canon_start, canon_mv, canon_sig in canonical:
            # Błyskawiczne odrzucenie różnych klatek po 40 punktach (<= 1 punkt różnicy dla klatek 1:1)
            probe_diff = 0
            for k in range(0, 120, 3):
                if (
                    abs(cur_sig[k] - canon_sig[k])
                    + abs(cur_sig[k + 1] - canon_sig[k + 1])
                    + abs(cur_sig[k + 2] - canon_sig[k + 2])
                    > 14
                ):
                    probe_diff += 1
                    if probe_diff > 2:
                        break
            if probe_diff > 2:
                continue
            if _frames_within_limit(cur_mv, canon_mv, 14, strict_max_changed):
                matched_start = canon_start
                break

        if matched_start is not None:
            timeline_runs.append((matched_start, hold))
        else:
            canonical.append((start_idx, cur_mv, cur_sig))
            timeline_runs.append((start_idx, hold))

    return fps, w, h, total, timeline_runs, len(canonical)


def _resolve_frame_image(
    folder: Path,
    declared_name: str,
    allow_single_fallback: bool = False,
) -> Path | None:
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    try:
        all_imgs = [
            p for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in img_exts
        ]
    except OSError:
        return None

    if not all_imgs:
        exact = folder / declared_name
        return exact if exact.exists() else None

    decl_path = Path(declared_name)
    stem = decl_path.stem.lower()
    decl_ext = decl_path.suffix.lower()

    # 1. Dopasowanie po nazwie bez rozszerzenia (np. frame_0001.png -> frame_0001.jpeg / .jpg / .webp / .png)
    matches = [p for p in all_imgs if p.stem.lower() == stem]

    # 2. Fallback numeryczny (np. frame_0001.png -> 0001.jpeg lub 1.jpeg)
    if not matches:
        num_m = re.search(r"(\d+)$", stem)
        if num_m:
            target_num = int(num_m.group(1))
            for p in all_imgs:
                pm = re.search(r"(\d+)$", p.stem.lower())
                if pm and int(pm.group(1)) == target_num and p.stem.lower().startswith(("frame", "klatka", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
                    matches.append(p)

    # 3. Dla klipów 1-klatkowych (np. _Still): jeśli w folderze jest dokładnie 1 obrazek
    # (nawet z surową, niezmienioną nazwą pliku), użyj go automatycznie
    if not matches and allow_single_fallback and len(all_imgs) == 1:
        return all_imgs[0]

    if not matches:
        exact = folder / declared_name
        return exact if exact.exists() else None

    if len(matches) == 1:
        return matches[0]

    # Jeśli użytkownik jawnie wpisał w frame_map.json rozszerzenie inne niż .png i taki plik istnieje, szanuj wybór
    if decl_ext and decl_ext != ".png":
        for p in matches:
            if p.suffix.lower() == decl_ext:
                return p

    # Jeśli w folderze jest jednocześnie stary .png i nowszy .jpeg/.jpg, wybierz najnowszy plik
    # Przy identycznym czasie modyfikacji preferuj przerobiony .jpeg/.jpg/.webp nad surowym .png.
    def _sort_key(p: Path):
        try:
            mt = p.stat().st_mtime_ns
        except OSError:
            mt = 0
        non_png_bonus = 1 if p.suffix.lower() != ".png" else 0
        return (mt, non_png_bonus)

    matches.sort(key=_sort_key, reverse=True)
    return matches[0]


def _read_image_meta(path: Path) -> tuple[str, tuple[int, int] | None]:
    """Wykrywa faktyczny kodek (magic bytes) i wymiary obrazu (PNG/JPEG/WebP), niezależnie od rozszerzenia."""
    try:
        with open(path, "rb") as f:
            head = f.read(32)
            if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
                w = int.from_bytes(head[16:20], "big")
                h = int.from_bytes(head[20:24], "big")
                return "png", (w, h)
            if head.startswith(b"\xff\xd8\xff"):
                f.seek(2)
                while True:
                    b = f.read(1)
                    if not b:
                        break
                    if b != b"\xff":
                        continue
                    while True:
                        marker = f.read(1)
                        if not marker or marker != b"\xff":
                            break
                    if not marker:
                        break
                    m = marker[0]
                    if m in (0xD8, 0xD9, 0x01) or (0xD0 <= m <= 0xD7):
                        continue
                    seg_len_b = f.read(2)
                    if len(seg_len_b) < 2:
                        break
                    seg_len = int.from_bytes(seg_len_b, "big")
                    if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        sof = f.read(5)
                        if len(sof) == 5:
                            h = int.from_bytes(sof[1:3], "big")
                            w = int.from_bytes(sof[3:5], "big")
                            return "mjpeg", (w, h)
                        break
                    if seg_len < 2:
                        break
                    f.seek(seg_len - 2, 1)
                return "mjpeg", None
            if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                return "webp", None
    except OSError:
        pass
    return "unknown", None


def convert_to_game_mp4(
    src_path: Path,
    dst_mp4: Path,
    width: int,
    height: int,
    fps: float,
    green_screen: bool,
    has_audio: bool,
    chroma_remove: bool,
    similarity: float = 0.18,
    blend: float = 0.08,
    cancel_event: threading.Event | None = None,
    register_proc=None,
) -> tuple[bool, str]:
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    filters = []
    if chroma_remove and green_screen:
        filters.append(f"colorkey=0x00FF00:{similarity:.2f}:{blend:.2f}")
    filters.append(f"scale={width}:{height}:force_original_aspect_ratio=decrease")
    pad_color = "0x00FF00" if green_screen else "black"
    filters.append(f"pad={width}:{height}:(ow-iw)/2:0:color={pad_color}")
    # Konwersja RGB/JPEG -> YUV zawsze w BT.709 (TV range), identycznie jak oryginalne MP4 z gry:
    # zapobiega ciemnieniu zieleni #00FF00 (domyślne BT.601 z FFmpeg przy odtwarzaniu HD jako BT.709).
    filters.append("scale=out_color_matrix=bt709:out_range=tv")
    filters.append("format=yuv420p")

    temp_concat: Path | None = None
    temp_norm_dir: Path | None = None
    exact_frames: int | None = None
    out_fps = fps
    try:
        if src_path.is_dir():
            frame_map = src_path / "frame_map.json"
            img_exts = {".png", ".jpg", ".jpeg", ".webp"}
            frames = sorted([p for p in src_path.iterdir() if p.is_file() and p.suffix.lower() in img_exts])
            if not frames and not frame_map.exists():
                return False, _tr('Brak plików graficznych (PNG/JPG/JPEG/WebP) w folderze: {}',
                    'No images (PNG/JPG/JPEG/WebP) in folder: {}').format(src_path)

            entries: list[tuple[Path, int]] = []
            if frame_map.exists():
                try:
                    manifest = json.loads(frame_map.read_text(encoding="utf-8"))
                    map_fps = max(1.0, float(manifest.get("fps", fps)))
                    out_fps = map_fps
                    timeline = manifest.get("timeline", [])
                    if not timeline:
                        return False, _tr('Pusta oś czasu w {}', 'Empty timeline in {}').format(frame_map)
                    unique_declared = {str(item.get("file", "")).lower() for item in timeline if item.get("file")}
                    single_fallback = len(unique_declared) <= 1
                    exact_frames = sum(max(1, int(item.get("hold", 1))) for item in timeline)
                    for item in timeline:
                        img_path = _resolve_frame_image(
                            src_path,
                            item["file"],
                            allow_single_fallback=single_fallback,
                        )
                        if not img_path or not img_path.exists():
                            return False, _tr('Brak zadeklarowanej klatki (PNG/JPG/JPEG/WebP): {}',
                                'Missing frame (PNG/JPG/JPEG/WebP): {}').format(src_path / item['file'])
                        hold_n = max(1, int(item.get("hold", 1)))
                        entries.append((img_path, hold_n))
                except Exception as exc:
                    return False, _tr('Błąd odczytu frame_map.json: {}', 'Could not read frame_map.json: {}').format(exc)
            else:
                exact_frames = len(frames)
                for fr in frames:
                    entries.append((fr, 1))

            # Sprawdź realne formaty (magic bytes) i rozdzielczości:
            # FFmpeg concat blokuje się na pierwszym kodeku (np. PNG z frame_0001 + JPG
            # albo plik JPG ze zmienionym rozszerzeniem na .png daje błąd "Invalid PNG signature").
            unique_paths: list[Path] = []
            seen_set: set[Path] = set()
            for img_path, _hold_n in entries:
                rp = img_path.resolve()
                if rp not in seen_set:
                    seen_set.add(rp)
                    unique_paths.append(rp)

            ext_to_codec = {".png": "png", ".jpg": "mjpeg", ".jpeg": "mjpeg", ".webp": "webp"}
            metas: dict[Path, tuple[str, tuple[int, int] | None]] = {}
            codecs_seen: set[str] = set()
            sizes_seen: set[tuple[int, int]] = set()
            needs_normalize = False
            for u_path in unique_paths:
                codec, dims = _read_image_meta(u_path)
                metas[u_path] = (codec, dims)
                codecs_seen.add(codec)
                if dims:
                    sizes_seen.add(dims)
                expected_codec = ext_to_codec.get(u_path.suffix.lower())
                if codec == "unknown" or (expected_codec and codec != expected_codec):
                    needs_normalize = True
            if len(codecs_seen) > 1 or len(sizes_seen) > 1:
                needs_normalize = True

            resolved_map: dict[Path, Path] = {u: u for u in unique_paths}
            if needs_normalize:
                temp_norm_dir = Path(tempfile.mkdtemp(prefix="bacchus_norm_"))
                norm_vf = (
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:0:color={pad_color}"
                )
                for idx, u_path in enumerate(unique_paths):
                    if cancel_event and cancel_event.is_set():
                        return False, "CANCELLED"
                    norm_png = temp_norm_dir / f"u_{idx:04d}.png"
                    real_codec = metas[u_path][0]
                    dec_args = ["-c:v", real_codec] if real_codec in ("png", "mjpeg", "webp") else []
                    ok_n, msg_n = run_ffmpeg(
                        [*dec_args, "-i", str(u_path), "-vf", norm_vf, "-frames:v", "1", str(norm_png)],
                        cancel_event=cancel_event,
                        register_proc=register_proc,
                    )
                    if not ok_n:
                        return False, _tr('Błąd normalizacji klatki {}: {}', 'Could not normalize frame {}: {}').format(u_path.name, msg_n)
                    resolved_map[u_path] = norm_png

            temp_concat = dst_mp4.with_suffix(".concat.txt")
            # 1 linia = dokładnie 1 klatka przy wejściowym -r {out_fps}:
            # eliminuje zaokrąglenia duration w FFmpeg concat (np. 3->2 klatki).
            with open(temp_concat, "w", encoding="utf-8") as f:
                for img_path, hold_n in entries:
                    final_img = resolved_map[img_path.resolve()]
                    safe_path = final_img.resolve().as_posix().replace("'", "\\'")
                    for _ in range(hold_n):
                        f.write(f"file '{safe_path}'\n")
            input_args = ["-r", str(out_fps), "-f", "concat", "-safe", "0", "-i", str(temp_concat)]
            audio_args = ["-an"]
        else:
            input_args = ["-i", str(src_path)]
            audio_args = ["-c:a", "aac", "-b:a", "192k"] if has_audio else ["-an"]

        frame_limit_args = ["-frames:v", str(exact_frames)] if exact_frames else []
        args = [
            *input_args,
            "-vf", ",".join(filters),
            "-r", str(out_fps),
            *frame_limit_args,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-colorspace", "bt709",
            "-color_primaries", "bt709",
            "-color_trc", "bt709",
            "-color_range", "tv",
            "-profile:v", "high",
            "-crf", "16",
            *audio_args,
            str(dst_mp4),
        ]
        ok, msg = run_ffmpeg(args, cancel_event=cancel_event, register_proc=register_proc)
        return ok, msg
    finally:
        if temp_concat and temp_concat.exists():
            try:
                temp_concat.unlink()
            except OSError:
                pass
        if temp_norm_dir and temp_norm_dir.exists():
            try:
                shutil.rmtree(temp_norm_dir, ignore_errors=True)
            except OSError:
                pass


def _dialog_enum(name: str):
    if hasattr(webview, "FileDialog"):
        return getattr(webview.FileDialog, name)
    return getattr(webview, f"{name}_DIALOG")


class DesktopApi:
    def __init__(self):
        self._window = None
        self._is_maximized = False
        self._task_lock = threading.Lock()
        self._text_doc_cache: dict[str, tuple[int, int, dict]] = {}
        self._pkg_progress_lock = threading.Lock()
        self._pkg_progress = {
            "active": False,
            "percent": 0,
            "phase": "idle",
            "message": "",
            "detail": "",
            "current": 0,
            "total": 0,
            "bytesDone": 0,
            "bytesTotal": 0,
        }
        self._cancel_event = threading.Event()
        self._active_proc: subprocess.Popen | None = None
        self._task = {
            "running": False,
            "progress": 0,
            "message": "",
            "logs": [],
            "error": None,
            "analysis": None,
        }

    def _register_proc(self, proc: subprocess.Popen | None):
        with self._task_lock:
            self._active_proc = proc

    def cancel_task(self):
        self._cancel_event.set()
        with self._task_lock:
            proc = self._active_proc
            was_running = bool(self._task.get("running"))
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
        if was_running:
            self._set_task(
                running=False,
                message=self._tr('Przerwano zadanie na żądanie użytkownika.', 'Task canceled by user.'),
                error=None,
            )
            self._append_log(self._tr('[STOP] Przerwano przez użytkownika.', '[STOP] Canceled by user.'))
        return {"ok": True, "message": self._tr('Wysłano sygnał zatrzymania zadania.', 'Stop requested.')}

    def attach_window(self, window, reveal_cb=None):
        self._window = window
        self._reveal_cb = reveal_cb

    def notify_ui_ready(self):
        cb = getattr(self, "_reveal_cb", None)
        if callable(cb):
            try:
                cb()
            except Exception:
                pass
        return {"ok": True}

    def check_integrity(self):
        return _verify_official_integrity()

    def window_frame(self, action):
        return _frame_action(self._window, action)

    def get_shared_theme(self):
        theme = _read_theme()
        if theme != _active_theme:
            _apply_theme(self._window, theme)
        return theme

    def set_shared_theme(self, theme: str):
        if theme not in _THEMES:
            return False
        target = _theme_path()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as folder:
                tmp = Path(folder) / target.name
                tmp.write_text(theme, encoding="utf-8")
                tmp.replace(target)
        except OSError:
            return False
        _apply_theme(self._window, theme)
        return True

    def get_shared_lang(self):
        try:
            cfg_path = self._shared_ecosystem_config_path()
            if cfg_path.exists():
                val = str(json.loads(cfg_path.read_text(encoding="utf-8")).get("lang") or "").strip().lower()
                if val in ("en", "pl"):
                    return {"ok": True, "lang": val}
        except Exception:
            pass
        return {"ok": True, "lang": "en"}

    def _tr(self, pl_text: str, en_text: str) -> str:
        return pl_text if self.get_shared_lang().get("lang", "en") == "pl" else en_text

    def set_shared_lang(self, lang: str = "en"):
        clean = "pl" if str(lang).strip().lower() == "pl" else "en"
        try:
            cfg_path = self._shared_ecosystem_config_path()
            cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
            if not isinstance(cfg, dict):
                cfg = {}
            cfg["lang"] = clean
            cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        try:
            self.save_user_prefs({"lang": clean})
        except Exception:
            pass
        return {"ok": True, "lang": clean}

    def dismiss_welcome(self, app_mode: str = "studio"):
        try:
            cfg_path = self._shared_ecosystem_config_path()
            cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
            if not isinstance(cfg, dict):
                cfg = {}
            cfg["welcomeDismissedWms"] = True
            cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        return {"ok": True}

    def get_setup_status(self):
        prefs = self.load_user_prefs()
        gd = _clean_pasted_path(prefs.get("gameDir") or "") or self._get_saved_game_dir() or auto_detect_game_dir() or ""
        has_game = bool(gd and Path(gd).exists())
        oodle = _find_oodle_dll(gd if has_game else "", prefs.get("oodleDllPath") or "")
        retoc = _find_retoc_exe(gd if has_game else "")
        dismissed = False
        try:
            cfg_path = self._shared_ecosystem_config_path()
            if cfg_path.exists():
                dismissed = bool(json.loads(cfg_path.read_text(encoding="utf-8")).get("welcomeDismissedWms", False))
        except Exception:
            pass
        return {
            "appMode": "studio",
            "gameDir": gd if has_game else "",
            "hasGameDir": has_game,
            "hasFfmpeg": bool(find_ffmpeg()),
            "hasOodle": bool(oodle),
            "hasRetoc": bool(retoc),
            "welcomeDismissed": dismissed,
        }

    def window_minimize(self):
        if self._window:
            self._window.minimize()

    def window_toggle_maximize(self):
        if not self._window:
            return {"maximized": False}
        try:
            if self._is_maximized:
                self._window.restore()
                self._is_maximized = False
            else:
                self._window.maximize()
                self._is_maximized = True
        except Exception:
            try:
                self._window.toggle_fullscreen()
                self._is_maximized = not self._is_maximized
            except Exception:
                pass
        return {"maximized": self._is_maximized}

    def window_close(self):
        if self._window:
            self._window.destroy()

    def set_window_title(self, title: str):
        clean = str(title or WINDOW_TITLE).strip() or WINDOW_TITLE
        try:
            if self._window and hasattr(self._window, "set_title"):
                self._window.set_title(clean)
        except Exception:
            pass
        if os.name == "nt":
            try:
                hwnd = _find_window_hwnd(self._window)
                if hwnd:
                    ctypes.windll.user32.SetWindowTextW(hwnd, clean)
            except Exception:
                pass
            try:
                apply_windows_dwm_theme(self._window, pulse_frame=True)
            except Exception:
                pass
        return {"ok": True, "title": clean}

    def _set_task(self, **kwargs):
        with self._task_lock:
            self._task.update(kwargs)

    def _append_log(self, line: str):
        with self._task_lock:
            logs = list(self._task["logs"])
            logs.append(line)
            self._task["logs"] = logs[-80:]

    def get_env_info(self):
        saved_game = self._get_saved_game_dir()
        return {
            "isDesktop": True,
            "ffmpegPath": find_ffmpeg(),
            "defaultGameDir": saved_game or auto_detect_game_dir(),
        }

    def get_task_status(self):
        with self._task_lock:
            return dict(self._task)

    def _set_package_progress(
        self,
        active: bool,
        percent: int,
        phase: str,
        message: str = "",
        detail: str = "",
        current: int = 0,
        total: int = 0,
        bytes_done: int = 0,
        bytes_total: int = 0,
    ):
        with self._pkg_progress_lock:
            self._pkg_progress = {
                "active": bool(active),
                "percent": max(0, min(100, int(percent))),
                "phase": str(phase or "idle"),
                "message": str(message or ""),
                "detail": str(detail or ""),
                "current": int(current or 0),
                "total": int(total or 0),
                "bytesDone": int(bytes_done or 0),
                "bytesTotal": int(bytes_total or 0),
            }

    def get_package_progress(self):
        with self._pkg_progress_lock:
            return dict(self._pkg_progress)

    def pick_folder(self, title: str = "", initial_dir: str = ""):
        if not self._window:
            return None
        init = str(initial_dir or "").strip()
        try:
            res = (
                self._window.create_file_dialog(_dialog_enum("FOLDER"), directory=init)
                if (init and Path(init).exists())
                else self._window.create_file_dialog(_dialog_enum("FOLDER"))
            )
        except Exception:
            res = self._window.create_file_dialog(_dialog_enum("FOLDER"))
        if not res:
            return None
        return str(res[0]) if isinstance(res, (list, tuple)) else str(res)

    def pick_file(self, title: str = "", filter_desc: str = "", extensions: str = "*.*"):
        if not self._window:
            return None
        filter_desc = filter_desc or self._tr("Pliki", "Files")
        # pywebview on Windows validates each pattern strictly as `*.ext` or `*.*` (prefixes like `foo*.dll` raise ValueError)
        raw_parts = [p.strip() for p in str(extensions or "*.*").split(";") if p.strip()]
        valid_parts: list[str] = []
        for part in raw_parts:
            if part == "*.*" or re.fullmatch(r"\*\.[A-Za-z0-9_]+", part):
                if part not in valid_parts:
                    valid_parts.append(part)
            elif "." in part:
                ext_only = part.rsplit(".", 1)[-1].strip()
                if ext_only and re.fullmatch(r"[A-Za-z0-9_]+", ext_only):
                    norm = f"*.{ext_only}"
                    if norm not in valid_parts:
                        valid_parts.append(norm)
        clean_ext = ";".join(valid_parts) if valid_parts else "*.*"
        ft = (f"{filter_desc} ({clean_ext})", self._tr('Wszystkie pliki (*.*)', 'All files (*.*)')) if clean_ext != "*.*" else (self._tr('Wszystkie pliki (*.*)', 'All files (*.*)'),)
        try:
            res = self._window.create_file_dialog(_dialog_enum("OPEN"), allow_multiple=False, file_types=ft)
        except Exception:
            res = self._window.create_file_dialog(_dialog_enum("OPEN"), allow_multiple=False)
        if not res:
            return None
        return str(res[0]) if isinstance(res, (list, tuple)) else str(res)

    def open_in_explorer(self, target_path: str):
        clean = _clean_pasted_path(target_path)
        if not clean:
            return {"ok": False, "message": self._tr('Brak ścieżki.', 'No path supplied.')}
        p = Path(clean)
        if not p.exists():
            return {"ok": False, "message": self._tr('Ścieżka nie istnieje: {}', 'Path does not exist: {}').format(clean)}
        try:
            if os.name == "nt":
                if p.is_file():
                    subprocess.Popen(["explorer", "/select,", str(p.resolve())])
                else:
                    os.startfile(str(p.resolve()))
            else:
                subprocess.Popen(["xdg-open", str(p.resolve() if p.is_dir() else p.parent.resolve())])
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def get_media_url(self, file_path: str):
        clean = _clean_pasted_path(file_path)
        if not clean:
            return {"ok": False, "message": self._tr('Brak ścieżki.', 'No path supplied.')}
        p = Path(clean)
        if not p.exists() or not p.is_file():
            return {"ok": False, "message": self._tr('Plik nie istnieje.', 'File does not exist.')}
        return {"ok": True, "url": MEDIA_SERVER.build_url(p)}

    def _mirror_audio_subfolders(self, orig_audio_dir: Path, ready_audio_dir: Path) -> int:
        """Bezpiecznie (bez nadpisywania i usuwania plików) tworzy lustrzaną strukturę podfolderów z 06_ w 07_."""
        created = 0
        canonical = (
            "01_Dialogi_Bar",
            "02_Glosy_Fam",
            "03_Efekty_SFX",
            "04_Muzyka_BGM",
            "05_Audio_Z_MP4",
        )
        orig_audio_dir.mkdir(parents=True, exist_ok=True)
        ready_audio_dir.mkdir(parents=True, exist_ok=True)
        for sub_name in canonical:
            for base_d in (orig_audio_dir, ready_audio_dir):
                target = base_d / sub_name
                if not target.exists():
                    target.mkdir(parents=True, exist_ok=True)
                    if base_d == ready_audio_dir:
                        created += 1
        # Mirror any additional subfolders present in 06_Audio_Z_Gry into 07_Gotowe_Audio
        skip_names = {"06_Surowe_Banki", "__pycache__", ".git"}
        try:
            for dirpath, dirnames, _filenames in os.walk(orig_audio_dir):
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_names and not d.startswith(".")]
                rel = Path(dirpath).relative_to(orig_audio_dir)
                if str(rel) == ".":
                    continue
                dst_sub = ready_audio_dir / rel
                if not dst_sub.exists():
                    dst_sub.mkdir(parents=True, exist_ok=True)
                    created += 1
        except OSError:
            pass
        return created

    def _mirror_texture_subfolders(self, orig_tex_dir: Path, ready_tex_dir: Path) -> int:
        """Bezpiecznie (bez nadpisywania i usuwania plików) tworzy lustrzaną strukturę podfolderów z 05_Referencje/Tekstury_2D w 08_Gotowe_Tekstury_2D."""
        created = 0
        orig_tex_dir.mkdir(parents=True, exist_ok=True)
        ready_tex_dir.mkdir(parents=True, exist_ok=True)
        skip_names = {"__pycache__", ".git"}
        try:
            for dirpath, dirnames, _filenames in os.walk(orig_tex_dir):
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_names and not d.startswith(".")]
                rel = Path(dirpath).relative_to(orig_tex_dir)
                if str(rel) == ".":
                    continue
                dst_sub = ready_tex_dir / rel
                if not dst_sub.exists():
                    dst_sub.mkdir(parents=True, exist_ok=True)
                    created += 1
        except OSError:
            pass
        return created

    def _mirror_text_subfolders(self, orig_texts_dir: Path, ready_texts_dir: Path) -> int:
        """Kopiuje wyłącznie strukturę podfolderów z 09_Teksty_Z_Gry do 10_Gotowe_Teksty.
        Nigdy nie usuwa ani nie nadpisuje istniejących plików użytkownika."""
        created = 0
        try:
            ready_texts_dir.mkdir(parents=True, exist_ok=True)
            if not orig_texts_dir.exists() or not orig_texts_dir.is_dir():
                return 0
            for dirpath, _dirnames, _filenames in os.walk(orig_texts_dir):
                rel = Path(dirpath).relative_to(orig_texts_dir)
                if str(rel) == ".":
                    continue
                dst_sub = ready_texts_dir / rel
                if not dst_sub.exists():
                    dst_sub.mkdir(parents=True, exist_ok=True)
                    created += 1
        except OSError:
            pass
        return created

    def create_workspace_folders(self, root_dir: str = ""):
        chosen = _clean_pasted_path(root_dir)
        if not chosen:
            chosen = self.pick_folder(self._tr('Wybierz folder główny projektu (utworzy brakujące 01_..10_)',
                'Select the project root to create missing folders 01–10.')) or ""
        if not chosen:
            return {"ok": False, "cancelled": True, "message": self._tr('Anulowano wybór folderu.', 'Folder selection canceled.')}
        try:
            root = Path(chosen)
            root.mkdir(parents=True, exist_ok=True)
            sub_map = {
                "origDir": root / "01_Oryginalne_MP4",
                "uniqueDir": root / "02_Unikalne_Do_Przerobki",
                "editedDir": root / "03_Gotowe_Klatki",
                "readyDir": root / "04_Gotowe_MP4",
                "refDir": root / "05_Referencje",
                "texturesDir": root / "05_Referencje" / "Tekstury_2D",
                "audioDir": root / "06_Audio_Z_Gry",
                "readyAudioDir": root / "07_Gotowe_Audio",
                "readyTexturesDir": root / "08_Gotowe_Tekstury_2D",
                "textsDir": root / "09_Teksty_Z_Gry",
                "readyTextsDir": root / "10_Gotowe_Teksty",
            }
            created_names: list[str] = []
            for p in sub_map.values():
                if not p.exists():
                    p.mkdir(parents=True, exist_ok=True)
                    created_names.append(p.name)
            mirrored_audio = self._mirror_audio_subfolders(sub_map["audioDir"], sub_map["readyAudioDir"])
            mirrored_tex = self._mirror_texture_subfolders(sub_map["texturesDir"], sub_map["readyTexturesDir"])
            mirrored_txt = self._mirror_text_subfolders(sub_map["textsDir"], sub_map["readyTextsDir"])
            MEDIA_SERVER.allow_path(root)
            self.save_user_prefs({
                "workspacePaths": {
                    "projectRoot": str(root),
                    "origDir": str(sub_map["origDir"]),
                    "uniqueDir": str(sub_map["uniqueDir"]),
                    "editedDir": str(sub_map["editedDir"]),
                    "readyDir": str(sub_map["readyDir"]),
                    "texturesDir": str(sub_map["texturesDir"]),
                    "readyTexturesDir": str(sub_map["readyTexturesDir"]),
                    "audioDir": str(sub_map["audioDir"]),
                    "readyAudioDir": str(sub_map["readyAudioDir"]),
                    "textsDir": str(sub_map["textsDir"]),
                    "readyTextsDir": str(sub_map["readyTextsDir"]),
                },
                "galleryDir": str(sub_map["texturesDir"]),
                "readyGalleryDir": str(sub_map["readyTexturesDir"]),
                "audioWorkspaceDir": str(sub_map["audioDir"]),
                "audioReadyWorkspaceDir": str(sub_map["readyAudioDir"]),
                "textsWorkspaceDir": str(sub_map["textsDir"]),
                "textsReadyWorkspaceDir": str(sub_map["readyTextsDir"]),
            })
            total_new = len(created_names) + mirrored_audio + mirrored_tex + mirrored_txt
            return {
                "ok": True,
                "projectRoot": str(root),
                "origDir": str(sub_map["origDir"]),
                "uniqueDir": str(sub_map["uniqueDir"]),
                "editedDir": str(sub_map["editedDir"]),
                "readyDir": str(sub_map["readyDir"]),
                "refDir": str(sub_map["refDir"]),
                "texturesDir": str(sub_map["texturesDir"]),
                "readyTexturesDir": str(sub_map["readyTexturesDir"]),
                "audioDir": str(sub_map["audioDir"]),
                "readyAudioDir": str(sub_map["readyAudioDir"]),
                "textsDir": str(sub_map["textsDir"]),
                "readyTextsDir": str(sub_map["readyTextsDir"]),
                "createdCount": total_new,
                "message": (
                    self._tr('Utworzono {} brakujących folderów/podfolderów (01–10) w: {} (istniejące pliki nietknięte)',
                        'Created {} missing folders (01–10) in {}. Existing files are unchanged.').format(total_new, root)
                    if total_new > 0
                    else self._tr('Wszystkie foldery 01–10 już istnieją i zostały bezpiecznie podpięte: {}',
                        'All project folders 01–10 are connected: {}').format(root)
                ),
            }
        except PermissionError:
            return {"ok": False, "message": self._tr('Brak uprawnień do zapisu w folderze: {}. Wybierz inną lokalizację (np. D:\\Mody).',
                'Cannot write to {}. Choose another location (e.g. D:\\Mods).').format(chosen)}
        except OSError as exc:
            return {"ok": False, "message": self._tr('Nie udało się utworzyć folderów w „{}”: {}', 'Could not create folders in “{}”: {}').format(chosen, exc)}
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd tworzenia folderów: {}', 'Could not create folders: {}').format(exc)}

    def sync_audio_folder_structure(self, payload: dict):
        """Kopiuje strukturę podfolderów z 06_Audio_Z_Gry do 07_Gotowe_Audio (nigdy nie kasuje ani nie nadpisuje plików)."""
        orig_clean = _clean_pasted_path(payload.get("origAudioDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyAudioDir") or "")
        if not orig_clean and not ready_clean:
            return {"ok": False, "message": self._tr('Wskaż folder 06_Audio_Z_Gry lub 07_Gotowe_Audio.',
                'Select 06_Audio_Z_Gry or 07_Gotowe_Audio.')}
        orig_dir = Path(orig_clean) if orig_clean else Path(ready_clean).parent / "06_Audio_Z_Gry"
        ready_dir = Path(ready_clean) if ready_clean else orig_dir.parent / "07_Gotowe_Audio"
        try:
            created = self._mirror_audio_subfolders(orig_dir, ready_dir)
            MEDIA_SERVER.allow_path(orig_dir)
            MEDIA_SERVER.allow_path(ready_dir)
            self.save_user_prefs({
                "audioWorkspaceDir": str(orig_dir),
                "audioReadyWorkspaceDir": str(ready_dir),
            })
            return {
                "ok": True,
                "origAudioDir": str(orig_dir),
                "readyAudioDir": str(ready_dir),
                "createdCount": created,
                "message": (
                    self._tr('Skopiowano strukturę katalogów 06 → 07 (utworzono {} brakujących podfolderów, istniejące pliki nietknięte).',
                        'Copied folder structure 06 → 07. Created {} missing folders. Existing files are unchanged.').format(created)
                    if created > 0
                    else self._tr('Struktura podfolderów w 07_Gotowe_Audio jest już w pełni zsynchronizowana z 06_Audio_Z_Gry.',
                        'Folder 07_Gotowe_Audio is already in sync with 06_Audio_Z_Gry.')
                ),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Nie udało się zsynchronizować podfolderów audio: {}', 'Could not sync audio folders: {}').format(exc)}

    def sync_texture_folder_structure(self, payload: dict):
        """Kopiuje strukturę podfolderów z 05_Referencje/Tekstury_2D do 08_Gotowe_Tekstury_2D (nigdy nie kasuje ani nie nadpisuje plików)."""
        orig_clean = _clean_pasted_path(payload.get("origTexturesDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTexturesDir") or "")
        if not orig_clean and not ready_clean:
            return {"ok": False, "message": self._tr('Wskaż folder 05_Referencje\\Tekstury_2D lub 08_Gotowe_Tekstury_2D.',
                'Select 05_Referencje\\Tekstury_2D or 08_Gotowe_Tekstury_2D.')}
        if orig_clean:
            orig_dir = Path(orig_clean)
            if ready_clean:
                ready_dir = Path(ready_clean)
            else:
                # If orig_dir is <root>/05_Referencje/Tekstury_2D -> <root>/08_Gotowe_Tekstury_2D
                base_root = orig_dir.parent.parent if orig_dir.parent.name.startswith("05_") else orig_dir.parent
                ready_dir = base_root / "08_Gotowe_Tekstury_2D"
        else:
            ready_dir = Path(ready_clean)
            orig_dir = ready_dir.parent / "05_Referencje" / "Tekstury_2D"
        try:
            created = self._mirror_texture_subfolders(orig_dir, ready_dir)
            MEDIA_SERVER.allow_path(orig_dir)
            MEDIA_SERVER.allow_path(ready_dir)
            self.save_user_prefs({
                "galleryDir": str(orig_dir),
                "readyGalleryDir": str(ready_dir),
            })
            return {
                "ok": True,
                "origTexturesDir": str(orig_dir),
                "readyTexturesDir": str(ready_dir),
                "createdCount": created,
                "message": (
                    self._tr('Skopiowano strukturę katalogów 05 → 08 (utworzono {} brakujących podfolderów, istniejące pliki nietknięte).',
                        'Copied folder structure 05 → 08. Created {} missing folders. Existing files are unchanged.').format(created)
                    if created > 0
                    else self._tr('Struktura podfolderów w 08_Gotowe_Tekstury_2D jest już w pełni zsynchronizowana z 05_Referencje\\Tekstury_2D.',
                        'Folder 08_Gotowe_Tekstury_2D is already in sync with 05_Referencje\\Tekstury_2D.')
                ),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Nie udało się zsynchronizować podfolderów tekstur 2D: {}',
                'Could not sync 2D texture folders: {}').format(exc)}

    def sync_text_folder_structure(self, payload: dict):
        """Kopiuje strukturę podfolderów z 09_Teksty_Z_Gry do 10_Gotowe_Teksty (nigdy nie kasuje ani nie nadpisuje plików)."""
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        if not orig_clean and not ready_clean:
            return {"ok": False, "message": self._tr('Wskaż folder 09_Teksty_Z_Gry lub 10_Gotowe_Teksty.',
                'Select 09_Teksty_Z_Gry or 10_Gotowe_Teksty.')}
        orig_dir = Path(orig_clean) if orig_clean else Path(ready_clean).parent / "09_Teksty_Z_Gry"
        ready_dir = Path(ready_clean) if ready_clean else orig_dir.parent / "10_Gotowe_Teksty"
        try:
            created = self._mirror_text_subfolders(orig_dir, ready_dir)
            MEDIA_SERVER.allow_path(orig_dir)
            MEDIA_SERVER.allow_path(ready_dir)
            self.save_user_prefs({
                "textsWorkspaceDir": str(orig_dir),
                "textsReadyWorkspaceDir": str(ready_dir),
            })
            return {
                "ok": True,
                "origTextsDir": str(orig_dir),
                "readyTextsDir": str(ready_dir),
                "createdCount": created,
                "message": (
                    self._tr('Skopiowano strukturę katalogów 09 → 10 (utworzono {} brakujących podfolderów, istniejące pliki nietknięte).',
                        'Copied folder structure 09 → 10. Created {} missing folders. Existing files are unchanged.').format(created)
                    if created > 0
                    else self._tr('Struktura podfolderów w 10_Gotowe_Teksty jest już w pełni zsynchronizowana z 09_Teksty_Z_Gry.',
                        'Folder 10_Gotowe_Teksty is already in sync with 09_Teksty_Z_Gry.')
                ),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Nie udało się zsynchronizować podfolderów tekstów: {}', 'Could not sync text folders: {}').format(exc)}

    def scan_project_workspace(self, payload: dict):
        root_str = str(payload.get("rootDir") or "").strip()
        root_path = Path(root_str) if root_str else None
        if root_path and root_path.exists():
            MEDIA_SERVER.allow_path(root_path)

        used_resolved: set[Path] = set()

        def _detect_sub(
            explicit: str | None,
            prefixes: tuple[str, ...],
            keywords: tuple[str, ...],
        ) -> Path | None:
            if explicit:
                ep = Path(explicit)
                if ep.exists() and ep.is_dir():
                    res = ep.resolve()
                    if res not in used_resolved:
                        used_resolved.add(res)
                        return ep
            if root_path and root_path.exists():
                children = [c for c in sorted(root_path.iterdir()) if c.is_dir()]
                # Priorytet 1: dokładny prefiks numeru (01_, 02_, 03_, 04_, 05_)
                for child in children:
                    res = child.resolve()
                    if res in used_resolved:
                        continue
                    low = child.name.lower()
                    if any(low.startswith(pref) for pref in prefixes):
                        used_resolved.add(res)
                        return child
                # Priorytet 2: bezpieczne słowa kluczowe (tylko wśród wolnych folderów)
                for child in children:
                    res = child.resolve()
                    if res in used_resolved:
                        continue
                    low = child.name.lower()
                    if any(k in low for k in keywords):
                        used_resolved.add(res)
                        return child
            return None

        orig_dir = _detect_sub(
            payload.get("origDir"),
            ("01_", "01 "),
            ("oryginal", "original", "movie"),
        )
        unique_dir = _detect_sub(
            payload.get("uniqueDir"),
            ("02_", "02 "),
            ("unikal", "do_przerob", "extract"),
        )
        edited_dir = _detect_sub(
            payload.get("editedDir"),
            ("03_", "03 "),
            ("gotowe_klat", "klatki_gotowe", "przerobione", "edited", "edited_klat", "mod_klat"),
        )
        ready_dir = _detect_sub(
            payload.get("readyDir"),
            ("04_", "04 "),
            ("gotowe_mp4", "ready", "output", "wyjsc"),
        )
        ref_dir = _detect_sub(
            None,
            ("05_", "05 "),
            ("referen", "ref"),
        )

        # Jeżeli użytkownik wskazał od razu folder z samymi .mp4 (np. 01_Oryginalny_MP4\Fam)
        if not orig_dir and root_path and root_path.exists():
            if any(root_path.rglob("*.mp4")):
                orig_dir = root_path

        for d in (orig_dir, unique_dir, edited_dir, ready_dir, ref_dir):
            if d and d.exists():
                MEDIA_SERVER.allow_path(d)

        clips: dict[str, dict] = {}
        ready_mtimes: dict[str, int] = {}

        def _ensure(stem: str) -> dict:
            key = stem.lower()
            if key not in clips:
                clips[key] = {
                    "stem": stem,
                    "relPath": None,
                    "width": None,
                    "height": None,
                    "fps": None,
                    "durationSec": None,
                    "originalMp4Path": None,
                    "originalMp4Url": None,
                    "uniqueFramesDir": None,
                    "uniqueFramesCount": 0,
                    "editedFramesDir": None,
                    "editedFramesCount": 0,
                    "readyMp4Path": None,
                    "readyMp4Url": None,
                }
            return clips[key]

        known_subfolders = {"fam", "event", "player", "logo", "common", "ui", "tutorial"}

        def _derive_rel_path(base: Path | None, target: Path, stem: str, is_dir: bool) -> str | None:
            if not base:
                return None
            try:
                rel_parts = list(target.relative_to(base).parts)
            except Exception:
                return None
            if not rel_parts:
                return None
            if is_dir:
                rel_parts[-1] = f"{stem}.mp4"
            low_parts = [p.lower() for p in rel_parts]
            if "movie" in low_parts:
                m_idx = low_parts.index("movie")
                if m_idx > 0 and low_parts[m_idx - 1] == "bacchus":
                    return "/".join(["Bacchus", "Movie", *rel_parts[m_idx + 1 :]])
                return "/".join(["Bacchus", "Movie", *rel_parts[m_idx + 1 :]])
            if len(rel_parts) >= 2:
                return "/".join(["Bacchus", "Movie", *rel_parts])
            if base.name.lower() in known_subfolders:
                return f"Bacchus/Movie/{base.name}/{stem}.mp4"
            return None

        def _read_frame_map_meta(folder: Path, entry: dict):
            fmap = folder / "frame_map.json"
            if not fmap.exists():
                return
            try:
                manifest = json.loads(fmap.read_text(encoding="utf-8"))
                w = int(manifest.get("width") or 0)
                h = int(manifest.get("height") or 0)
                fps = float(manifest.get("fps") or 0)
                total_frames = int(manifest.get("totalFrames") or 0)
                if total_frames <= 0 and isinstance(manifest.get("timeline"), list):
                    total_frames = sum(
                        max(1, int(item.get("hold", 1)))
                        for item in manifest["timeline"]
                        if isinstance(item, dict)
                    )
                if w > 0 and h > 0 and not entry["width"]:
                    entry["width"] = w
                    entry["height"] = h
                if fps > 0 and not entry["fps"]:
                    entry["fps"] = round(fps, 2)
                if fps > 0 and total_frames > 0 and not entry["durationSec"]:
                    entry["durationSec"] = round(total_frames / fps, 2)
            except Exception:
                pass

        if orig_dir and orig_dir.exists():
            for mp4 in sorted(orig_dir.rglob("*.mp4")):
                entry = _ensure(mp4.stem)
                if not entry["relPath"]:
                    entry["relPath"] = _derive_rel_path(orig_dir, mp4, mp4.stem, is_dir=False)
                if not entry["originalMp4Path"]:
                    entry["originalMp4Path"] = str(mp4)
                    entry["originalMp4Url"] = MEDIA_SERVER.build_url(mp4)

        def _scan_frame_folders(base: Path | None, field_dir: str, field_count: str):
            if not base or not base.exists():
                return
            img_exts = {".png", ".jpg", ".jpeg", ".webp"}
            for cur_root, _dirs, files in os.walk(base):
                imgs = [f for f in files if Path(f).suffix.lower() in img_exts]
                if not imgs:
                    continue
                cur_path = Path(cur_root)
                if cur_path == base:
                    continue
                entry = _ensure(cur_path.name)
                if not entry["relPath"]:
                    entry["relPath"] = _derive_rel_path(base, cur_path, cur_path.name, is_dir=True)
                _read_frame_map_meta(cur_path, entry)
                if not entry[field_dir]:
                    entry[field_dir] = str(cur_path)
                    entry[field_count] = len(imgs)

        _scan_frame_folders(unique_dir, "uniqueFramesDir", "uniqueFramesCount")
        _scan_frame_folders(edited_dir, "editedFramesDir", "editedFramesCount")

        def _register_ready_mp4(mp4: Path, base: Path | None = None):
            key = mp4.stem.lower()
            try:
                mt = mp4.stat().st_mtime_ns
            except Exception:
                mt = 0
            if key not in ready_mtimes or mt >= ready_mtimes[key]:
                ready_mtimes[key] = mt
                entry = _ensure(mp4.stem)
                if not entry["relPath"]:
                    entry["relPath"] = _derive_rel_path(base, mp4, mp4.stem, is_dir=False)
                entry["readyMp4Path"] = str(mp4)
                entry["readyMp4Url"] = MEDIA_SERVER.build_url(mp4)

        if ready_dir and ready_dir.exists():
            for mp4 in sorted(ready_dir.rglob("*.mp4")):
                _register_ready_mp4(mp4, ready_dir)

        # Sprawdź również gotowe MP4 wgrane już bezpośrednio do MovieSwap/Movies w folderze gry
        game_dir = str(payload.get("gameDir") or "").strip()
        w64 = resolve_win64_dir(game_dir) if game_dir else None
        if w64:
            game_movies = w64 / "ue4ss" / "Mods" / "MovieSwap" / "Movies"
            if game_movies.exists():
                MEDIA_SERVER.allow_path(game_movies)
                for mp4 in sorted(game_movies.rglob("*.mp4")):
                    _register_ready_mp4(mp4, game_movies)

        summary = {
            "originalsFound": sum(1 for c in clips.values() if c["originalMp4Path"]),
            "uniqueFoldersFound": sum(1 for c in clips.values() if c["uniqueFramesDir"]),
            "editedFoldersFound": sum(1 for c in clips.values() if c["editedFramesDir"]),
            "readyMp4Found": sum(1 for c in clips.values() if c["readyMp4Path"]),
        }

        return {
            "ok": True,
            "rootDir": str(root_path) if root_path else "",
            "origDir": str(orig_dir) if orig_dir else None,
            "uniqueDir": str(unique_dir) if unique_dir else None,
            "editedDir": str(edited_dir) if edited_dir else None,
            "readyDir": str(ready_dir) if ready_dir else None,
            "refDir": str(ref_dir) if ref_dir else None,
            "clips": clips,
            "summary": summary,
        }

    def list_folder_frames(self, folder_path: str):
        folder = Path(folder_path)
        if not folder.exists() or not folder.is_dir():
            return {
                "ok": False,
                "folder": folder_path,
                "fps": 24.0,
                "hasFrameMap": False,
                "totalTimelineFrames": 0,
                "frames": [],
                "message": self._tr('Folder klatek nie istnieje.', 'Frame folder does not exist.'),
            }
        MEDIA_SERVER.allow_path(folder)
        frame_map = folder / "frame_map.json"
        fps = 24.0
        has_map = False
        frames_out = []
        total_timeline = 0

        if frame_map.exists():
            try:
                manifest = json.loads(frame_map.read_text(encoding="utf-8"))
                fps = max(1.0, float(manifest.get("fps", 24.0)))
                timeline = manifest.get("timeline", [])
                if timeline:
                    has_map = True
                    unique_declared = {str(item.get("file", "")).lower() for item in timeline if item.get("file")}
                    single_fallback = len(unique_declared) <= 1
                    for item in timeline:
                        fname = item.get("file", "")
                        hold = max(1, int(item.get("hold", 1)))
                        img_p = _resolve_frame_image(folder, fname, allow_single_fallback=single_fallback)
                        if img_p and img_p.exists():
                            frames_out.append(
                                {
                                    "filename": img_p.name,
                                    "path": str(img_p),
                                    "url": MEDIA_SERVER.build_url(img_p),
                                    "hold": hold,
                                }
                            )
                            total_timeline += hold
            except Exception:
                frames_out = []
                has_map = False

        if not frames_out:
            img_exts = {".png", ".jpg", ".jpeg", ".webp"}
            imgs = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in img_exts])
            for img_p in imgs:
                frames_out.append(
                    {
                        "filename": img_p.name,
                        "path": str(img_p),
                        "url": MEDIA_SERVER.build_url(img_p),
                        "hold": 1,
                    }
                )
            total_timeline = len(frames_out)

        return {
            "ok": True,
            "folder": str(folder),
            "fps": fps,
            "hasFrameMap": has_map,
            "totalTimelineFrames": total_timeline,
            "frames": frames_out,
        }

    def scan_image_gallery(self, folder_path: str):
        root = Path(folder_path)
        if not root.exists() or not root.is_dir():
            return {
                "ok": False,
                "rootDir": folder_path,
                "totalFound": 0,
                "truncated": False,
                "folders": [],
                "items": [],
                "message": self._tr('Folder nie istnieje.', 'Folder does not exist.'),
            }
        MEDIA_SERVER.allow_path(root)
        img_exts = {".png", ".jpg", ".jpeg", ".webp"}
        all_imgs = sorted([p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in img_exts])
        max_items = 3000
        truncated = len(all_imgs) > max_items
        shown = all_imgs[:max_items]
        folders_set: set[str] = set()
        items = []
        for p in shown:
            rel = p.relative_to(root)
            rel_str = str(rel).replace("\\", "/")
            folder_lbl = str(rel.parent).replace("\\", "/")
            if folder_lbl == ".":
                folder_lbl = self._tr('(Główny folder)', '(Root folder)')
            folders_set.add(folder_lbl)
            try:
                size_kb = round(p.stat().st_size / 1024.0, 1)
            except Exception:
                size_kb = 0.0
            items.append(
                {
                    "name": p.name,
                    "relPath": rel_str,
                    "folder": folder_lbl,
                    "path": str(p),
                    "url": MEDIA_SERVER.build_url(p),
                    "sizeKb": size_kb,
                }
            )
        return {
            "ok": True,
            "rootDir": str(root),
            "totalFound": len(all_imgs),
            "truncated": truncated,
            "folders": sorted(folders_set),
            "items": items,
        }

    def pick_game_dir(self):
        start_dir = self._get_saved_game_dir() or ""
        if not start_dir or not Path(start_dir).exists():
            steam_common = next((d for d in _steam_common_dirs() if d.is_dir()), None)
            start_dir = str(steam_common) if steam_common and steam_common.is_dir() else ""
        chosen = self.pick_folder(self._tr('Wskaż folder gry lub folder Binaries\\Win64', 'Select the game folder or Binaries\\Win64'), initial_dir=start_dir)
        if not chosen:
            return {"path": None, "hasUe4ss": False}
        resolved = resolve_win64_dir(chosen)
        if not resolved:
            return {"path": None, "hasUe4ss": False}
        has_ue4ss = has_ue4ss_installed(resolved)
        try:
            self.save_user_prefs({"gameDir": str(resolved)})
        except Exception:
            pass
        return {"path": str(resolved), "hasUe4ss": has_ue4ss}

    def save_base64_file(self, default_name: str, base64_data: str, direct_path: str | None = None):
        raw = base64.b64decode(base64_data)
        if direct_path:
            out_path = Path(direct_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(raw)
            return {"ok": True, "path": str(out_path)}

        if not self._window:
            return {"ok": False, "message": self._tr('Brak aktywnego okna aplikacji.', 'No active application window.')}
        res = self._window.create_file_dialog(_dialog_enum("SAVE"), save_filename=default_name)
        if not res:
            return {"ok": False, "message": self._tr('Anulowano zapis pliku.', 'Save canceled.')}
        chosen = str(res[0]) if isinstance(res, (list, tuple)) else str(res)
        out_path = Path(chosen)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw)
        return {"ok": True, "path": str(out_path)}

    def install_mods_to_game(self, payload: dict):
        w64 = resolve_win64_dir(payload.get("gameDir", ""))
        if not w64 or not w64.exists():
            return {"ok": False, "message": self._tr('Wskaż istniejący folder gry lub Binaries\\Win64.',
                'Select an existing game folder or Binaries\\Win64.')}

        has_ue4ss = has_ue4ss_installed(w64)
        mods_dir = w64 / "ue4ss" / "Mods"
        fam_dir = mods_dir / "FamSwap"
        mov_dir = mods_dir / "MovieSwap"
        (fam_dir / "Scripts").mkdir(parents=True, exist_ok=True)
        (mov_dir / "Scripts").mkdir(parents=True, exist_ok=True)
        (mov_dir / "Movies").mkdir(parents=True, exist_ok=True)

        (fam_dir / "enabled.txt").write_text("", encoding="utf-8")
        (fam_dir / "Scripts" / "main.lua").write_text(payload["famMainLua"], encoding="utf-8")
        (fam_dir / "settings.lua").write_text(payload["famSettingsLua"], encoding="utf-8")

        if payload.get("barPngBase64"):
            (fam_dir / "bar.png").write_bytes(base64.b64decode(payload["barPngBase64"]))
        if payload.get("gamePngBase64"):
            (fam_dir / "game.png").write_bytes(base64.b64decode(payload["gamePngBase64"]))

        (mov_dir / "enabled.txt").write_text("", encoding="utf-8")
        (mov_dir / "Scripts" / "main.lua").write_text(payload["movieMainLua"], encoding="utf-8")
        (mov_dir / "settings.lua").write_text(payload["movieSettingsLua"], encoding="utf-8")
        (mov_dir / "VIDEOS.txt").write_text(payload["videosTxt"], encoding="utf-8")

        mods_txt = mods_dir / "mods.txt"
        if mods_txt.exists():
            txt = mods_txt.read_text(encoding="utf-8", errors="ignore")
            for bad in ["CheatManagerEnablerMod", "ConsoleEnablerMod", "ConsoleCommandsMod"]:
                txt = txt.replace(f"{bad} : 1", f"{bad} : 0")
            mods_txt.write_text(txt, encoding="utf-8")

        ed = str(payload.get("edition", "demo")).upper()
        note = "" if has_ue4ss else self._tr('\nUwaga: nie wykryto jeszcze UE4SS (dwmapi.dll) w Win64 — wypakuj tam UE4SS experimental-latest (bez zDEV).',
            '\nWarning: UE4SS (dwmapi.dll) was not found in Win64. Extract UE4SS experimental-latest there (exclude zDEV).')
        return {
            "ok": True,
            "hasUe4ss": has_ue4ss,
            "resolvedWin64": str(w64),
            "message": self._tr('Zainstalowano FamSwap i MovieSwap ({}) w: {}{}',
                'Installed FamSwap and MovieSwap ({}) in {}{}').format(ed, mods_dir, note),
        }

    def _get_movie_root(self, game_dir: str, custom_out_dir: str = "") -> Path:
        if custom_out_dir:
            return Path(custom_out_dir)
        w64 = resolve_win64_dir(game_dir)
        if w64 and w64.exists():
            return w64 / "ue4ss" / "Mods" / "MovieSwap" / "Movies"
        return get_data_dir() / "WygenerowanyMod" / "ue4ss" / "Mods" / "MovieSwap" / "Movies"

    def analyze_mp4_folder(
        self,
        src_dir: str,
        pixel_pct_threshold: float = 0.25,
        dedup_loop_exact: bool = True,
        scope: str = "all",
    ):
        src = Path(src_dir)
        if not src.exists():
            return {"ok": False, "message": self._tr('Folder źródłowy .mp4 nie istnieje.', 'Source MP4 folder does not exist.')}
        ff = find_ffmpeg()
        if not ff:
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono ffmpeg.exe! Zainstaluj FFmpeg lub wrzuć go obok WolfStudio.exe.',
                    'ffmpeg.exe not found. Install FFmpeg or put it next to WolfStudio.exe.'),
            }
        with self._task_lock:
            if self._task["running"]:
                return {"ok": False, "message": self._tr('Trwa inne zadanie FFmpeg — poczekaj chwilę.',
                    'Another FFmpeg task is running. Please wait.')}

        thresh = max(0.05, float(pixel_pct_threshold))
        dedup_exact = bool(dedup_loop_exact)
        self._cancel_event.clear()
        self._set_task(
            running=True,
            progress=5,
            message=self._tr('Analiza unikalnych klatek w folderze .mp4...',
                'Analyzing unique frames in the MP4 folder...'),
            logs=[],
            error=None,
            analysis=None,
        )

        def worker():
            try:
                all_mp4s = sorted(src.rglob("*.mp4"))
                mp4s = _filter_mp4s_by_scope(all_mp4s, src, scope)
                if not mp4s:
                    self._set_task(
                        running=False,
                        progress=0,
                        message=self._tr('Brak plików .mp4 pasujących do wybranego zakresu.',
                            'No MP4 files match the selected range.'),
                        error=self._tr('Brak plików .mp4', 'No MP4 files'),
                    )
                    return

                clips = []
                sum_total = 0
                sum_unique = 0
                sum_reused = 0

                for idx, mp4 in enumerate(mp4s, 1):
                    if self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano analizę po {}/{} klipach.', 'Analysis stopped after {}/{} clips.').format(idx - 1, len(mp4s)),
                            error=None,
                        )
                        return
                    rel = mp4.relative_to(src)
                    pct = int((idx / len(mp4s)) * 100)
                    self._set_task(progress=pct, message=self._tr('[{}/{}] Analizuję {}...', '[{}/{}] Analyzing {}...').format(idx, len(mp4s), rel))
                    fps, w, h, total, timeline_runs, uniq_files = detect_unique_runs(
                        ff,
                        mp4,
                        thresh,
                        dedup_exact,
                        cancel_event=self._cancel_event,
                        register_proc=self._register_proc,
                    )
                    if self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano analizę po {}/{} klipach.', 'Analysis stopped after {}/{} clips.').format(idx - 1, len(mp4s)),
                            error=None,
                        )
                        return
                    reused = max(0, len(timeline_runs) - uniq_files)
                    saved = ((total - uniq_files) / total * 100.0) if total else 0.0
                    sum_total += total
                    sum_unique += uniq_files
                    sum_reused += reused
                    rel_str = str(rel).replace("\\", "/")
                    clips.append(
                        {
                            "filename": mp4.name,
                            "relPath": rel_str,
                            "fps": round(fps, 2),
                            "width": w,
                            "height": h,
                            "totalFrames": total,
                            "uniqueFrames": uniq_files,
                            "timelineSegments": len(timeline_runs),
                            "reusedLoopFrames": reused,
                            "savedPct": round(saved, 1),
                        }
                    )
                    reused_note = self._tr(' (złączono {} powtórek 1:1)', ' (merged {} exact duplicates)').format(reused) if reused > 0 else ""
                    self._append_log(self._tr(f"{rel_str}: {uniq_files}/{total} unikalnych ({saved:.1f}% mniej){reused_note}", f"{rel_str}: {uniq_files}/{total} unique ({saved:.1f}% fewer){reused_note}"))

                overall = round(((sum_total - sum_unique) / sum_total * 100.0) if sum_total else 0.0, 1)
                analysis = {
                    "srcDir": str(src),
                    "thresholdPct": thresh,
                    "dedupLoopExact": dedup_exact,
                    "totalClips": len(mp4s),
                    "totalFrames": sum_total,
                    "uniqueFrames": sum_unique,
                    "reusedLoopFrames": sum_reused,
                    "savedPct": overall,
                    "clips": clips,
                }
                reused_summary = self._tr(', w tym złączono {} powtórek 1:1 z pętli', ', including {} identical loop frames merged').format(sum_reused) if sum_reused > 0 else ""
                self._set_task(
                    running=False,
                    progress=100,
                    message=self._tr('Analiza gotowa: {} unikalnych z {} klatek w {} klipach ({}% mniej{}).',
                        'Analysis complete: {} unique frames out of {} across {} clips ({}% fewer{}).').format(sum_unique, sum_total, len(mp4s), overall, reused_summary),
                    analysis=analysis,
                )
            except Exception as exc:
                self._set_task(running=False, progress=0, message=self._tr('Błąd analizy: {}', 'Analysis failed: {}').format(exc), error=str(exc))

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "message": self._tr('Rozpoczęto analizę unikalnych klatek...', 'Started unique frame analysis...')}

    def _resolve_mirror_edited_dir(self, unique_root: Path, explicit_edited: str = "") -> Path | None:
        unique_res = unique_root.resolve()
        if explicit_edited and str(explicit_edited).strip():
            cand = Path(str(explicit_edited).strip())
            try:
                if cand.resolve() != unique_res:
                    return cand
            except Exception:
                return cand
        parent = unique_root.parent
        if parent.exists():
            children = [c for c in sorted(parent.iterdir()) if c.is_dir() and c.resolve() != unique_res]
            for child in children:
                low = child.name.lower()
                if low.startswith("03_") or low.startswith("03 "):
                    return child
            for child in children:
                low = child.name.lower()
                if any(k in low for k in ("gotowe_klat", "klatki_gotowe", "przerobione", "edited", "edited_klat", "mod_klat")):
                    return child
        return None

    def sync_edited_templates(self, unique_dir: str, edited_dir: str = ""):
        src = Path(unique_dir) if unique_dir else None
        if not src or not src.exists():
            return {"ok": False, "message": self._tr('Wskaż najpierw istniejący folder 02_Unikalne_Do_Przerobki.',
                'Select an existing 02_Unikalne_Do_Przerobki folder first.')}
        dst = self._resolve_mirror_edited_dir(src, edited_dir)
        if not dst:
            dst = src.parent / "03_Gotowe_Klatki"
        dst.mkdir(parents=True, exist_ok=True)
        MEDIA_SERVER.allow_path(dst)

        maps = sorted(src.rglob("frame_map.json"))
        if not maps:
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono żadnych plików frame_map.json w folderze 02_Unikalne_Do_Przerobki.',
                    'No frame_map.json files found in 02_Unikalne_Do_Przerobki.'),
            }

        folders_created = 0
        maps_copied = 0
        for map_file in maps:
            rel_dir = map_file.parent.relative_to(src)
            target_dir = dst / rel_dir
            if not target_dir.exists():
                target_dir.mkdir(parents=True, exist_ok=True)
                folders_created += 1
            shutil.copy2(map_file, target_dir / "frame_map.json")
            maps_copied += 1

        return {
            "ok": True,
            "foldersCreated": folders_created,
            "mapsCopied": maps_copied,
            "totalFolders": len(maps),
            "editedDir": str(dst),
            "message": self._tr('Gotowe! Utworzono {} nowych folderów i skopiowano {} plików frame_map.json do: {}',
                'Created {} folders and copied {} frame_map.json files to {}.').format(folders_created, maps_copied, dst),
        }

    def extract_mp4_folder(
        self,
        src_dir: str,
        dst_dir: str,
        strip_green: bool,
        only_unique: bool = False,
        pixel_pct_threshold: float = 0.25,
        dedup_loop_exact: bool = True,
        scope: str = "all",
        edited_dir: str = "",
    ):
        src = Path(src_dir)
        dst = Path(dst_dir)
        if not src.exists():
            return {"ok": False, "message": self._tr('Folder źródłowy .mp4 nie istnieje.', 'Source MP4 folder does not exist.')}
        ff = find_ffmpeg()
        if not ff:
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono ffmpeg.exe! Zainstaluj FFmpeg lub wrzuć go obok WolfStudio.exe.',
                    'ffmpeg.exe not found. Install FFmpeg or put it next to WolfStudio.exe.'),
            }
        with self._task_lock:
            if self._task["running"]:
                return {"ok": False, "message": self._tr('Trwa inne zadanie FFmpeg — poczekaj chwilę.',
                    'Another FFmpeg task is running. Please wait.')}

        thresh = max(0.05, float(pixel_pct_threshold))
        dedup_exact = bool(dedup_loop_exact)
        self._cancel_event.clear()
        self._set_task(
            running=True,
            progress=5,
            message=self._tr('Szukanie plików .mp4...', 'Looking for MP4 files...'),
            logs=[],
            error=None,
            analysis=None,
        )

        def worker():
            try:
                all_mp4s = sorted(src.rglob("*.mp4"))
                mp4s = _filter_mp4s_by_scope(all_mp4s, src, scope)
                if not mp4s:
                    self._set_task(
                        running=False,
                        progress=0,
                        message=self._tr('Brak plików .mp4 pasujących do wybranego zakresu.',
                            'No MP4 files match the selected range.'),
                        error=self._tr('Brak plików .mp4', 'No MP4 files'),
                    )
                    return

                dst.mkdir(parents=True, exist_ok=True)
                mirror_edited = self._resolve_mirror_edited_dir(dst, edited_dir)
                if mirror_edited:
                    mirror_edited.mkdir(parents=True, exist_ok=True)
                sum_total = 0
                sum_unique = 0
                mirrored_count = 0

                for idx, mp4 in enumerate(mp4s, 1):
                    if self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano rozbijanie po {}/{} klipach.', 'Extraction stopped after {}/{} clips.').format(idx - 1, len(mp4s)),
                            error=None,
                        )
                        return
                    rel = mp4.relative_to(src)
                    out_dir = dst / rel.with_suffix("")
                    out_dir.mkdir(parents=True, exist_ok=True)
                    pct = int((idx / len(mp4s)) * 100)
                    self._set_task(progress=pct, message=self._tr('[{}/{}] Eksportuję {}...', '[{}/{}] Exporting {}...').format(idx, len(mp4s), rel))

                    if only_unique:
                        fps, w, h, total, timeline_runs, uniq_files = detect_unique_runs(
                            ff,
                            mp4,
                            thresh,
                            dedup_exact,
                            cancel_event=self._cancel_event,
                            register_proc=self._register_proc,
                        )
                        if self._cancel_event.is_set():
                            self._set_task(
                                running=False,
                                message=self._tr('Przerwano rozbijanie po {}/{} klipach.', 'Extraction stopped after {}/{} clips.').format(idx - 1, len(mp4s)),
                                error=None,
                            )
                            return
                        if not timeline_runs:
                            self._append_log(self._tr('Pominięto (0 klatek): {}', 'Skipped (0 frames): {}').format(rel))
                            continue

                        # Usuń poprzednie frame_*.png oraz ewentualne _tmp_*.png — zero mieszania ze starymi plikami!
                        for old_png in list(out_dir.glob("frame_*.png")) + list(out_dir.glob("_tmp_*.png")):
                            try:
                                old_png.unlink()
                            except OSError:
                                pass

                        args = ["-i", str(mp4)]
                        if strip_green:
                            args.extend(["-vf", "colorkey=0x00FF00:0.18:0.08"])
                        args.append(str(out_dir / "_tmp_%04d.png"))
                        ok, err = run_ffmpeg(
                            args,
                            cancel_event=self._cancel_event,
                            register_proc=self._register_proc,
                        )
                        if err == "CANCELLED" or self._cancel_event.is_set():
                            for leftover in out_dir.glob("_tmp_*.png"):
                                try:
                                    leftover.unlink()
                                except OSError:
                                    pass
                            self._set_task(
                                running=False,
                                message=self._tr('Przerwano rozbijanie na {} (posprzątano pliki tymczasowe).',
                                    'Stopped extraction at {}. Temporary files removed.').format(rel),
                                error=None,
                            )
                            return
                        if not ok:
                            self._append_log(self._tr('Błąd ({}): {}', 'Error ({}): {}').format(rel, err))
                            continue

                        needed_indices = {canon_start + 1 for canon_start, _hold in timeline_runs}
                        for f_idx in range(1, total + 1):
                            tmp_file = out_dir / f"_tmp_{f_idx:04d}.png"
                            if not tmp_file.exists():
                                continue
                            if f_idx in needed_indices:
                                final_name = f"frame_{f_idx:04d}.png"
                                tmp_file.replace(out_dir / final_name)
                            else:
                                tmp_file.unlink()

                        timeline = [
                            {"file": f"frame_{canon_start + 1:04d}.png", "hold": hold}
                            for canon_start, hold in timeline_runs
                        ]
                        reused = max(0, len(timeline) - uniq_files)
                        manifest = {
                            "source": mp4.name,
                            "fps": fps,
                            "width": w,
                            "height": h,
                            "totalFrames": total,
                            "uniqueFrames": uniq_files,
                            "timelineSegments": len(timeline),
                            "reusedLoopFrames": reused,
                            "dedupLoopExact": dedup_exact,
                            "thresholdPct": thresh,
                            "timeline": timeline,
                        }
                        manifest_text = json.dumps(manifest, indent=2)
                        (out_dir / "frame_map.json").write_text(manifest_text, encoding="utf-8")
                        if mirror_edited:
                            mirror_dir = mirror_edited / rel.with_suffix("")
                            mirror_dir.mkdir(parents=True, exist_ok=True)
                            (mirror_dir / "frame_map.json").write_text(manifest_text, encoding="utf-8")
                            mirrored_count += 1
                        sum_total += total
                        sum_unique += uniq_files
                        reused_note = self._tr(' (powtórki 1:1: -{})', ' (exact duplicates: -{})').format(reused) if reused > 0 else ""
                        mirror_note = " + folder 03" if mirror_edited else ""
                        self._append_log(self._tr(f"{rel} -> {uniq_files}/{total} unikalnych{reused_note} (+ frame_map.json{mirror_note})", f"{rel} → {uniq_files}/{total} unique{reused_note} (+ frame_map.json{mirror_note})"))
                    else:
                        self._append_log(self._tr(f"Rozbijam {rel} -> {out_dir}", f"Extracting {rel} → {out_dir}"))
                        args = ["-i", str(mp4)]
                        if strip_green:
                            args.extend(["-vf", "colorkey=0x00FF00:0.18:0.08"])
                        args.append(str(out_dir / "frame_%04d.png"))
                        ok, err = run_ffmpeg(
                            args,
                            cancel_event=self._cancel_event,
                            register_proc=self._register_proc,
                        )
                        if err == "CANCELLED" or self._cancel_event.is_set():
                            self._set_task(
                                running=False,
                                message=self._tr('Przerwano rozbijanie po {}/{} klipach.', 'Extraction stopped after {}/{} clips.').format(idx - 1, len(mp4s)),
                                error=None,
                            )
                            return
                        if not ok:
                            self._append_log(self._tr('Błąd ({}): {}', 'Error ({}): {}').format(rel, err))

                mirror_summary = (
                    self._tr(' oraz przygotowano {} folderów z frame_map.json w: {}',
                        ' and prepared {} folders with frame_map.json in {}').format(mirrored_count, mirror_edited)
                    if only_unique and mirror_edited and mirrored_count > 0
                    else ""
                )
                summary = (
                    self._tr('Gotowe! Wyeksportowano {}/{} unikalnych klatek z {} klipów do: {}{}',
                        'Exported {}/{} unique frames from {} clips to {}{}').format(sum_unique, sum_total, len(mp4s), dst, mirror_summary)
                    if only_unique
                    else self._tr('Gotowe! Wyeksportowano {} klipów do: {}', 'Exported {} clips to {}').format(len(mp4s), dst)
                )
                self._set_task(running=False, progress=100, message=summary)
            except Exception as exc:
                self._set_task(running=False, progress=0, message=self._tr('Błąd: {}', 'Error: {}').format(exc), error=str(exc))

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "message": self._tr('Rozpoczęto rozbijanie klipów na klatki PNG...', 'Started extracting PNG frames...')}

    def save_generated_sequence(self, payload: dict):
        temp_ctx = None
        try:
            frames = payload.get("frames") or []
            if not frames:
                return {"ok": False, "message": self._tr('Brak wygenerowanych klatek do zapisania.', 'No generated frames to save.')}
            clip_stem = str(payload.get("clipStem") or "T_FAM_STANDBY_A_TYPEA_01").strip()
            mp4_only = bool(payload.get("mp4Only", False))

            if mp4_only:
                temp_ctx = tempfile.TemporaryDirectory(prefix="bacchus_seq_")
                target_dir = Path(temp_ctx.name)
            else:
                out_root = str(payload.get("outDir") or "").strip()
                if not out_root:
                    chosen = self.pick_folder(self._tr('Wybierz folder 03_Gotowe_Klatki (docelowy)',
                        'Select the destination folder 03_Gotowe_Klatki'))
                    if not chosen:
                        return {"ok": False, "message": self._tr('Anulowano wybór folderu.', 'Folder selection canceled.')}
                    out_root = chosen

                target_dir = Path(out_root)
                if target_dir.name.lower() != clip_stem.lower():
                    target_dir = target_dir / clip_stem
                target_dir.mkdir(parents=True, exist_ok=True)

                # Wyczyść poprzednie frame_* w tym podfolderze, żeby stare pliki nie mieszały się ze świeżą animacją
                if payload.get("cleanExisting", True):
                    for old in target_dir.iterdir():
                        if old.is_file() and old.stem.lower().startswith("frame_") and old.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                            try:
                                old.unlink()
                            except OSError:
                                pass

            fps = max(1.0, float(payload.get("fps", 24.0)))
            width = int(payload.get("width", 2560))
            height = int(payload.get("height", 1440))
            timeline = []
            saved_files: set[str] = set()
            total_frames = 0

            for item in frames:
                fname = Path(str(item.get("filename") or "")).name
                if not fname:
                    continue
                hold = max(1, int(item.get("hold", 1)))
                b64 = item.get("base64")
                if b64 and fname not in saved_files:
                    (target_dir / fname).write_bytes(base64.b64decode(b64))
                    saved_files.add(fname)
                timeline.append({"file": fname, "hold": hold})
                total_frames += hold

            manifest = {
                "source": f"{clip_stem}.mp4",
                "fps": fps,
                "width": width,
                "height": height,
                "totalFrames": total_frames,
                "uniqueFrames": len(saved_files),
                "timelineSegments": len(timeline),
                "generatedBy": "Wolf Standby 2D Animator",
                "buildSig": BUILD_SIG,
                "timeline": timeline,
            }
            (target_dir / "frame_map.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            if not mp4_only:
                MEDIA_SERVER.allow_path(target_dir)

            mp4_path_str = None
            if payload.get("buildMp4", False) or mp4_only:
                custom_mp4_dir = str(payload.get("mp4OutDir") or "").strip()
                rel_path = str(payload.get("relPath") or f"{clip_stem}.mp4")
                if custom_mp4_dir:
                    dst_mp4 = Path(custom_mp4_dir) / Path(rel_path).name
                else:
                    dst_mp4 = self._get_movie_root(str(payload.get("gameDir") or "")) / rel_path
                ok, msg = convert_to_game_mp4(
                    target_dir,
                    dst_mp4,
                    width,
                    height,
                    fps,
                    bool(payload.get("greenScreen", True)),
                    bool(payload.get("hasAudio", False)),
                    bool(payload.get("chromaClean", False)),
                )
                if not ok:
                    return {
                        "ok": False,
                        "framesDir": None if mp4_only else str(target_dir),
                        "message": self._tr('Błąd FFmpeg przy składaniu MP4: {}', 'FFmpeg failed to assemble the MP4: {}').format(msg),
                    }
                MEDIA_SERVER.allow_path(dst_mp4.parent)
                mp4_path_str = str(dst_mp4)

            if mp4_only:
                msg_done = self._tr('Złożono MP4 z sekwencji ({} klatek, bez ruszania 03_): {}',
                    'Built MP4 from {} frames without changing folder 03: {}').format(len(saved_files), mp4_path_str)
            else:
                msg_done = (
                    self._tr('Zapisano {} klatek PNG + frame_map.json oraz złożono MP4: {}',
                        'Saved {} PNG frames and frame_map.json and built MP4: {}').format(len(saved_files), mp4_path_str)
                    if mp4_path_str
                    else self._tr('Zapisano {} klatek PNG + frame_map.json do: {}',
                        'Saved {} PNG frames and frame_map.json to {}').format(len(saved_files), target_dir)
                )
            return {
                "ok": True,
                "framesDir": None if mp4_only else str(target_dir),
                "mp4Path": mp4_path_str,
                "message": msg_done,
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd zapisu animacji: {}', 'Could not save animation: {}').format(exc)}
        finally:
            if temp_ctx is not None:
                try:
                    temp_ctx.cleanup()
                except Exception:
                    pass

    def convert_clip_ffmpeg(self, payload: dict):
        src_raw = str(payload.get("srcPath") or "").strip()
        src = Path(src_raw) if src_raw else None
        unique_dir_str = str(payload.get("uniqueDir") or "").strip()
        edited_dir_str = str(payload.get("editedDir") or "").strip()
        clip_stem = Path(str(payload.get("relPath") or "")).stem.lower()
        img_exts = {".png", ".jpg", ".jpeg", ".webp"}

        def _dir_has_imgs(d: Path) -> bool:
            try:
                return d.is_dir() and any(p.is_file() and p.suffix.lower() in img_exts for p in d.iterdir())
            except OSError:
                return False

        def _is_under(child: Path, parent: Path) -> bool:
            try:
                child.resolve().relative_to(parent.resolve())
                return True
            except Exception:
                return False

        auto_upgraded_note = ""
        # Jeśli użytkownik wrzucił nowe .jpeg/.png do 03_Gotowe_Klatki bez klikania „Odśwież”,
        # a UI nadal trzymało ścieżkę z 02_Unikalne lub pustą — znajdź żywy folder w 03_ na dysku!
        should_probe_edited = (
            src is None
            or not src.exists()
            or (src.is_dir() and not _dir_has_imgs(src))
            or (unique_dir_str and src.is_dir() and _is_under(src, Path(unique_dir_str)))
        )
        if should_probe_edited and edited_dir_str and clip_stem:
            e_root = Path(edited_dir_str)
            if e_root.exists():
                for cand in e_root.rglob("*"):
                    if cand.is_dir() and cand.name.lower() == clip_stem and _dir_has_imgs(cand):
                        src = cand
                        auto_upgraded_note = self._tr('Automatycznie wykryto przerobione klatki w: {}', 'Detected edited frames in {}').format(cand)
                        break

        if not src or not src.exists():
            return {"ok": False, "message": self._tr('Wskazany plik źródłowy lub folder klatek (PNG/JPG/JPEG) nie istnieje.',
                'Source file or frame folder (PNG/JPG/JPEG) does not exist.')}
        with self._task_lock:
            if self._task["running"]:
                return {"ok": False, "message": self._tr('Trwa inne zadanie FFmpeg — poczekaj chwilę.',
                    'Another FFmpeg task is running. Please wait.')}
        custom_out = str(payload.get("customOutDir") or "").strip()
        if custom_out:
            dst = Path(custom_out) / Path(payload["relPath"]).name
        else:
            dst = self._get_movie_root(payload.get("gameDir", "")) / payload["relPath"]
        self._cancel_event.clear()
        self._set_task(
            running=True,
            progress=20,
            message=self._tr('Konwertowanie {}...', 'Converting {}...').format(src.name),
            logs=[auto_upgraded_note] if auto_upgraded_note else [],
            error=None,
            analysis=None,
        )

        def worker():
            if src.is_dir() and not (src / "frame_map.json").exists() and unique_dir_str:
                u_root = Path(unique_dir_str)
                if u_root.exists():
                    stem_low = src.name.lower()
                    for cand_map in u_root.rglob("frame_map.json"):
                        if cand_map.parent.name.lower() == stem_low:
                            try:
                                shutil.copy2(cand_map, src / "frame_map.json")
                                self._append_log(self._tr('Automatycznie skopiowano frame_map.json z {}',
                                    'Automatically copied frame_map.json from {}').format(cand_map.parent.name))
                            except OSError:
                                pass
                            break
            ok, msg = convert_to_game_mp4(
                src,
                dst,
                int(payload["width"]),
                int(payload["height"]),
                float(payload["fps"]),
                bool(payload["greenScreen"]),
                bool(payload["hasAudio"]),
                bool(payload["chromaRemove"]),
                cancel_event=self._cancel_event,
                register_proc=self._register_proc,
            )
            if msg == "CANCELLED" or self._cancel_event.is_set():
                self._set_task(running=False, message=self._tr('Przerwano konwersję na żądanie użytkownika.', 'Conversion canceled by user.'), error=None)
            elif ok:
                self._append_log(self._tr('Zapisano: {}', 'Saved: {}').format(dst))
                self._set_task(running=False, progress=100, message=self._tr('Gotowe! Zapisano {}', 'Finished saving {}').format(dst))
            else:
                self._set_task(running=False, progress=0, message=self._tr('Błąd FFmpeg: {}', 'FFmpeg error: {}').format(msg), error=msg)

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "message": self._tr('Konwertuję {} przez FFmpeg...', 'Converting {} with FFmpeg...').format(src.name)}

    def batch_convert_ffmpeg(self, payload: dict):
        root_src = Path(payload.get("srcRoot", ""))
        if not root_src.exists():
            return {"ok": False, "message": self._tr('Wskazany folder wsadowy nie istnieje.', 'Batch folder does not exist.')}
        with self._task_lock:
            if self._task["running"]:
                return {"ok": False, "message": self._tr('Trwa inne zadanie FFmpeg — poczekaj chwilę.',
                    'Another FFmpeg task is running. Please wait.')}
        catalog = payload.get("catalog", [])
        custom_out = str(payload.get("customOutDir") or "").strip()
        unique_dir_str = str(payload.get("uniqueDir") or "").strip()
        movie_root = self._get_movie_root(payload.get("gameDir", ""), custom_out)
        chroma_remove = bool(payload.get("chromaRemove", False))
        self._cancel_event.clear()
        self._set_task(
            running=True,
            progress=5,
            message=self._tr('Dopasowywanie plików do katalogu...', 'Matching files to the catalog...'),
            logs=[],
            error=None,
            analysis=None,
        )

        def worker():
            try:
                img_exts = {".png", ".jpg", ".jpeg", ".webp"}
                u_maps: dict[str, Path] = {}
                if unique_dir_str and Path(unique_dir_str).exists():
                    for cand_map in Path(unique_dir_str).rglob("frame_map.json"):
                        u_maps[cand_map.parent.name.lower()] = cand_map

                def _dir_has_images(folder: Path) -> bool:
                    return any(p.is_file() and p.suffix.lower() in img_exts for p in folder.iterdir())

                matches = []
                for meta in catalog:
                    stem = Path(meta["path"]).stem
                    cand_file = next(root_src.rglob(f"{stem}.mp4"), None)
                    cand_dir = next(
                        (p for p in root_src.rglob(stem) if p.is_dir() and _dir_has_images(p)),
                        None,
                    )
                    src_item = cand_file or cand_dir
                    if src_item:
                        matches.append((src_item, meta))

                if not matches:
                    self._set_task(
                        running=False,
                        progress=0,
                        message=self._tr('Nie znaleziono żadnych plików .mp4 ani folderów zawierających przerobione klatki PNG/JPG.',
                            'No MP4 files or folders with edited PNG/JPG frames found.'),
                        error=self._tr('Brak dopasowań', 'No matches'),
                    )
                    return

                for idx, (src_item, meta) in enumerate(matches, 1):
                    if self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano konwersję po {}/{} klipach.', 'Conversion stopped after {}/{} clips.').format(idx - 1, len(matches)),
                            error=None,
                        )
                        return
                    if src_item.is_dir() and not (src_item / "frame_map.json").exists():
                        fallback_map = u_maps.get(src_item.name.lower())
                        if fallback_map:
                            try:
                                shutil.copy2(fallback_map, src_item / "frame_map.json")
                            except OSError:
                                pass
                    dst = movie_root / meta["path"]
                    pct = int((idx / len(matches)) * 100)
                    self._set_task(progress=pct, message=self._tr('[{}/{}] Konwertuję {}...', '[{}/{}] Converting {}...').format(idx, len(matches), src_item.name))
                    ok, msg = convert_to_game_mp4(
                        src_item,
                        dst,
                        int(meta["width"]),
                        int(meta["height"]),
                        float(meta["fps"]),
                        bool(meta["needsGreenScreen"]),
                        bool(meta.get("hasAudio", True)),
                        chroma_remove,
                        cancel_event=self._cancel_event,
                        register_proc=self._register_proc,
                    )
                    if msg == "CANCELLED" or self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano konwersję po {}/{} klipach.', 'Conversion stopped after {}/{} clips.').format(idx - 1, len(matches)),
                            error=None,
                        )
                        return
                    if ok:
                        self._append_log(f"OK -> {meta['path']}")
                    else:
                        self._append_log(self._tr('BŁĄD ({}): {}', 'ERROR ({}): {}').format(src_item.name, msg))

                self._set_task(
                    running=False,
                    progress=100,
                    message=self._tr('Zakończono konwersję wsadową! Przetworzono klipów: {} -> {}',
                        'Batch conversion complete. Clips processed: {} → {}').format(len(matches), movie_root),
                )
            except Exception as exc:
                self._set_task(running=False, progress=0, message=self._tr('Błąd: {}', 'Error: {}').format(exc), error=str(exc))

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "message": self._tr('Rozpoczęto masową konwersję...', 'Started batch conversion...')}

    def read_discovered_videos(self, game_dir: str = ""):
        cand = None
        w64 = resolve_win64_dir(game_dir)
        if w64:
            for mod_folder in ("WolfRuntime", "MovieSwap"):
                auto_file = w64 / "ue4ss" / "Mods" / mod_folder / "discovered_videos.txt"
                if auto_file.exists():
                    cand = auto_file
                    break
        if not cand:
            chosen = self.pick_file(self._tr('Wybierz discovered_videos.txt', 'Select discovered_videos.txt'), self._tr('Plik tekstowy', 'Text file'), "*.txt")
            if not chosen:
                return {"ok": False, "lines": [], "message": self._tr('Anulowano wybór pliku.', 'File selection canceled.')}
            cand = Path(chosen)
        try:
            lines = [
                ln.strip().lstrip("./")
                for ln in cand.read_text(encoding="utf-8", errors="ignore").splitlines()
                if ln.strip().lower().endswith(".mp4")
            ]
            return {"ok": True, "lines": lines, "path": str(cand)}
        except OSError as exc:
            return {"ok": False, "lines": [], "message": self._tr('Nie można odczytać pliku {}: {}', 'Cannot read file {}: {}').format(cand, exc)}

    def _shared_ecosystem_config_path(self) -> Path:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        cfg_dir = Path(base) / "WolfModEcosystem"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        return cfg_dir / "config.json"

    def _user_prefs_path(self) -> Path:
        return self._shared_ecosystem_config_path().parent / "wms_prefs.json"

    def _get_saved_game_dir(self) -> str | None:
        try:
            prefs = self.load_user_prefs()
            gd = _clean_pasted_path(prefs.get("gameDir") or "")
            if gd and Path(gd).exists():
                return gd
        except Exception:
            pass
        return None

    def load_user_prefs(self):
        try:
            p = self._user_prefs_path()
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def save_user_prefs(self, patch: dict):
        if not isinstance(patch, dict):
            return {"ok": False, "message": self._tr('Nieprawidłowy format ustawień.', 'Invalid settings format.')}
        try:
            p = self._user_prefs_path()
            cur = self.load_user_prefs()
            cur.update(patch)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(p)
            if "lang" in patch and str(patch.get("lang") or "").strip().lower() in ("en", "pl"):
                try:
                    cfg_path = self._shared_ecosystem_config_path()
                    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
                    if not isinstance(cfg, dict):
                        cfg = {}
                    cfg["lang"] = str(patch["lang"]).strip().lower()
                    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
            if "gameDir" in patch and str(patch.get("gameDir") or "").strip():
                try:
                    cfg_path = self._shared_ecosystem_config_path()
                    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
                    if not isinstance(cfg, dict):
                        cfg = {}
                    clean_gd = _clean_pasted_path(patch["gameDir"])
                    if clean_gd and clean_gd != cfg.get("wmsGameDir"):
                        cfg["wmsGameDir"] = clean_gd
                        cfg["wmsGameDirUpdatedAt"] = time.time()
                    cfg["lastGameDir"] = clean_gd
                    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "message": self._tr('Nie udało się zapisać ustawień: {}', 'Could not save settings: {}').format(exc)}

    def get_shared_wml_dir(self):
        saved_lib = ""
        try:
            cfg_path = self._shared_ecosystem_config_path()
            if cfg_path.exists():
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                saved_lib = str(data.get("wmlLibraryDir") or "").strip()
                if saved_lib and (Path(saved_lib).exists() or Path(saved_lib).parent.exists()):
                    return {"ok": True, "wmlLibraryDir": saved_lib}
        except Exception:
            pass
        # Fallback: check sibling Wolf Mod Loader / Loader folders
        parent = get_app_dir().parent
        for sibling in (
            parent / "Wolf Mod Loader" / "Data" / "Library",
            parent / "Wolf Mod Loader" / "Library",
            parent / "Loader" / "Data" / "Library",
            parent / "Loader" / "Library",
        ):
            if sibling.exists() or sibling.parent.exists():
                return {"ok": True, "wmlLibraryDir": str(sibling)}
        if saved_lib:
            return {"ok": True, "wmlLibraryDir": saved_lib}
        return {"ok": True, "wmlLibraryDir": None}

    def set_shared_wml_dir(self, dir_path: str):
        try:
            clean = str(dir_path or "").strip()
            if not clean:
                return {"ok": False, "wmlLibraryDir": None, "message": self._tr('Brak ścieżki.', 'No path supplied.')}
            p = Path(clean)
            p.mkdir(parents=True, exist_ok=True)
            cfg_path = self._shared_ecosystem_config_path()
            data = {}
            if cfg_path.exists():
                try:
                    data = json.loads(cfg_path.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            data["wmlLibraryDir"] = str(p.resolve())
            cfg_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            return {"ok": True, "wmlLibraryDir": str(p.resolve())}
        except Exception as exc:
            return {"ok": False, "wmlLibraryDir": None, "message": str(exc)}

    def probe_audio_info(self, file_path: str):
        clean = _clean_pasted_path(file_path)
        if not clean:
            return {"ok": False, "message": self._tr('Brak ścieżki pliku audio.', 'No audio file path supplied.')}
        p = Path(clean)
        if not p.exists() or not p.is_file():
            return {"ok": False, "message": self._tr('Plik audio nie istnieje.', 'Audio file does not exist.')}
        url = MEDIA_SERVER.build_url(p)
        size_kb = round(p.stat().st_size / 1024.0, 1)
        duration_sec = None
        sample_rate = None
        channels = None
        codec = p.suffix.lstrip(".").lower()
        ff = find_ffmpeg()
        if ff:
            creationflags = 0x08000000 if os.name == "nt" else 0
            proc = subprocess.run(
                [ff, "-hide_banner", "-i", str(p)],
                capture_output=True,
                text=True,
                creationflags=creationflags,
            )
            txt = proc.stderr or ""
            m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
            if m_dur:
                duration_sec = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
            m_aud = re.search(
                r"Audio:\s*([a-zA-Z0-9_]+).*?(\d+)\s*Hz,\s*(mono|stereo|quad|\d+(?:\.\d+)?(?:\s*channels)?)",
                txt,
                re.IGNORECASE,
            )
            if m_aud:
                codec = m_aud.group(1)
                sample_rate = int(m_aud.group(2))
                ch_txt = m_aud.group(3).lower()
                if ch_txt == "mono" or ch_txt.startswith("1 "):
                    channels = 1
                elif ch_txt == "stereo" or ch_txt.startswith("2 "):
                    channels = 2
                elif ch_txt == "quad":
                    channels = 4
                else:
                    m_num = re.match(r"(\d+)", ch_txt)
                    channels = int(m_num.group(1)) if m_num else 2
        return {
            "ok": True,
            "url": url,
            "durationSec": duration_sec,
            "sampleRate": sample_rate,
            "channels": channels,
            "codec": codec,
            "sizeKb": size_kb,
        }

    def normalize_audio_file(self, payload: dict):
        src_clean = _clean_pasted_path(payload.get("srcPath") or "")
        src_path = Path(src_clean) if src_clean else Path("")
        if not src_clean or not src_path.exists() or not src_path.is_file():
            return {"ok": False, "message": self._tr('Plik źródłowy audio nie istnieje.', 'Source audio file does not exist.')}
        out_fmt = "ogg" if str(payload.get("outFormat") or "wav").lower() == "ogg" else "wav"
        do_norm = bool(payload.get("normalize", True))
        gain_db = float(payload.get("gainDb", 0))
        target_key = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(payload.get("targetKey") or "voice")).strip("_") or "voice"

        out_dir = get_data_dir() / "AudioOutput"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_name = _sanitize_filename_py(f"{target_key}_{src_path.stem}.{out_fmt}", f"voice.{out_fmt}")
        dst = out_dir / out_name

        af_chain = []
        if do_norm:
            af_chain.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        if abs(gain_db) >= 0.1:
            af_chain.append(f"volume={gain_db:.1f}dB")

        args = ["-i", str(src_path), "-vn", "-ar", "48000", "-ac", "2"]
        if af_chain:
            args.extend(["-af", ",".join(af_chain)])
        if out_fmt == "ogg":
            args.extend(["-c:a", "libvorbis", "-q:a", "6", str(dst)])
        else:
            args.extend(["-c:a", "pcm_s16le", str(dst)])

        ok, msg = run_ffmpeg(args)
        if not ok:
            return {"ok": False, "message": self._tr('Błąd FFmpeg: {}', 'FFmpeg error: {}').format(msg)}

        info = self.probe_audio_info(str(dst))
        return {
            "ok": True,
            "outPath": str(dst),
            "filename": out_name,
            "url": info.get("url"),
            "durationSec": info.get("durationSec"),
            "sizeKb": info.get("sizeKb"),
            "message": self._tr('Znormalizowano audio (48 kHz {}): {}', 'Normalized audio (48 kHz {}): {}').format(out_fmt.upper(), dst),
        }

    def scan_audio_workspace(self, folder_path: str):
        clean = _clean_pasted_path(folder_path)
        if not clean:
            return {"ok": False, "folder": "", "files": [], "folders": [], "message": self._tr('Wskaż folder z plikami audio.', 'Select a folder containing audio files.')}
        root = Path(clean)
        if not root.exists() or not root.is_dir():
            return {"ok": False, "folder": clean, "files": [], "folders": [], "message": self._tr('Wskazany folder audio nie istnieje.', 'Selected audio folder does not exist.')}

        audio_exts = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac", ".opus"}
        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", ".venv_wms", ".venv_wml", "_internal"}
        items = []
        folder_set = set()
        try:
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_dirs and not d.startswith(".venv")]
                for fname in sorted(filenames):
                    ext = Path(fname).suffix.lower()
                    if ext not in audio_exts:
                        continue
                    fp = Path(dirpath) / fname
                    try:
                        rel = fp.relative_to(root).as_posix()
                        parent_rel = fp.parent.relative_to(root).as_posix()
                        folder_label = "" if parent_rel == "." else parent_rel
                        size_kb = round(fp.stat().st_size / 1024.0, 1)
                        url = MEDIA_SERVER.build_url(fp)
                        if folder_label:
                            folder_set.add(folder_label)
                        items.append(
                            {
                                "name": fname,
                                "relPath": rel,
                                "folder": folder_label,
                                "fullPath": str(fp.resolve()),
                                "ext": ext.lstrip(".").upper(),
                                "sizeKb": size_kb,
                                "url": url,
                            }
                        )
                        if len(items) >= 3000:
                            break
                    except Exception:
                        continue
                if len(items) >= 3000:
                    break
        except OSError as exc:
            return {"ok": False, "folder": str(root), "files": [], "folders": [], "message": self._tr('Nie można przeskanować folderu: {}', 'Could not scan folder: {}').format(exc)}

        return {
            "ok": True,
            "folder": str(root.resolve()),
            "files": items,
            "folders": sorted(folder_set),
            "truncated": len(items) >= 3000,
        }

    def compare_audio_files(self, payload: dict):
        """
        Porównuje oryginał (06_Audio_Z_Gry) z przerobionym plikiem (07_Gotowe_Audio) pod kątem:
        1) pokrycia timingu i obwiedni mowy (kiedy postać mówi i milczy),
        2) konturu intonacji (względne skoki tonu F0 w półtonach — odporne na stałe przesunięcie barwy RVC),
        3) zgodności czasu trwania.
        Zwraca wynik 0..100% oraz kategorię 'good' (>=75%), 'warn' (55..74.9%) lub 'bad' (<55%).
        """
        orig_clean = _clean_pasted_path(payload.get("origPath") or "")
        mod_clean = _clean_pasted_path(payload.get("modPath") or "")
        if not orig_clean or not mod_clean:
            return {"ok": False, "message": self._tr('Brak ścieżek do porównania.', 'No paths supplied for comparison.')}
        p_orig = Path(orig_clean)
        p_mod = Path(mod_clean)
        if not p_orig.is_file() or not p_mod.is_file():
            return {"ok": False, "message": self._tr('Jeden z plików audio nie istnieje.', 'One of the audio files does not exist.')}

        try:
            st_a = p_orig.stat()
            st_b = p_mod.stat()
            cache_key = (str(p_orig.resolve()).lower(), str(p_mod.resolve()).lower(), st_a.st_mtime_ns, st_b.st_mtime_ns)
        except Exception:
            cache_key = None

        cache_dict = getattr(self, "_audio_compare_cache", None)
        if cache_dict is None:
            cache_dict = {}
            self._audio_compare_cache = cache_dict
        if cache_key and cache_key in cache_dict:
            return cache_dict[cache_key]

        ff = find_ffmpeg()
        if not ff:
            return {"ok": False, "message": self._tr('Brak FFmpeg do analizy pokrycia audio.', 'FFmpeg is required for audio coverage analysis.')}

        res = _analyze_audio_pair_coverage(p_orig, p_mod, ff)
        if res.get("ok") and cache_key:
            if len(cache_dict) > 600:
                cache_dict.clear()
            cache_dict[cache_key] = res
        return res

    def mux_audio_to_mp4(self, payload: dict):
        vid_clean = _clean_pasted_path(payload.get("videoPath") or "")
        aud_clean = _clean_pasted_path(payload.get("audioPath") or "")
        vid_path = Path(vid_clean) if vid_clean else Path("")
        aud_path = Path(aud_clean) if aud_clean else Path("")
        if not vid_clean or not vid_path.exists() or not vid_path.is_file():
            return {"ok": False, "message": self._tr('Plik wideo .mp4 nie istnieje.', 'MP4 file does not exist.')}
        if not aud_clean or not aud_path.exists() or not aud_path.is_file():
            return {"ok": False, "message": self._tr('Plik audio nie istnieje.', 'Audio file does not exist.')}

        out_dir_str = _clean_pasted_path(payload.get("outDir") or "")
        if out_dir_str:
            out_dir = Path(out_dir_str)
            out_dir.mkdir(parents=True, exist_ok=True)
            safe_vid_name = _sanitize_filename_py(vid_path.name, "clip.mp4")
            dst = out_dir / safe_vid_name
            if dst.resolve() == vid_path.resolve():
                dst = out_dir / _sanitize_filename_py(f"{vid_path.stem}_audio.mp4", "clip_audio.mp4")
        else:
            dst = vid_path.with_name(_sanitize_filename_py(f"{vid_path.stem}_audio.mp4", "clip_audio.mp4"))

        do_norm = bool(payload.get("normalize", True))
        gain_db = float(payload.get("gainDb", 0))
        match_mode = str(payload.get("matchMode") or "shortest").lower()

        af_chain = []
        if do_norm:
            af_chain.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        if abs(gain_db) >= 0.1:
            af_chain.append(f"volume={gain_db:.1f}dB")

        args: list[str] = ["-i", str(vid_path)]
        if match_mode == "loop":
            args.extend(["-stream_loop", "-1"])
        args.extend(["-i", str(aud_path), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy"])
        if af_chain:
            args.extend(["-af", ",".join(af_chain)])
        args.extend([
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-shortest", str(dst),
        ])

        ok, msg = run_ffmpeg(args)
        if not ok:
            return {"ok": False, "message": self._tr('Błąd FFmpeg: {}', 'FFmpeg error: {}').format(msg)}

        size_kb = round(dst.stat().st_size / 1024.0, 1)
        out_url = MEDIA_SERVER.build_url(dst)
        return {
            "ok": True,
            "outPath": str(dst),
            "audioPreviewUrl": out_url,
            "videoPreviewUrl": out_url,
            "sizeKb": size_kb,
            "message": self._tr('Wklejono nową ścieżkę audio do MP4 (bez utraty jakości wideo): {}',
                'Replaced the MP4 audio track without re-encoding the video: {}').format(dst),
        }

    def scan_ready_mp4s_for_package(self, folder_path: str):
        clean = _clean_pasted_path(folder_path)
        p = Path(clean) if clean else Path("")
        if not clean or not p.exists() or not p.is_dir():
            return {"ok": False, "clips": [], "message": self._tr('Folder nie istnieje.', 'Folder does not exist.')}
        clips = []
        for mp4 in sorted(p.rglob("*.mp4")):
            rel_parts = list(mp4.relative_to(p).parts)
            low_parts = [part.lower() for part in rel_parts]
            if "movie" in low_parts:
                idx = low_parts.index("movie")
                rel = "/".join(["Bacchus", "Movie", *rel_parts[idx + 1 :]])
            elif len(rel_parts) >= 2:
                rel = "/".join(["Bacchus", "Movie", *rel_parts])
            else:
                rel = f"Bacchus/Movie/Fam/{mp4.name}"
            clips.append({
                "relPath": rel,
                "diskPath": str(mp4.resolve()),
                "sizeKb": round(mp4.stat().st_size / 1024.0, 1),
            })
        return {"ok": True, "rootDir": str(p), "clips": clips}

    @staticmethod
    def _strip_tool_affixes_py(raw_stem: str) -> str:
        s = str(raw_stem or "").strip()
        if not s:
            return ""
        changed = True
        guard = 0
        while changed and guard < 8:
            guard += 1
            prev = s
            s = re.sub(
                r"\s*[\(\[]\s*(?:rvc|applio|uvr|vocals?|out(?:put)?|converted|conv|norm(?:alized)?|fixed|edit(?:ed)?|mod(?:ded)?|new|final|upscaled?|comfy(?:ui)?|clean(?:ed)?|voice|ai|clone[d]?|remux|mux|copy|kopia|v\d+|\d+)\s*[\)\]]\s*$",
                "",
                s,
                flags=re.IGNORECASE,
            ).strip()
            s = re.sub(
                r"(?:[_\-\s]+(?:rvc|applio|uvr|vocals?|out(?:put)?|converted|conv|norm(?:alized)?|fixed|edit(?:ed)?|mod(?:ded)?|new|final|upscaled?|comfy(?:ui)?|clean(?:ed)?|voice|ai|clone[d]?|remux|mux|copy|kopia|v\d+))+$",
                "",
                s,
                flags=re.IGNORECASE,
            ).strip()
            s = re.sub(r"_\d{4,5}_?$", "", s).strip()
            s = re.sub(
                r"^(?:rvc|applio|out|output|mod|new|edited|edit|clean|converted)[_\-\s]+",
                "",
                s,
                flags=re.IGNORECASE,
            ).strip()
            changed = s != prev
        return s or str(raw_stem or "").strip()

    def _collect_ref_stems_py(self, ref_dir: Path, exts: set[str]) -> tuple[dict[str, str], dict[str, str], list[tuple[str, str]]]:
        exact_map: dict[str, str] = {}
        alnum_counts: dict[str, int] = {}
        alnum_map: dict[str, str] = {}
        stems_set: set[str] = set()
        if ref_dir and ref_dir.exists() and ref_dir.is_dir():
            for fp in ref_dir.rglob("*"):
                if not fp.is_file() or fp.suffix.lower() not in exts:
                    continue
                if fp.name.startswith(".") or fp.name.lower().endswith(".tmp"):
                    continue
                st = fp.stem
                if not st:
                    continue
                exact_map.setdefault(st.casefold(), st)
                stems_set.add(st)
                al = re.sub(r"[^a-z0-9]+", "", st.lower())
                if al:
                    alnum_counts[al] = alnum_counts.get(al, 0) + 1
                    alnum_map[al] = st
        unique_alnum = {k: v for k, v in alnum_map.items() if alnum_counts.get(k) == 1}
        stems_desc = sorted(((st.lower(), st) for st in stems_set), key=lambda x: len(x[0]), reverse=True)
        return exact_map, unique_alnum, stems_desc

    def _match_canonical_stem_py(
        self,
        raw_stem: str,
        exact_map: dict[str, str],
        unique_alnum: dict[str, str],
        stems_desc: list[tuple[str, str]],
    ) -> str:
        low_raw = raw_stem.casefold()
        if low_raw in exact_map:
            return exact_map[low_raw]
        cleaned = self._strip_tool_affixes_py(raw_stem)
        low_clean = cleaned.casefold()
        if low_clean in exact_map:
            return exact_map[low_clean]
        al = re.sub(r"[^a-z0-9]+", "", low_clean)
        if al and al in unique_alnum:
            return unique_alnum[al]
        for ref_low, ref_orig in stems_desc:
            if len(ref_low) >= 4 and low_clean.startswith(ref_low):
                tail = low_clean[len(ref_low) :]
                if not tail or tail[0] in ("_", "-", " ", "(", "[", "."):
                    return ref_orig
        return cleaned or raw_stem

    def scan_ready_textures_for_package(self, folder_path: str = ""):
        clean = _clean_pasted_path(folder_path)
        prefs = self.load_user_prefs()
        wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
        if not clean:
            clean = _clean_pasted_path(prefs.get("readyGalleryDir") or wp.get("readyTexturesDir") or "")
        if not clean:
            return {"ok": True, "rootDir": "", "items": []}
        root = Path(clean)
        if not root.exists() or not root.is_dir():
            return {"ok": True, "rootDir": str(root), "items": []}

        tex_exts = {".png", ".jpg", ".jpeg", ".webp"}
        ref_candidates = [
            root.parent / "05_Referencje" / "Tekstury_2D",
            Path(_clean_pasted_path(prefs.get("galleryDir") or wp.get("texturesDir") or ""))
            if (prefs.get("galleryDir") or wp.get("texturesDir"))
            else Path(""),
        ]
        ref_dir = next((c for c in ref_candidates if str(c) and c.exists() and c.is_dir()), Path(""))
        exact_map, unique_alnum, stems_desc = self._collect_ref_stems_py(ref_dir, tex_exts)

        items: list[dict] = []
        for fp in sorted(root.rglob("*")):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            if ext not in tex_exts:
                continue
            if fp.name.startswith(".") or fp.name.lower().endswith(".tmp"):
                continue
            rel = fp.relative_to(root).as_posix()
            canonical = self._match_canonical_stem_py(fp.stem, exact_map, unique_alnum, stems_desc)
            low_can = canonical.lower()
            if low_can in ("bar", "game"):
                slot_key = low_can
                out_name = f"{low_can}{ext}"
                target_pattern = low_can
            else:
                slot_key = f"custom_{low_can}"
                out_name = _sanitize_filename_py(f"{canonical}{ext}", fp.name)
                target_pattern = canonical
            try:
                raw_size = fp.stat().st_size
            except OSError:
                continue
            if raw_size <= 0:
                continue
            size_kb = round(raw_size / 1024.0, 1)
            items.append({
                "relPath": rel,
                "diskPath": str(fp.resolve()),
                "filename": out_name,
                "targetPattern": target_pattern,
                "slotKey": slot_key,
                "sizeKb": size_kb,
            })
        return {"ok": True, "rootDir": str(root), "items": items}

    def scan_ready_audio_for_package(self, folder_path: str = ""):
        clean = _clean_pasted_path(folder_path)
        prefs = self.load_user_prefs()
        wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
        if not clean:
            clean = _clean_pasted_path(prefs.get("audioReadyWorkspaceDir") or wp.get("readyAudioDir") or "")
        if not clean:
            return {"ok": True, "rootDir": "", "items": []}
        root = Path(clean)
        if not root.exists() or not root.is_dir():
            return {"ok": True, "rootDir": str(root), "items": []}

        aud_exts = {".wav", ".ogg", ".mp3", ".flac", ".m4a"}
        ref_candidates = [
            root.parent / "06_Audio_Z_Gry",
            Path(_clean_pasted_path(prefs.get("audioWorkspaceDir") or wp.get("audioDir") or ""))
            if (prefs.get("audioWorkspaceDir") or wp.get("audioDir"))
            else Path(""),
        ]
        ref_dir = next((c for c in ref_candidates if str(c) and c.exists() and c.is_dir()), Path(""))
        exact_map, unique_alnum, stems_desc = self._collect_ref_stems_py(ref_dir, aud_exts)

        items: list[dict] = []
        for fp in sorted(root.rglob("*")):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            if ext not in aud_exts:
                continue
            if fp.name.startswith(".") or fp.name.lower().endswith(".tmp"):
                continue
            rel = fp.relative_to(root).as_posix()
            canonical = self._match_canonical_stem_py(fp.stem, exact_map, unique_alnum, stems_desc)
            out_name = _sanitize_filename_py(f"{canonical}{ext}", fp.name)
            parent_name = fp.parent.name if fp.parent != root else ""
            low_rel = f"/{rel.lower()}"
            low_parent = parent_name.lower()
            if (
                "/se/" in low_rel
                or "/sfx/" in low_rel
                or "/efekty" in low_rel
                or "/soundeffect" in low_rel
                or low_parent in ("se", "sfx", "efekty", "soundeffects")
                or canonical.lower().startswith("se_")
            ):
                kind = "sfx"
            elif (
                "/bgm/" in low_rel
                or "/music/" in low_rel
                or "/muzyka" in low_rel
                or low_parent in ("bgm", "music", "muzyka")
                or canonical.lower().startswith("bgm_")
            ):
                kind = "bgm"
            else:
                kind = "voice"
            source_group = parent_name or ("SE" if kind == "sfx" else "BGM" if kind == "bgm" else "Voice")
            try:
                raw_size = fp.stat().st_size
            except OSError:
                continue
            if raw_size <= 0:
                continue
            size_kb = round(raw_size / 1024.0, 1)
            items.append({
                "relPath": rel,
                "diskPath": str(fp.resolve()),
                "filename": out_name,
                "targetKey": canonical,
                "kind": kind,
                "label": rel,
                "sourceGroup": source_group,
                "sizeKb": size_kb,
            })
        return {"ok": True, "rootDir": str(root), "items": items}

    def build_wolfmod_package(self, payload: dict):
        try:
            if not bool(payload.get("altAuthorized", False)):
                try:
                    man_obj = json.loads(str(payload.get("manifestJson") or "{}"))
                    if _is_reserved_author(str(man_obj.get("author") or "")):
                        return {"ok": False, "message": self._tr('Niedozwolona nazwa autora.', 'Author name is not allowed.')}
                except Exception:
                    pass
            default_name = _sanitize_filename_py(
                str(payload.get("defaultFilename") or "character_mod.wolfmod").strip(),
                "character_mod.wolfmod",
            )
            if not default_name.lower().endswith(".wolfmod"):
                default_name += ".wolfmod"
            send_to_wml = bool(payload.get("sendToWml", False))

            target_path: Path | None = None
            wml_copied_path: Path | None = None

            if send_to_wml:
                shared = self.get_shared_wml_dir()
                wml_dir_str = shared.get("wmlLibraryDir")
                if not wml_dir_str:
                    chosen_dir = self.pick_folder(self._tr('Wskaż folder biblioteki Wolf Mod Loadera (Library)',
                        'Select the Wolf Mod Loader library folder (Library)'))
                    if not chosen_dir:
                        return {"ok": False, "cancelled": True, "message": self._tr('Anulowano wybór biblioteki WML.', 'WML library selection canceled.')}
                    self.set_shared_wml_dir(chosen_dir)
                    wml_dir_str = chosen_dir
                wml_dir = Path(_clean_pasted_path(wml_dir_str))
                wml_dir.mkdir(parents=True, exist_ok=True)
                target_path = wml_dir / default_name
                wml_copied_path = target_path
            else:
                if not self._window:
                    return {"ok": False, "message": self._tr('Okno aplikacji nie jest gotowe.', 'Application window is not ready.')}
                save_res = self._window.create_file_dialog(
                    _dialog_enum("SAVE"),
                    save_filename=default_name,
                    file_types=("WolfMod Package (*.wolfmod)", self._tr('Wszystkie pliki (*.*)', 'All files (*.*)')),
                )
                if not save_res:
                    return {"ok": False, "cancelled": True, "message": self._tr('Anulowano zapis paczki.', 'Package save canceled.')}
                out_str = str(save_res[0]) if isinstance(save_res, (list, tuple)) else str(save_res)
                if not out_str.lower().endswith(".wolfmod"):
                    out_str += ".wolfmod"
                target_path = Path(out_str)

            target_path.parent.mkdir(parents=True, exist_ok=True)
            self._set_package_progress(
                True,
                2,
                "prepare",
                self._tr('Przygotowywanie i walidacja listy zasobów paczki .wolfmod...',
                    'Preparing and validating .wolfmod assets...'),
                target_path.name,
                0,
                0,
            )
            manifest = json.loads(payload.get("manifestJson") or "{}")

            tex_items = payload.get("textures") or []
            man_textures = manifest.get("textures") or []
            if len(man_textures) != len(tex_items):
                raise ValueError(self._tr('Lista tekstur nie zgadza się z manifestem.', 'Texture list does not match the manifest.'))
            used_tex: set[str] = set()
            for item, tx in zip(man_textures, tex_items):
                original = _sanitize_filename_py(str(tx.get("filename") or item.get("file") or ""), "")
                disk = _clean_pasted_path(tx.get("diskPath") or "")
                if not original or not ((disk and Path(disk).is_file()) or tx.get("base64")):
                    raise ValueError(self._tr('Brak pliku tekstury: ', 'Missing texture: ') + original)
                name = original
                i = 1
                while name.casefold() in used_tex:
                    i += 1
                    name = f"{Path(original).stem}__wml{i}{Path(original).suffix}"
                used_tex.add(name.casefold())
                item["file"] = tx["filename"] = name
            manifest["textures"] = man_textures

            tracks = payload.get("audioItems") or []
            audio = manifest.get("audio") or []
            if len(audio) != len(tracks):
                raise ValueError(self._tr('Lista audio nie zgadza się z manifestem.', 'Audio list does not match the manifest.'))
            used = set()
            for item, track in zip(audio, tracks):
                original = _sanitize_filename_py(str(track.get("filename") or ""), "")
                disk = _clean_pasted_path(track.get("diskPath") or "")
                if not original or not ((disk and Path(disk).is_file()) or track.get("base64")):
                    raise ValueError(self._tr('Brak pliku audio: ', 'Missing audio file: ') + original)
                name = original
                i = 1
                while name.casefold() in used:
                    i += 1
                    name = f"{Path(original).stem}__wml{i}{Path(original).suffix}"
                used.add(name.casefold())
                item["file"] = track["filename"] = name
                item["targetKey"] = item.get("targetKey") or Path(original).stem
                if disk and not item.get("sourceGroup"):
                    item["sourceGroup"] = Path(disk).parent.name
            manifest["audio"] = audio
            manifest["mediaVersion"] = 1
            payload["manifestJson"] = json.dumps(manifest, ensure_ascii=False, indent=2)

            movie_items = payload.get("movieFiles") or []
            pak_items = payload.get("pakFiles") or []
            text_items = payload.get("textItems") or []

            def _estimate_item_bytes(disk_str: str, b64_str: str | None, text_str: str | None = None) -> int:
                if disk_str:
                    try:
                        p_obj = Path(disk_str)
                        if p_obj.is_file():
                            return p_obj.stat().st_size
                    except OSError:
                        pass
                if b64_str:
                    return max(1, (len(b64_str) * 3) // 4)
                if text_str:
                    return max(1, len(text_str.encode("utf-8")))
                return 0

            total_files = len(tex_items) + len(tracks) + len(movie_items) + len(pak_items) + len(text_items)
            total_bytes = 0
            for tx in tex_items:
                total_bytes += _estimate_item_bytes(_clean_pasted_path(tx.get("diskPath") or ""), tx.get("base64"))
            for au in tracks:
                total_bytes += _estimate_item_bytes(_clean_pasted_path(au.get("diskPath") or ""), au.get("base64"))
            for mv in movie_items:
                total_bytes += _estimate_item_bytes(_clean_pasted_path(mv.get("diskPath") or ""), mv.get("base64"))
            for pk in pak_items:
                total_bytes += _estimate_item_bytes(_clean_pasted_path(pk.get("diskPath") or ""), pk.get("base64"))
            for tx_item in text_items:
                total_bytes += _estimate_item_bytes(
                    _clean_pasted_path(tx_item.get("diskPath") or ""),
                    tx_item.get("base64"),
                    tx_item.get("contentJson"),
                )

            done_files = 0
            done_bytes = 0
            last_emit_ts = 0.0
            _STORED_EXTS = {".mp4", ".m4v", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".ogg", ".mp3", ".binka", ".ucas"}

            def _fmt_mb(n_bytes: int) -> str:
                return f"{n_bytes / (1024 * 1024):.1f}"

            def _emit_pack_progress(phase_id: str, phase_msg: str, label: str, force: bool = False):
                nonlocal last_emit_ts
                now_m = time.monotonic()
                if not force and (now_m - last_emit_ts) < 0.1:
                    return
                last_emit_ts = now_m
                if total_bytes > 0:
                    ratio = min(1.0, done_bytes / total_bytes)
                elif total_files > 0:
                    ratio = min(1.0, done_files / total_files)
                else:
                    ratio = 1.0
                pct = 5 + int(ratio * 87)
                size_suffix = f" ({_fmt_mb(done_bytes)} / {_fmt_mb(total_bytes)} MB)" if total_bytes >= 1024 * 1024 else ""
                self._set_package_progress(
                    True,
                    pct,
                    phase_id,
                    phase_msg,
                    f"{label}{size_suffix}",
                    done_files,
                    total_files,
                    done_bytes,
                    total_bytes,
                )

            def _write_disk_tracked(zf_obj: zipfile.ZipFile, disk_path_str: str, arcname: str, phase_id: str, phase_msg: str):
                nonlocal done_bytes
                p_obj = Path(disk_path_str)
                ext = p_obj.suffix.lower()
                comp = zipfile.ZIP_STORED if ext in _STORED_EXTS else zipfile.ZIP_DEFLATED
                zinfo = zipfile.ZipInfo.from_file(p_obj, arcname)
                zinfo.compress_type = comp
                label = p_obj.name
                _emit_pack_progress(phase_id, phase_msg, label, force=False)
                with open(p_obj, "rb") as src_f, zf_obj.open(zinfo, "w", force_zip64=True) as dst_f:
                    while True:
                        chunk = src_f.read(2 * 1024 * 1024)
                        if not chunk:
                            break
                        dst_f.write(chunk)
                        done_bytes += len(chunk)
                        _emit_pack_progress(phase_id, phase_msg, label, force=False)

            def _write_bytes_tracked(zf_obj: zipfile.ZipFile, arcname: str, raw_bytes: bytes, phase_id: str, phase_msg: str):
                nonlocal done_bytes
                ext = Path(arcname).suffix.lower()
                comp = zipfile.ZIP_STORED if ext in _STORED_EXTS else zipfile.ZIP_DEFLATED
                zf_obj.writestr(arcname, raw_bytes, compress_type=comp)
                done_bytes += len(raw_bytes)
                _emit_pack_progress(phase_id, phase_msg, Path(arcname).name, force=False)

            tmp_path = target_path.with_name(f"{target_path.name}.tmp")
            try:
                self._set_package_progress(
                    True,
                    5,
                    "metadata",
                    self._tr('Zapisywanie manifestu wolfmod.json, reguł i okładki...',
                        'Saving wolfmod.json, rules and cover...'),
                    "wolfmod.json",
                    0,
                    total_files,
                    0,
                    total_bytes,
                )
                with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
                    zf.writestr("wolfmod.json", str(payload.get("manifestJson") or "{}"))
                    zf.writestr("runtime_rules.json", str(payload.get("runtimeRulesJson") or "{}"))
                    cover_b64 = payload.get("coverBase64")
                    if cover_b64:
                        zf.writestr("cover.png", base64.b64decode(cover_b64), compress_type=zipfile.ZIP_STORED)

                    for tx in tex_items:
                        fname = _sanitize_filename_py(str(tx.get("filename") or ""), "")
                        if not fname:
                            done_files += 1
                            continue
                        disk_p = _clean_pasted_path(tx.get("diskPath") or "")
                        if disk_p and Path(disk_p).is_file():
                            _write_disk_tracked(zf, disk_p, f"textures/{fname}", "textures", self._tr('Pakowanie tekstur 2D...', 'Packing 2D textures...'))
                        elif tx.get("base64"):
                            _write_bytes_tracked(zf, f"textures/{fname}", base64.b64decode(tx["base64"]), "textures", self._tr('Pakowanie tekstur 2D...', 'Packing 2D textures...'))
                        done_files += 1

                    for au in tracks:
                        fname = _sanitize_filename_py(str(au.get("filename") or ""), "")
                        if not fname:
                            done_files += 1
                            continue
                        disk_p = _clean_pasted_path(au.get("diskPath") or "")
                        if disk_p and Path(disk_p).is_file():
                            _write_disk_tracked(zf, disk_p, f"audio/{fname}", "audio", self._tr('Pakowanie ścieżek audio...', 'Packing audio tracks...'))
                        elif au.get("base64"):
                            _write_bytes_tracked(zf, f"audio/{fname}", base64.b64decode(au["base64"]), "audio", self._tr('Pakowanie ścieżek audio...', 'Packing audio tracks...'))
                        done_files += 1

                    for mv in movie_items:
                        rel = str(mv.get("relPath") or "").replace("\\", "/").lstrip("/")
                        if not rel or ".." in rel.split("/"):
                            done_files += 1
                            continue
                        disk_p = _clean_pasted_path(mv.get("diskPath") or "")
                        if disk_p and Path(disk_p).is_file():
                            _write_disk_tracked(zf, disk_p, f"movies/{rel}", "movies", self._tr('Pakowanie klipów MP4...', 'Packing MP4 clips...'))
                        elif mv.get("base64"):
                            _write_bytes_tracked(zf, f"movies/{rel}", base64.b64decode(mv["base64"]), "movies", self._tr('Pakowanie klipów MP4...', 'Packing MP4 clips...'))
                        done_files += 1

                    for pk in pak_items:
                        fname = _sanitize_filename_py(str(pk.get("filename") or ""), "")
                        if not fname:
                            done_files += 1
                            continue
                        disk_p = _clean_pasted_path(pk.get("diskPath") or "")
                        if disk_p and Path(disk_p).is_file():
                            _write_disk_tracked(zf, disk_p, f"paks/{fname}", "paks", self._tr('Pakowanie paczek ~mods (.pak)...', 'Packing ~mods packages (.pak)...'))
                        elif pk.get("base64"):
                            _write_bytes_tracked(zf, f"paks/{fname}", base64.b64decode(pk["base64"]), "paks", self._tr('Pakowanie paczek ~mods (.pak)...', 'Packing ~mods packages (.pak)...'))
                        done_files += 1

                    for tx_item in text_items:
                        rel = str(tx_item.get("relPath") or tx_item.get("file") or "").replace("\\", "/").lstrip("/")
                        if not rel or ".." in rel.split("/"):
                            done_files += 1
                            continue
                        disk_p = _clean_pasted_path(tx_item.get("diskPath") or "")
                        if disk_p and Path(disk_p).is_file():
                            _write_disk_tracked(zf, disk_p, f"texts/{rel}", "texts", self._tr('Pakowanie tekstów i dialogów...', 'Packing text and dialogue...'))
                        elif tx_item.get("contentJson"):
                            _write_bytes_tracked(zf, f"texts/{rel}", str(tx_item["contentJson"]).encode("utf-8"), "texts", self._tr('Pakowanie tekstów i dialogów...', 'Packing text and dialogue...'))
                        elif tx_item.get("base64"):
                            _write_bytes_tracked(zf, f"texts/{rel}", base64.b64decode(tx_item["base64"]), "texts", self._tr('Pakowanie tekstów i dialogów...', 'Packing text and dialogue...'))
                        done_files += 1

                self._set_package_progress(
                    True,
                    94,
                    "verify",
                    self._tr('Weryfikacja integralności archiwum .wolfmod...', 'Verifying .wolfmod archive integrity...'),
                    target_path.name,
                    total_files,
                    total_files,
                    total_bytes,
                    total_bytes,
                )
                with zipfile.ZipFile(tmp_path) as check_zip:
                    for kind in ("audio", "textures"):
                        for entry in manifest.get(kind) or []:
                            member = kind+"/"+entry["file"]
                            if check_zip.getinfo(member).file_size == 0:
                                raise ValueError(self._tr('Pusty plik: ', 'Empty file: ')+member)
                    for t_entry in manifest.get("texts") or []:
                        rel = str(t_entry.get("file") or "").replace("\\", "/").lstrip("/")
                        if rel:
                            member = "texts/" + rel
                            if check_zip.getinfo(member).file_size == 0:
                                raise ValueError(self._tr('Pusty plik tekstu: ', 'Empty text file: ') + member)

                self._set_package_progress(
                    True,
                    98,
                    "finalize",
                    self._tr('Zapisywanie gotowej paczki i powiadamianie Wolf Mod Loadera...',
                        'Saving the package and notifying Wolf Mod Loader...') if wml_copied_path else self._tr('Zapisywanie gotowej paczki na dysku...', 'Saving package to disk...'),
                    target_path.name,
                    total_files,
                    total_files,
                    total_bytes,
                    total_bytes,
                )
                tmp_path.replace(target_path)
            except Exception:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
                raise

            size_bytes = target_path.stat().st_size
            size_kb = round(size_bytes / 1024.0, 1)
            if wml_copied_path:
                try:
                    sig_path = wml_copied_path.parent / ".wml_inbox_signal.json"
                    sig_tmp = sig_path.with_name(f"{sig_path.name}.{os.getpid()}.tmp")
                    sig_payload = {
                        "filename": wml_copied_path.name,
                        "modId": str(manifest.get("id") or wml_copied_path.stem),
                        "name": str(manifest.get("name") or wml_copied_path.stem),
                        "version": str(manifest.get("version") or ""),
                        "sizeBytes": size_bytes,
                        "sentAt": time.time(),
                    }
                    sig_tmp.write_text(json.dumps(sig_payload, ensure_ascii=False, indent=2), encoding="utf-8")
                    os.replace(str(sig_tmp), str(sig_path))
                except Exception:
                    pass
            msg = (
                self._tr('Zapisano i wysłano paczkę .wolfmod do biblioteki Wolf Mod Loadera: {} ({} KB)',
                    'Saved and sent the .wolfmod package to Wolf Mod Loader: {} ({} KB)').format(target_path, size_kb)
                if wml_copied_path
                else self._tr('Wygenerowano paczkę .wolfmod: {} ({} KB)', 'Generated .wolfmod package: {} ({} KB)').format(target_path, size_kb)
            )
            return {
                "ok": True,
                "path": str(target_path),
                "wmlPath": str(wml_copied_path) if wml_copied_path else None,
                "sizeKb": size_kb,
                "message": msg,
            }
        except PermissionError:
            return {"ok": False, "message": self._tr('Brak uprawnień do zapisu paczki .wolfmod w wybranym folderze (lub plik jest otwarty w innym programie).',
                'Cannot write the .wolfmod package in the selected folder. Check permissions and whether the file is in use.')}
        except OSError as exc:
            return {"ok": False, "message": self._tr('Błąd zapisu na dysku podczas pakowania .wolfmod (sprawdź wolne miejsce i ścieżkę): {}',
                'Disk write failed during .wolfmod packaging. Check free space and the path: {}').format(exc)}
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd tworzenia paczki .wolfmod: {}', 'Could not build .wolfmod package: {}').format(exc)}
        finally:
            self._set_package_progress(False, 100, "done", "")

    # ------------------------------------------------------------------
    # UE5 Game Asset Extractor (PUKEY GODDESS SHOT TRICK / Drunken Goddess Reflux)
    # ------------------------------------------------------------------

    def get_extractor_env(self, game_dir: str = ""):
        prefs = self.load_user_prefs()
        eff_game = _clean_pasted_path(game_dir) or _clean_pasted_path(prefs.get("gameDir") or "") or (auto_detect_game_dir() or "")
        oodle = _find_oodle_dll(eff_game, prefs.get("oodleDllPath") or "")
        vgm = _find_vgmstream_cli(prefs.get("vgmstreamPath") or "", eff_game)
        game_root, content_dir, paks_dir, movies_dir = _resolve_game_content_dirs(eff_game)
        paks_summary = []
        if paks_dir and paks_dir.exists():
            for fp in sorted(paks_dir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in {".pak", ".utoc", ".ucas"}:
                    paks_summary.append({
                        "name": fp.name,
                        "path": str(fp.resolve()),
                        "ext": fp.suffix.lower(),
                        "sizeMb": round(fp.stat().st_size / (1024 * 1024), 2),
                    })
        return {
            "ok": True,
            "gameDir": eff_game,
            "gameRoot": str(game_root) if game_root else "",
            "contentDir": str(content_dir) if content_dir else "",
            "paksDir": str(paks_dir) if paks_dir else "",
            "moviesDir": str(movies_dir) if movies_dir else "",
            "ffmpegPath": find_ffmpeg(),
            "oodlePath": oodle,
            "retocPath": _find_retoc_exe(eff_game),
            "vgmstreamPath": vgm,
            "archiveFiles": paks_summary,
        }

    def pick_oodle_dll(self):
        chosen = self.pick_file(self._tr('Wskaż bibliotekę oo2core_9_win64.dll (np. z FModel\\Output\\.data)',
            'Select oo2core_9_win64.dll (e.g. from FModel\\Output\\.data)'), "Oodle DLL", "*.dll")
        if not chosen:
            return {"ok": False, "cancelled": True, "path": None}
        self.save_user_prefs({"oodleDllPath": chosen})
        return {"ok": True, "path": chosen}

    def pick_vgmstream_exe(self):
        chosen = self.pick_file(self._tr('Wskaż vgmstream-cli.exe (opcjonalnie do BinkA / Wwise .wem / CRI .hca)',
            'Select vgmstream-cli.exe (optional for BinkA / Wwise .wem / CRI .hca)'), "vgmstream CLI", "*.exe")
        if not chosen:
            return {"ok": False, "cancelled": True, "path": None}
        self.save_user_prefs({"vgmstreamPath": chosen})
        return {"ok": True, "path": chosen}

    def _extractor_scan_cache_path(self) -> Path:
        return self._user_prefs_path().with_name("extractor_scan_cache.json")

    @staticmethod
    def _compute_archives_signature(paks_dir: Path | None, movies_dir: Path | None) -> str:
        parts: list[str] = ["v4-texts"]
        if paks_dir and paks_dir.exists():
            for ext in ("*.pak", "*.utoc", "*.ucas"):
                for fp in sorted(paks_dir.glob(ext)):
                    try:
                        st = fp.stat()
                        parts.append(f"p:{fp.name.lower()}:{st.st_size}:{st.st_mtime_ns}")
                    except Exception:
                        parts.append(f"p:{fp.name.lower()}:err")
        if movies_dir and movies_dir.exists():
            m_count = 0
            m_total = 0
            m_max_mt = 0
            media_exts = {".mp4", ".bik", ".bk2", ".webm", ".wav", ".ogg", ".mp3", ".png", ".jpg"}
            try:
                for fp in movies_dir.rglob("*"):
                    if fp.is_file() and fp.suffix.lower() in media_exts:
                        st = fp.stat()
                        m_count += 1
                        m_total += st.st_size
                        if st.st_mtime_ns > m_max_mt:
                            m_max_mt = st.st_mtime_ns
            except Exception:
                pass
            parts.append(f"m:{m_count}:{m_total}:{m_max_mt}")
        return "|".join(parts)

    def _save_extractor_scan_cache(self, response: dict, full_assets: list[dict], signature: str) -> None:
        try:
            cache_path = self._extractor_scan_cache_path()
            payload = {
                "version": 4,
                "gameDir": response.get("gameDir") or "",
                "signature": signature,
                "savedAt": time.time(),
                "response": response,
                "fullAssets": full_assets,
            }
            tmp = cache_path.with_name(cache_path.name + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(cache_path)
        except Exception:
            pass

    def get_cached_scan_archives(self, game_dir: str = ""):
        """Zwraca ostatni wynik skanowania archiwów (z pamięci lub dysku), jeśli pliki gry nie zmieniły się."""
        clean_dir = _clean_pasted_path(game_dir or "")
        prefs = self.load_user_prefs()
        if not clean_dir:
            clean_dir = _clean_pasted_path(prefs.get("gameDir") or "") or (auto_detect_game_dir() or "")
        game_root, content_dir, paks_dir, movies_dir = _resolve_game_content_dirs(clean_dir)
        if not paks_dir and not movies_dir:
            return {"ok": False, "cached": False, "archives": [], "assets": []}

        sig = self._compute_archives_signature(paks_dir, movies_dir)
        norm_req = clean_dir.replace("\\", "/").rstrip("/").lower()

        def _refresh_tool_paths(resp: dict) -> dict:
            out = dict(resp)
            out["ffmpegPath"] = find_ffmpeg()
            out["oodlePath"] = _find_oodle_dll(clean_dir, prefs.get("oodleDllPath") or "")
            out["retocPath"] = _find_retoc_exe(clean_dir)
            out["vgmstreamPath"] = _find_vgmstream_cli(prefs.get("vgmstreamPath") or "", clean_dir)
            if (out["oodlePath"] or out["retocPath"]) and isinstance(out.get("warnings"), list):
                out["warnings"] = [w for w in out["warnings"] if "oo2core_9_win64.dll" not in str(w)]
            out["fromCache"] = True
            return out

        # 1. Fast path: in-memory cache from current session
        mem_resp = getattr(self, "_last_scan_response", None)
        mem_sig = getattr(self, "_last_scan_signature", "")
        if isinstance(mem_resp, dict) and mem_resp.get("ok") and mem_sig == sig:
            mem_gd = str(mem_resp.get("gameDir") or "").replace("\\", "/").rstrip("/").lower()
            if not norm_req or not mem_gd or mem_gd == norm_req:
                return _refresh_tool_paths(mem_resp)

        # 2. Disk cache: extractor_scan_cache.json
        try:
            cache_path = self._extractor_scan_cache_path()
            if not cache_path.exists():
                return {"ok": False, "cached": False, "archives": [], "assets": []}
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 4:
                return {"ok": False, "cached": False, "archives": [], "assets": []}
            if data.get("signature") != sig:
                return {"ok": False, "cached": False, "archives": [], "assets": []}
            cached_gd = str(data.get("gameDir") or "").replace("\\", "/").rstrip("/").lower()
            if norm_req and cached_gd and cached_gd != norm_req:
                return {"ok": False, "cached": False, "archives": [], "assets": []}
            resp = data.get("response")
            full_assets = data.get("fullAssets")
            if not isinstance(resp, dict) or not resp.get("ok") or not isinstance(full_assets, list):
                return {"ok": False, "cached": False, "archives": [], "assets": []}
            self._last_scan_assets = {a["id"]: a for a in full_assets if isinstance(a, dict) and "id" in a}
            self._last_scan_game_dir = data.get("gameDir") or clean_dir
            self._last_scan_response = resp
            self._last_scan_signature = sig
            return _refresh_tool_paths(resp)
        except Exception:
            return {"ok": False, "cached": False, "archives": [], "assets": []}

    def scan_game_archives(self, payload: dict):
        game_dir = _clean_pasted_path(payload.get("gameDir") or "")
        prefs = self.load_user_prefs()
        if not game_dir:
            game_dir = _clean_pasted_path(prefs.get("gameDir") or "") or (auto_detect_game_dir() or "")
        game_root, content_dir, paks_dir, movies_dir = _resolve_game_content_dirs(game_dir)
        if not paks_dir and not movies_dir:
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono folderu Content\\Paks ani Content\\Movies. Wskaż główny folder gry (np. Drunken Goddess Reflux lub PUKEY_GODDESS_SHOT_TRICK).',
                    'Could not find Content\\Paks or Content\\Movies. Select the game root or Binaries\\Win64.'),
                "archives": [],
                "assets": [],
            }

        oodle_path = _find_oodle_dll(game_dir, prefs.get("oodleDllPath") or "")
        vgm_path = _find_vgmstream_cli(prefs.get("vgmstreamPath") or "", game_dir)

        archives_info: list[dict] = []
        assets: list[dict] = []
        seen_ids: set[str] = set()
        warnings: list[str] = []
        pak_oodle = io_oodle = False

        # 1. Loose MP4s and loose assets in Content/Movies
        if movies_dir and movies_dir.exists():
            loose_count = 0
            for fp in sorted(movies_dir.rglob("*")):
                if not fp.is_file():
                    continue
                ext = fp.suffix.lower()
                if ext not in {".mp4", ".bik", ".bk2", ".webm", ".wav", ".ogg", ".mp3", ".png", ".jpg"}:
                    continue
                rel = fp.relative_to(movies_dir).as_posix()
                vpath = f"Content/Movies/{rel}"
                aid = f"loose::{str(fp.resolve()).lower()}"
                if aid in seen_ids:
                    continue
                seen_ids.add(aid)
                size_bytes = fp.stat().st_size
                meta = _classify_ue_asset(vpath, size_bytes)
                assets.append({
                    "id": aid,
                    "sourceType": "loose",
                    "archivePath": str(fp.resolve()),
                    "archiveName": "Content/Movies",
                    "vpath": vpath,
                    "filename": fp.name,
                    "ext": ext,
                    "sizeBytes": size_bytes,
                    "category": meta["category"],
                    "isFam": meta["isFam"],
                    "hasAudioHint": meta["hasAudioHint"],
                    "destFolder": meta["destFolder"],
                    "compression": "None",
                    "entryRef": str(fp.resolve()),
                })
                loose_count += 1
            if loose_count > 0:
                archives_info.append({
                    "name": self._tr('Content/Movies (luźne pliki)', 'Content/Movies (loose files)'),
                    "kind": "loose",
                    "sizeMb": 0,
                    "entriesCount": loose_count,
                    "compression": "None",
                    "status": "OK",
                })

        # 1b. Loose localization files in Content/Localization (if any)
        loc_dir = (content_dir / "Localization") if content_dir else None
        if loc_dir and loc_dir.exists():
            loose_loc_count = 0
            for fp in sorted(loc_dir.rglob("*")):
                if not fp.is_file():
                    continue
                ext = fp.suffix.lower()
                if ext not in {".locres", ".json", ".csv", ".txt", ".po"}:
                    continue
                rel = fp.relative_to(loc_dir).as_posix()
                proj_prefix = content_dir.parent.name if content_dir and content_dir.parent else "Game"
                vpath = f"{proj_prefix}/Content/Localization/{rel}"
                aid = f"loose::{str(fp.resolve()).lower()}"
                if aid in seen_ids:
                    continue
                seen_ids.add(aid)
                size_bytes = fp.stat().st_size
                meta = _classify_ue_asset(vpath, size_bytes)
                is_text_cat = meta["category"] == "text"
                assets.append({
                    "id": aid,
                    "sourceType": "loose",
                    "archivePath": str(fp.resolve()),
                    "archiveName": "Content/Localization",
                    "vpath": vpath,
                    "filename": fp.name,
                    "ext": ext,
                    "sizeBytes": size_bytes,
                    "category": meta["category"],
                    "isFam": meta["isFam"],
                    "hasAudioHint": False,
                    "destFolder": meta["destFolder"],
                    "compression": "None",
                    "entryRef": str(fp.resolve()),
                    "culture": _guess_text_culture(vpath) if is_text_cat else None,
                    "isEngineText": _is_engine_text_vpath(vpath) if is_text_cat else False,
                })
                loose_loc_count += 1
            if loose_loc_count > 0:
                archives_info.append({
                    "name": self._tr('Content/Localization (luźne pliki)', 'Content/Localization (loose files)'),
                    "kind": "loose",
                    "sizeMb": 0,
                    "entriesCount": loose_loc_count,
                    "compression": "None",
                    "status": "OK",
                })

        # 2. UE4/UE5 .pak archives
        if paks_dir and paks_dir.exists():
            for pak_file in sorted(paks_dir.glob("*.pak")):
                try:
                    reader = UEPakReader(pak_file)
                    reader.parse()
                    if any("oodle" in m.lower() for m in reader.compression_methods):
                        pak_oodle = True
                    archives_info.append({
                        "name": pak_file.name,
                        "kind": "pak",
                        "path": str(pak_file.resolve()),
                        "sizeMb": round(pak_file.stat().st_size / (1024 * 1024), 2),
                        "entriesCount": len(reader.entries),
                        "compression": ", ".join(m for m in reader.compression_methods if m) or "None",
                        "version": reader.version,
                        "encrypted": reader.index_encrypted,
                        "status": "ENCRYPTED" if reader.index_encrypted else "OK",
                    })
                    if reader.index_encrypted:
                        warnings.append(self._tr('{}: indeks jest zaszyfrowany AES.', '{}: the index is AES encrypted.').format(pak_file.name))
                    for entry in reader.entries:
                        vpath = entry["vpath"]
                        aid = f"pak::{pak_file.name}::{vpath.lower()}"
                        if aid in seen_ids:
                            continue
                        seen_ids.add(aid)
                        ext = Path(vpath).suffix.lower()
                        meta = _classify_ue_asset(vpath, entry["uncompressedSize"])
                        is_text_cat = meta["category"] == "text"
                        assets.append({
                            "id": aid,
                            "sourceType": "pak",
                            "archivePath": str(pak_file.resolve()),
                            "archiveName": pak_file.name,
                            "vpath": vpath,
                            "filename": Path(vpath).name,
                            "ext": ext,
                            "sizeBytes": entry["uncompressedSize"],
                            "category": meta["category"],
                            "isFam": meta["isFam"],
                            "hasAudioHint": meta["hasAudioHint"],
                            "destFolder": meta["destFolder"],
                            "compression": entry["compression"],
                            "entryRef": vpath,
                            "culture": _guess_text_culture(vpath) if is_text_cat else None,
                            "isEngineText": _is_engine_text_vpath(vpath) if is_text_cat else False,
                        })
                except Exception as exc:
                    archives_info.append({
                        "name": pak_file.name,
                        "kind": "pak",
                        "path": str(pak_file.resolve()),
                        "sizeMb": round(pak_file.stat().st_size / (1024 * 1024), 2),
                        "entriesCount": 0,
                        "compression": "?",
                        "status": f"ERR: {exc}",
                    })
                    warnings.append(f"{pak_file.name}: {exc}")

            # 3. UE5 IoStore .utoc + .ucas containers
            for utoc_file in sorted(paks_dir.glob("*.utoc")):
                ucas_file = utoc_file.with_suffix(".ucas")
                if not ucas_file.exists():
                    continue
                if utoc_file.stem.lower() == "global":
                    archives_info.append({
                        "name": f"{utoc_file.name} + .ucas",
                        "kind": "utoc",
                        "path": str(utoc_file.resolve()),
                        "sizeMb": round(ucas_file.stat().st_size / (1024 * 1024), 2),
                        "entriesCount": 0,
                        "compression": "Shader/Global",
                        "status": "GLOBAL",
                    })
                    continue
                try:
                    io_reader = UEIoStoreReader(utoc_file, ucas_file)
                    io_reader.parse()
                    if any("oodle" in m.lower() for m in io_reader.compression_methods):
                        io_oodle = True
                    archives_info.append({
                        "name": f"{utoc_file.name} + .ucas",
                        "kind": "utoc",
                        "path": str(utoc_file.resolve()),
                        "sizeMb": round(ucas_file.stat().st_size / (1024 * 1024), 2),
                        "entriesCount": len(io_reader.files),
                        "totalChunks": io_reader.entry_count,
                        "compression": ", ".join(m for m in io_reader.compression_methods if m) or "None",
                        "version": io_reader.version,
                        "encrypted": io_reader.is_encrypted,
                        "status": "ENCRYPTED" if io_reader.is_encrypted else "OK",
                    })
                    if io_reader.is_encrypted:
                        warnings.append(self._tr('{}: kontener IoStore jest zaszyfrowany AES.', '{}: the IoStore container is AES encrypted.').format(utoc_file.name))
                    elif io_reader.entry_count > 0 and not io_reader.files:
                        detail = f" ({io_reader.dir_index_error})" if io_reader.dir_index_error else ""
                        warnings.append(
                            self._tr('{}: wykryto {} chunków (TocVersion={}), ale nie odczytano drzewa DirectoryIndex{}.',
                                '{}: found {} chunks (TocVersion={}) but could not read DirectoryIndex{}.').format(utoc_file.name, io_reader.entry_count, io_reader.version, detail)
                        )
                    for fentry in io_reader.files:
                        vpath = fentry["vpath"]
                        ext = Path(vpath).suffix.lower()
                        # Skip .uexp/.ubulk duplicate entries when pairing automatically by PackageId
                        if ext in {".ubulk", ".uexp", ".uptnl"}:
                            continue
                        aid = f"utoc::{utoc_file.name}::{vpath.lower()}"
                        if aid in seen_ids:
                            continue
                        seen_ids.add(aid)
                        total_sz = fentry["size"] + fentry.get("bulkSize", 0)
                        meta = _classify_ue_asset(vpath, total_sz)
                        is_text_cat = meta["category"] == "text"
                        assets.append({
                            "id": aid,
                            "sourceType": "utoc",
                            "archivePath": str(utoc_file.resolve()),
                            "archiveName": utoc_file.name,
                            "vpath": vpath,
                            "filename": Path(vpath).name,
                            "ext": ext,
                            "sizeBytes": total_sz,
                            "hasBulk": fentry.get("bulkSize", 0) > 0,
                            "category": meta["category"],
                            "isFam": meta["isFam"],
                            "hasAudioHint": meta["hasAudioHint"],
                            "destFolder": meta["destFolder"],
                            "compression": io_reader.primary_compression,
                            "entryRef": str(fentry["tocIndex"]),
                            "culture": _guess_text_culture(vpath) if is_text_cat else None,
                            "isEngineText": _is_engine_text_vpath(vpath) if is_text_cat else False,
                        })
                except Exception as exc:
                    archives_info.append({
                        "name": f"{utoc_file.name} + .ucas",
                        "kind": "utoc",
                        "path": str(utoc_file.resolve()),
                        "sizeMb": round(ucas_file.stat().st_size / (1024 * 1024), 2),
                        "entriesCount": 0,
                        "compression": "?",
                        "status": f"ERR: {exc}",
                    })
                    warnings.append(f"{utoc_file.name}: {exc}")

        retoc_path = _find_retoc_exe(game_dir)
        repak_path = _find_repak_exe()
        if pak_oodle and not oodle_path and not repak_path:
            warnings.append(self._tr(
                "Kompresja Oodle w .pak wymaga oo2core_9_win64.dll lub repak.exe.",
                "Oodle-compressed .pak files require oo2core_9_win64.dll or repak.exe."))
        if io_oodle and not oodle_path and not retoc_path:
            warnings.append(
                self._tr('Wykryto kompresję Oodle w archiwach UE5 - wskaż plik oo2core_9_win64.dll lub umieść Wolf Mod Loader (retoc.exe) obok WMS, aby rozpakować zasoby z .ucas.',
                    'UE5 Oodle compression detected. Select oo2core_9_win64.dll or place Wolf Mod Loader (retoc.exe) beside WMS to extract .ucas assets.')
            )

        text_assets = [a for a in assets if a["category"] == "text"]
        game_text_assets = [a for a in text_assets if not a.get("isEngineText")]
        engine_text_assets = [a for a in text_assets if a.get("isEngineText")]
        game_cultures = sorted(
            {str(a.get("culture") or "").strip() for a in game_text_assets if a.get("culture") and str(a.get("culture")).lower() != "default"},
            key=lambda s: s.lower(),
        )
        all_cultures = sorted(
            {str(a.get("culture") or "").strip() for a in text_assets if a.get("culture") and str(a.get("culture")).lower() != "default"},
            key=lambda s: s.lower(),
        )

        counts = {
            "total": len(assets),
            "video": sum(1 for a in assets if a["category"] == "video"),
            "texture": sum(1 for a in assets if a["category"] == "texture"),
            "voice": sum(1 for a in assets if a["category"] == "voice"),
            "music_sfx": sum(1 for a in assets if a["category"] == "music_sfx"),
            "text": len(text_assets),
            "textGame": len(game_text_assets),
            "textEngine": len(engine_text_assets),
            "other": sum(1 for a in assets if a["category"] == "other"),
            "famVideoWithAudio": sum(1 for a in assets if a["category"] == "video" and a["isFam"]),
        }

        # Cache full scan list in memory + on disk so switching tabs or restarting app keeps scan results
        self._last_scan_assets = {a["id"]: a for a in assets}
        self._last_scan_game_dir = game_dir

        resp = {
            "ok": True,
            "gameDir": game_dir,
            "paksDir": str(paks_dir) if paks_dir else "",
            "moviesDir": str(movies_dir) if movies_dir else "",
            "ffmpegPath": find_ffmpeg(),
            "oodlePath": oodle_path,
            "retocPath": retoc_path,
            "vgmstreamPath": vgm_path,
            "needsOodle": pak_oodle or io_oodle,
            "repakPath": repak_path,
            "archives": archives_info,
            "counts": counts,
            "availableTextCultures": game_cultures if game_cultures else all_cultures,
            "availableAllTextCultures": all_cultures,
            "warnings": warnings,
            "truncated": len(assets) > 25000,
            "assets": assets[:25000],
            "fromCache": False,
        }
        sig = self._compute_archives_signature(paks_dir, movies_dir)
        self._last_scan_response = resp
        self._last_scan_signature = sig
        self._save_extractor_scan_cache(resp, assets, sig)
        return resp

    def extract_game_assets(self, payload: dict):
        """
        Asynchroniczna ekstrakcja zasobów z gry (MP4, Texture2D->PNG, Audio/Głosy Fam + Demux MP4)
        bezpośrednio do folderów ekosystemu Wolf Mod Studio (01_..06_).
        """
        with self._task_lock:
            if self._task["running"]:
                return {"ok": False, "message": self._tr('Trwa inne zadanie — poczekaj chwilę lub kliknij Zatrzymaj.',
                    'Another task is running. Wait or click Stop.')}

        game_dir = _clean_pasted_path(payload.get("gameDir") or "") or getattr(self, "_last_scan_game_dir", "")
        project_root_str = _clean_pasted_path(payload.get("projectRoot") or "")
        if not project_root_str:
            prefs = self.load_user_prefs()
            wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
            project_root_str = _clean_pasted_path(wp.get("projectRoot") or "")
        if not project_root_str:
            return {"ok": False, "message": self._tr('Wskaż lub utwórz najpierw folder projektu (utworzy foldery 01_..06_).',
                'Select or create a project folder first (creates folders 01–10).')}

        mode = str(payload.get("mode") or "all").strip().lower()
        selected_ids = set(payload.get("assetIds") or [])
        only_fam = bool(payload.get("onlyFam", False))
        demux_mp4_audio = bool(payload.get("demuxMp4Audio", True))
        skip_silent_mp4_audio = bool(payload.get("skipSilentMp4Audio", True))
        decode_textures = bool(payload.get("decodeTextures", True))
        raw_text_cultures = payload.get("textCultures")
        selected_text_cultures: set[str] = set()
        if isinstance(raw_text_cultures, list):
            for c in raw_text_cultures:
                cs = str(c or "").strip().lower()
                if cs and cs != "all":
                    selected_text_cultures.add(cs)
        include_engine_texts = bool(payload.get("includeEngineTexts", False))

        # Ensure ecosystem 01..10 directories exist and wire prefs immediately
        ws_res = self.create_workspace_folders(project_root_str)
        if not ws_res.get("ok"):
            return {"ok": False, "message": ws_res.get("message") or self._tr('Nie udało się utworzyć folderów 01–10.', 'Could not create folders 01–10.')}

        orig_dir = Path(ws_res["origDir"])
        textures_dir = Path(ws_res["texturesDir"])
        ready_textures_dir = Path(ws_res.get("readyTexturesDir") or (Path(project_root_str) / "08_Gotowe_Tekstury_2D"))
        audio_dir = Path(ws_res["audioDir"])
        ready_audio_dir = Path(ws_res.get("readyAudioDir") or (Path(project_root_str) / "07_Gotowe_Audio"))
        texts_dir = Path(ws_res.get("textsDir") or (Path(project_root_str) / "09_Teksty_Z_Gry"))
        ready_texts_dir = Path(ws_res.get("readyTextsDir") or (Path(project_root_str) / "10_Gotowe_Teksty"))
        ref_catalog_dir = Path(ws_res["refDir"]) / "Katalog_Gry"
        ref_catalog_dir.mkdir(parents=True, exist_ok=True)
        for sub_a in (
            "01_Dialogi_Bar",
            "02_Glosy_Fam",
            "03_Efekty_SFX",
            "04_Muzyka_BGM",
            "05_Audio_Z_MP4",
            "06_Surowe_Banki",
        ):
            (audio_dir / sub_a).mkdir(parents=True, exist_ok=True)
        self._mirror_audio_subfolders(audio_dir, ready_audio_dir)
        self._mirror_texture_subfolders(textures_dir, ready_textures_dir)
        self._mirror_text_subfolders(texts_dir, ready_texts_dir)

        # Ensure we have scanned assets
        cached_map: dict[str, dict] = getattr(self, "_last_scan_assets", {}) or {}
        if not cached_map:
            scan_res = self.scan_game_archives({"gameDir": game_dir})
            if not scan_res.get("ok"):
                return {"ok": False, "message": scan_res.get("message") or self._tr('Błąd skanowania archiwów gry.', 'Could not scan game archives.')}
            cached_map = getattr(self, "_last_scan_assets", {}) or {}

        all_assets = list(cached_map.values())

        def _text_asset_matches_filter(asset_obj: dict) -> bool:
            is_eng = (
                bool(asset_obj.get("isEngineText"))
                if "isEngineText" in asset_obj
                else _is_engine_text_vpath(str(asset_obj.get("vpath") or ""))
            )
            if is_eng and not include_engine_texts:
                return False
            if selected_text_cultures:
                cult = str(asset_obj.get("culture") or _guess_text_culture(str(asset_obj.get("vpath") or ""))).strip().lower()
                if cult not in {"default", "game"} and cult not in selected_text_cultures:
                    return False
            return True

        targets: list[dict] = []
        if selected_ids:
            targets = [cached_map[aid] for aid in selected_ids if aid in cached_map]
        else:
            for a in all_assets:
                cat = a["category"]
                if only_fam and not a["isFam"] and cat not in {"voice", "text"}:
                    continue
                if mode == "videos" and cat == "video":
                    targets.append(a)
                elif mode == "textures" and cat == "texture":
                    targets.append(a)
                elif mode == "audio" and (cat in {"voice", "music_sfx"} or (demux_mp4_audio and cat == "video")):
                    targets.append(a)
                elif mode == "mp4_demux" and cat == "video":
                    targets.append(a)
                elif mode == "texts" and cat == "text":
                    if _text_asset_matches_filter(a):
                        targets.append(a)
                elif mode == "all" and cat in {"video", "texture", "voice", "music_sfx", "text"}:
                    if cat == "text" and not _text_asset_matches_filter(a):
                        continue
                    targets.append(a)

        if mode == "texts" and not targets:
            return {
                "ok": False,
                "message": self._tr('Brak plików tekstowych pasujących do wybranego języka lub filtra (techniczne pliki Engine.locres są domyślnie pomijane). Zmień wybór języka lub zaznacz opcję dołączenia plików silnika UE.',
                    'No text files match this language or filter. Technical Engine.locres files are excluded.'),
            }

        prefs = self.load_user_prefs()
        oodle_path = _find_oodle_dll(game_dir, prefs.get("oodleDllPath") or "")
        vgm_path = _find_vgmstream_cli(prefs.get("vgmstreamPath") or "", game_dir)
        binkadec_path = _find_binkadec_exe(game_dir)
        retoc_path = _find_retoc_exe(game_dir)
        ff = find_ffmpeg()

        self._cancel_event.clear()
        self._set_task(
            running=True,
            progress=3,
            message=self._tr('Start ekstrakcji ({}) -> {}...', 'Starting extraction ({}) → {}...').format(mode, project_root_str),
            logs=[],
            error=None,
            analysis=None,
        )

        def worker():
            try:
                try:
                    oodle = _OodleDecompressor(oodle_path) if oodle_path else None
                except (OSError, AttributeError) as exc:
                    # A DLL can exist but be unusable (wrong architecture or missing export).
                    oodle = None
                    self._append_log(self._tr(
                        f"[UWAGA] Nie można załadować Oodle. Próba użycia narzędzi zapasowych: {exc}",
                        f"[WARNING] Could not load Oodle. Trying fallback tools: {exc}"))
                pak_cache: dict[str, UEPakReader] = {}
                utoc_cache: dict[str, UEIoStoreReader] = {}

                def _get_pak(p: str) -> UEPakReader:
                    if p not in pak_cache:
                        r = UEPakReader(Path(p))
                        r.parse()
                        pak_cache[p] = r
                    return pak_cache[p]

                def _get_utoc(p: str) -> UEIoStoreReader:
                    if p not in utoc_cache:
                        up = Path(p)
                        r = UEIoStoreReader(up, up.with_suffix(".ucas"))
                        r.parse()
                        utoc_cache[p] = r
                    return utoc_cache[p]

                stats = {
                    "videos": 0,
                    "texturesPng": 0,
                    "texturesRaw": 0,
                    "audioDecoded": 0,
                    "audioFromMp4": 0,
                    "audioRaw": 0,
                    "textsExtracted": 0,
                    "textEntriesCount": 0,
                    "skipped": 0,
                    "errors": 0,
                    "discoveredMp4s": [],
                    "voiceReportLines": [],
                }

                # Write full asset catalog index + voice candidates report into 05_Referencje/Katalog_Gry
                try:
                    voice_cands = [
                        a["vpath"]
                        for a in all_assets
                        if a["category"] in {"voice", "music_sfx"} or (a["category"] == "video" and a["isFam"])
                    ]
                    (ref_catalog_dir / "voice_candidates_report.txt").write_text(
                        "\n".join(voice_cands), encoding="utf-8"
                    )
                    (ref_catalog_dir / "game_assets_index.json").write_text(
                        json.dumps(
                            {
                                "gameDir": game_dir,
                                "totalAssets": len(all_assets),
                                "voiceCandidatesCount": len(voice_cands),
                                "paths": [a["vpath"] for a in all_assets],
                            },
                            indent=2,
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )
                except Exception:
                    pass

                total_items = max(1, len(targets))
                extracted_mp4_paths: list[Path] = []
                skipped_audio_logged = 0
                retoc_unpacked_dirs: dict[str, Path] = {}
                retoc_temp_roots: list[Path] = []

                cnt_audio = sum(1 for a in targets if a["category"] in {"voice", "music_sfx"})
                cnt_tex = sum(1 for a in targets if a["category"] == "texture")
                cnt_vid = sum(1 for a in targets if a["category"] == "video")
                cnt_txt = sum(1 for a in targets if a["category"] == "text")
                lang_note = self._tr(' | język={}', ' / language={}').format(','.join(sorted(selected_text_cultures))) if selected_text_cultures else ""
                self._append_log(
                    self._tr('[EKSTRAKTOR] Celów: {} (audio={}, tex={}, mp4={}, txt={}{}) | Oodle: {} | vgmstream: {} | binkadec: {} | retoc: {} | FFmpeg: {}',
                        '[EXTRACTOR] Targets: {} (audio={}, textures={}, mp4={}, text={}{}) / Oodle: {} / vgmstream: {} / binkadec: {} / retoc: {} / FFmpeg: {}').format(len(targets), cnt_audio, cnt_tex, cnt_vid, cnt_txt, lang_note, 'OK' if oodle else self._tr('BRAK', 'missing'), 'OK' if vgm_path else self._tr('brak', 'missing'), 'OK' if binkadec_path else self._tr('brak', 'missing'), 'OK' if retoc_path else self._tr('brak', 'missing'), 'OK' if ff else self._tr('BRAK', 'missing'))
                )

                needs_oodle_targets = any(
                    a.get("sourceType") == "utoc"
                    for a in targets
                )
                if not oodle and needs_oodle_targets:
                    if retoc_path:
                        self._append_log(
                            self._tr('[INFO] Brak oo2core_9_win64.dll — używam wykrytego retoc.exe ({}) jako zapasowego rozpakowywacza .ucas.',
                                '[INFO] Missing oo2core_9_win64.dll. Using retoc.exe ({}) as the .ucas fallback.').format(Path(retoc_path).name)
                        )
                    else:
                        self._append_log(
                            self._tr('[UWAGA] Brak biblioteki oo2core_9_win64.dll (Oodle) ani retoc.exe — wskaż oo2core_9_win64.dll (np. z FModel\\Output\\.data), aby rozpakować zasoby z .ucas.',
                                '[WARNING] Neither oo2core_9_win64.dll (Oodle) nor retoc.exe was found. Select oo2core_9_win64.dll (e.g. FModel\\Output\\.data) to extract .ucas assets.')
                        )

                def _get_retoc_dir(utoc_str: str) -> Path | None:
                    if utoc_str in retoc_unpacked_dirs:
                        cached_d = retoc_unpacked_dirs[utoc_str]
                        return cached_d if str(cached_d) and cached_d.is_dir() else None
                    if not retoc_path:
                        return None
                    tmp_dir = Path(tempfile.mkdtemp(prefix="wms_retoc_"))
                    retoc_temp_roots.append(tmp_dir)
                    out_dir = tmp_dir / "unpacked"
                    self._append_log(self._tr('[RETOC] Rozpakowywanie {} (może potrwać kilkanaście sekund)...',
                        '[RETOC] Unpacking {}. This can take a few seconds...').format(Path(utoc_str).name))
                    creationflags = 0x08000000 if os.name == "nt" else 0
                    try:
                        proc = subprocess.run(
                            [retoc_path, "unpack", utoc_str, str(out_dir)],
                            cwd=str(Path(retoc_path).parent),
                            capture_output=True,
                            creationflags=creationflags,
                            timeout=600,
                        )
                        if proc.returncode == 0 and out_dir.is_dir():
                            retoc_unpacked_dirs[utoc_str] = out_dir
                            return out_dir
                        err_txt = (proc.stderr or proc.stdout or b"").decode("utf-8", errors="replace").strip()
                        if err_txt:
                            self._append_log(self._tr('[RETOC BŁĄD] {}', '[RETOC ERROR] {}').format(err_txt[:300]))
                    except Exception as exc:
                        self._append_log(self._tr('[RETOC BŁĄD] {}', '[RETOC ERROR] {}').format(exc))
                    retoc_unpacked_dirs[utoc_str] = Path("")
                    return None

                def _read_from_retoc_dir(base_dir: Path, vpath_str: str) -> tuple[bytes | None, bytes | None]:
                    vp_clean = re.sub(r"^(?:\.\./)+", "", vpath_str.replace("\\", "/")).lstrip("/")
                    cands = [base_dir / vp_clean]
                    parts = vp_clean.split("/")
                    if len(parts) > 1:
                        cands.append(base_dir / "/".join(parts[1:]))
                    if len(parts) > 2:
                        cands.append(base_dir / "/".join(parts[2:]))
                    if parts and parts[0].lower() == "content":
                        cands.append(base_dir / "PUKEY_GODDESS_SHOT_TRICK" / vp_clean)
                    found_main: Path | None = None
                    for c in cands:
                        if c.is_file():
                            found_main = c
                            break
                    if not found_main:
                        return None, None
                    main_b = found_main.read_bytes()
                    bulk_b: bytes | None = None
                    for bsuf in (".ubulk", ".m.ubulk", ".uptnl"):
                        bp = found_main.with_suffix(bsuf)
                        if bp.is_file():
                            bulk_b = bp.read_bytes()
                            break
                    return main_b, bulk_b

                failed_textures = []
                for idx, asset in enumerate(targets, 1):
                    if self._cancel_event.is_set():
                        self._set_task(
                            running=False,
                            message=self._tr('Przerwano ekstrakcję po {}/{} zasobach.', 'Extraction stopped after {}/{} assets.').format(idx - 1, len(targets)),
                            error=None,
                        )
                        return

                    pct = min(92, max(5, int((idx / total_items) * 85)))
                    fname = asset["filename"]
                    cat = asset["category"]
                    vpath = asset["vpath"]
                    self._set_task(progress=pct, message=f"[{idx}/{len(targets)}] {fname}")

                    # For mp4_demux / audio mode, reuse already extracted MP4s if they exist in 01_Oryginalne_MP4
                    if mode in {"mp4_demux", "audio"} and cat == "video":
                        rel_mp4 = _normalize_movie_relpath(vpath)
                        existing_mp4 = orig_dir / rel_mp4
                        if existing_mp4.is_file():
                            extracted_mp4_paths.append(existing_mp4)
                            continue

                    # Read raw payload bytes (+ optional ubulk for UE5 IoStore)
                    payload_bytes: bytes | None = None
                    bulk_bytes: bytes | None = None
                    try:
                        stype = asset["sourceType"]
                        if stype == "loose":
                            lp = Path(asset["archivePath"])
                            if cat == "video":
                                rel_mp4 = _normalize_movie_relpath(vpath)
                                dst_mp4 = orig_dir / rel_mp4
                                dst_mp4.parent.mkdir(parents=True, exist_ok=True)
                                if not dst_mp4.exists() or dst_mp4.stat().st_size != lp.stat().st_size:
                                    shutil.copy2(lp, dst_mp4)
                                stats["videos"] += 1
                                stats["discoveredMp4s"].append(rel_mp4)
                                extracted_mp4_paths.append(dst_mp4)
                                continue
                            payload_bytes = lp.read_bytes()
                        elif stype == "pak":
                            pr = _get_pak(asset["archivePath"])
                            payload_bytes = pr.read_entry_bytes(asset["entryRef"], oodle)
                        elif stype == "utoc":
                            ur = _get_utoc(asset["archivePath"])
                            toc_idx = int(asset["entryRef"])
                            try:
                                payload_bytes, bulk_bytes = ur.read_package_with_bulk(toc_idx, oodle, vpath=vpath)
                            except Exception as read_exc:
                                if not oodle and retoc_path and "oodle" in str(read_exc).lower():
                                    rdir = _get_retoc_dir(asset["archivePath"])
                                    if rdir and str(rdir) and rdir.is_dir():
                                        payload_bytes, bulk_bytes = _read_from_retoc_dir(rdir, vpath)
                                    else:
                                        raise
                                else:
                                    raise
                    except Exception as exc:
                        stats["errors"] += 1
                        if stats["errors"] <= 20:
                            self._append_log(self._tr('[BŁĄD] {}: {}', '[ERROR] {}: {}').format(fname, exc))
                        continue

                    if not payload_bytes and not bulk_bytes:
                        stats["skipped"] += 1
                        continue

                    # Route by category (isolated per asset so one corrupted item never aborts the whole batch)
                    try:
                        if cat == "video":
                            rel_mp4 = _normalize_movie_relpath(vpath)
                            dst_mp4 = orig_dir / rel_mp4
                            dst_mp4.parent.mkdir(parents=True, exist_ok=True)
                            dst_mp4.write_bytes(payload_bytes or b"")
                            stats["videos"] += 1
                            stats["discoveredMp4s"].append(rel_mp4)
                            extracted_mp4_paths.append(dst_mp4)
                            self._append_log(f"[MP4 -> 01_] {rel_mp4}")

                        elif cat == "texture":
                            ext = asset["ext"]
                            sub_rel = _clean_asset_subfolder(vpath)
                            out_folder = textures_dir / sub_rel
                            out_folder.mkdir(parents=True, exist_ok=True)
                            stem = _sanitize_filename_py(Path(fname).stem, "tex")
                            if ext in {".png", ".jpg", ".jpeg", ".webp"}:
                                out_p = out_folder / f"{stem}{ext}"
                                out_p.write_bytes(payload_bytes or b"")
                                stats["texturesPng"] += 1
                                self._append_log(f"[IMG -> 05_] {out_p.name}")
                            elif ext in {".dds", ".tga"} and ff:
                                tmp_in = out_folder / f"_tmp_{stem}{ext}"
                                out_png = out_folder / f"{stem}.png"
                                tmp_in.write_bytes(payload_bytes or b"")
                                ok_c, _ = run_ffmpeg(["-i", str(tmp_in), "-frames:v", "1", str(out_png)], self._cancel_event, self._register_proc)
                                tmp_in.unlink(missing_ok=True)
                                if ok_c and out_png.exists():
                                    stats["texturesPng"] += 1
                                    self._append_log(f"[PNG -> 05_] {out_png.name}")
                                else:
                                    stats["texturesRaw"] += 1
                            elif decode_textures:
                                out_png = out_folder / f"{stem}.png"
                                ok_t, t_msg = _decode_ue_texture_to_png(
                                    payload_bytes or b"",
                                    bulk_bytes,
                                    out_png,
                                    ff,
                                    cancel_event=self._cancel_event,
                                    register_proc=self._register_proc,
                                )
                                if ok_t:
                                    stats["texturesPng"] += 1
                                    self._append_log(f"[PNG -> 05_] {sub_rel}/{out_png.name} ({t_msg})")
                                else:
                                    stats["skipped"] += 1
                                    # Sprite/material packages usually contain no texture data.
                                    if _UE_TEX_FMT_RE.search(payload_bytes or b""):
                                        failed_textures.append(f"{vpath}: {t_msg}")
                                        if len(failed_textures) <= 10:
                                            self._append_log(self._tr('[POMINIĘTO TEX] {}: {}', '[SKIPPED TEXTURE] {}: {}').format(fname, t_msg))
                            else:
                                (out_folder / f"{stem}.uasset").write_bytes(payload_bytes or b"")
                                if bulk_bytes:
                                    (out_folder / f"{stem}.ubulk").write_bytes(bulk_bytes)
                                stats["texturesRaw"] += 1

                        elif cat in {"voice", "music_sfx"}:
                            audio_bucket = _pick_audio_bucket(vpath, cat)
                            out_folder = audio_dir / audio_bucket
                            out_folder.mkdir(parents=True, exist_ok=True)
                            stem = _sanitize_filename_py(Path(fname).stem, "sound")
                            extracted_list = _carve_and_decode_audio(
                                payload_bytes or b"",
                                bulk_bytes,
                                stem,
                                asset["ext"],
                                out_folder,
                                ff,
                                vgm_path,
                                cancel_event=self._cancel_event,
                                register_proc=self._register_proc,
                                raw_fallback_dir=audio_dir / "06_Surowe_Banki",
                                binkadec_path=binkadec_path,
                            )
                            if extracted_list:
                                for ep, decoded_ok in extracted_list:
                                    if decoded_ok:
                                        stats["audioDecoded"] += 1
                                        self._append_log(f"[AUDIO -> 06_/{audio_bucket}] {ep.name}")
                                    else:
                                        stats["audioRaw"] += 1
                                        if stats["audioRaw"] <= 20:
                                            self._append_log(
                                                self._tr('[AUDIO-RAW -> 06_/06_Surowe_Banki] {} (zapisano surowy BinkA/stream — brak dekodera lub wariant BA2)',
                                                    '[RAW AUDIO → 06_/06_Surowe_Banki] {} (saved raw BinkA stream, decoder unavailable or unsupported variant)').format(ep.name)
                                            )
                            else:
                                stats["skipped"] += 1
                                if skipped_audio_logged < 15:
                                    skipped_audio_logged += 1
                                    p_len = len(payload_bytes or b"")
                                    b_len = len(bulk_bytes or b"")
                                    self._append_log(
                                        self._tr('[POMINIĘTO AUDIO] {} (uasset={}B, ubulk={}B — brak sygnatury UEBA/1FCB/OggS/RIFF)',
                                            '[SKIPPED AUDIO] {} (uasset={}B, ubulk={}B, no UEBA/1FCB/OggS/RIFF signature)').format(fname, p_len, b_len)
                                    )

                        elif cat == "text":
                            extracted_doc = _extract_ue_text_document(
                                payload_bytes or b"",
                                vpath=vpath,
                                ext=asset["ext"],
                                archive_name=asset.get("archiveName") or "",
                                source_container=asset.get("sourceType") or "pak",
                            )
                            if extracted_doc and extracted_doc.get("entries"):
                                rel_txt = _normalize_text_relpath(vpath)
                                out_json = texts_dir / f"{rel_txt}.json"
                                out_json.parent.mkdir(parents=True, exist_ok=True)
                                out_json.write_text(
                                    json.dumps(extracted_doc, indent=2, ensure_ascii=False),
                                    encoding="utf-8",
                                )
                                stats["textsExtracted"] += 1
                                stats["textEntriesCount"] += len(extracted_doc["entries"])
                                self._append_log(
                                    self._tr('[TEKST -> 09_] {}.json ({} wpisów, {})', '[TEXT → 09_] {}.json ({} entries, {})').format(rel_txt, len(extracted_doc['entries']), extracted_doc.get('sourceType'))
                                )
                            else:
                                stats["skipped"] += 1
                    except Exception as item_exc:
                        stats["errors"] += 1
                        if stats["errors"] <= 25:
                            self._append_log(self._tr('[BŁĄD] {}: {}', '[ERROR] {}: {}').format(fname, item_exc))

                # Demux embedded voice/audio tracks from MP4 clips (crucial for finding Fam's voice lines!)
                if demux_mp4_audio and mode in {"all", "audio", "mp4_demux", "videos"} and ff:
                    # Also pick up any already-extracted MP4s in 01_Oryginalne_MP4 when running audio/mp4_demux
                    mp4_pool: list[Path] = []
                    seen_mp4s: set[Path] = set()
                    for p in extracted_mp4_paths:
                        rp = p.resolve()
                        if rp.is_file() and rp not in seen_mp4s:
                            seen_mp4s.add(rp)
                            mp4_pool.append(rp)
                    if mode in {"audio", "mp4_demux"} and orig_dir.exists():
                        for p in sorted(orig_dir.rglob("*.mp4")):
                            rp = p.resolve()
                            if rp not in seen_mp4s:
                                seen_mp4s.add(rp)
                                mp4_pool.append(rp)

                    if mp4_pool:
                        demux_dir = audio_dir / "05_Audio_Z_MP4"
                        demux_dir.mkdir(parents=True, exist_ok=True)
                        self._append_log(self._tr('--- Demux audio z {} klipów MP4 ---', 'Extracting audio from {} MP4 clips').format(len(mp4_pool)))
                        for m_idx, mp4_p in enumerate(mp4_pool, 1):
                            if self._cancel_event.is_set():
                                self._set_task(running=False, message=self._tr('Przerwano demux audio z MP4.', 'MP4 audio extraction stopped.'), error=None)
                                return
                            pct = 86 + int((m_idx / max(1, len(mp4_pool))) * 12)
                            self._set_task(progress=min(99, pct), message=f"[Demux {m_idx}/{len(mp4_pool)}] {mp4_p.name}")
                            ok_d, d_out, d_note = _demux_audio_from_mp4(
                                ff,
                                mp4_p,
                                demux_dir,
                                skip_silent=skip_silent_mp4_audio,
                                cancel_event=self._cancel_event,
                                register_proc=self._register_proc,
                            )
                            if ok_d and d_out:
                                stats["audioFromMp4"] += 1
                                self._append_log(f"[MP4-AUDIO -> 06_/05_Audio_Z_MP4] {d_out.name} ({d_note})")

                self._mirror_audio_subfolders(audio_dir, ready_audio_dir)
                self._mirror_texture_subfolders(textures_dir, ready_textures_dir)
                self._mirror_text_subfolders(texts_dir, ready_texts_dir)
                MEDIA_SERVER.allow_path(Path(project_root_str))
                summary = (
                    self._tr('Gotowe! Wideo MP4: {} (01_), Tekstury PNG: {} (05_ + lustro 08_), Audio z gry: {} + z MP4: {} (06_ + lustro 07_), Teksty: {} plików / {} wpisów (09_ + lustro 10_).',
                        'Done. MP4 videos: {} (01_), PNG textures: {} (05_ mirrored to 08_), game audio: {} plus {} from MP4 (06_ mirrored to 07_), text: {} files / {} entries (09_ mirrored to 10_).').format(stats['videos'], stats['texturesPng'], stats['audioDecoded'], stats['audioFromMp4'], stats['textsExtracted'], stats['textEntriesCount'])
                )
                if failed_textures:
                    summary += self._tr(' Nieudane konwersje tekstur: {}.', ' Failed texture conversions: {}.').format(len(failed_textures))
                    report = ref_catalog_dir / "texture_decode_errors.txt"
                    try:
                        report.write_text("\n".join(failed_textures) + "\n", encoding="utf-8")
                        self._append_log(self._tr(f"[TEKSTURY] {report}", f"[TEXTURES] {report}"))
                    except OSError as exc:
                        self._append_log(self._tr(f"[TEKSTURY] {exc}", f"[TEXTURES] {exc}"))
                if stats["audioRaw"] > 0:
                    summary += self._tr(' Surowe banki (06_Surowe_Banki): {}.', ' Raw banks (06_Surowe_Banki): {}.').format(stats['audioRaw'])
                if stats["errors"] > 0:
                    summary += self._tr(' Pominięto/błędy: {}.', ' Skipped or failed: {}.').format(stats['errors'])
                self._set_task(
                    running=False,
                    progress=100,
                    message=summary,
                    analysis={
                        "extractorResult": {
                            **stats,
                            "projectRoot": project_root_str,
                            "origDir": str(orig_dir),
                            "texturesDir": str(textures_dir),
                            "readyTexturesDir": str(ready_textures_dir),
                            "audioDir": str(audio_dir),
                            "readyAudioDir": str(ready_audio_dir),
                            "textsDir": str(texts_dir),
                            "readyTextsDir": str(ready_texts_dir),
                        }
                    },
                )
            except Exception as exc:
                self._set_task(running=False, progress=0, message=self._tr('Błąd ekstrakcji: {}', 'Extraction error: {}').format(exc), error=str(exc))
            finally:
                for tmp_r in locals().get("retoc_temp_roots", []):
                    shutil.rmtree(tmp_r, ignore_errors=True)

        threading.Thread(target=worker, daemon=True).start()
        return {"ok": True, "message": self._tr('Rozpoczęto ekstrakcję zasobów gry do folderów 01–10...',
            'Started extracting game assets to folders 01–10...')}

    def import_fmodel_export_folder(self, payload: dict):
        """
        Posegreguj istniejący folder eksportu z FModel (Output/Exports) automatycznie
        do folderów ekosystemu Wolf Mod Studio (01_Oryginalne_MP4, 05_Referencje/Tekstury_2D, 06_Audio_Z_Gry).
        """
        src_str = _clean_pasted_path(payload.get("fmodelDir") or "")
        if not src_str:
            src_str = self.pick_folder(self._tr('Wskaż folder eksportu z FModel (np. Output\\Exports)',
                'Select the FModel export folder (e.g. Output\\Exports)')) or ""
        if not src_str:
            return {"ok": False, "cancelled": True, "message": self._tr('Anulowano wybór folderu FModel.', 'FModel folder selection canceled.')}
        src_root = Path(src_str)
        if not src_root.exists() or not src_root.is_dir():
            return {"ok": False, "message": self._tr('Wskazany folder FModel nie istnieje.', 'FModel folder does not exist.')}

        project_root_str = _clean_pasted_path(payload.get("projectRoot") or "")
        if not project_root_str:
            prefs = self.load_user_prefs()
            wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
            project_root_str = _clean_pasted_path(wp.get("projectRoot") or "")
        if not project_root_str:
            return {"ok": False, "message": self._tr('Wskaż lub utwórz najpierw folder projektu (01_..08_).',
                'Select or create a project folder first (01–08).')}

        ws_res = self.create_workspace_folders(project_root_str)
        if not ws_res.get("ok"):
            return {"ok": False, "message": ws_res.get("message") or self._tr('Nie udało się przygotować folderów 01–08.', 'Could not prepare folders 01–08.')}

        orig_dir = Path(ws_res["origDir"])
        textures_dir = Path(ws_res["texturesDir"])
        audio_dir = Path(ws_res["audioDir"])
        ff = find_ffmpeg()
        prefs = self.load_user_prefs()
        vgm = _find_vgmstream_cli(prefs.get("vgmstreamPath") or "", prefs.get("gameDir") or "")

        copied_mp4 = 0
        copied_tex = 0
        copied_audio = 0
        discovered_mp4s: list[str] = []

        for fp in sorted(src_root.rglob("*")):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            rel_posix = fp.relative_to(src_root).as_posix()
            try:
                if ext == ".mp4":
                    rel_mp4 = _normalize_movie_relpath(rel_posix)
                    dst = orig_dir / rel_mp4
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(fp, dst)
                    copied_mp4 += 1
                    discovered_mp4s.append(rel_mp4)
                elif ext in {".png", ".jpg", ".jpeg", ".webp", ".tga", ".dds"}:
                    sub = _clean_asset_subfolder(rel_posix)
                    dst_dir = textures_dir / sub
                    dst_dir.mkdir(parents=True, exist_ok=True)
                    if ext in {".tga", ".dds"} and ff:
                        out_png = dst_dir / f"{fp.stem}.png"
                        ok_c, _ = run_ffmpeg(["-i", str(fp), "-frames:v", "1", str(out_png)])
                        if ok_c:
                            copied_tex += 1
                    else:
                        shutil.copy2(fp, dst_dir / fp.name)
                        copied_tex += 1
                elif ext in {".wav", ".ogg", ".mp3", ".flac", ".m4a", ".wem", ".binka", ".hca", ".adx"}:
                    cat = _classify_ue_asset(rel_posix, fp.stat().st_size)["category"]
                    bucket = _pick_audio_bucket(rel_posix, cat)
                    dst_dir = audio_dir / bucket
                    dst_dir.mkdir(parents=True, exist_ok=True)
                    if ext in {".wem", ".binka", ".hca", ".adx"}:
                        out_wav = dst_dir / f"{fp.stem}.wav"
                        if _transcode_audio_file(fp, out_wav, ff, vgm):
                            copied_audio += 1
                        else:
                            shutil.copy2(fp, dst_dir / fp.name)
                            copied_audio += 1
                    else:
                        shutil.copy2(fp, dst_dir / fp.name)
                        copied_audio += 1
            except Exception:
                continue

        ready_audio_dir = Path(ws_res.get("readyAudioDir") or (Path(project_root_str) / "07_Gotowe_Audio"))
        ready_textures_dir = Path(ws_res.get("readyTexturesDir") or (Path(project_root_str) / "08_Gotowe_Tekstury_2D"))
        texts_dir = Path(ws_res.get("textsDir") or (Path(project_root_str) / "09_Teksty_Z_Gry"))
        ready_texts_dir = Path(ws_res.get("readyTextsDir") or (Path(project_root_str) / "10_Gotowe_Teksty"))
        self._mirror_audio_subfolders(audio_dir, ready_audio_dir)
        self._mirror_texture_subfolders(textures_dir, ready_textures_dir)
        self._mirror_text_subfolders(texts_dir, ready_texts_dir)
        MEDIA_SERVER.allow_path(Path(project_root_str))
        return {
            "ok": True,
            "videos": copied_mp4,
            "textures": copied_tex,
            "audio": copied_audio,
            "discoveredMp4s": discovered_mp4s,
            "origDir": str(orig_dir),
            "texturesDir": str(textures_dir),
            "readyTexturesDir": str(ready_textures_dir),
            "audioDir": str(audio_dir),
            "readyAudioDir": str(ready_audio_dir),
            "textsDir": str(texts_dir),
            "readyTextsDir": str(ready_texts_dir),
            "message": self._tr(f"Zaimportowano z FModel: {copied_mp4} MP4 (01_), {copied_tex} grafik (05_ + lustro 08_), {copied_audio} audio (06_ + lustro 07_).", f"Imported from FModel: {copied_mp4} MP4 (01_), {copied_tex} images (05_ mirrored to 08_), {copied_audio} audio files (06_ mirrored to 07_)."),
        }

    # ------------------------------------------------------------------
    # TextSwap Studio (09_Teksty_Z_Gry -> 10_Gotowe_Teksty delta overrides)
    # ------------------------------------------------------------------

    def scan_text_workspace(self, payload: dict):
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        if not orig_clean and ready_clean:
            orig_clean = str(Path(ready_clean).parent / "09_Teksty_Z_Gry")
        if not ready_clean and orig_clean:
            ready_clean = str(Path(orig_clean).parent / "10_Gotowe_Teksty")
        if not orig_clean:
            return {"ok": False, "origTextsDir": "", "readyTextsDir": "", "files": [], "message": self._tr('Wskaż folder 09_Teksty_Z_Gry.', 'Select folder 09_Teksty_Z_Gry.')}

        orig_dir = Path(orig_clean)
        ready_dir = Path(ready_clean)
        if not orig_dir.exists() or not orig_dir.is_dir():
            return {
                "ok": True,
                "origTextsDir": str(orig_dir),
                "readyTextsDir": str(ready_dir),
                "files": [],
                "message": self._tr('Folder 09_Teksty_Z_Gry jest pusty — użyj Ekstraktora, aby wyciągnąć teksty z gry.',
                    '09_Teksty_Z_Gry is empty. Use the extractor to get text from the game.'),
            }

        files: list[dict] = []
        for fp in sorted(orig_dir.rglob("*.json")):
            if not fp.is_file():
                continue
            try:
                doc = json.loads(fp.read_text(encoding="utf-8"))
                if not isinstance(doc, dict) or not isinstance(doc.get("entries"), list):
                    continue
                rel = fp.relative_to(orig_dir).as_posix()
                override_path = ready_dir / rel
                mod_count = 0
                if override_path.is_file():
                    try:
                        ov_doc = json.loads(override_path.read_text(encoding="utf-8"))
                        if isinstance(ov_doc, dict) and isinstance(ov_doc.get("overrides"), list):
                            mod_count = len(ov_doc["overrides"])
                    except Exception:
                        mod_count = 0
                vpath_str = str(doc.get("virtualPath") or rel)
                is_engine_text = _is_engine_text_vpath(vpath_str) or _is_engine_text_vpath(rel)
                files.append({
                    "relPath": rel,
                    "name": fp.name,
                    "virtualPath": vpath_str,
                    "archiveName": str(doc.get("archiveName") or ""),
                    "culture": str(doc.get("culture") or "default"),
                    "sourceType": str(doc.get("sourceType") or "locres"),
                    "patchable": bool(doc.get("patchable", True)),
                    "isEngineText": is_engine_text,
                    "totalEntries": len(doc["entries"]),
                    "modifiedCount": mod_count,
                    "origPath": str(fp.resolve()),
                    "overridePath": str(override_path.resolve()) if override_path.is_file() else None,
                })
            except Exception:
                continue

        # Sort real dialogue/localization DataAssets first (DA_LocalizeTextData, /Text/, live captures),
        # then UI widgets/props, then dev EventScripts (CS_*), and UE Engine files last.
        def _text_sort_tier(item: dict) -> int:
            if item.get("isEngineText"):
                return 4
            rp = str(item.get("relPath") or "").replace("\\", "/").lower()
            nm = str(item.get("name") or "").lower()
            if nm.startswith("_przechwycone") or "localizetextdata" in nm or "/text/" in f"/{rp}":
                return 0
            if "/eventscript/" in f"/{rp}" or nm.startswith("cs_"):
                return 2
            return 1

        files.sort(
            key=lambda item: (
                _text_sort_tier(item),
                0 if item.get("modifiedCount", 0) > 0 else 1,
                str(item.get("culture") or "").lower(),
                str(item.get("relPath") or "").lower(),
            )
        )

        self.save_user_prefs({
            "textsWorkspaceDir": str(orig_dir),
            "textsReadyWorkspaceDir": str(ready_dir),
        })
        return {
            "ok": True,
            "origTextsDir": str(orig_dir),
            "readyTextsDir": str(ready_dir),
            "files": files,
        }

    def load_text_file(self, payload: dict):
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        rel = str(payload.get("relPath") or "").replace("\\", "/").lstrip("/")
        if not orig_clean or not rel or ".." in rel.split("/"):
            return {"ok": False, "message": self._tr('Nieprawidłowa ścieżka pliku tekstowego.', 'Invalid text file path.')}

        orig_dir = Path(orig_clean).resolve()
        ready_dir = Path(ready_clean).resolve() if ready_clean else (orig_dir.parent / "10_Gotowe_Teksty").resolve()
        orig_file = (orig_dir / rel).resolve()
        try:
            orig_file.relative_to(orig_dir)
        except ValueError:
            return {"ok": False, "message": self._tr('Ścieżka poza folderem 09_Teksty_Z_Gry.', 'Path outside 09_Teksty_Z_Gry.')}
        if not orig_file.is_file():
            return {"ok": False, "message": self._tr('Nie znaleziono pliku: {}', 'File not found: {}').format(rel)}

        try:
            doc = json.loads(orig_file.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd odczytu JSON: {}', 'Could not read JSON: {}').format(exc)}

        ov_map: dict[tuple[str, str], str] = {}
        ov_file = (ready_dir / rel).resolve()
        try:
            ov_file.relative_to(ready_dir)
            if ov_file.is_file():
                ov_doc = json.loads(ov_file.read_text(encoding="utf-8"))
                for item in ov_doc.get("overrides") or []:
                    if isinstance(item, dict):
                        ns = str(item.get("namespace") or "")
                        key = str(item.get("key") or "")
                        if "text" in item:
                            ov_map[(ns, key)] = str(item["text"])
        except Exception:
            pass

        merged_entries: list[dict] = []
        for idx, e in enumerate(doc.get("entries") or []):
            if not isinstance(e, dict):
                continue
            ns = str(e.get("namespace") or "")
            key = str(e.get("key") or "")
            orig_text = str(e.get("text") or "")
            cur_text = ov_map.get((ns, key), orig_text)
            merged_entries.append({
                "index": idx,
                "namespace": ns,
                "key": key,
                "original": orig_text,
                "text": cur_text,
                "modified": cur_text != orig_text,
            })

        return {
            "ok": True,
            "relPath": rel,
            "virtualPath": str(doc.get("virtualPath") or rel),
            "archiveName": str(doc.get("archiveName") or ""),
            "culture": str(doc.get("culture") or "default"),
            "sourceType": str(doc.get("sourceType") or "locres"),
            "patchable": bool(doc.get("patchable", True)),
            "entries": merged_entries,
        }

    def save_text_overrides(self, payload: dict):
        """Zapisuje do 10_Gotowe_Teksty WYŁĄCZNIE zmienione wpisy (delta JSON).
        Jeśli wszystkie zmiany zostały cofnięte, usuwa pusty plik delty z 10_, aby plik pozostał Vanilla."""
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        rel = str(payload.get("relPath") or "").replace("\\", "/").lstrip("/")
        if not orig_clean or not rel or ".." in rel.split("/"):
            return {"ok": False, "message": self._tr('Nieprawidłowa ścieżka pliku tekstowego.', 'Invalid text file path.')}

        orig_dir = Path(orig_clean).resolve()
        ready_dir = Path(ready_clean).resolve() if ready_clean else (orig_dir.parent / "10_Gotowe_Teksty").resolve()
        orig_file = (orig_dir / rel).resolve()
        ov_file = (ready_dir / rel).resolve()
        try:
            orig_file.relative_to(orig_dir)
            ov_file.relative_to(ready_dir)
        except ValueError:
            return {"ok": False, "message": self._tr('Ścieżka poza folderem projektu.', 'Path outside the project folder.')}
        if not orig_file.is_file():
            return {"ok": False, "message": self._tr('Nie znaleziono oryginału w 09_: {}', 'Original not found in 09_: {}').format(rel)}

        try:
            orig_doc = json.loads(orig_file.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd odczytu oryginału: {}', 'Could not read the original: {}').format(exc)}

        orig_lookup: dict[tuple[str, str], str] = {}
        for e in orig_doc.get("entries") or []:
            if isinstance(e, dict):
                orig_lookup[(str(e.get("namespace") or ""), str(e.get("key") or ""))] = str(e.get("text") or "")

        clean_overrides: list[dict] = []
        seen_keys: set[tuple[str, str]] = set()
        for item in payload.get("overrides") or []:
            if not isinstance(item, dict):
                continue
            ns = str(item.get("namespace") or "")
            key = str(item.get("key") or "")
            new_text = str(item.get("text") if item.get("text") is not None else "")
            if (ns, key) not in orig_lookup or (ns, key) in seen_keys:
                continue
            orig_text = orig_lookup[(ns, key)]
            if new_text == orig_text:
                continue
            seen_keys.add((ns, key))
            clean_overrides.append({
                "namespace": ns,
                "key": key,
                "text": new_text,
                "original": orig_text,
            })

        try:
            if not clean_overrides:
                if ov_file.is_file():
                    ov_file.unlink(missing_ok=True)
                return {
                    "ok": True,
                    "savedCount": 0,
                    "removedDelta": True,
                    "overridePath": None,
                    "message": self._tr('Brak zmian w tym pliku — usunięto pusty plik nadpisań (gra użyje 100% oryginału Vanilla).',
                        'No changes in this file. Removed the empty override so the game will use the original text.'),
                }

            ov_file.parent.mkdir(parents=True, exist_ok=True)
            out_doc = {
                "schemaVersion": 1,
                "kind": "wolf_text_override",
                "sourceType": str(orig_doc.get("sourceType") or "locres"),
                "virtualPath": str(orig_doc.get("virtualPath") or rel),
                "culture": str(orig_doc.get("culture") or "default"),
                "overrides": clean_overrides,
            }
            tmp = ov_file.with_name(ov_file.name + ".tmp")
            tmp.write_text(json.dumps(out_doc, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(ov_file)
            return {
                "ok": True,
                "savedCount": len(clean_overrides),
                "removedDelta": False,
                "overridePath": str(ov_file),
                "message": self._tr('Zapisano {} zmienionych wpisów w 10_Gotowe_Teksty/{} (reszta pozostaje oryginalna Vanilla).',
                    'Saved {} edited entries in 10_Gotowe_Teksty/{}. Other entries remain unchanged.').format(len(clean_overrides), rel),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd zapisu zmian tekstu: {}', 'Could not save text changes: {}').format(exc)}

    def _load_orig_text_doc_cached(self, orig_file: Path, rel: str) -> dict | None:
        try:
            st = orig_file.stat()
        except OSError:
            return None
        cached = self._text_doc_cache.get(rel)
        if cached is not None and cached[0] == st.st_size and cached[1] == st.st_mtime_ns:
            return cached[2]
        try:
            doc = json.loads(orig_file.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or not isinstance(doc.get("entries"), list):
                return None
            self._text_doc_cache[rel] = (st.st_size, st.st_mtime_ns, doc)
            return doc
        except Exception:
            return None

    @staticmethod
    def _is_technical_text_entry(orig: str, cur: str) -> bool:
        if cur != orig:
            return False
        raw = (orig or "").strip()
        if not raw:
            return True
        if re.fullmatch(r"[#*\-_=.?~!:/\\|<>()\[\]{}0-9\s]+", raw):
            return True
        stripped = re.sub(r"\{[^}]*\}", " ", raw)
        stripped = re.sub(r"%[0-9.$+-]*[a-zA-Z]", " ", stripped)
        stripped = re.sub(r"<[^>]+>", " ", stripped).strip()
        if not stripped or not any(ch.isalpha() for ch in stripped):
            return True
        if re.match(r"^/(?:Game|Engine|Script)/", raw, flags=re.IGNORECASE):
            return True
        if re.match(r"^\s*(?://|@[A-Za-z_]+)", raw):
            return True
        if "\n" in raw and all((not ln.strip()) or re.match(r"^\s*(?://|@)", ln) for ln in raw.split("\n")):
            return True
        if not re.search(r"\s", raw):
            if "::" in raw or "/" in raw or "\\" in raw:
                return True
            if "_" in raw and re.fullmatch(r"[A-Za-z0-9_]+", raw):
                return True
            if len(raw) >= 16 and len(re.findall(r"[a-z][A-Z]", raw)) >= 2 and re.fullmatch(r"[A-Za-z0-9]+", raw):
                return True
        return False

    @staticmethod
    def _matches_script_filter_py(orig: str, cur: str, script_filter: str) -> bool:
        if script_filter == "all":
            return True
        txt = f"{orig}\n{cur}"
        has_cjk = bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", txt))
        has_cyr = bool(re.search(r"[\u0400-\u04ff]", txt))
        has_lat = bool(re.search(r"[A-Za-z\u00c0-\u024f]", txt))
        if script_filter == "cjk":
            return has_cjk
        if script_filter == "cyrillic":
            return has_cyr
        if script_filter == "latin":
            return has_lat and not has_cjk and not has_cyr
        if script_filter == "pl_hint":
            if has_cjk or has_cyr or not has_lat:
                return False
            # Reject text with non-Polish Romance/German diacritics or quotes (ES/PT/FR/DE/IT)
            if re.search(r"[áàâãäåçéèêëíìîïñôõöúùûüýÿ¡¿«»ß]", txt, flags=re.IGNORECASE):
                return False
            # Uniquely Polish letters (excluding 'ó' which is shared with ES/PT)
            if re.search(r"[ąćęłńśźżĄĆĘŁŃŚŹŻ]", txt):
                return True
            # Reject obvious non-Polish stopwords (EN/ES/PT/FR/DE/IT)
            if re.search(
                r"\b(the|and|with|your|you|from|that|this|into|have|been|will|would|about|their|"
                r"para|como|pero|con|los|las|del|una|por|uma|com|dos|das|"
                r"les|des|une|avec|dans|pour|est|qui|que|"
                r"und|der|die|das|ich|nicht|ein|eine|mit|ist|"
                r"che|per|gli|della|delle|sono|questo|questa)\b",
                txt,
                flags=re.IGNORECASE,
            ):
                return False
            # Polish 'ó' without foreign markers or common Polish words
            if re.search(r"[óÓ]", txt):
                return True
            if re.search(
                r"\b(nie|jest|dla|czy|jak|ale|ten|tej|tym|przez|tylko|tutaj|teraz|wszystk\w*|alkohol\w*|kieliszk\w*|klucz\w*|wilk\w*|bogin\w*|piek\w*)\b",
                txt,
                flags=re.IGNORECASE,
            ):
                return True
            trimmed = (cur or orig or "").strip()
            if len(trimmed) <= 24:
                return True
            return False
        return True

    def search_text_workspace(self, payload: dict):
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        if not orig_clean and ready_clean:
            orig_clean = str(Path(ready_clean).parent / "09_Teksty_Z_Gry")
        if not ready_clean and orig_clean:
            ready_clean = str(Path(orig_clean).parent / "10_Gotowe_Teksty")
        if not orig_clean:
            return {"ok": False, "results": [], "fileMatchCounts": {}, "message": self._tr('Wskaż folder 09_Teksty_Z_Gry.', 'Select folder 09_Teksty_Z_Gry.')}

        orig_dir = Path(orig_clean).resolve()
        ready_dir = Path(ready_clean).resolve() if ready_clean else (orig_dir.parent / "10_Gotowe_Teksty").resolve()
        if not orig_dir.is_dir():
            return {"ok": True, "results": [], "fileMatchCounts": {}, "totalMatches": 0, "totalOccurrences": 0, "matchedFilesCount": 0, "truncated": False}

        query = str(payload.get("query") or "")
        if not query.strip():
            return {"ok": True, "results": [], "fileMatchCounts": {}, "totalMatches": 0, "totalOccurrences": 0, "matchedFilesCount": 0, "truncated": False}

        case_sensitive = bool(payload.get("caseSensitive", False))
        whole_word = bool(payload.get("wholeWord", False))
        search_original = bool(payload.get("searchOriginal", False))
        search_in_keys = bool(payload.get("searchInKeys", False))
        include_engine = bool(payload.get("includeEngine", False))
        culture_filter = str(payload.get("culture") or "all").strip().lower()
        hide_technical = bool(payload.get("hideTechnical", True))
        entry_filter = str(payload.get("entryFilter") or "all").strip().lower()
        script_filter = str(payload.get("scriptFilter") or "all").strip().lower()
        max_results = max(50, min(15000, int(payload.get("maxResults") or 3000)))

        flags = 0 if case_sensitive else re.IGNORECASE
        escaped = re.escape(query)
        pattern_str = rf"\b{escaped}\b" if whole_word else escaped
        try:
            pattern = re.compile(pattern_str, flags)
        except re.error as exc:
            return {"ok": False, "results": [], "fileMatchCounts": {}, "message": self._tr('Nieprawidłowe zapytanie: {}', 'Invalid query: {}').format(exc)}

        candidates: list[tuple[int, str, Path]] = []
        for fp in sorted(orig_dir.rglob("*.json")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(orig_dir).as_posix()
            if not include_engine and _is_engine_text_vpath(rel):
                continue
            rp_low = rel.lower()
            nm_low = fp.name.lower()
            if nm_low.startswith("_przechwycone") or "localizetextdata" in nm_low or "/text/" in f"/{rp_low}":
                tier = 0
            elif "/eventscript/" in f"/{rp_low}" or nm_low.startswith("cs_"):
                tier = 2
            else:
                tier = 1
            candidates.append((tier, rp_low, fp))
        candidates.sort(key=lambda t: (t[0], t[1]))

        results: list[dict] = []
        file_match_counts: dict[str, int] = {}
        total_matches = 0
        total_occurrences = 0
        hidden_technical_matches = 0
        truncated = False

        for _, _, fp in candidates:
            rel = fp.relative_to(orig_dir).as_posix()
            doc = self._load_orig_text_doc_cached(fp, rel)
            if doc is None:
                continue
            vpath_str = str(doc.get("virtualPath") or rel)
            if not include_engine and _is_engine_text_vpath(vpath_str):
                continue
            doc_culture = str(doc.get("culture") or "default")
            if culture_filter != "all":
                c_low = doc_culture.lower()
                if c_low != culture_filter and c_low not in ("game", "default"):
                    continue

            ov_map: dict[tuple[str, str], str] = {}
            ov_file = ready_dir / rel
            if ov_file.is_file():
                try:
                    ov_doc = json.loads(ov_file.read_text(encoding="utf-8"))
                    for item in ov_doc.get("overrides") or []:
                        if isinstance(item, dict) and "text" in item:
                            ov_map[(str(item.get("namespace") or ""), str(item.get("key") or ""))] = str(item["text"])
                except Exception:
                    pass

            src_type = str(doc.get("sourceType") or "locres")
            patchable = bool(doc.get("patchable", True))
            file_hits = 0

            for idx, e in enumerate(doc.get("entries") or []):
                if not isinstance(e, dict):
                    continue
                ns = str(e.get("namespace") or "")
                key = str(e.get("key") or "")
                orig_text = str(e.get("text") or "")
                cur_text = ov_map.get((ns, key), orig_text)
                is_mod = cur_text != orig_text

                if entry_filter == "modified" and not is_mod:
                    continue
                if entry_filter == "unmodified" and is_mod:
                    continue
                if src_type == "ue_runtime_text" and script_filter != "all":
                    if not self._matches_script_filter_py(orig_text, cur_text, script_filter):
                        continue

                cur_matches = pattern.findall(cur_text)
                hit_cur = len(cur_matches) > 0
                hit_orig = bool(search_original and not hit_cur and pattern.search(orig_text))
                hit_meta = bool(search_in_keys and not hit_cur and not hit_orig and (pattern.search(key) or pattern.search(ns)))
                if not (hit_cur or hit_orig or hit_meta):
                    continue

                if hide_technical and self._is_technical_text_entry(orig_text, cur_text):
                    hidden_technical_matches += 1
                    continue

                file_hits += 1
                total_matches += 1
                total_occurrences += len(cur_matches) if hit_cur else 1
                if len(results) < max_results:
                    results.append({
                        "relPath": rel,
                        "fileName": fp.name,
                        "virtualPath": vpath_str,
                        "culture": doc_culture,
                        "sourceType": src_type,
                        "patchable": patchable,
                        "index": idx,
                        "namespace": ns,
                        "key": key,
                        "original": orig_text,
                        "text": cur_text,
                        "modified": is_mod,
                    })
                else:
                    truncated = True

            if file_hits > 0:
                file_match_counts[rel] = file_hits

        return {
            "ok": True,
            "query": query,
            "totalMatches": total_matches,
            "totalOccurrences": total_occurrences,
            "hiddenTechnicalMatches": hidden_technical_matches,
            "matchedFilesCount": len(file_match_counts),
            "fileMatchCounts": file_match_counts,
            "truncated": truncated,
            "results": results,
        }

    def save_text_overrides_batch(self, payload: dict):
        """Scala i zapisuje zmiany (delta JSON) dla wielu plików naraz bez nadpisywania pozostałych zapisanych wpisów."""
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        changes = payload.get("changes") or []
        if not orig_clean:
            return {"ok": False, "message": self._tr('Wskaż folder 09_Teksty_Z_Gry.', 'Select folder 09_Teksty_Z_Gry.')}
        if not isinstance(changes, list) or not changes:
            return {"ok": True, "filesUpdated": 0, "entriesChanged": 0, "perFileCounts": {}, "message": self._tr('Brak zmian do zapisania.', 'No changes to save.')}

        orig_dir = Path(orig_clean).resolve()
        ready_dir = Path(ready_clean).resolve() if ready_clean else (orig_dir.parent / "10_Gotowe_Teksty").resolve()

        grouped: dict[str, list[dict]] = {}
        for ch in changes:
            if not isinstance(ch, dict):
                continue
            rel = str(ch.get("relPath") or "").replace("\\", "/").lstrip("/")
            if not rel or ".." in rel.split("/"):
                continue
            grouped.setdefault(rel, []).append(ch)

        files_updated = 0
        entries_changed = 0
        per_file_counts: dict[str, int] = {}
        errors: list[str] = []

        for rel, file_changes in grouped.items():
            ov_map: dict[tuple[str, str], str] = {}
            ov_file = (ready_dir / rel).resolve()
            try:
                ov_file.relative_to(ready_dir)
                if ov_file.is_file():
                    ov_doc = json.loads(ov_file.read_text(encoding="utf-8"))
                    for item in ov_doc.get("overrides") or []:
                        if isinstance(item, dict) and "text" in item:
                            ov_map[(str(item.get("namespace") or ""), str(item.get("key") or ""))] = str(item["text"])
            except Exception:
                pass

            for ch in file_changes:
                ns = str(ch.get("namespace") or "")
                key = str(ch.get("key") or "")
                new_text = str(ch.get("text") if ch.get("text") is not None else "")
                ov_map[(ns, key)] = new_text
                entries_changed += 1

            merged_list = [{"namespace": ns, "key": key, "text": txt} for (ns, key), txt in ov_map.items()]
            res = self.save_text_overrides({
                "origTextsDir": str(orig_dir),
                "readyTextsDir": str(ready_dir),
                "relPath": rel,
                "overrides": merged_list,
            })
            if res.get("ok"):
                files_updated += 1
                per_file_counts[rel] = int(res.get("savedCount") or 0)
            else:
                errors.append("{}: {}".format(rel, res.get("message", self._tr("Błąd", "Error"))))

        if errors:
            return {
                "ok": False,
                "filesUpdated": files_updated,
                "entriesChanged": entries_changed,
                "perFileCounts": per_file_counts,
                "message": self._tr('Zapisano {} plików, błędy: {}', 'Saved {} files. Errors: {}').format(files_updated, '; '.join(errors[:3])),
            }

        return {
            "ok": True,
            "filesUpdated": files_updated,
            "entriesChanged": entries_changed,
            "perFileCounts": per_file_counts,
            "message": self._tr('Zapisano zmiany w {} plikach ({} edytowanych wpisów) w 10_Gotowe_Teksty.',
                'Saved changes to {} files ({} edited entries) in 10_Gotowe_Teksty.').format(files_updated, entries_changed),
        }

    def scan_ready_texts_for_package(self, folder_path: str = ""):
        clean = _clean_pasted_path(folder_path)
        if not clean:
            prefs = self.load_user_prefs()
            wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
            clean = _clean_pasted_path(prefs.get("textsReadyWorkspaceDir") or wp.get("readyTextsDir") or "")
        if not clean:
            return {"ok": True, "rootDir": "", "items": []}
        root = Path(clean)
        if not root.exists() or not root.is_dir():
            return {"ok": True, "rootDir": str(root), "items": []}

        items: list[dict] = []
        for fp in sorted(root.rglob("*.json")):
            if not fp.is_file():
                continue
            try:
                doc = json.loads(fp.read_text(encoding="utf-8"))
                if not isinstance(doc, dict) or doc.get("kind") != "wolf_text_override":
                    continue
                src_type = str(doc.get("sourceType") or "locres")
                overrides = doc.get("overrides") or []
                rules = doc.get("rules") or []
                if src_type == "runtime_rules":
                    count_val = len(rules) if isinstance(rules, list) else 0
                else:
                    count_val = len(overrides) if isinstance(overrides, list) else 0
                if count_val <= 0:
                    continue
                rel = fp.relative_to(root).as_posix()
                items.append({
                    "relPath": rel,
                    "diskPath": str(fp.resolve()),
                    "virtualPath": str(doc.get("virtualPath") or rel),
                    "culture": str(doc.get("culture") or "default"),
                    "sourceType": src_type,
                    "overrideCount": count_val,
                    "sizeKb": round(fp.stat().st_size / 1024.0, 2),
                })
            except Exception:
                continue
        return {
            "ok": True,
            "rootDir": str(root),
            "items": items,
        }

    def load_runtime_text_rules(self, payload: dict | None = None):
        payload = payload or {}
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        if not ready_clean:
            prefs = self.load_user_prefs()
            wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
            ready_clean = _clean_pasted_path(prefs.get("textsReadyWorkspaceDir") or wp.get("readyTextsDir") or "")
        if not ready_clean:
            return {"ok": True, "readyTextsDir": "", "rules": []}
        ready_dir = Path(ready_clean)
        rules_file = ready_dir / "_Runtime_Text_Rules.json"
        if not rules_file.is_file():
            return {"ok": True, "readyTextsDir": str(ready_dir), "rules": []}
        try:
            doc = json.loads(rules_file.read_text(encoding="utf-8"))
            raw_rules = doc.get("rules") if isinstance(doc, dict) else []
            clean: list[dict] = []
            for r in raw_rules or []:
                if isinstance(r, dict) and str(r.get("find") or "").strip():
                    clean.append({
                        "find": str(r.get("find") or ""),
                        "replace": str(r.get("replace") or ""),
                        "caseSensitive": bool(r.get("caseSensitive", False)),
                        "wholeWord": bool(r.get("wholeWord", False)),
                    })
            return {"ok": True, "readyTextsDir": str(ready_dir), "rules": clean}
        except Exception as exc:
            return {"ok": False, "readyTextsDir": str(ready_dir), "rules": [], "message": self._tr('Błąd odczytu reguł tekstowych: {}', 'Could not read text rules: {}').format(exc)}

    def save_runtime_text_rules(self, payload: dict):
        ready_clean = _clean_pasted_path(payload.get("readyTextsDir") or "")
        if not ready_clean:
            orig_clean = _clean_pasted_path(payload.get("origTextsDir") or "")
            if orig_clean:
                ready_clean = str(Path(orig_clean).parent / "10_Gotowe_Teksty")
        if not ready_clean:
            return {"ok": False, "message": self._tr('Wskaż najpierw folder 10_Gotowe_Teksty.', 'Select 10_Gotowe_Teksty first.')}
        ready_dir = Path(ready_clean)
        rules_file = ready_dir / "_Runtime_Text_Rules.json"
        clean_rules: list[dict] = []
        seen: set[tuple[str, bool, bool]] = set()
        for r in payload.get("rules") or []:
            if not isinstance(r, dict):
                continue
            find_s = str(r.get("find") or "")
            if not find_s.strip():
                continue
            rep_s = str(r.get("replace") if r.get("replace") is not None else "")
            cs = bool(r.get("caseSensitive", False))
            ww = bool(r.get("wholeWord", False))
            k = (find_s if cs else find_s.lower(), cs, ww)
            if k in seen:
                continue
            seen.add(k)
            clean_rules.append({
                "find": find_s,
                "replace": rep_s,
                "caseSensitive": cs,
                "wholeWord": ww,
            })
        try:
            if not clean_rules:
                if rules_file.is_file():
                    rules_file.unlink(missing_ok=True)
                return {
                    "ok": True,
                    "savedCount": 0,
                    "message": self._tr('Usunięto puste reguły zamiany na żywo (gra użyje 100% oryginalnych tekstów).',
                        'Removed empty live replacement rules. The game will use the original text.'),
                }
            ready_dir.mkdir(parents=True, exist_ok=True)
            out_doc = {
                "schemaVersion": 1,
                "kind": "wolf_text_override",
                "sourceType": "runtime_rules",
                "virtualPath": "WolfRuntime/LiveTextRules",
                "culture": "all",
                "overrides": [],
                "rules": clean_rules,
            }
            tmp = rules_file.with_name(rules_file.name + ".tmp")
            tmp.write_text(json.dumps(out_doc, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(rules_file)
            return {
                "ok": True,
                "savedCount": len(clean_rules),
                "message": self._tr('Zapisano {} reguł zamiany na żywo w 10_Gotowe_Teksty/_Runtime_Text_Rules.json (zostaną dołączone do .wolfmod i WolfRuntime UE4SS).',
                    'Saved {} live replacement rules in 10_Gotowe_Teksty/_Runtime_Text_Rules.json for inclusion in the package.').format(len(clean_rules)),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Błąd zapisu reguł na żywo: {}', 'Could not save live rules: {}').format(exc)}

    def import_discovered_texts(self, payload: dict | None = None):
        """Wczytuje teksty przechwycone na żywo z gry przez WolfRuntime (discovered_texts.txt) do 09_Teksty_Z_Gry/_Przechwycone_Z_Gry.json."""
        payload = payload or {}
        prefs = self.load_user_prefs()
        game_dir_clean = _clean_pasted_path(payload.get("gameDir") or prefs.get("gameDir") or "") or (auto_detect_game_dir() or "")
        orig_clean = _clean_pasted_path(payload.get("origTextsDir") or prefs.get("textsWorkspaceDir") or "")
        if not orig_clean:
            wp = prefs.get("workspacePaths") if isinstance(prefs.get("workspacePaths"), dict) else {}
            orig_clean = _clean_pasted_path(wp.get("textsDir") or "")
        if not orig_clean:
            return {"ok": False, "message": self._tr('Wskaż folder 09_Teksty_Z_Gry przed importem przechwyconych tekstów.',
                'Select 09_Teksty_Z_Gry before importing captured text.')}
        if not game_dir_clean:
            return {"ok": False, "message": self._tr('Wskaż folder gry, aby odczytać ue4ss\\Mods\\WolfRuntime\\discovered_texts.txt.',
                'Select the game folder to read ue4ss\\Mods\\WolfRuntime\\discovered_texts.txt.')}

        groot = Path(game_dir_clean)
        candidates = [
            groot / "ue4ss" / "Mods" / "WolfRuntime" / "discovered_texts.txt",
            groot / "Binaries" / "Win64" / "ue4ss" / "Mods" / "WolfRuntime" / "discovered_texts.txt",
            groot / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "ue4ss" / "Mods" / "WolfRuntime" / "discovered_texts.txt",
            groot.parent / "ue4ss" / "Mods" / "WolfRuntime" / "discovered_texts.txt",
        ]
        found_log = next((p for p in candidates if p.is_file()), None)
        if not found_log:
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono jeszcze pliku discovered_texts.txt w ue4ss\\Mods\\WolfRuntime\\. Uruchom grę z włączonym Wolf Mod Loader i przejdź przez dialogi — WolfRuntime zapisze je automatycznie.',
                    'No discovered_texts.txt in ue4ss\\Mods\\WolfRuntime yet. Launch the game with WolfRuntime enabled and press F11.'),
            }

        raw_lines = [ln.strip() for ln in found_log.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
        if not raw_lines:
            return {"ok": False, "message": self._tr('Plik discovered_texts.txt jest jeszcze pusty — porozmawiaj chwilę w grze, aby przechwycić dialogi.',
                'discovered_texts.txt is still empty. Play through some dialogue to capture text.')}

        orig_dir = Path(orig_clean)
        orig_dir.mkdir(parents=True, exist_ok=True)
        out_file = orig_dir / "_Przechwycone_Z_Gry.json"
        existing_entries: list[dict] = []
        seen_texts: set[str] = set()
        if out_file.is_file():
            try:
                old_doc = json.loads(out_file.read_text(encoding="utf-8"))
                for e in old_doc.get("entries") or []:
                    if isinstance(e, dict) and str(e.get("text") or "").strip():
                        txt = str(e["text"])
                        if txt not in seen_texts:
                            seen_texts.add(txt)
                            existing_entries.append(e)
            except Exception:
                pass

        added = 0
        for line in raw_lines:
            text_val = line.replace("\\n", "\n")
            if text_val in seen_texts:
                continue
            seen_texts.add(text_val)
            added += 1
            existing_entries.append({
                "namespace": "WolfRuntime",
                "key": f"LIVE_{len(existing_entries) + 1:05d}",
                "text": text_val,
            })

        doc = {
            "schemaVersion": 1,
            "kind": "wolf_text_source",
            "sourceType": "ue_runtime_text",
            "virtualPath": "WolfRuntime/Przechwycone_Z_Gry",
            "archiveName": "discovered_texts.txt",
            "culture": "game",
            "patchable": True,
            "entries": existing_entries,
        }
        tmp = out_file.with_name(out_file.name + ".tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(out_file)
        return {
            "ok": True,
            "importedCount": added,
            "totalCount": len(existing_entries),
            "relPath": "_Przechwycone_Z_Gry.json",
            "message": self._tr('Wczytano teksty z gry (UE4SS): +{} nowych (łącznie {} w _Przechwycone_Z_Gry.json).',
                'Loaded captured game text (UE4SS): {} new entries ({} total in _Przechwycone_Z_Gry.json).').format(added, len(existing_entries)),
        }


def _decode_pcm_mono_8khz(file_path: Path, ff: str, max_sec: int = 45) -> tuple[array.array | None, float]:
    """Dekoduje dowolny plik audio przez FFmpeg do surowego mono 8 kHz s16le (szybka analiza DSP bez zewnętrznych bibliotek)."""
    creationflags = 0x08000000 if os.name == "nt" else 0
    try:
        proc = subprocess.run(
            [
                ff,
                "-hide_banner",
                "-loglevel",
                "error",
                "-t",
                str(max_sec),
                "-i",
                str(file_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-f",
                "s16le",
                "-",
            ],
            capture_output=True,
            creationflags=creationflags,
            timeout=15,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None, 0.0
        raw = proc.stdout
        if len(raw) % 2 == 1:
            raw = raw[:-1]
        samples = array.array("h")
        samples.frombytes(raw)
        if sys.byteorder == "big":
            samples.byteswap()
        dur_sec = len(samples) / 8000.0
        return samples, dur_sec
    except Exception:
        return None, 0.0


def _estimate_frame_f0_semitones(samples: array.array, start: int, win: int = 320, sr: int = 8000) -> float | None:
    """Szacuje wysokość tonu (F0 w półtonach wzgl. 220 Hz) dla ramki 40 ms metodą znormalizowanej autokorelacji."""
    end = start + win
    if end > len(samples):
        return None
    seg = [float(samples[k]) for k in range(start, end)]
    mean_v = sum(seg) / win
    x = [v - mean_v for v in seg]
    energy0 = sum(v * v for v in x)
    if energy0 < 1e-6:
        return None

    # Zakres 90 Hz .. 650 Hz (lags 12 .. 89 przy 8000 Hz) — idealny dla kobiecych i anime głosów (Fam / głos żeński)
    lag_min = 12
    lag_max = min(89, win - 32)
    best_lag = -1
    best_corr = 0.0
    corrs: dict[int, float] = {}

    for lag in range(lag_min, lag_max + 1):
        n_overlap = win - lag
        num = 0.0
        e_a = 0.0
        e_b = 0.0
        for k in range(n_overlap):
            va = x[k]
            vb = x[k + lag]
            num += va * vb
            e_a += va * va
            e_b += vb * vb
        denom = math.sqrt(e_a * e_b)
        c = (num / denom) if denom > 1e-9 else 0.0
        corrs[lag] = c
        if c > best_corr:
            best_corr = c
            best_lag = lag

    if best_lag < 0 or best_corr < 0.42:
        return None

    # Preferuj pierwszą harmoniczną (najmniejszy lag z mocnym pikiem >= 88% maksimum), żeby unikać błędów oktawowych
    chosen_lag = best_lag
    for lag in range(lag_min + 1, best_lag):
        c_cur = corrs[lag]
        if c_cur >= max(0.50, best_corr * 0.88) and c_cur >= corrs[lag - 1] and c_cur >= corrs[lag + 1]:
            chosen_lag = lag
            break

    # Interpolacja paraboliczna dla dokładności ułamkowej
    refined = float(chosen_lag)
    if (chosen_lag - 1) in corrs and (chosen_lag + 1) in corrs:
        y0 = corrs[chosen_lag - 1]
        y1 = corrs[chosen_lag]
        y2 = corrs[chosen_lag + 1]
        denom_p = 2.0 * (y0 - 2.0 * y1 + y2)
        if abs(denom_p) > 1e-9:
            delta = (y0 - y2) / denom_p
            if -0.5 <= delta <= 0.5:
                refined += delta

    f0 = sr / max(1.0, refined)
    return 12.0 * math.log2(f0 / 220.0)


def _pearson_corr(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    num = 0.0
    dx2 = 0.0
    dy2 = 0.0
    for i in range(n):
        ax = xs[i] - mx
        ay = ys[i] - my
        num += ax * ay
        dx2 += ax * ax
        dy2 += ay * ay
    if dx2 < 1e-9 or dy2 < 1e-9:
        # Oba fragmenty są bardzo stabilne (monotonny ton) — traktuj jako zgodne, jeśli oba są stabilne
        if dx2 < 1e-6 and dy2 < 1e-6:
            return 1.0
        return 0.0
    return max(-1.0, min(1.0, num / math.sqrt(dx2 * dy2)))


def _analyze_audio_pair_coverage_from_pcm(
    samples_a: array.array,
    dur_a: float,
    samples_b: array.array,
    dur_b: float,
    sr: int = 8000,
) -> dict:
    """Oblicza % pokrycia (timing + obwiednia mowy + intonacja F0 + zgodność długości) z surowych próbek PCM."""
    hop = 160   # 20 ms
    win = 320   # 40 ms

    def _rms_envelope(samples: array.array) -> tuple[list[float], list[bool]]:
        n_frames = max(1, (len(samples) - win) // hop + 1) if len(samples) >= win else (1 if len(samples) > 0 else 0)
        rms_vals: list[float] = []
        for fi in range(n_frames):
            st = fi * hop
            en = min(len(samples), st + win)
            cnt = max(1, en - st)
            s2 = 0.0
            for k in range(st, en):
                v = float(samples[k])
                s2 += v * v
            rms_vals.append(math.sqrt(s2 / cnt))
        if not rms_vals:
            return [], []
        sorted_r = sorted(rms_vals)
        p95 = sorted_r[min(len(sorted_r) - 1, int(len(sorted_r) * 0.95))]
        scale = max(p95, 1.0)
        norm_env = [min(1.5, r / scale) for r in rms_vals]
        vad = [v >= 0.10 for v in norm_env]
        return norm_env, vad

    env_a, vad_a = _rms_envelope(samples_a)
    env_b, vad_b = _rms_envelope(samples_b)
    n_max = max(len(env_a), len(env_b))
    if n_max == 0:
        return {"ok": False, "message": _tr('Puste pliki audio.', 'Empty audio files.')}

    # 1. Timing & speech activity overlap (padded to max duration so truncations/delays penalize cleanly)
    dot = 0.0
    na2 = 0.0
    nb2 = 0.0
    vad_inter = 0
    vad_a_cnt = 0
    vad_b_cnt = 0
    common_voiced_indices: list[int] = []

    for i in range(n_max):
        ea = env_a[i] if i < len(env_a) else 0.0
        eb = env_b[i] if i < len(env_b) else 0.0
        la = math.log1p(4.0 * ea)
        lb = math.log1p(4.0 * eb)
        dot += la * lb
        na2 += la * la
        nb2 += lb * lb
        va = vad_a[i] if i < len(vad_a) else False
        vb = vad_b[i] if i < len(vad_b) else False
        if va:
            vad_a_cnt += 1
        if vb:
            vad_b_cnt += 1
        if va and vb:
            vad_inter += 1
            common_voiced_indices.append(i)

    env_cos = (dot / math.sqrt(na2 * nb2)) if (na2 > 1e-9 and nb2 > 1e-9) else 0.0
    if vad_a_cnt + vad_b_cnt > 0:
        vad_f1 = (2.0 * vad_inter) / (vad_a_cnt + vad_b_cnt)
    else:
        vad_f1 = 1.0
    timing_pct = max(0.0, min(100.0, 100.0 * (0.55 * env_cos + 0.45 * vad_f1)))

    # 2. Intonation contour (mean-centered semitones so constant RVC pitch shift does not penalize!)
    step = max(1, len(common_voiced_indices) // 320)
    sampled_voiced = common_voiced_indices[::step]
    st_a_list: list[float] = []
    st_b_list: list[float] = []
    for fi in sampled_voiced:
        f0_a = _estimate_frame_f0_semitones(samples_a, fi * hop, win, sr)
        if f0_a is None:
            continue
        f0_b = _estimate_frame_f0_semitones(samples_b, fi * hop, win, sr)
        if f0_b is None:
            continue
        st_a_list.append(f0_a)
        st_b_list.append(f0_b)

    has_intonation = len(st_a_list) >= 6
    if has_intonation:
        r_level = _pearson_corr(st_a_list, st_b_list)
        da = [st_a_list[i] - st_a_list[i - 1] for i in range(1, len(st_a_list))]
        db = [st_b_list[i] - st_b_list[i - 1] for i in range(1, len(st_b_list))]
        r_delta = _pearson_corr(da, db)
        r_comb = 0.65 * r_level + 0.35 * r_delta
        intonation_pct = max(0.0, min(100.0, 100.0 * ((r_comb + 0.20) / 1.20)))
    else:
        intonation_pct = timing_pct

    # 3. Duration ratio
    max_d = max(dur_a, dur_b)
    min_d = min(dur_a, dur_b)
    dur_ratio = (min_d / max_d) if max_d > 1e-6 else 1.0
    duration_pct = max(0.0, min(100.0, 100.0 * dur_ratio))

    if has_intonation:
        raw_cov = 0.45 * timing_pct + 0.35 * intonation_pct + 0.20 * duration_pct
    else:
        raw_cov = 0.75 * timing_pct + 0.25 * duration_pct

    coverage_pct = round(max(0.0, min(100.0, raw_cov)), 1)
    if coverage_pct >= 75.0:
        tier = "good"
    elif coverage_pct >= 55.0:
        tier = "warn"
    else:
        tier = "bad"

    return {
        "ok": True,
        "coveragePct": coverage_pct,
        "timingPct": round(timing_pct, 1),
        "intonationPct": round(intonation_pct, 1),
        "durationPct": round(duration_pct, 1),
        "origDurationSec": round(dur_a, 3),
        "modDurationSec": round(dur_b, 3),
        "deltaMs": int(round((dur_b - dur_a) * 1000.0)),
        "tier": tier,
    }


def _analyze_audio_pair_coverage(p_orig: Path, p_mod: Path, ff: str) -> dict:
    samples_a, dur_a = _decode_pcm_mono_8khz(p_orig, ff)
    samples_b, dur_b = _decode_pcm_mono_8khz(p_mod, ff)
    if samples_a is None or samples_b is None:
        return {"ok": False, "message": _tr('Nie udało się zdekodować jednego z plików audio do analizy.',
            'Could not decode one of the audio files for analysis.')}
    return _analyze_audio_pair_coverage_from_pcm(samples_a, dur_a, samples_b, dur_b, sr=8000)


# ==============================================================================
# UE5 Archive Readers (.pak v3-v11 & IoStore .utoc/.ucas v3-v10) + Decoders
# ==============================================================================

_UE_PAK_MAGIC = 0x5A6F12E1
_UE_UTOC_MAGIC = b"-==--==--==--==-"


def _resolve_game_content_dirs(raw_path: str) -> tuple[Path | None, Path | None, Path | None, Path | None]:
    clean = _clean_pasted_path(raw_path)
    if not clean:
        return None, None, None, None
    p = Path(clean)
    if not p.exists():
        return None, None, None, None

    # Direct Paks folder
    if p.name.lower() == "paks" and p.is_dir():
        content_dir = p.parent
        movies_dir = content_dir / "Movies"
        return content_dir.parent, content_dir, p, (movies_dir if movies_dir.is_dir() else None)

    # Walk up if user gave Binaries\Win64 or Content\...
    cand_roots = [p]
    for parent in list(p.parents)[:4]:
        cand_roots.append(parent)

    for root in cand_roots:
        # Case A: root/Content/Paks
        paks = root / "Content" / "Paks"
        if paks.is_dir():
            movies = root / "Content" / "Movies"
            return root, root / "Content", paks, (movies if movies.is_dir() else None)
        # Case B: root/<ProjectName>/Content/Paks (e.g. Drunken Goddess Reflux/PUKEY_GODDESS_SHOT_TRICK/Content/Paks)
        try:
            for sub in root.iterdir():
                if sub.is_dir() and sub.name.lower() not in {"engine", "binaries", "saved", "ue4ss"}:
                    spaks = sub / "Content" / "Paks"
                    if spaks.is_dir():
                        smovies = sub / "Content" / "Movies"
                        return root, sub / "Content", spaks, (smovies if smovies.is_dir() else None)
        except OSError:
            pass

    # Fallback: check if Content/Movies exists alone
    for root in cand_roots:
        movies = root / "Content" / "Movies"
        if movies.is_dir():
            return root, root / "Content", None, movies

    return p, None, None, None


def _collect_fmodel_dirs() -> list[Path]:
    dirs: list[Path] = []
    for env_key in ("APPDATA", "LOCALAPPDATA"):
        v = os.environ.get(env_key)
        if not v:
            continue
        fm_dir = Path(v) / "FModel"
        if fm_dir.is_dir():
            dirs.append(fm_dir)
        cfg_file = fm_dir / "AppSettings.json"
        if cfg_file.is_file():
            try:
                cfg = json.loads(cfg_file.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(cfg, dict):
                    for key in ("OutputDirectory", "RawDataDirectory", "PropertiesDirectory", "TextureDirectory"):
                        val = cfg.get(key)
                        if isinstance(val, str) and val.strip():
                            p_val = Path(val.strip())
                            dirs.append(p_val)
                            dirs.append(p_val / ".data")
                            if p_val.parent != p_val:
                                dirs.append(p_val.parent)
            except Exception:
                pass
    return dirs


def _search_tool_in_dirs(
    names: tuple[str, ...],
    roots: list[Path],
    max_depth: int = 3,
    name_filter_roots: list[Path] | None = None,
) -> str | None:
    """Fast bounded-depth search for companion tools (Oodle DLL, vgmstream-cli, binkadec, retoc)."""
    wanted = {n.lower() for n in names}
    skip_dirs = {
        "content",
        "movies",
        "paks",
        "node_modules",
        ".git",
        "__pycache__",
        "windows",
        "programdata",
        "shadercache",
        "01_oryginalne_mp4",
        "02_unikalne_do_przerobki",
        "03_gotowe_klatki",
        "04_gotowe_mp4",
        "05_referencje",
        "06_audio_z_gry",
    }
    tool_dir_hints = ("senko", "fmodel", "vgm", "oodle", "bink", "retoc", "wolf", "tool", "narzedz", "narzędz", "bin")

    seen: set[str] = set()

    def _walk_bounded(root: Path, depth_limit: int) -> str | None:
        if not root or not root.exists():
            return None
        key = str(root).lower()
        if key in seen:
            return None
        seen.add(key)

        # Direct hits first (highest priority, respects names order)
        for nm in names:
            for cand in (root / nm, root / "tools" / nm, root / "Data" / nm, root / ".data" / nm, root / "Output" / ".data" / nm):
                if cand.is_file():
                    return str(cand.resolve())

        queue: list[tuple[Path, int]] = [(root, 0)]
        visited_dirs = 0
        while queue and visited_dirs < 400:
            cur, depth = queue.pop(0)
            if depth >= depth_limit:
                continue
            try:
                entries = list(cur.iterdir())
            except OSError:
                continue
            visited_dirs += 1
            for entry in entries:
                try:
                    if entry.is_file():
                        if entry.name.lower() in wanted:
                            return str(entry.resolve())
                    elif entry.is_dir():
                        low = entry.name.lower()
                        if low in skip_dirs or low.startswith("$"):
                            continue
                        queue.append((entry, depth + 1))
                except OSError:
                    continue
        return None

    for r in roots:
        hit = _walk_bounded(r, max_depth)
        if hit:
            return hit

    # Also inspect matching tool subfolders inside Downloads / Desktop / AppData
    for parent in name_filter_roots or []:
        if not parent or not parent.is_dir():
            continue
        try:
            for sub in parent.iterdir():
                if sub.is_dir() and any(h in sub.name.lower() for h in tool_dir_hints):
                    hit = _walk_bounded(sub, max_depth)
                    if hit:
                        return hit
        except OSError:
            continue
    return None


def _build_companion_search_roots(game_dir: str = "") -> tuple[list[Path], list[Path]]:
    app_dir = get_app_dir()
    roots: list[Path] = [app_dir, app_dir / "Data", app_dir / "tools", Path.cwd()]
    if app_dir.parent != app_dir:
        roots.append(app_dir.parent)
    roots.extend(_collect_fmodel_dirs())

    if game_dir:
        gr, _, _, _ = _resolve_game_content_dirs(game_dir)
        if gr:
            roots.append(gr)
            if gr.parent != gr:
                roots.append(gr.parent)

    home = Path.home()
    roots.extend([Path("C:/FModel"), Path("D:/FModel")])
    hint_parents = [home / "Downloads", home / "Desktop", home / "Documents"]
    for env_key in ("LOCALAPPDATA", "APPDATA"):
        ev = os.environ.get(env_key)
        if ev:
            hint_parents.append(Path(ev))
    return roots, hint_parents


def _save_shared_oodle_path(dll_path: str) -> None:
    try:
        if not dll_path or not Path(dll_path).is_file():
            return
        cfg_path = _ecosystem_config_path_global()
        data = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        if not isinstance(data, dict):
            data = {}
        if data.get("oodleDllPath") != dll_path:
            data["oodleDllPath"] = dll_path
            cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _find_oodle_dll(game_dir: str = "", custom_path: str = "") -> str | None:
    if custom_path:
        cp = Path(_clean_pasted_path(custom_path))
        if cp.is_file():
            resolved = str(cp.resolve())
            _save_shared_oodle_path(resolved)
            return resolved
    # 1. Check shared ecosystem folder & cached path so switching game folders never loses Oodle
    try:
        cfg_path = _ecosystem_config_path_global()
        direct_eco = cfg_path.parent / "oo2core_9_win64.dll"
        if direct_eco.is_file():
            return str(direct_eco.resolve())
        if cfg_path.exists():
            cached = str(json.loads(cfg_path.read_text(encoding="utf-8")).get("oodleDllPath") or "").strip()
            if cached and Path(cached).is_file():
                return str(Path(cached).resolve())
    except Exception:
        pass
    names = ("oo2core_9_win64.dll", "oo2core_8_win64.dll", "oo2core_7_win64.dll")
    roots, hint_parents = _build_companion_search_roots(game_dir)
    app_dir = get_app_dir()
    roots.extend([
        app_dir.parent / "Wolf Mod Loader" / "Data" / "tools",
        app_dir.parent / "Wolf Mod Loader" / "Data",
    ])
    hit = _search_tool_in_dirs(names, roots, max_depth=4, name_filter_roots=hint_parents)
    if hit:
        _save_shared_oodle_path(hit)
        return hit
    # 2. Fast shallow check across common Steam library folders (any installed UE/Oodle game)
    for steam_common in _steam_common_dirs():
        if not steam_common.is_dir():
            continue
        try:
            for game_sub in steam_common.iterdir():
                if not game_sub.is_dir():
                    continue
                for rel in (
                    "oo2core_9_win64.dll",
                    "bin/x64/oo2core_9_win64.dll",
                    "Engine/Binaries/ThirdParty/Oodle/Win64/oo2core_9_win64.dll",
                    "Engine/Binaries/Win64/oo2core_9_win64.dll",
                ):
                    cand = game_sub / rel
                    if cand.is_file():
                        resolved = str(cand.resolve())
                        _save_shared_oodle_path(resolved)
                        return resolved
        except OSError:
            pass
    return None


def _find_vgmstream_cli(custom_path: str = "", game_dir: str = "") -> str | None:
    if custom_path:
        cp = Path(_clean_pasted_path(custom_path))
        if cp.is_file():
            return str(cp.resolve())
    in_path = shutil.which("vgmstream-cli")
    if in_path:
        return in_path
    names = ("vgmstream-cli.exe", "vgmstream-cli")
    roots, hint_parents = _build_companion_search_roots(game_dir)
    return _search_tool_in_dirs(names, roots, max_depth=4, name_filter_roots=hint_parents)


def _find_binkadec_exe(game_dir: str = "") -> str | None:
    in_path = shutil.which("binkadec")
    if in_path:
        return in_path
    names = ("binkadec.exe", "binkadec")
    roots, hint_parents = _build_companion_search_roots(game_dir)
    return _search_tool_in_dirs(names, roots, max_depth=3, name_filter_roots=hint_parents)


def _find_retoc_exe(game_dir: str = "") -> str | None:
    try:
        cfg_path = _ecosystem_config_path_global()
        if cfg_path.exists():
            shared_rt = str(json.loads(cfg_path.read_text(encoding="utf-8")).get("retocPath") or "").strip()
            if shared_rt and Path(shared_rt).is_file():
                return str(Path(shared_rt).resolve())
    except Exception:
        pass
    app_dir = get_app_dir()
    for direct in (
        app_dir / "Data" / "tools" / "retoc.exe",
        app_dir.parent / "Wolf Mod Loader" / "Data" / "tools" / "retoc.exe",
        app_dir.parent / "Loader" / "tools" / "retoc.exe",
    ):
        if direct.is_file():
            return str(direct.resolve())
    in_path = shutil.which("retoc")
    if in_path:
        return in_path
    names = ("retoc.exe", "retoc")
    roots, hint_parents = _build_companion_search_roots(game_dir)
    return _search_tool_in_dirs(names, roots, max_depth=4, name_filter_roots=hint_parents)


class _OodleDecompressor:
    def __init__(self, dll_path: str):
        self.dll_path = dll_path
        self._lib = None
        if os.name == "nt" and dll_path and Path(dll_path).is_file():
            lib = ctypes.WinDLL(str(dll_path))
            fn = lib.OodleLZ_Decompress
            fn.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ssize_t,
                ctypes.c_void_p,
                ctypes.c_ssize_t,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_ssize_t,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_ssize_t,
                ctypes.c_int,
            ]
            fn.restype = ctypes.c_ssize_t
            self._lib = fn

    def decompress(self, data: bytes, raw_size: int) -> bytes:
        if not self._lib:
            raise RuntimeError(_tr('Brak załadowanej biblioteki oo2core_9_win64.dll do dekompresji Oodle.',
                'The Oodle decompression library oo2core_9_win64.dll is not loaded.'))
        out = (ctypes.c_char * raw_size)()
        res = self._lib(
            data,
            len(data),
            out,
            raw_size,
            1,  # fuzzSafe
            0,  # checkCRC
            0,  # verbosity
            None,
            0,
            None,
            None,
            None,
            0,
            3,  # threadPhase=Unthreaded
        )
        if res < 0:
            raise RuntimeError(_tr('OodleLZ_Decompress zwrócił błąd ({}).', 'OodleLZ_Decompress returned error {}.').format(res))
        return bytes(out[: raw_size if res == 0 else min(raw_size, int(res))])


def _decompress_ue_block(comp_bytes: bytes, uncomp_size: int, method_name: str, oodle: _OodleDecompressor | None) -> bytes:
    m = (method_name or "None").strip().lower()
    if m in ("", "none"):
        return comp_bytes[:uncomp_size]
    if m == "zlib":
        return zlib.decompress(comp_bytes)
    if m == "gzip":
        return zlib.decompress(comp_bytes, 16 + zlib.MAX_WBITS)
    if m == "oodle":
        if not oodle:
            raise RuntimeError(_tr('Wymagana biblioteka oo2core_9_win64.dll (kompresja Oodle).',
                'oo2core_9_win64.dll is required for Oodle compression.'))
        return oodle.decompress(comp_bytes, uncomp_size)
    if m == "zstd":
        try:
            import zstandard  # type: ignore
            return zstandard.ZstdDecompressor().decompress(comp_bytes, max_output_size=uncomp_size)
        except Exception as exc:
            raise RuntimeError(_tr('Kompresja Zstd niedostępna: {}', 'Zstd compression unavailable: {}').format(exc))
    raise RuntimeError(_tr('Nieobsługiwana metoda kompresji UE: {}', 'Unsupported UE compression method: {}').format(method_name))


def _read_fstring(buf: bytes, off: int) -> tuple[str, int]:
    if off + 4 > len(buf):
        return "", off
    length = struct.unpack_from("<i", buf, off)[0]
    off += 4
    if length == 0:
        return "", off
    if length < 0:
        char_count = -length
        byte_len = char_count * 2
        s = buf[off : off + byte_len].decode("utf-16-le", errors="ignore").rstrip("\x00")
        return s, off + byte_len
    s = buf[off : off + length].decode("utf-8", errors="ignore").rstrip("\x00")
    return s, off + length


def _find_repak_exe():
    app = get_app_dir()
    for folder in (get_data_dir() / "tools", app, app.parent / "Loader/tools",
                   app.parent / "Wolf Mod Loader/Data/tools"):
        exe = folder / "repak.exe"
        if exe.is_file():
            return str(exe.resolve())
    return shutil.which("repak.exe")


class UEPakReader:
    """Czytnik archiwów Unreal Engine 4/5 (.pak v3-v11)."""

    def __init__(self, pak_path: Path):
        self.pak_path = pak_path
        self.version = 0
        self.index_offset = 0
        self.index_size = 0
        self.index_encrypted = False
        self.compression_methods: list[str] = ["None"]
        self.mount_point = ""
        self.entries: list[dict] = []
        self._entry_map: dict[str, dict] = {}

    def parse(self):
        file_size = self.pak_path.stat().st_size
        with open(self.pak_path, "rb") as f:
            tail_len = min(file_size, 512)
            f.seek(file_size - tail_len)
            tail = f.read(tail_len)
            magic_bytes = struct.pack("<I", _UE_PAK_MAGIC)
            pos = tail.rfind(magic_bytes)
            if pos < 0:
                raise RuntimeError(_tr('Nieprawidłowy plik .pak (brak sygnatury UE).', 'Invalid .pak file (missing UE signature).'))
            footer_abs = file_size - tail_len + pos
            # Check encrypted flag byte right before magic (v4+: 16-byte GUID + 1-byte encrypted before magic)
            if pos >= 1:
                self.index_encrypted = tail[pos - 1] != 0
            f.seek(footer_abs + 4)
            self.version, self.index_offset, self.index_size = struct.unpack("<iQQ", f.read(20))
            f.seek(footer_abs + 4 + 20 + 20)  # skip 20-byte SHA1
            methods = ["None"]
            if self.version >= 8:
                rem = file_size - f.tell()
                # v8a has 4 methods (128B), v8b+/v11 has 5 methods (160B)
                m_count = 5 if rem >= 160 else (4 if rem >= 128 else 0)
                for _ in range(m_count):
                    raw_m = f.read(32)
                    name = raw_m.split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
                    methods.append(name or "None")
            self.compression_methods = methods

            if self.index_encrypted:
                return

            f.seek(self.index_offset)
            idx_buf = f.read(self.index_size)

            if self.version >= 10:
                self._parse_index_v11(f, idx_buf)
            else:
                self._parse_index_legacy(idx_buf)

    def _method_name(self, idx: int) -> str:
        if 0 <= idx < len(self.compression_methods):
            return self.compression_methods[idx] or "None"
        return "None"

    def _normalize_mount(self, mp: str, rel: str) -> str:
        m = mp.replace("\\", "/")
        while m.startswith("../"):
            m = m[3:]
        m = m.strip("/")
        r = rel.replace("\\", "/").lstrip("/")
        return f"{m}/{r}" if m else r

    def _parse_index_v11(self, fh, idx_buf: bytes):
        off = 0
        self.mount_point, off = _read_fstring(idx_buf, off)
        _num_entries = struct.unpack_from("<i", idx_buf, off)[0]
        off += 4
        _path_hash_seed = struct.unpack_from("<Q", idx_buf, off)[0]
        off += 8

        has_path_hash = struct.unpack_from("<i", idx_buf, off)[0]
        off += 4
        if has_path_hash:
            off += 8 + 8 + 20  # offset + size + sha1

        has_full_dir = struct.unpack_from("<i", idx_buf, off)[0]
        off += 4
        full_dir_offset = 0
        full_dir_size = 0
        if has_full_dir:
            full_dir_offset, full_dir_size = struct.unpack_from("<QQ", idx_buf, off)
            off += 16 + 20

        encoded_len = struct.unpack_from("<i", idx_buf, off)[0]
        off += 4
        encoded_buf = idx_buf[off : off + encoded_len]
        off += encoded_len

        # Unencoded trailing FPakEntry items (rare, usually 0)
        unencoded_entries: list[dict] = []
        if off + 4 <= len(idx_buf):
            unenc_count = struct.unpack_from("<i", idx_buf, off)[0]
            off += 4
            for _ in range(max(0, unenc_count)):
                e, off = self._read_full_entry(idx_buf, off)
                unencoded_entries.append(e)

        if not has_full_dir or full_dir_size <= 0:
            return

        fh.seek(full_dir_offset)
        dir_buf = fh.read(full_dir_size)
        doff = 0
        dir_count = struct.unpack_from("<i", dir_buf, doff)[0]
        doff += 4
        for _ in range(dir_count):
            dir_name, doff = _read_fstring(dir_buf, doff)
            file_count = struct.unpack_from("<i", dir_buf, doff)[0]
            doff += 4
            for _ in range(file_count):
                file_name, doff = _read_fstring(dir_buf, doff)
                enc_loc = struct.unpack_from("<i", dir_buf, doff)[0]
                doff += 4
                rel = f"{dir_name.strip('/')}/{file_name}" if dir_name.strip("/") else file_name
                vpath = self._normalize_mount(self.mount_point, rel)
                if enc_loc >= 0:
                    entry = self._decode_encoded_entry(encoded_buf, enc_loc, vpath)
                else:
                    u_idx = -(enc_loc + 1)
                    if 0 <= u_idx < len(unencoded_entries):
                        entry = dict(unencoded_entries[u_idx], vpath=vpath)
                    else:
                        continue
                self.entries.append(entry)
                self._entry_map[vpath] = entry

    def _decode_encoded_entry(self, buf: bytes, off: int, vpath: str) -> dict:
        flags = struct.unpack_from("<I", buf, off)[0]
        off += 4
        comp_method_idx = (flags >> 23) & 0x3F
        is_offset_32 = bool(flags & (1 << 31))
        is_uncomp_32 = bool(flags & (1 << 30))
        is_size_32 = bool(flags & (1 << 29))
        if (flags & 0x3F) == 0x3F:
            comp_block_size = struct.unpack_from("<I", buf, off)[0]
            off += 4
        else:
            comp_block_size = (flags & 0x3F) << 11
        comp_block_count = (flags >> 6) & 0xFFFF
        is_encrypted = bool(flags & (1 << 22))

        if is_offset_32:
            offset = struct.unpack_from("<I", buf, off)[0]
            off += 4
        else:
            offset = struct.unpack_from("<Q", buf, off)[0]
            off += 8

        if is_uncomp_32:
            uncomp_size = struct.unpack_from("<I", buf, off)[0]
            off += 4
        else:
            uncomp_size = struct.unpack_from("<Q", buf, off)[0]
            off += 8

        if comp_method_idx != 0:
            if is_size_32:
                comp_size = struct.unpack_from("<I", buf, off)[0]
                off += 4
            else:
                comp_size = struct.unpack_from("<Q", buf, off)[0]
                off += 8
        else:
            comp_size = uncomp_size

        blocks: list[tuple[int, int]] = []
        if comp_block_count > 0:
            # Inline entry header size before data blocks in v11:
            # 8(pos) + 8(compSize) + 8(uncompSize) + 4(method) + 20(sha1) + [4(blockCount) + blockCount*16] + 1(flags) + 4(blockSize)
            inline_hdr = 53 + (4 + comp_block_count * 16 if comp_method_idx != 0 else 0)
            if comp_block_count == 1 and not is_encrypted:
                blocks.append((inline_hdr, inline_hdr + comp_size))
            else:
                cur = inline_hdr
                for _ in range(comp_block_count):
                    blk_sz = struct.unpack_from("<I", buf, off)[0]
                    off += 4
                    blocks.append((cur, cur + blk_sz))
                    cur += blk_sz

        return {
            "vpath": vpath,
            "offset": offset,
            "compressedSize": comp_size,
            "uncompressedSize": uncomp_size,
            "compressionIndex": comp_method_idx,
            "compression": self._method_name(comp_method_idx),
            "encrypted": is_encrypted,
            "blocks": blocks,
            "compressionBlockSize": comp_block_size,
        }

    def _read_full_entry(self, buf: bytes, off: int) -> tuple[dict, int]:
        offset, comp_size, uncomp_size, method_idx = struct.unpack_from("<QQQi", buf, off)
        off += 28 + 20  # + sha1
        blocks: list[tuple[int, int]] = []
        if method_idx != 0:
            bcount = struct.unpack_from("<i", buf, off)[0]
            off += 4
            for _ in range(bcount):
                s, e = struct.unpack_from("<QQ", buf, off)
                off += 16
                blocks.append((s, e))
        flags_b = buf[off]
        off += 1
        blk_sz = struct.unpack_from("<I", buf, off)[0]
        off += 4
        return {
            "offset": offset,
            "compressedSize": comp_size,
            "uncompressedSize": uncomp_size,
            "compressionIndex": method_idx,
            "compression": self._method_name(method_idx),
            "encrypted": bool(flags_b & 1),
            "blocks": blocks,
            "compressionBlockSize": blk_sz,
        }, off

    def _parse_index_legacy(self, idx_buf: bytes):
        off = 0
        self.mount_point, off = _read_fstring(idx_buf, off)
        count = struct.unpack_from("<i", idx_buf, off)[0]
        off += 4
        for _ in range(count):
            rel, off = _read_fstring(idx_buf, off)
            entry, off = self._read_full_entry(idx_buf, off)
            vpath = self._normalize_mount(self.mount_point, rel)
            entry["vpath"] = vpath
            self.entries.append(entry)
            self._entry_map[vpath] = entry

    def read_entry_bytes(self, vpath: str, oodle: _OodleDecompressor | None = None) -> bytes:
        entry = self._entry_map.get(vpath)
        if not entry:
            raise KeyError(_tr('Brak wpisu w .pak: {}', 'Missing .pak entry: {}').format(vpath))
        if entry["encrypted"]:
            raise RuntimeError(_tr('Wpis w .pak jest zaszyfrowany AES.', 'The .pak entry is AES encrypted.'))

        with open(self.pak_path, "rb") as f:
            # Read inline FPakEntry header right at entry["offset"] to know exact data start
            f.seek(entry["offset"])
            hdr = f.read(48)
            _pos, _csize, _usize, method_idx = struct.unpack_from("<QQQi", hdr, 0)
            blocks: list[tuple[int, int]] = []
            if method_idx != 0:
                bcount = struct.unpack("<i", f.read(4))[0]
                for _ in range(bcount):
                    blocks.append(struct.unpack("<QQ", f.read(16)))
            _eflags = f.read(1)
            blk_sz = struct.unpack("<I", f.read(4))[0]
            data_start = f.tell()

            if method_idx == 0:
                return f.read(entry["uncompressedSize"])

            method_name = self._method_name(method_idx)
            out = bytearray()
            remaining = entry["uncompressedSize"]
            # In v5+, block start/end are relative to entry["offset"]
            for b_start, b_end in blocks:
                abs_start = entry["offset"] + b_start if self.version >= 5 else b_start
                abs_end = entry["offset"] + b_end if self.version >= 5 else b_end
                if abs_start < data_start:
                    abs_start = data_start
                f.seek(abs_start)
                comp_data = f.read(max(0, abs_end - abs_start))
                expected = min(blk_sz or remaining, remaining)
                try:
                    decoded = _decompress_ue_block(comp_data, expected, method_name, oodle)
                    if len(decoded) != expected:
                        raise ValueError(f"{method_name}: {len(decoded)} / {expected}")
                    out.extend(decoded)
                except (RuntimeError, OSError, ValueError) as exc:
                    if method_name.lower() != "oodle":
                        raise
                    repak = _find_repak_exe()
                    if not repak:
                        raise
                    result = subprocess.run(
                        [repak, "get", str(self.pak_path.resolve()), vpath],
                        cwd=Path(repak).parent, capture_output=True,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    if result.returncode or len(result.stdout) != entry["uncompressedSize"]:
                        detail = result.stderr[-500:].decode("utf-8", errors="replace")
                        raise RuntimeError(f"repak.exe ({vpath}): {detail or len(result.stdout)}") from exc
                    return result.stdout
                remaining -= expected
            return bytes(out[: entry["uncompressedSize"]])


class UEIoStoreReader:
    """Czytnik kontenerów Unreal Engine 5 IoStore (.utoc + .ucas, TocVersion 3..10)."""

    def __init__(self, utoc_path: Path, ucas_path: Path):
        self.utoc_path = utoc_path
        self.ucas_path = ucas_path
        self.version = 0
        self.entry_count = 0
        self.compression_block_size = 65536
        self.partition_size = 0
        self.container_flags = 0
        self.is_encrypted = False
        self.compression_methods: list[str] = ["None"]
        self.primary_compression = "None"
        self._chunk_ids: list[bytes] = []
        self._chunk_off_lens: list[tuple[int, int]] = []
        self._comp_blocks: list[tuple[int, int, int, int]] = []
        self._pkg_chunks: dict[int, dict[int, list[tuple[int, int]]]] = {}
        self._vpath_map: dict[str, int] = {}
        self.dir_index_error: str | None = None
        self.files: list[dict] = []

    def parse(self):
        raw = self.utoc_path.read_bytes()
        if len(raw) < 144 or raw[:16] != _UE_UTOC_MAGIC:
            raise RuntimeError(_tr('Nieprawidłowa sygnatura pliku .utoc.', 'Invalid .utoc signature.'))

        # FIoStoreTocHeader (144 bytes)
        self.version = raw[16]
        header_size = struct.unpack_from("<I", raw, 20)[0]
        self.entry_count = struct.unpack_from("<I", raw, 24)[0]
        comp_block_count = struct.unpack_from("<I", raw, 28)[0]
        comp_block_entry_size = struct.unpack_from("<I", raw, 32)[0]
        comp_method_count = struct.unpack_from("<I", raw, 36)[0]
        comp_method_len = struct.unpack_from("<I", raw, 40)[0]
        self.compression_block_size = struct.unpack_from("<I", raw, 44)[0] or 65536
        dir_index_size = struct.unpack_from("<I", raw, 48)[0]
        _partition_count = struct.unpack_from("<I", raw, 52)[0]
        _container_id = struct.unpack_from("<Q", raw, 56)[0]
        # EncryptionKeyGuid: 64..80 (16 bytes)
        self.container_flags = raw[80]
        self.is_encrypted = bool(self.container_flags & 0x02)
        is_signed = bool(self.container_flags & 0x04)
        is_indexed = bool(self.container_flags & 0x08) or dir_index_size > 0
        # Perfect hash counts at offset 84 (uint32) and 96 (uint32), PartitionSize at offset 88 (uint64)
        perfect_hash_seeds_count = struct.unpack_from("<I", raw, 84)[0]
        self.partition_size = struct.unpack_from("<Q", raw, 88)[0]
        chunks_without_perfect_hash = struct.unpack_from("<I", raw, 96)[0]

        off = header_size if header_size >= 144 else 144

        # 1. ChunkIds (12 bytes each: 8B ChunkId/PackageId, 2B ChunkIndex, 1B Pad, 1B ChunkType)
        self._chunk_ids = []
        self._pkg_chunks = {}
        for i in range(self.entry_count):
            cid = raw[off : off + 12]
            off += 12
            self._chunk_ids.append(cid)
            pkg_id = struct.unpack_from("<Q", cid, 0)[0]
            chunk_idx = struct.unpack_from("<H", cid, 8)[0]
            ctype = cid[11]
            self._pkg_chunks.setdefault(pkg_id, {}).setdefault(ctype, []).append((chunk_idx, i))

        # 2. ChunkOffsetLengths (10 bytes each: 5-byte BE offset + 5-byte BE length)
        self._chunk_off_lens = []
        for _ in range(self.entry_count):
            c_off = int.from_bytes(raw[off : off + 5], "big")
            c_len = int.from_bytes(raw[off + 5 : off + 10], "big")
            off += 10
            self._chunk_off_lens.append((c_off, c_len))

        # 3. Perfect hash tables (TocVersion >= 4: Seeds, >= 5: Overflow / WithoutPerfectHash)
        if self.version >= 4 and perfect_hash_seeds_count > 0:
            off += perfect_hash_seeds_count * 4
        if self.version >= 5 and chunks_without_perfect_hash > 0:
            off += chunks_without_perfect_hash * 4

        # 4. CompressionBlocks (12 bytes each: 5B LE offset, 3B LE compSize, 3B LE uncompSize, 1B methodIdx)
        cb_stride = comp_block_entry_size if comp_block_entry_size >= 12 else 12
        self._comp_blocks = []
        for _ in range(comp_block_count):
            b_off = int.from_bytes(raw[off : off + 5], "little")
            b_comp = int.from_bytes(raw[off + 5 : off + 8], "little")
            b_uncomp = int.from_bytes(raw[off + 8 : off + 11], "little")
            b_meth = raw[off + 11]
            off += cb_stride
            self._comp_blocks.append((b_off, b_comp, b_uncomp, b_meth))

        # 5. CompressionMethods
        methods = ["None"]
        for _ in range(comp_method_count):
            m_raw = raw[off : off + comp_method_len]
            off += comp_method_len
            m_name = m_raw.split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
            methods.append(m_name or "None")
        self.compression_methods = methods
        non_none = [m for m in methods if m and m != "None"]
        self.primary_compression = non_none[0] if non_none else "None"

        # 6. Optional Signatures
        if is_signed and off + 4 <= len(raw):
            hash_sz = struct.unpack_from("<i", raw, off)[0]
            if 0 < hash_sz < 4096:
                off += 4 + hash_sz * 2 + comp_block_count * 20

        # 7. DirectoryIndex (FIoDirectoryIndexResource)
        if is_indexed and dir_index_size > 0 and not self.is_encrypted:
            if off + dir_index_size <= len(raw):
                try:
                    self._parse_directory_index(raw[off : off + dir_index_size])
                except Exception as exc:
                    self.dir_index_error = str(exc)
                    self.files = []
                    self._vpath_map = {}
            # Fallback: if UE 5.x shifted DirectoryIndex offset, locate mount_point FString ("../../../..." or "../../...")
            if not self.files:
                self._fallback_parse_directory_index(raw, dir_index_size)

    def _fallback_parse_directory_index(self, raw: bytes, dir_index_size: int):
        for needle in (b"../../../", b"../../", b"../"):
            pos = 0
            while True:
                hit = raw.find(needle, pos)
                if hit < 4:
                    break
                pos = hit + 1
                cand_start = hit - 4
                slen = struct.unpack_from("<i", raw, cand_start)[0]
                if not (len(needle) + 1 <= slen <= 240):
                    continue
                if hit + slen > len(raw) or raw[hit + slen - 1] != 0:
                    continue
                end_pos = min(len(raw), cand_start + max(dir_index_size, 64))
                try:
                    self.files = []
                    self._vpath_map = {}
                    self._parse_directory_index(raw[cand_start:end_pos])
                    if self.files:
                        self.dir_index_error = None
                        return
                except Exception as exc:
                    self.dir_index_error = str(exc)
                    self.files = []
                    self._vpath_map = {}

    def _parse_directory_index(self, buf: bytes):
        off = 0
        mount_point, off = _read_fstring(buf, off)
        mp_clean = mount_point.replace("\\", "/")
        while mp_clean.startswith("../"):
            mp_clean = mp_clean[3:]
        mp_clean = mp_clean.strip("/")

        dir_count = struct.unpack_from("<i", buf, off)[0]
        off += 4
        if dir_count < 0 or dir_count > 500000 or off + dir_count * 16 > len(buf):
            raise ValueError(_tr('Nieprawidłowy dir_count w DirectoryIndex', 'Invalid dir_count in DirectoryIndex'))
        dirs: list[tuple[int, int, int, int]] = []
        for _ in range(dir_count):
            dirs.append(struct.unpack_from("<IIII", buf, off))
            off += 16

        file_count = struct.unpack_from("<i", buf, off)[0]
        off += 4
        if file_count < 0 or file_count > 2000000 or off + file_count * 12 > len(buf):
            raise ValueError(_tr('Nieprawidłowy file_count w DirectoryIndex', 'Invalid file_count in DirectoryIndex'))
        files: list[tuple[int, int, int]] = []
        for _ in range(file_count):
            files.append(struct.unpack_from("<III", buf, off))
            off += 12

        str_count = struct.unpack_from("<i", buf, off)[0]
        off += 4
        if str_count < 0 or str_count > 2000000:
            raise ValueError(_tr('Nieprawidłowy str_count w DirectoryIndex', 'Invalid str_count in DirectoryIndex'))
        strings: list[str] = []
        for _ in range(str_count):
            s, off = _read_fstring(buf, off)
            strings.append(s)

        NONE_IDX = 0xFFFFFFFF

        # Iterative tree walk (avoids Python RecursionError on wide sibling chains in UE5 containers)
        if dirs:
            stack: list[tuple[int, str]] = [(0, "")]
            visited_dirs: set[int] = set()
            while stack:
                dir_idx, prefix = stack.pop()
                if dir_idx == NONE_IDX or dir_idx >= len(dirs) or dir_idx in visited_dirs:
                    continue
                visited_dirs.add(dir_idx)
                name_idx, first_child, next_sibling, first_file = dirs[dir_idx]
                cur_prefix = prefix
                if name_idx != NONE_IDX and name_idx < len(strings):
                    seg = strings[name_idx].strip("/")
                    if seg:
                        cur_prefix = f"{prefix}/{seg}" if prefix else seg

                # Files in this directory
                f_idx = first_file
                guard = 0
                while f_idx != NONE_IDX and f_idx < len(files) and guard < 200000:
                    guard += 1
                    f_name_idx, f_next, toc_entry_idx = files[f_idx]
                    if f_name_idx < len(strings) and toc_entry_idx < self.entry_count:
                        fname = strings[f_name_idx]
                        rel = f"{cur_prefix}/{fname}" if cur_prefix else fname
                        vpath = f"{mp_clean}/{rel}" if mp_clean else rel
                        _, c_len = self._chunk_off_lens[toc_entry_idx]
                        pkg_id = struct.unpack_from("<Q", self._chunk_ids[toc_entry_idx], 0)[0]
                        bulk_sz = 0
                        sibs = self._pkg_chunks.get(pkg_id, {})
                        for bt in (2, 4, 3):
                            if bt in sibs:
                                bulk_sz += sum(self._chunk_off_lens[ti][1] for _, ti in sibs[bt] if ti != toc_entry_idx)
                        self._vpath_map[vpath.lower()] = toc_entry_idx
                        self.files.append({
                            "vpath": vpath,
                            "tocIndex": toc_entry_idx,
                            "size": c_len,
                            "bulkSize": bulk_sz,
                        })
                    f_idx = f_next

                if next_sibling != NONE_IDX:
                    stack.append((next_sibling, prefix))
                if first_child != NONE_IDX:
                    stack.append((first_child, cur_prefix))

    def _open_partition(self, partition_idx: int) -> Path:
        if partition_idx <= 0:
            return self.ucas_path
        return self.ucas_path.with_name(f"{self.ucas_path.stem}_s{partition_idx}.ucas")

    def read_chunk_bytes(self, toc_index: int, oodle: _OodleDecompressor | None = None) -> bytes:
        if self.is_encrypted:
            raise RuntimeError(_tr('Kontener .ucas jest zaszyfrowany AES.', 'The .ucas container is AES encrypted.'))
        c_off, c_len = self._chunk_off_lens[toc_index]
        if c_len == 0:
            return b""

        blk_sz = self.compression_block_size
        first_blk = c_off // blk_sz
        last_blk = (c_off + c_len - 1) // blk_sz
        start_in_first = c_off - (first_blk * blk_sz)

        out = bytearray()
        for b_idx in range(first_blk, last_blk + 1):
            if b_idx >= len(self._comp_blocks):
                break
            b_off, b_comp, b_uncomp, b_meth = self._comp_blocks[b_idx]
            part_idx = 0
            local_off = b_off
            if self.partition_size > 0:
                part_idx = b_off // self.partition_size
                local_off = b_off % self.partition_size
            ucas_part = self._open_partition(part_idx)
            with open(ucas_part, "rb") as f:
                f.seek(local_off)
                raw_blk = f.read(b_comp)
            m_name = self.compression_methods[b_meth] if b_meth < len(self.compression_methods) else "None"
            if b_meth == 0 or m_name == "None":
                out.extend(raw_blk[:b_uncomp])
            else:
                out.extend(_decompress_ue_block(raw_blk, b_uncomp, m_name, oodle))

        return bytes(out[start_in_first : start_in_first + c_len])

    def read_package_with_bulk(
        self,
        toc_index: int,
        oodle: _OodleDecompressor | None = None,
        vpath: str = "",
    ) -> tuple[bytes, bytes | None]:
        main_bytes = self.read_chunk_bytes(toc_index, oodle)
        pkg_id = struct.unpack_from("<Q", self._chunk_ids[toc_index], 0)[0]
        sibs = self._pkg_chunks.get(pkg_id, {})
        bulk_parts: list[bytes] = []
        for bt in (2, 4, 3, 11, 13):  # BulkData, MemoryMappedBulkData, OptionalBulkData, DerivedData, PackageResource
            if bt in sibs:
                for _cidx, ti in sorted(sibs[bt], key=lambda item: item[0]):
                    if ti == toc_index:
                        continue
                    try:
                        chunk_b = self.read_chunk_bytes(ti, oodle)
                        if chunk_b:
                            bulk_parts.append(chunk_b)
                    except Exception:
                        pass
                if bulk_parts:
                    break
        # Fallback: pair sibling .ubulk / .m.ubulk / .uptnl by virtual path if PackageId lookup had no bulk chunks
        if not bulk_parts and vpath and self._vpath_map:
            low_vp = vpath.lower()
            base_vp = low_vp[:-7] if low_vp.endswith(".uasset") else low_vp.rsplit(".", 1)[0]
            for bsuf in (".ubulk", ".m.ubulk", ".uptnl"):
                b_ti = self._vpath_map.get(base_vp + bsuf)
                if b_ti is not None and b_ti != toc_index:
                    try:
                        chunk_b = self.read_chunk_bytes(b_ti, oodle)
                        if chunk_b:
                            bulk_parts.append(chunk_b)
                            break
                    except Exception:
                        pass
        bulk_bytes = b"".join(bulk_parts) if bulk_parts else None
        return main_bytes, bulk_bytes


def _classify_ue_asset(vpath: str, size_bytes: int) -> dict:
    low = vpath.replace("\\", "/").lower()
    name = Path(low).name
    ext = Path(low).suffix

    is_fam = any(
        k in low
        for k in (
            "/fam/",
            "t_fam_",
            "fam_",
            "_fam",
            "bacchus/movie/fam",
            "standby_a_",
            "heroine",
            "goddess",
            "chara",
        )
    )

    if ext in {".mp4", ".bik", ".bk2", ".webm", ".mov"}:
        return {
            "category": "video",
            "isFam": is_fam,
            "hasAudioHint": True if is_fam else ("prerender" not in name),
            "destFolder": "01_Oryginalne_MP4",
        }

    # Localization / In-game text & dialogue assets (.locres, localization csv/json/txt, game DataTables/StringTables/Widgets/Dialogues)
    is_engine_icu = "/internationalization/" in low or "/icu/" in low
    is_engine_pkg = low.startswith("engine/") or "/engine/content/" in low
    if ext == ".locres":
        return {
            "category": "text",
            "isFam": True,
            "hasAudioHint": False,
            "destFolder": "09_Teksty_Z_Gry",
        }
    text_dir_markers = ("/localization/", "/text/", "/texts/", "/dialogue/", "/dialog/", "/serif/", "/stringtable/", "/stringtables/", "/lang/")
    if (
        not is_engine_icu
        and ext in {".csv", ".json", ".txt", ".po"}
        and any(m in low for m in text_dir_markers)
        and not name.endswith((".locmeta", ".manifest", ".archive"))
    ):
        return {
            "category": "text",
            "isFam": True,
            "hasAudioHint": False,
            "destFolder": "09_Teksty_Z_Gry",
        }
    if not is_engine_icu and not is_engine_pkg and ext == ".uasset":
        non_text_uasset_prefixes = (
            "t_", "m_", "mi_", "sm_", "sk_", "a_", "am_", "ns_", "sw_", "sc_", "se_",
            "bgm_", "vo_", "fms_", "mp_", "s_", "phys_", "skel_", "anim_", "spr_", "tex_", "bp_camera",
        )
        non_text_uasset_dirs = (
            "/movie/", "/movies/", "/sound/", "/sounds/", "/audio/", "/voice/", "/vo/", "/sfx/",
            "/se/", "/bgm/", "/music/", "/texture/", "/textures/", "/material/", "/materials/",
            "/mesh/", "/meshes/", "/animation/", "/animations/", "/vfx/", "/fx/", "/shader/",
            "/shaders/", "/map/", "/maps/", "/level/", "/levels/", "/art/",
        )
        non_text_uasset_suffixes = ("_sprite.uasset", "_flipbook.uasset", "_skeleton.uasset", "_physics.uasset")
        if (
            not name.startswith(non_text_uasset_prefixes)
            and not name.endswith(non_text_uasset_suffixes)
            and not any(d in low for d in non_text_uasset_dirs)
        ):
            text_uasset_prefixes = (
                "dt_", "st_", "da_", "wbp_", "wb_", "w_", "ui_", "umg_",
                "bp_dialog", "bp_talk", "bp_bar", "bp_fam", "bp_text", "bp_ui", "bp_game", "bp_hud", "bp_sub",
            )
            text_uasset_markers = (
                "_dt.uasset", "_st.uasset", "datatable", "stringtable", "/table", "/data/",
                "/master", "/dialog", "/serif", "/talk", "/text", "/subtitle", "/message",
                "/scenario", "/story", "/script", "/localization", "/lang", "/widget",
                "/menu", "/drink", "/event", "/ending", "/credit", "/tutorial",
            )
            is_ui_widget = "/ui/" in low and name.startswith(("wbp_", "wb_", "w_", "ui_", "umg_", "dt_", "st_", "da_", "bp_"))
            if is_ui_widget or name.startswith(text_uasset_prefixes) or any(m in low for m in text_uasset_markers):
                return {
                    "category": "text",
                    "isFam": True,
                    "hasAudioHint": False,
                    "destFolder": "09_Teksty_Z_Gry",
                }

    # Voice / dialogue candidates (tuned specifically for PUKEY GODDESS SHOT TRICK / Bacchus/Audio/Voice/*)
    voice_keys = (
        "/voice/",
        "/vo/",
        "/cv/",
        "/serif/",
        "/dialog",
        "/speech/",
        "/talk/",
        "bar_talk",
        "talk_phase",
        "vo_",
        "_vo_",
        "cv_",
        "voice_",
        "_voice",
        "serif_",
        "fam_vo",
        "v_fam",
        "se_fam",
        "fam_se",
        "fam_cry",
        "fam_laugh",
        "fam_drink",
        "fam_puke",
        "fam_vomit",
        "fam_sigh",
        "fam_breath",
        "sw_vo",
        "sc_vo",
        "cue_vo",
    )
    music_sfx_keys = (
        "/sound/",
        "/audio/",
        "/bgm/",
        "/music/",
        "/sfx/",
        "/se/",
        "/wwise",
        "/criware",
        "/fmod",
        "bgm_",
        "music_",
        "se_",
        "sfx_",
        "soundwave",
        "soundcue",
        "sw_",
        "sc_",
        "cue_",
    )
    audio_exts = {".wav", ".ogg", ".mp3", ".flac", ".m4a", ".wem", ".bnk", ".pck", ".awb", ".acb", ".bank", ".binka", ".ueba", ".hca"}
    # Only actual audio files or UE .uasset SoundWave/SoundCue packages can be audio (never ICU .res/.locres/.ini/.bin!)
    is_audio_file_type = (ext in audio_exts) or (ext == ".uasset")
    is_i18n_file = "/internationalization/" in low or "/localization/" in low
    non_audio_prefixes = ("t_", "m_", "mi_", "bp_", "w_", "wbp_", "dt_", "st_", "sm_", "sk_", "ns_", "fms_")

    # "serif_" in fam_serif_Wait_icon and "se_" in Base_Button are not audio markers.
    art_package = ext == ".uasset" and "/art/" in "/" + low and not any(
        folder in low for folder in ("/audio/", "/sound/", "/sounds/", "/voice/", "/sfx/", "/music/")
    )
    if is_audio_file_type and not art_package and not is_i18n_file and not name.startswith(non_audio_prefixes):
        if any(k in low for k in voice_keys):
            bucket = _pick_audio_bucket(vpath, "voice")
            return {
                "category": "voice",
                "isFam": True,
                "hasAudioHint": True,
                "destFolder": f"06_Audio_Z_Gry/{bucket}",
            }

        if ext in audio_exts or any(k in low for k in music_sfx_keys):
            is_voice_like = is_fam and not any(k in low for k in ("bgm", "music", "ambient", "ui_", "/se/", "/sfx/"))
            cat_final = "voice" if is_voice_like else "music_sfx"
            bucket = _pick_audio_bucket(vpath, cat_final)
            return {
                "category": cat_final,
                "isFam": is_fam,
                "hasAudioHint": True,
                "destFolder": f"06_Audio_Z_Gry/{bucket}",
            }

    # Textures / 2D Art
    tex_exts = {".png", ".jpg", ".jpeg", ".webp", ".tga", ".dds"}
    tex_keys = (
        "/texture",
        "/textures/",
        "/sprite",
        "/ui/",
        "/2d/",
        "/art/",
        "/illust",
        "/portrait",
        "/cutin",
        "/icon",
        "/still",
        "/t_",
        "t_fam",
        "t_ui_",
        "t_bg_",
        "t_special",
        "t_chara",
        "spr_",
        "tex_",
    )
    non_tex_prefixes = ("m_", "mi_", "bp_", "w_", "wbp_", "dt_", "st_", "sm_", "sk_", "a_", "am_", "ns_", "mp_", "fms_")
    if ext in tex_exts or (
        ext == ".uasset"
        and (art_package or any(k in low for k in tex_keys))
        and not name.startswith(non_tex_prefixes)
    ):
        return {
            "category": "texture",
            # Ignore GODDESS in the game directory for the Fam-only filter.
            "isFam": bool(re.search(r"(?:^|[/_.-])fam(?:mouth|line|room|[/_.-])", low.split("content/")[-1])),
            "hasAudioHint": False,
            "destFolder": "05_Referencje/Tekstury_2D",
        }

    return {
        "category": "other",
        "isFam": is_fam,
        "hasAudioHint": False,
        "destFolder": "05_Referencje/Katalog_Gry",
    }


def _normalize_movie_relpath(vpath: str) -> str:
    norm = vpath.replace("\\", "/").lstrip("/")
    low = norm.lower()
    for anchor in ("content/movies/", "movies/", "content/bacchus/movie/", "bacchus/movie/"):
        pos = low.find(anchor)
        if pos >= 0:
            tail = norm[pos + len(anchor) :].lstrip("/")
            if not tail.lower().startswith("bacchus/movie/"):
                if "bacchus/movie/" in anchor:
                    return f"Bacchus/Movie/{tail}"
                return tail
            return tail
    return Path(norm).name


_LOCRES_MAGIC = struct.pack("<4I", 0x7574140E, 0xFC034A67, 0x9D90154A, 0x1B7F37C3)


def _locres_read_fstring(data: bytes, pos: int) -> tuple[str, int]:
    if pos + 4 > len(data):
        raise ValueError(_tr('Nieoczekiwany koniec pliku podczas odczytu długości FString', 'Unexpected EOF reading FString length'))
    length = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    if length == 0:
        return "", pos
    if length > 0:
        if pos + length > len(data):
            raise ValueError(_tr('Nieoczekiwany koniec pliku podczas odczytu FString ANSI/UTF-8', 'Unexpected EOF reading ANSI/UTF-8 FString'))
        raw = data[pos : pos + length]
        pos += length
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        try:
            return raw.decode("utf-8"), pos
        except UnicodeDecodeError:
            return raw.decode("latin-1", errors="replace"), pos
    n_chars = -length
    byte_len = n_chars * 2
    if pos + byte_len > len(data):
        raise ValueError(_tr('Nieoczekiwany koniec pliku podczas odczytu FString UTF-16LE', 'Unexpected EOF reading UTF-16LE FString'))
    raw = data[pos : pos + byte_len]
    pos += byte_len
    txt = raw.decode("utf-16-le", errors="replace")
    if txt.endswith("\x00"):
        txt = txt[:-1]
    return txt, pos


def _locres_write_fstring(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(ch) < 128 and ch != "\x00" for ch in text):
        raw = text.encode("ascii") + b"\x00"
        return struct.pack("<i", len(raw)) + raw
    raw16 = text.encode("utf-16-le") + b"\x00\x00"
    return struct.pack("<i", -(len(raw16) // 2)) + raw16


def _parse_locres_bytes(data: bytes) -> dict:
    """Pure-Python Unreal Engine 4/5 .locres parser (supports versions 0, 1, 2, 3)."""
    if len(data) < 4:
        raise ValueError(_tr('Plik .locres jest pusty lub uszkodzony', 'The .locres file is empty or corrupt'))

    if len(data) >= 25 and data[:16] == _LOCRES_MAGIC:
        version = data[16]
        if version not in (1, 2, 3):
            raise ValueError(_tr('Nieobsługiwana wersja .locres: {}', 'Unsupported .locres version: {}').format(version))
        str_array_offset = struct.unpack_from("<q", data, 17)[0]
        if str_array_offset < 25 or str_array_offset >= len(data):
            raise ValueError(_tr('Nieprawidłowy offset tablicy napisów .locres', 'Invalid .locres string table offset'))

        # 1. Read LocalizedStringArray
        spos = str_array_offset
        str_count = struct.unpack_from("<I", data, spos)[0]
        spos += 4
        string_table: list[str] = []
        for _ in range(str_count):
            s_val, spos = _locres_read_fstring(data, spos)
            if version >= 2:
                spos += 4  # int32 ref_count
            string_table.append(s_val)

        # 2. Read Namespaces & Keys
        pos = 25
        if version >= 2:
            _entries_count = struct.unpack_from("<I", data, pos)[0]
            pos += 4
        ns_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4

        entries: list[dict] = []
        for _ in range(ns_count):
            ns_hash = None
            if version >= 2:
                ns_hash = struct.unpack_from("<I", data, pos)[0]
                pos += 4
            ns_name, pos = _locres_read_fstring(data, pos)
            key_count = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            for _ in range(key_count):
                key_hash = None
                if version >= 2:
                    key_hash = struct.unpack_from("<I", data, pos)[0]
                    pos += 4
                key_name, pos = _locres_read_fstring(data, pos)
                source_hash = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                str_idx = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                text_val = string_table[str_idx] if 0 <= str_idx < len(string_table) else ""
                entries.append({
                    "namespace": ns_name,
                    "key": key_name,
                    "text": text_val,
                    "nsHash": ns_hash,
                    "keyHash": key_hash,
                    "sourceHash": source_hash,
                })
        return {"version": version, "entries": entries}

    # Legacy v0 format
    pos = 0
    ns_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    entries = []
    for _ in range(ns_count):
        ns_name, pos = _locres_read_fstring(data, pos)
        key_count = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        for _ in range(key_count):
            key_name, pos = _locres_read_fstring(data, pos)
            source_hash = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            text_val, pos = _locres_read_fstring(data, pos)
            entries.append({
                "namespace": ns_name,
                "key": key_name,
                "text": text_val,
                "nsHash": None,
                "keyHash": None,
                "sourceHash": source_hash,
            })
    return {"version": 0, "entries": entries}


def _patch_locres_bytes(orig_bytes: bytes, overrides: dict[tuple[str, str], str]) -> tuple[bytes, int]:
    """Losslessly patches ONLY overridden (namespace, key) entries in a UE4/UE5 .locres binary.
    Preserves exact format version, all hashes, and every untouched entry verbatim."""
    parsed = _parse_locres_bytes(orig_bytes)
    version = parsed["version"]
    entries = parsed["entries"]

    applied = 0
    namespaces_order: list[str] = []
    ns_hashes: dict[str, int | None] = {}
    ns_entries: dict[str, list[dict]] = {}

    for e in entries:
        ns = e["namespace"]
        key = e["key"]
        new_e = dict(e)
        if (ns, key) in overrides:
            new_val = str(overrides[(ns, key)])
            if new_val != new_e["text"]:
                new_e["text"] = new_val
                applied += 1
        if ns not in ns_entries:
            namespaces_order.append(ns)
            ns_hashes[ns] = e["nsHash"]
            ns_entries[ns] = []
        ns_entries[ns].append(new_e)

    if applied == 0:
        return orig_bytes, 0

    out = bytearray()
    if version == 0:
        out.extend(struct.pack("<I", len(namespaces_order)))
        for ns in namespaces_order:
            out.extend(_locres_write_fstring(ns))
            items = ns_entries[ns]
            out.extend(struct.pack("<I", len(items)))
            for e in items:
                out.extend(_locres_write_fstring(e["key"]))
                out.extend(struct.pack("<I", int(e["sourceHash"]) & 0xFFFFFFFF))
                out.extend(_locres_write_fstring(e["text"]))
    else:
        str_to_idx: dict[str, int] = {}
        str_list: list[str] = []
        str_refs: list[int] = []
        for ns in namespaces_order:
            for e in ns_entries[ns]:
                txt = e["text"]
                if txt not in str_to_idx:
                    str_to_idx[txt] = len(str_list)
                    str_list.append(txt)
                    str_refs.append(1)
                else:
                    str_refs[str_to_idx[txt]] += 1

        out.extend(_LOCRES_MAGIC)
        out.extend(struct.pack("<B", version))
        out.extend(struct.pack("<q", 0))  # placeholder for LocalizedStringArray offset
        if version >= 2:
            total_count = sum(len(ns_entries[ns]) for ns in namespaces_order)
            out.extend(struct.pack("<I", total_count))
        out.extend(struct.pack("<I", len(namespaces_order)))
        for ns in namespaces_order:
            if version >= 2:
                out.extend(struct.pack("<I", int(ns_hashes[ns] or 0) & 0xFFFFFFFF))
            out.extend(_locres_write_fstring(ns))
            items = ns_entries[ns]
            out.extend(struct.pack("<I", len(items)))
            for e in items:
                if version >= 2:
                    out.extend(struct.pack("<I", int(e["keyHash"] or 0) & 0xFFFFFFFF))
                out.extend(_locres_write_fstring(e["key"]))
                out.extend(struct.pack("<I", int(e["sourceHash"]) & 0xFFFFFFFF))
                out.extend(struct.pack("<i", str_to_idx[e["text"]]))

        str_array_offset = len(out)
        struct.pack_into("<q", out, 17, str_array_offset)
        out.extend(struct.pack("<I", len(str_list)))
        for txt, ref_cnt in zip(str_list, str_refs):
            out.extend(_locres_write_fstring(txt))
            if version >= 2:
                out.extend(struct.pack("<i", ref_cnt))

    patched_bytes = bytes(out)
    # Round-trip verification so we never emit a corrupt .locres
    verify = _parse_locres_bytes(patched_bytes)
    if len(verify["entries"]) != len(entries):
        raise ValueError(_tr('Weryfikacja .locres nie powiodła się (niezgodna liczba wpisów)',
            '.locres verification failed (entry count mismatch)'))
    return patched_bytes, applied


def _normalize_text_relpath(vpath: str) -> str:
    norm = vpath.replace("\\", "/").lstrip("/")
    low = norm.lower()
    pos = low.find("content/")
    if pos >= 0:
        norm = norm[pos + len("content/") :]
    parts = [p for p in Path(norm).parts if p not in (".", "..", "")]
    if not parts:
        return "text_file"
    safe = [_sanitize_filename_py(seg, "sub") for seg in parts]
    return "/".join(safe)


def _is_engine_text_vpath(vpath: str) -> bool:
    """Rozpoznaje wewnętrzne, techniczne pliki lokalizacji silnika UE (np. Engine.locres, Editor.locres)."""
    low = vpath.replace("\\", "/").lstrip("/").lower()
    name = Path(low).name
    if low.startswith("engine/"):
        return True
    engine_path_markers = (
        "/engine/content/localization/",
        "/localization/engine/",
        "/localization/editor",
        "/localization/propertynames/",
        "/localization/keywords/",
        "/localization/category/",
        "/localization/tooltips/",
    )
    if any(m in low for m in engine_path_markers):
        return True
    engine_filenames = {
        "engine.locres",
        "engine.locres.json",
        "editor.locres",
        "editor.locres.json",
        "editortutorials.locres",
        "editortutorials.locres.json",
        "propertynames.locres",
        "propertynames.locres.json",
        "keywords.locres",
        "keywords.locres.json",
        "category.locres",
        "category.locres.json",
        "tooltips.locres",
        "tooltips.locres.json",
    }
    if name.startswith("onlinesubsystem") or "/onlinesubsystem" in low:
        return True
    return name in engine_filenames


def _guess_text_culture(vpath: str) -> str:
    parts = [p for p in vpath.replace("\\", "/").split("/") if p]
    for seg in reversed(parts[:-1]):
        if re.match(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$", seg):
            return seg
    return "default"


def _flatten_json_strings(obj, prefix: str = "", out: list[dict] | None = None) -> list[dict]:
    if out is None:
        out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            nxt = f"{prefix}.{k}" if prefix else str(k)
            _flatten_json_strings(v, nxt, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            nxt = f"{prefix}[{i}]"
            _flatten_json_strings(v, nxt, out)
    elif isinstance(obj, str):
        out.append({"namespace": "", "key": prefix, "text": obj})
    return out


def _extract_ue_text_document(
    data: bytes,
    vpath: str,
    ext: str,
    archive_name: str = "",
    source_container: str = "pak",
) -> dict | None:
    ext_l = ext.lower()
    culture = _guess_text_culture(vpath)
    if ext_l == ".locres":
        parsed = _parse_locres_bytes(data)
        entries = [
            {
                "namespace": e["namespace"],
                "key": e["key"],
                "text": e["text"],
                "sourceHash": e["sourceHash"],
            }
            for e in parsed["entries"]
        ]
        return {
            "schemaVersion": 1,
            "kind": "wolf_text_source",
            "sourceType": "locres",
            "virtualPath": vpath,
            "archiveName": archive_name,
            "culture": culture,
            "locresVersion": parsed["version"],
            "patchable": source_container in {"pak", "loose"},
            "entries": entries,
        }

    if ext_l == ".json":
        try:
            text_str = data.decode("utf-8-sig")
            parsed_json = json.loads(text_str)
            entries = _flatten_json_strings(parsed_json)
            if not entries:
                return None
            return {
                "schemaVersion": 1,
                "kind": "wolf_text_source",
                "sourceType": "pak_json",
                "virtualPath": vpath,
                "archiveName": archive_name,
                "culture": culture,
                "patchable": source_container == "pak",
                "entries": entries,
            }
        except Exception:
            return None

    if ext_l in {".csv", ".txt", ".po"}:
        try:
            text_str = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text_str = data.decode("utf-16", errors="ignore")
        lines = text_str.splitlines()
        entries = [
            {"namespace": "", "key": f"L{idx:05d}", "text": ln}
            for idx, ln in enumerate(lines, 1)
            if ln.strip()
        ]
        if not entries:
            return None
        return {
            "schemaVersion": 1,
            "kind": "wolf_text_source",
            "sourceType": f"pak_{ext_l.lstrip('.')}",
            "virtualPath": vpath,
            "archiveName": archive_name,
            "culture": culture,
            "patchable": source_container == "pak",
            "entries": entries,
        }

    if ext_l == ".uasset":
        extracted_strings = _extract_ue_fstrings_from_package(data)
        if not extracted_strings:
            return None
        stem = Path(vpath).stem
        found_entries = [
            {"namespace": stem, "key": f"TXT_{idx:04d}", "text": s}
            for idx, s in enumerate(extracted_strings, 1)
        ]
        return {
            "schemaVersion": 1,
            "kind": "wolf_text_source",
            "sourceType": "ue_runtime_text",
            "virtualPath": vpath,
            "archiveName": archive_name,
            "culture": culture if culture != "default" else "game",
            "patchable": True,
            "entries": found_entries,
        }

    return None


_UE_META_PREFIXES = (
    "/script/", "/game/", "/engine/", "/temp/", "/niagara/", "/paper2d/",
    "default__", "k2node_", "edgraph", "ubergraph", "executeubergraph",
    "pf_", "epixelformat", "eblendmode", "evisibility", "etext", "eslate",
    "fvector", "frotator", "ftransform", "flinearcolor", "fslate", "fkey",
    "ftext", "fstring", "fname", "uwidget", "ucanvas", "utextblock",
    "umaterial", "utexture", "usound", "widgettree", "canvaspanel",
    "verticalbox", "horizontalbox", "sizebox", "scrollbox", "scalebox",
    "gen_variable", "scs_node", "simpleconstructionscript",
    "inheritablecomponenthandler", "button_", "image_", "textblock_",
    "richtextblock_", "horizontalbox_", "verticalbox_", "canvaspanel_",
    "overlay_", "border_", "spacer_", "sizebox_", "scrollbox_", "widget_",
)

_UE_META_EXACT = {
    "none", "true", "false", "slot", "font", "brush", "style", "overlay",
    "border", "spacer", "margin", "padding", "visibility", "cursor",
    "clipping", "rootcomponent", "defaultsceneroot", "rendertransform",
    "colorandopacity", "shadowcolorandopacity", "tooltiptext",
    "bisvariable", "bisenabled", "bautowraptext", "justification",
    "mindesiredwidth", "wraptextat", "lineheightpercentage",
    "horizontalalignment", "verticalalignment", "objectproperty",
    "structproperty", "arrayproperty", "boolproperty", "floatproperty",
    "intproperty", "strproperty", "textproperty", "nameproperty",
    "byteproperty", "enumproperty", "softobjectproperty", "delegateproperty",
    "multicastinlinedelegateproperty", "mapproperty", "setproperty",
    "classproperty", "interfaceproperty", "doubleproperty", "fieldpathproperty",
    "userwidget", "blueprintgeneratedclass", "datatable", "stringtable",
    "widgetblueprintgeneratedclass", "regular", "bold", "italic", "light",
}


def _is_human_dialogue_candidate(s: str) -> bool:
    val = s.strip()
    if not val or len(val) > 800:
        return False
    # Reject control characters other than tabs/newlines
    for ch in val:
        o = ord(ch)
        if o < 32 and ch not in ("\n", "\r", "\t"):
            return False
        if 0x7F <= o <= 0x9F:
            return False
    # Must contain at least one letter (Latin, Polish, Japanese, Chinese, Korean, etc.)
    if not any(ch.isalpha() for ch in val):
        return False
    # Reject pure punctuation/placeholders like ####, ---, {0}
    stripped_fmt = re.sub(r"\{[^}]*\}|<[^>]+>|%[0-9.$+-]*[a-zA-Z]", " ", val).strip()
    if not stripped_fmt or not any(ch.isalpha() for ch in stripped_fmt):
        return False

    low = val.lower()
    if low in _UE_META_EXACT:
        return False
    if low.startswith(_UE_META_PREFIXES):
        return False
    if low.endswith((".uasset", ".uexp", ".ubulk", ".png", ".jpg", ".mp4", ".wav", ".ogg", ".cpp", ".h", ".ttf", ".otf", "_c", "_gen_variable")):
        return False
    if re.match(r"^[0-9a-f]{16,}$", low) or re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", low):
        return False

    has_non_ascii_alpha = any(ch.isalpha() and ord(ch) > 127 for ch in val)
    if has_non_ascii_alpha:
        return True

    # Pure ASCII heuristics: reject UE reflection/code tokens while keeping dialogue & UI names
    if len(val) < 2:
        return False
    if " " not in val and "\n" not in val:
        if any(sep in val for sep in ("::", "/", "\\", "_")):
            return False
        if re.match(r"^[A-Z]{2,}[0-9]+$", val):
            return False
        # Reject multi-hump CamelCase UE symbol names (e.g., ReceiveBeginPlay, CameraRigProxyAssetTypeTooltip)
        humps = re.findall(r"[a-z][A-Z]", val)
        if len(humps) >= 2:
            return False
        if len(humps) == 1 and val[0].isupper() and len(val) >= 12:
            return False
        if low.startswith(("get", "set", "on", "is", "has", "can", "try", "bp", "wbp", "dt", "st", "mi", "sm", "sk")) and humps:
            return False
    return True


def _extract_ue_fstrings_from_package(data: bytes, max_entries: int = 250000) -> list[str]:
    """Ekstrahuje czytelne ciągi FString (UTF-16LE oraz UTF-8) z ugotowanego pliku .uasset/.uexp UE4/UE5."""
    n = len(data)
    if n < 12:
        return []
    found: list[str] = []
    seen: set[str] = set()

    def _accept(candidate: str) -> bool:
        clean = candidate.replace("\r\n", "\n").strip()
        if not clean or clean in seen:
            return False
        if not _is_human_dialogue_candidate(clean):
            return False
        seen.add(clean)
        found.append(clean)
        return True

    # Pass 1: UTF-16LE length-prefixed FStrings (negative int32 length: Japanese, Polish, Unicode dialogues)
    i = 0
    limit = n - 6
    while i < limit and len(found) < max_entries:
        # Quick byte check: negative int32 in [-2048, -2] has high bytes 0xFF 0xFF
        if data[i + 2] == 0xFF and data[i + 3] == 0xFF:
            raw_len = struct.unpack_from("<i", data, i)[0]
            if -2048 <= raw_len <= -2:
                n_chars = -raw_len
                byte_len = n_chars * 2
                end = i + 4 + byte_len
                if end <= n and data[end - 2] == 0 and data[end - 1] == 0:
                    payload = data[i + 4 : end - 2]
                    # Reject if contains premature UTF-16 null terminator
                    has_inner_null = False
                    for k in range(0, len(payload), 2):
                        if payload[k] == 0 and payload[k + 1] == 0:
                            has_inner_null = True
                            break
                    if not has_inner_null:
                        try:
                            s = payload.decode("utf-16-le")
                            if _accept(s):
                                i = end
                                continue
                        except UnicodeDecodeError:
                            pass
        i += 1

    # Pass 2: UTF-8/ASCII length-prefixed FStrings (positive int32 length: English/Polish UTF-8 dialogues & names)
    i = 0
    while i < limit and len(found) < max_entries:
        # Positive int32 in [2, 2048] has high bytes 0x00 0x00
        if data[i + 2] == 0x00 and data[i + 3] == 0x00:
            raw_len = struct.unpack_from("<i", data, i)[0]
            if 2 <= raw_len <= 2048:
                end = i + 4 + raw_len
                if end <= n and data[end - 1] == 0:
                    payload = data[i + 4 : end - 1]
                    if payload and 0 not in payload:
                        try:
                            s = payload.decode("utf-8")
                            if _accept(s):
                                i = end
                                continue
                        except UnicodeDecodeError:
                            pass
        i += 1

    return found


def _clean_asset_subfolder(vpath: str) -> str:
    norm = vpath.replace("\\", "/").lstrip("/")
    low = norm.lower()
    pos = low.find("content/")
    if pos >= 0:
        norm = norm[pos + len("content/") :]
    parts = [p for p in Path(norm).parent.parts if p not in (".", "..", "")]
    if not parts:
        return "Misc"
    safe = [_sanitize_filename_py(seg, "sub") for seg in parts[:4]]
    return "/".join(safe)


def _pick_audio_bucket(vpath: str, category: str) -> str:
    low = vpath.replace("\\", "/").lower()
    if any(k in low for k in (".bnk", ".awb", ".acb", ".bank")):
        return "06_Surowe_Banki"
    if any(k in low for k in ("bar_talk", "talk_phase", "/dialog", "serif")):
        return "01_Dialogi_Bar"
    if category == "voice" or any(k in low for k in ("/voice/", "/vo/", "/cv/", "fam_vo", "voice_")):
        return "02_Glosy_Fam"
    if any(k in low for k in ("/bgm/", "/music/", "bgm_", "music_", "theme", "title_song", "loop_music", "jingle")):
        return "04_Muzyka_BGM"
    if any(k in low for k in ("prerender_op", "glosy_z_klipow_mp4", "audio_z_mp4")):
        return "05_Audio_Z_MP4"
    return "03_Efekty_SFX"


# UE5 PixelFormat -> (dxgi_format, bytes_per_block_or_pixel, is_block_compressed)
_UE_PF_TO_DXGI: dict[str, tuple[int, int, bool]] = {
    "BC7": (98, 16, True),
    "DXT5": (77, 16, True),
    "DXT1": (71, 8, True),
    "BC5": (83, 16, True),
    "BC4": (80, 8, True),
    "B8G8R8A8": (87, 4, False),
    "R8G8B8A8": (28, 4, False),
    "FloatRGBA": (10, 8, False),
    "G8": (61, 1, False),
}

_UE_TEX_FMT_RE = re.compile(rb"PF_(BC7|BC5|BC4|DXT1|DXT5|B8G8R8A8|R8G8B8A8|FloatRGBA|G8)\x00")


def _ue_tex_storage_size(fmt: str, w: int, h: int) -> int:
    _dxgi, bpp_or_blk, is_bc = _UE_PF_TO_DXGI[fmt]
    if is_bc:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bpp_or_blk
    return w * h * bpp_or_blk


def _parse_ue5_texture_platform_data(uasset: bytes, ubulk: bytes | None) -> tuple[str, int, int, bytes] | None:
    """
    Dokładny parser UE 5.x FTexturePlatformData (kompatybilny z PUKEY GODDESS SHOT TRICK / UE 5.8.3).
    Odczytuje nagłówek (SizeX, SizeY, PackedData/Depth, PF_*\\x00, FirstMip, NumMips) oraz tablicę mipmap
    z weryfikacją stopki (cw, ch, depth) dla każdego poziomu — zarówno dla tekstur inline (.uasset),
    jak i zewnętrznych (.ubulk). Eliminuje przesunięcie bloków DXT5/BC7.
    """
    bulk_size = len(ubulk) if ubulk else 0
    u_len = len(uasset)

    for m in _UE_TEX_FMT_RE.finditer(uasset):
        if m.start() < 16:
            continue
        w, h, raw_depth, str_len = struct.unpack_from("<4I", uasset, m.start() - 16)
        if str_len != len(m.group(0)):
            continue
        if not (1 <= w <= 16384 and 1 <= h <= 16384):
            continue
        depth = raw_depth & 0x3FFFFFFF
        if not (1 <= depth <= 128):
            continue
        fmt = m.group(1).decode("ascii")

        # Try standard offset right after PF_*\x00; also try +8 bytes if bHasOptData (bit 31) is set
        candidate_starts = [m.end()]
        if raw_depth & 0x80000000:
            candidate_starts.append(m.end() + 8)

        for start_p in candidate_starts:
            if start_p + 8 > u_len:
                continue
            skip, count = struct.unpack_from("<2I", uasset, start_p)
            if skip != 0 or not (1 <= count <= 16):
                continue

            p = start_p + 8
            bulk_off = 0
            levels: list[tuple[bool, int, int, int, int]] = []
            valid = True

            for j in range(count):
                if p + 4 > u_len:
                    valid = False
                    break
                mip_idx = struct.unpack_from("<I", uasset, p)[0]
                if mip_idx != j:
                    valid = False
                    break
                p += 4
                cw = max(1, w >> j)
                ch = max(1, h >> j)
                mip_sz = _ue_tex_storage_size(fmt, cw, ch) * depth

                # Determine whether mip j is stored externally in .ubulk or inline in .uasset,
                # verified by the exact (cw, ch, depth) trailing triple!
                is_ext_here = (
                    bulk_size > 0
                    and bulk_off + mip_sz <= bulk_size
                    and p + 12 <= u_len
                    and struct.unpack_from("<III", uasset, p) == (cw, ch, depth)
                )
                is_inline_here = (
                    not is_ext_here
                    and p + mip_sz + 12 <= u_len
                    and struct.unpack_from("<III", uasset, p + mip_sz) == (cw, ch, depth)
                )

                if is_ext_here:
                    levels.append((True, bulk_off, mip_sz, cw, ch))
                    bulk_off += mip_sz
                    p += 12
                elif is_inline_here:
                    levels.append((False, p, mip_sz, cw, ch))
                    p += mip_sz + 12
                else:
                    valid = False
                    break

            if valid and levels:
                ext0, off0, sz0, cw0, ch0 = levels[0]
                slice_sz = _ue_tex_storage_size(fmt, cw0, ch0)
                if ext0 and ubulk is not None:
                    raw_mip = ubulk[off0 : off0 + slice_sz]
                else:
                    raw_mip = uasset[off0 : off0 + slice_sz]
                if len(raw_mip) == slice_sz:
                    return fmt, cw0, ch0, raw_mip

    return None


def _build_dds_fourcc_header(w: int, h: int, fourcc: bytes, mip_size: int) -> bytes:
    """Klasyczny 128-bajtowy nagłówek DDS (DXT1 / DXT5) bez rozszerzenia DX10 — 100% zgodności z FFmpeg."""
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000
    hdr = bytearray(128)
    hdr[0:4] = b"DDS "
    struct.pack_into("<I", hdr, 4, 124)          # dwSize
    struct.pack_into("<I", hdr, 8, flags)        # dwFlags
    struct.pack_into("<I", hdr, 12, h)           # dwHeight
    struct.pack_into("<I", hdr, 16, w)           # dwWidth
    struct.pack_into("<I", hdr, 20, mip_size)    # dwPitchOrLinearSize
    struct.pack_into("<I", hdr, 24, 1)           # dwDepth
    struct.pack_into("<I", hdr, 28, 1)           # dwMipMapCount
    struct.pack_into("<I", hdr, 76, 32)          # pf.dwSize
    struct.pack_into("<I", hdr, 80, 0x4)         # DDPF_FOURCC
    hdr[84:88] = fourcc[:4]
    struct.pack_into("<I", hdr, 108, 0x1000)     # DDSCAPS_TEXTURE
    return bytes(hdr)


def _build_dds_dx10_header(w: int, h: int, dxgi_fmt: int, mip_size: int, bpp_or_blk: int, is_bc: bool) -> bytes:
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | (0x80000 if is_bc else 0x8)
    pitch_or_linear = mip_size if is_bc else (w * bpp_or_blk)
    hdr = bytearray(148)
    hdr[0:4] = b"DDS "
    struct.pack_into("<I", hdr, 4, 124)          # dwSize
    struct.pack_into("<I", hdr, 8, flags)        # dwFlags
    struct.pack_into("<I", hdr, 12, h)           # dwHeight
    struct.pack_into("<I", hdr, 16, w)           # dwWidth
    struct.pack_into("<I", hdr, 20, pitch_or_linear)
    struct.pack_into("<I", hdr, 24, 1)           # dwDepth
    struct.pack_into("<I", hdr, 28, 1)           # dwMipMapCount
    # DDS_PIXELFORMAT at offset 76 (32 bytes)
    struct.pack_into("<I", hdr, 76, 32)          # pf.dwSize
    struct.pack_into("<I", hdr, 80, 0x4)         # DDPF_FOURCC
    hdr[84:88] = b"DX10"
    struct.pack_into("<I", hdr, 108, 0x1000)     # DDSCAPS_TEXTURE
    # DDS_HEADER_DXT10 at offset 128 (20 bytes)
    struct.pack_into("<I", hdr, 128, dxgi_fmt)   # dxgiFormat
    struct.pack_into("<I", hdr, 132, 3)          # D3D10_RESOURCE_DIMENSION_TEXTURE2D
    struct.pack_into("<I", hdr, 136, 0)          # miscFlag
    struct.pack_into("<I", hdr, 140, 1)          # arraySize
    struct.pack_into("<I", hdr, 144, 0)          # miscFlags2
    return bytes(hdr)


def _try_decode_mip_with_pillow(fmt: str, w: int, h: int, mip_bytes: bytes, out_png: Path) -> bool:
    """Opcjonalna szybka ścieżka przez Pillow (bcn / raw), jeśli PIL jest dostępny w środowisku."""
    try:
        from PIL import Image  # type: ignore
    except Exception:
        return False
    try:
        bcn_map = {"DXT1": (1, "RGBA"), "DXT5": (3, "RGBA"), "BC4": (4, "L"), "BC5": (5, "RGB"), "BC7": (7, "RGBA")}
        if fmt in bcn_map:
            bcn_n, mode = bcn_map[fmt]
            img = Image.frombytes(mode, (w, h), mip_bytes, "bcn", (bcn_n,))
        elif fmt == "B8G8R8A8":
            img = Image.frombytes("RGBA", (w, h), mip_bytes, "raw", "BGRA")
        elif fmt == "R8G8B8A8":
            img = Image.frombytes("RGBA", (w, h), mip_bytes, "raw", "RGBA")
        elif fmt == "G8":
            img = Image.frombytes("L", (w, h), mip_bytes, "raw", "L")
        else:
            return False
        img.save(str(out_png), format="PNG")
        return out_png.exists() and out_png.stat().st_size > 0
    except Exception:
        return False


def _decode_ue_texture_to_png(
    uasset: bytes,
    ubulk: bytes | None,
    out_png: Path,
    ff: str | None,
    cancel_event: threading.Event | None = None,
    register_proc=None,
) -> tuple[bool, str]:
    parsed = _parse_ue5_texture_platform_data(uasset, ubulk)

    # Legacy fallback for non-Zen UE4 .pak textures (only when exact UE5 parser did not match)
    if parsed is None:
        matched_fmt: str | None = None
        pf_pos = -1
        for m in _UE_TEX_FMT_RE.finditer(uasset):
            if m.start() > pf_pos:
                matched_fmt = m.group(1).decode("ascii")
                pf_pos = m.start()
        if not matched_fmt:
            return False, _tr('Nie znaleziono nagłówka Texture2D (PF_*)', 'Texture2D header (PF_*) not found')
        if ubulk:
            scan_start = max(0, pf_pos - 40)
            for off in range(pf_pos - 12, scan_start - 1, -1):
                if off + 8 > len(uasset):
                    continue
                cw, ch = struct.unpack_from("<II", uasset, off)
                if 16 <= cw <= 8192 and 16 <= ch <= 8192 and (cw % 2 == 0) and (ch % 2 == 0):
                    exp_sz = _ue_tex_storage_size(matched_fmt, cw, ch)
                    if exp_sz <= len(ubulk) <= int(exp_sz * 1.45) + 4096:
                        parsed = (matched_fmt, cw, ch, ubulk[:exp_sz])
                        break

    if parsed is None:
        return False, _tr('Nie dopasowano struktury mipmap Texture2D (FTexturePlatformData)',
            'Could not match the Texture2D mipmap layout (FTexturePlatformData)')

    fmt, w, h, mip_bytes = parsed

    # 1. Optional Pillow fast path (instant in-process decode without spawning FFmpeg)
    if _try_decode_mip_with_pillow(fmt, w, h, mip_bytes, out_png):
        return True, f"{w}x{h} PF_{fmt}"

    if not ff:
        return False, _tr('Brak FFmpeg do konwersji tekstury -> PNG', 'FFmpeg required for texture-to-PNG conversion')

    # 2. Raw uncompressed pixel formats -> feed FFmpeg rawvideo directly (zero DDS ambiguity)
    raw_pix_map = {"B8G8R8A8": "bgra", "R8G8B8A8": "rgba", "G8": "gray"}
    if fmt in raw_pix_map:
        tmp_raw = out_png.with_suffix(".tmp.raw")
        try:
            tmp_raw.write_bytes(mip_bytes)
            ok, msg = run_ffmpeg(
                ["-f", "rawvideo", "-pix_fmt", raw_pix_map[fmt], "-s", f"{w}x{h}", "-i", str(tmp_raw), "-frames:v", "1", str(out_png)],
                cancel_event=cancel_event,
                register_proc=register_proc,
            )
            if ok and out_png.exists() and out_png.stat().st_size > 0:
                return True, f"{w}x{h} PF_{fmt}"
            return False, msg
        finally:
            tmp_raw.unlink(missing_ok=True)

    # 3. Block-compressed formats -> classic FourCC DDS for DXT1/DXT5, DX10 DDS for BC7/BC5/BC4/FloatRGBA
    dxgi_fmt, bpp_or_blk, is_bc = _UE_PF_TO_DXGI[fmt]
    if fmt in ("DXT1", "DXT5"):
        dds_hdr = _build_dds_fourcc_header(w, h, fmt.encode("ascii"), len(mip_bytes))
    else:
        dds_hdr = _build_dds_dx10_header(w, h, dxgi_fmt, len(mip_bytes), bpp_or_blk, is_bc)

    tmp_dds = out_png.with_suffix(".tmp.dds")
    try:
        tmp_dds.write_bytes(dds_hdr + mip_bytes)
        ok, msg = run_ffmpeg(
            ["-i", str(tmp_dds), "-frames:v", "1", str(out_png)],
            cancel_event=cancel_event,
            register_proc=register_proc,
        )
        if ok and out_png.exists() and out_png.stat().st_size > 0:
            return True, f"{w}x{h} PF_{fmt}"
        return False, msg
    finally:
        tmp_dds.unlink(missing_ok=True)


def _transcode_audio_file(
    src_file: Path,
    dst_wav: Path,
    ff: str | None,
    vgm: str | None,
    cancel_event: threading.Event | None = None,
    register_proc=None,
    ffmpeg_input_fmt: str | None = None,
) -> bool:
    creationflags = 0x08000000 if os.name == "nt" else 0
    if vgm and Path(vgm).is_file():
        try:
            proc = subprocess.run(
                [vgm, "-i", "-o", str(dst_wav), str(src_file)],
                capture_output=True,
                creationflags=creationflags,
                timeout=30,
            )
            if proc.returncode == 0 and dst_wav.exists() and dst_wav.stat().st_size > 44:
                return True
        except Exception:
            pass
    if ff:
        args: list[str] = []
        if ffmpeg_input_fmt:
            args.extend(["-f", ffmpeg_input_fmt])
        args.extend(["-i", str(src_file), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", str(dst_wav)])
        ok, _ = run_ffmpeg(
            args,
            cancel_event=cancel_event,
            register_proc=register_proc,
        )
        if ok and dst_wav.exists() and dst_wav.stat().st_size > 44:
            return True
    return False


def _strip_binka_ffff_markers(frames_raw: bytes) -> bytes:
    """Walk 0x9999 BinkAudio frames and drop any 0xFFFF UE5 trimmed-block padding markers."""
    out = bytearray()
    off = 0
    n = len(frames_raw)
    while off + 4 <= n:
        magic = struct.unpack_from("<H", frames_raw, off)[0]
        if magic == 0x9999:
            sz = struct.unpack_from("<H", frames_raw, off + 2)[0]
            end = off + 4 + sz
            if end > n:
                out.extend(frames_raw[off:])
                break
            out.extend(frames_raw[off:end])
            off = end
        elif magic == 0xFFFF:
            off += 2
        else:
            nxt = frames_raw.find(b"\x99\x99", off + 1)
            if nxt < 0:
                break
            off = nxt
    return bytes(out) if len(out) >= 8 else frames_raw


def _pack_1fcb_header(hdr_28: bytes, seek_entries_override: int | None = None) -> bytes:
    """Convert 28-byte UE BinkAudio ('ABEU'/'UEBA') header into 24-byte classic '1FCB' header for FFmpeg binka."""
    version = hdr_28[4]
    channels = hdr_28[5]
    rate, sample_count = struct.unpack_from("<II", hdr_28, 8)
    max_comp_space, flags = struct.unpack_from("<HH", hdr_28, 16)
    seek_entries, blocks_per_seek = struct.unpack_from("<HH", hdr_28, 24)
    if seek_entries_override is not None:
        seek_entries = seek_entries_override
    return struct.pack(
        "<4sBBHIIIHH",
        b"1FCB",
        version if version in (1, 2) else 1,
        channels,
        min(65535, rate),
        sample_count,
        max_comp_space,
        flags,
        seek_entries,
        blocks_per_seek,
    )


def _strip_seek_chunks_by_scan(bulk: bytes) -> bytes | None:
    """Fallback SEEK-chunk stripper when FStreamedAudioChunk descriptor table differs."""
    starts: list[tuple[int, int]] = []
    pos = 0
    n = len(bulk)
    while pos + 15 <= n:
        hit = bulk.find(b"SEEK", pos)
        if hit < 0 or hit + 15 > n:
            break
        count = struct.unpack_from("<I", bulk, hit + 11)[0]
        payload_start = hit + 15 + 2 * count
        if count <= 65535 and payload_start + 2 <= n and bulk[payload_start : payload_start + 2] == b"\x99\x99":
            starts.append((hit, payload_start))
            pos = payload_start + 2
        else:
            pos = hit + 4
    if not starts:
        return None
    segments: list[bytes] = []
    for i, (_h, p_start) in enumerate(starts):
        seg_end = starts[i + 1][0] if i + 1 < len(starts) else n
        if seg_end > p_start:
            segments.append(bulk[p_start:seg_end])
    return b"".join(segments) if segments else None


def _reconstruct_ue5_binka_from_seek_bulk(
    uasset: bytes,
    ubulk: bytes,
) -> tuple[bytes, bytes, bytes | None] | None:
    """
    Exact UE 5.8 streamed Bink Audio reconstructor (matching Senko-Workshop/media.py):
    - Last 'ABEU' in .uasset holds the 28-byte binka_ue_file_header at `at`
    - FStreamedAudioChunk descriptors sit at `at + 44 + 20 * j` (uint32 chunk size in .ubulk)
    - Single-block assets may carry 2 identical copies in .ubulk (`bulk[:sz] == bulk[sz:]`)
    - Each chunk in .ubulk starts with b'SEEK', uint32 seek entry count at +11, and raw BinkAudio frames at +15 + 2*count
    """
    if not uasset or not ubulk:
        return None

    # Locate rightmost valid 28-byte ABEU/UEBA header in .uasset
    at = -1
    for sig in (b"ABEU", b"UEBA"):
        search_end = len(uasset)
        while True:
            pos = uasset.rfind(sig, 0, search_end)
            if pos < 0:
                break
            search_end = pos
            if pos + 28 > len(uasset):
                continue
            channels = uasset[pos + 5]
            rate = struct.unpack_from("<I", uasset, pos + 8)[0]
            if 1 <= channels <= 8 and 4000 <= rate <= 192000:
                at = pos
                break
        if at >= 0:
            break
    if at < 0:
        return None

    hdr_28 = uasset[at : at + 28]
    bulk_view = ubulk

    # Handle duplicated single-block copy in .ubulk (Senko-Workshop audio_copies)
    if at + 56 <= len(uasset):
        sz0 = struct.unpack_from("<I", uasset, at + 44)[0]
        if sz0 > 15 and len(ubulk) == 2 * sz0 and ubulk[:sz0] == ubulk[sz0:]:
            bulk_view = ubulk[sz0 : sz0 + sz0]

    payload: bytes | None = None
    if bulk_view[:4] == b"SEEK":
        # Primary exact path: walk FStreamedAudioChunk sizes at at + 44 + 20 * j
        segments: list[bytes] = []
        off = 0
        j = 0
        ok_walk = True
        while off < len(bulk_view) and at + 48 + 20 * j <= len(uasset):
            sz = struct.unpack_from("<I", uasset, at + 44 + 20 * j)[0]
            if sz <= 15 or off + sz > len(bulk_view):
                ok_walk = False
                break
            seg = bulk_view[off : off + sz]
            if seg[:4] != b"SEEK":
                ok_walk = False
                break
            count = struct.unpack_from("<I", seg, 11)[0]
            frame_off = 15 + 2 * count
            if frame_off > sz:
                ok_walk = False
                break
            segments.append(seg[frame_off:])
            off += sz
            j += 1
        if ok_walk and segments and off == len(bulk_view):
            payload = b"".join(segments)
        else:
            # Fallback: scan SEEK boundaries directly inside bulk_view
            payload = _strip_seek_chunks_by_scan(bulk_view)

    if not payload:
        return None

    # Exact Senko-Workshop output: 28-byte ABEU header + concatenated BinkAudio frame segments
    raw_ueba = hdr_28 + payload
    # Converted 24-byte 1FCB header with seek_entries=0 (all SEEK tables stripped) for FFmpeg fallback
    hdr_1fcb = _pack_1fcb_header(hdr_28, seek_entries_override=0)
    conv_1fcb = hdr_1fcb + payload
    cleaned_frames = _strip_binka_ffff_markers(payload)
    cleaned_1fcb = (hdr_1fcb + cleaned_frames) if cleaned_frames != payload else None
    return raw_ueba, conv_1fcb, cleaned_1fcb


def _find_valid_ueba_stream(uasset: bytes, ubulk: bytes | None) -> tuple[bytes, bytes, bytes | None] | None:
    """
    Locate UE 4.27–5.8 Bink Audio ('ABEU' / 'UEBA' — 28-byte binka_ue_file_header):
      1. First try UE 5.x streamed SEEK-chunked .uasset + .ubulk reconstruction (exact PGST / UE 5.8 format)
      2. Then fall back to contiguous inline ABEU/UEBA stream inside ubulk or uasset
    Returns:
      (raw_ueba_stream, converted_1fcb_stream, cleaned_1fcb_stream_or_None)
    """
    if uasset and ubulk:
        streamed = _reconstruct_ue5_binka_from_seek_bulk(uasset, ubulk)
        if streamed:
            return streamed

    sources: list[tuple[bytes, bytes | None]] = []
    if ubulk:
        sources.append((ubulk, None))
    if uasset:
        sources.append((uasset, ubulk))

    for primary, tail_extra in sources:
        for sig in (b"ABEU", b"UEBA"):
            search_from = 0
            while True:
                pos = primary.find(sig, search_from)
                if pos < 0:
                    break
                search_from = pos + 1
                if pos + 28 > len(primary):
                    continue
                channels = primary[pos + 5]
                rate = struct.unpack_from("<I", primary, pos + 8)[0]
                file_size = struct.unpack_from("<I", primary, pos + 20)[0]
                seek_entries = struct.unpack_from("<H", primary, pos + 24)[0]
                if not (1 <= channels <= 8 and 4000 <= rate <= 192000):
                    continue
                if file_size > 128 * 1024 * 1024:
                    continue
                seek_bytes_len = seek_entries * 2
                if file_size > 0 and 28 + seek_bytes_len > file_size:
                    continue

                raw_stream = primary[pos:]
                if file_size > 28 and len(raw_stream) < file_size and tail_extra:
                    raw_stream = raw_stream + tail_extra
                if file_size > 28 and len(raw_stream) >= file_size:
                    raw_stream = raw_stream[:file_size]
                if len(raw_stream) <= 28 + seek_bytes_len:
                    continue

                hdr_28 = raw_stream[:28]
                seek_table = raw_stream[28 : 28 + seek_bytes_len]
                frames_raw = raw_stream[28 + seek_bytes_len :]
                hdr_1fcb = _pack_1fcb_header(hdr_28)
                conv_1fcb = hdr_1fcb + seek_table + frames_raw
                cleaned_frames = _strip_binka_ffff_markers(frames_raw)
                cleaned_1fcb = (hdr_1fcb + seek_table + cleaned_frames) if cleaned_frames != frames_raw else None
                return raw_stream, conv_1fcb, cleaned_1fcb
    return None


def _decode_ueba_to_wav(
    raw_ueba: bytes,
    conv_1fcb: bytes,
    cleaned_1fcb: bytes | None,
    stem: str,
    out_dir: Path,
    raw_fallback_dir: Path,
    ff: str | None,
    vgm: str | None,
    cancel_event: threading.Event | None = None,
    register_proc=None,
    binkadec_path: str | None = None,
) -> tuple[Path, bool]:
    creationflags = 0x08000000 if os.name == "nt" else 0
    out_wav = out_dir / f"{stem}.wav"
    tmp_binka = out_dir / f"_tmp_{stem}.binka"
    tmp_1fcb = out_dir / f"_tmp_{stem}_1fcb.binka"

    try:
        # 1. vgmstream-cli -i -o out.wav in.binka (exact Senko-Workshop command — handles UE 5.8 ABEU + BA2 natively!)
        if vgm and Path(vgm).is_file():
            tmp_binka.write_bytes(raw_ueba)
            try:
                proc = subprocess.run(
                    [vgm, "-i", "-o", str(out_wav), str(tmp_binka)],
                    capture_output=True,
                    creationflags=creationflags,
                    timeout=30,
                )
                if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 44:
                    return out_wav, True
            except Exception:
                pass

        # 2. binkadec.exe (official UE5 BinkAudio decoder if present in AppDir / FModel/.data)
        binkadec = binkadec_path or _find_binkadec_exe()
        if binkadec and Path(binkadec).is_file():
            if not tmp_binka.exists():
                tmp_binka.write_bytes(raw_ueba)
            try:
                proc = subprocess.run(
                    [binkadec, "-i", str(tmp_binka), "-o", str(out_wav)],
                    capture_output=True,
                    creationflags=creationflags,
                    timeout=30,
                )
                if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 44:
                    return out_wav, True
            except Exception:
                pass

        # 3. FFmpeg native binka demuxer on converted 1FCB header (works out of the box with zero extra tools!)
        if ff:
            tmp_1fcb.write_bytes(conv_1fcb)
            if _transcode_audio_file(tmp_1fcb, out_wav, ff, None, cancel_event, register_proc, ffmpeg_input_fmt="binka"):
                return out_wav, True
            if cleaned_1fcb:
                tmp_1fcb.write_bytes(cleaned_1fcb)
                if _transcode_audio_file(tmp_1fcb, out_wav, ff, None, cancel_event, register_proc, ffmpeg_input_fmt="binka"):
                    return out_wav, True
            # 4. Also try raw ABEU/UEBA directly with FFmpeg (newer FFmpeg builds)
            if not tmp_binka.exists():
                tmp_binka.write_bytes(raw_ueba)
            if _transcode_audio_file(tmp_binka, out_wav, ff, None, cancel_event, register_proc):
                return out_wav, True
    finally:
        tmp_binka.unlink(missing_ok=True)
        tmp_1fcb.unlink(missing_ok=True)

    # All decoders failed -> preserve reconstructed .binka stream in 06_Surowe_Banki
    raw_fallback_dir.mkdir(parents=True, exist_ok=True)
    raw_out = raw_fallback_dir / f"{stem}.binka"
    raw_out.write_bytes(raw_ueba)
    return raw_out, False


def _carve_and_decode_audio(
    uasset: bytes,
    ubulk: bytes | None,
    stem: str,
    orig_ext: str,
    out_dir: Path,
    ff: str | None,
    vgm: str | None,
    cancel_event: threading.Event | None = None,
    register_proc=None,
    raw_fallback_dir: Path | None = None,
    binkadec_path: str | None = None,
) -> list[tuple[Path, bool]]:
    results: list[tuple[Path, bool]] = []
    raw_ext = orig_ext.lower()
    fallback_dir = raw_fallback_dir or out_dir

    # 1. Direct standard audio files
    if raw_ext in {".wav", ".ogg", ".mp3", ".flac", ".m4a"}:
        out_p = out_dir / f"{stem}{raw_ext}"
        out_p.write_bytes(uasset)
        return [(out_p, True)]

    # 2. Direct exotic streams (.wem / .binka / .ueba / .hca)
    if raw_ext in {".wem", ".binka", ".ueba", ".hca", ".adx"}:
        ueba_hit = _find_valid_ueba_stream(uasset, None)
        if ueba_hit:
            raw_ueba, conv_1fcb, cleaned_1fcb = ueba_hit
            return [
                _decode_ueba_to_wav(
                    raw_ueba,
                    conv_1fcb,
                    cleaned_1fcb,
                    stem,
                    out_dir,
                    fallback_dir,
                    ff,
                    vgm,
                    cancel_event,
                    register_proc,
                    binkadec_path=binkadec_path,
                )
            ]
        tmp_p = out_dir / f"{stem}{raw_ext}"
        tmp_p.write_bytes(uasset)
        out_wav = out_dir / f"{stem}.wav"
        in_fmt = "binka" if uasset[:4] == b"1FCB" else None
        if _transcode_audio_file(tmp_p, out_wav, ff, vgm, cancel_event, register_proc, ffmpeg_input_fmt=in_fmt):
            tmp_p.unlink(missing_ok=True)
            return [(out_wav, True)]
        if fallback_dir != out_dir:
            fallback_dir.mkdir(parents=True, exist_ok=True)
            moved = fallback_dir / tmp_p.name
            shutil.move(str(tmp_p), str(moved))
            return [(moved, False)]
        return [(tmp_p, False)]

    # 3. Wwise SoundBank (.bnk: BKHD / DIDX / DATA)
    if raw_ext == ".bnk" or uasset[:4] == b"BKHD":
        didx_pos = uasset.find(b"DIDX")
        data_pos = uasset.find(b"DATA")
        if didx_pos >= 0 and data_pos >= 0 and didx_pos + 8 <= len(uasset) and data_pos + 8 <= len(uasset):
            didx_len = struct.unpack_from("<I", uasset, didx_pos + 4)[0]
            data_base = data_pos + 8
            for off in range(didx_pos + 8, min(len(uasset) - 12, didx_pos + 8 + didx_len), 12):
                wem_id, rel_off, wem_sz = struct.unpack_from("<III", uasset, off)
                wem_bytes = uasset[data_base + rel_off : data_base + rel_off + wem_sz]
                if len(wem_bytes) < 16:
                    continue
                tmp_wem = out_dir / f"{stem}_{wem_id}.wem"
                tmp_wem.write_bytes(wem_bytes)
                out_wav = out_dir / f"{stem}_{wem_id}.wav"
                if _transcode_audio_file(tmp_wem, out_wav, ff, vgm, cancel_event, register_proc):
                    tmp_wem.unlink(missing_ok=True)
                    results.append((out_wav, True))
                else:
                    results.append((tmp_wem, False))
            if results:
                return results

    # 4. CRI ADX2 AWB container (AFS2)
    if raw_ext == ".awb" or uasset[:4] == b"AFS2":
        if len(uasset) >= 16:
            off_sz = uasset[5] if uasset[5] in (2, 4) else 4
            id_sz = uasset[6] if uasset[6] in (2, 4) else 2
            count = struct.unpack_from("<I", uasset, 8)[0]
            align = struct.unpack_from("<H", uasset, 12)[0] or 32
            ids_start = 16
            offs_start = ids_start + count * id_sz
            if offs_start + (count + 1) * off_sz <= len(uasset) and count <= 2000:
                fmt = "<I" if off_sz == 4 else "<H"
                offsets = [struct.unpack_from(fmt, uasset, offs_start + i * off_sz)[0] for i in range(count + 1)]
                for i in range(count):
                    st = offsets[i]
                    if st % align:
                        st += align - (st % align)
                    en = offsets[i + 1]
                    chunk = uasset[st:en]
                    if len(chunk) < 16:
                        continue
                    c_ext = ".hca" if b"HCA" in chunk[:8] else ".adx"
                    tmp_c = out_dir / f"{stem}_{i:03d}{c_ext}"
                    tmp_c.write_bytes(chunk)
                    out_wav = out_dir / f"{stem}_{i:03d}.wav"
                    if _transcode_audio_file(tmp_c, out_wav, ff, vgm, cancel_event, register_proc):
                        tmp_c.unlink(missing_ok=True)
                        results.append((out_wav, True))
                    else:
                        results.append((tmp_c, False))
                if results:
                    return results

    # 5a. UE 4.27–5.8 Bink Audio (ABEU / UEBA — default UE 5.8 USoundWave codec!)
    ueba_hit = _find_valid_ueba_stream(uasset, ubulk)
    if ueba_hit:
        raw_ueba, conv_1fcb, cleaned_1fcb = ueba_hit
        return [
            _decode_ueba_to_wav(
                raw_ueba,
                conv_1fcb,
                cleaned_1fcb,
                stem,
                out_dir,
                fallback_dir,
                ff,
                vgm,
                cancel_event,
                register_proc,
                binkadec_path=binkadec_path,
            )
        ]

    # 5b. Other UE5 SoundWave codecs (.uasset + .ubulk): OggS, RIFF/WAVE, 1FCB, UE4OPUS, fLaC
    search_blobs = [b for b in (ubulk, uasset) if b]
    for blob in search_blobs:
        # Ogg Vorbis / Ogg Opus
        pos = blob.find(b"OggS")
        if pos >= 0:
            ogg_data = blob[pos:]
            out_ogg = out_dir / f"{stem}.ogg"
            out_ogg.write_bytes(ogg_data)
            return [(out_ogg, True)]

        # RIFF WAVE
        pos = blob.find(b"RIFF")
        if pos >= 0 and pos + 12 <= len(blob) and blob[pos + 8 : pos + 12] == b"WAVE":
            riff_sz = struct.unpack_from("<I", blob, pos + 4)[0]
            wav_data = blob[pos : pos + 8 + riff_sz]
            if len(wav_data) >= 44:
                out_wav = out_dir / f"{stem}.wav"
                out_wav.write_bytes(wav_data)
                return [(out_wav, True)]

        # Classic Bink Audio (1FCB)
        pos = blob.find(b"1FCB")
        if pos >= 0:
            binka_data = blob[pos:]
            tmp_b = out_dir / f"_tmp_{stem}.binka"
            tmp_b.write_bytes(binka_data)
            out_wav = out_dir / f"{stem}.wav"
            if _transcode_audio_file(tmp_b, out_wav, ff, vgm, cancel_event, register_proc, ffmpeg_input_fmt="binka"):
                tmp_b.unlink(missing_ok=True)
                return [(out_wav, True)]
            fallback_dir.mkdir(parents=True, exist_ok=True)
            raw_b = fallback_dir / f"{stem}.binka"
            shutil.move(str(tmp_b), str(raw_b))
            return [(raw_b, False)]

        # UE4/5 Opus
        pos = blob.find(b"UE4OPUS")
        if pos >= 0:
            tmp_o = out_dir / f"_tmp_{stem}.ue4opus"
            tmp_o.write_bytes(blob[pos:])
            out_wav = out_dir / f"{stem}.wav"
            if _transcode_audio_file(tmp_o, out_wav, ff, vgm, cancel_event, register_proc):
                tmp_o.unlink(missing_ok=True)
                return [(out_wav, True)]
            fallback_dir.mkdir(parents=True, exist_ok=True)
            raw_o = fallback_dir / f"{stem}.ue4opus"
            shutil.move(str(tmp_o), str(raw_o))
            return [(raw_o, False)]

        # FLAC
        pos = blob.find(b"fLaC")
        if pos >= 0:
            out_fl = out_dir / f"{stem}.flac"
            out_fl.write_bytes(blob[pos:])
            return [(out_fl, True)]

    return results


def _demux_audio_from_mp4(
    ff: str,
    mp4_path: Path,
    out_dir: Path,
    skip_silent: bool = True,
    cancel_event: threading.Event | None = None,
    register_proc=None,
) -> tuple[bool, Path | None, str]:
    creationflags = 0x08000000 if os.name == "nt" else 0
    # Quick probe to check if audio stream exists & measure peak volume
    probe = subprocess.run(
        [ff, "-hide_banner", "-i", str(mp4_path), "-vn", "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        creationflags=creationflags,
    )
    stderr_txt = probe.stderr or ""
    if "Audio:" not in stderr_txt:
        return False, None, _tr('brak ścieżki audio', 'no audio track')
    m_max = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", stderr_txt)
    if skip_silent and m_max:
        max_db = float(m_max.group(1))
        if max_db <= -68.0:
            return False, None, _tr(f"cisza ({max_db:.1f} dB)", f"silence ({max_db:.1f} dB)")

    out_wav = out_dir / f"{mp4_path.stem}.wav"
    ok, msg = run_ffmpeg(
        ["-i", str(mp4_path), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", str(out_wav)],
        cancel_event=cancel_event,
        register_proc=register_proc,
    )
    if ok and out_wav.exists() and out_wav.stat().st_size > 44:
        peak_note = f"peak {m_max.group(1)} dB" if m_max else "48 kHz WAV"
        return True, out_wav, peak_note
    return False, None, msg


_MAIN_HWND: int | None = None
_WINFORMS_HOOKED = False


def _enable_process_dark_mode():
    """Opt the process into Windows 10/11 dark mode BEFORE creating WinForms/WebView2 windows."""
    if os.name != "nt":
        return
    try:
        uxtheme = ctypes.WinDLL("uxtheme.dll")
        # Ordinal 135: SetPreferredAppMode(AllowDark = 1)
        fn_pref = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(135, uxtheme)
        fn_pref(1)
        # Ordinal 136: FlushMenuThemes()
        fn_flush = ctypes.WINFUNCTYPE(None)(136, uxtheme)
        fn_flush()
    except Exception:
        pass


def _find_window_hwnd(window=None) -> int | None:
    global _MAIN_HWND
    if os.name != "nt":
        return None
    user32 = ctypes.windll.user32
    user32.IsWindow.argtypes = [ctypes.c_void_p]
    user32.IsWindow.restype = ctypes.c_bool

    if _MAIN_HWND and user32.IsWindow(_MAIN_HWND):
        return _MAIN_HWND

    if window is not None:
        native = getattr(window, "native", None)
        if native is not None and not getattr(native, "InvokeRequired", False):
            handle = getattr(native, "Handle", None) or getattr(native, "handle", None)
            if handle is not None:
                try:
                    h_int = int(handle.ToInt64()) if hasattr(handle, "ToInt64") else int(handle)
                    if h_int and user32.IsWindow(h_int):
                        _MAIN_HWND = h_int
                        return h_int
                except Exception:
                    pass

    # Strictly find our own top-level titled application window (works even while hidden or after title change!)
    target_pid = os.getpid()
    titled_matches: list[tuple[int, int]] = []
    any_caption_matches: list[tuple[int, int]] = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.IsWindowVisible.restype = ctypes.c_bool
    user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
    user32.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetWindow.restype = ctypes.c_void_p
    user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int

    GWL_STYLE = -16
    WS_CAPTION = 0x00C00000
    GW_OWNER = 4
    prefix_low = WINDOW_TITLE.lower()

    def enum_cb(h, _lparam):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value != target_pid:
            return True
        if user32.GetWindow(h, GW_OWNER):
            return True
        style = user32.GetWindowLongW(h, GWL_STYLE)
        if (style & WS_CAPTION) != WS_CAPTION:
            return True
        vis = 1 if user32.IsWindowVisible(h) else 0
        tlen = user32.GetWindowTextLengthW(h)
        title_str = ""
        if tlen > 0:
            buf = ctypes.create_unicode_buffer(tlen + 1)
            user32.GetWindowTextW(h, buf, tlen + 1)
            title_str = buf.value
        h_int = int(h)
        if title_str.lower().startswith(prefix_low):
            titled_matches.append((vis, h_int))
        else:
            any_caption_matches.append((vis, h_int))
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    if titled_matches:
        titled_matches.sort(key=lambda x: x[0], reverse=True)
        _MAIN_HWND = titled_matches[0][1]
        return _MAIN_HWND
    if any_caption_matches:
        any_caption_matches.sort(key=lambda x: x[0], reverse=True)
        _MAIN_HWND = any_caption_matches[0][1]
        return _MAIN_HWND

    user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
    user32.FindWindowW.restype = ctypes.c_void_p
    hwnd = user32.FindWindowW(None, WINDOW_TITLE)
    if hwnd:
        _MAIN_HWND = int(hwnd)
        return _MAIN_HWND
    return None


# Shared Windows frame (generated by scripts/apply_themes.py).
def _prepare_frame(window):
    if os.name != "nt" or "--native-titlebar" in sys.argv:
        return

    def before_show():
        try:
            browser = window.native.browser
            navigate = browser.load_url

            def first_navigation(url):
                browser.load_url = navigate
                try:
                    # WebView2 applies this setting on the NEXT navigation.
                    settings = browser.webview.CoreWebView2.Settings
                    settings.IsNonClientRegionSupportEnabled = True
                    window._wolf_drag = bool(settings.IsNonClientRegionSupportEnabled)
                except Exception:
                    pass
                return navigate(url)

            browser.load_url = first_navigation
        except Exception:
            pass

    if hasattr(window.events, "before_show"):
        window.events.before_show += before_show


def _install_frame(window, hwnd):
    # Keep WS_CAPTION, WS_SYSMENU, the resize frame and the original HWND.
    # Only reclaim the caption, retaining the system-calculated border on each side.
    ptr, uint, word, result = ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
    controls = ctypes.WinDLL("comctl32")
    callback = ctypes.WINFUNCTYPE(result, ptr, uint, word, result, word, word)
    default = controls.DefSubclassProc
    default.argtypes = [ptr, uint, word, result]
    default.restype = result
    controls.SetWindowSubclass.argtypes = [ptr, callback, word, word]
    controls.RemoveWindowSubclass.argtypes = [ptr, callback, word]
    position = ctypes.WinDLL("user32").SetWindowPos
    position.argtypes = [ptr, ptr, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, uint]

    class WindowPos(ctypes.Structure):
        _fields_ = [("hwnd", ptr), ("after", ptr), ("x", ctypes.c_int), ("y", ctypes.c_int),
                    ("cx", ctypes.c_int), ("cy", ctypes.c_int), ("flags", uint)]

    caption = 0
    restoring = None

    @callback
    def frame(handle, msg, wp, lp, identifier, data):
        nonlocal caption, restoring
        if msg == 0x47 and lp:  # WM_WINDOWPOSCHANGED
            pos = WindowPos.from_address(lp)
            if pos.flags & 0x8000:  # SWP_STATECHANGED
                restoring = (pos.cx, pos.cy)
                try:
                    return default(handle, msg, wp, lp)
                finally:
                    restoring = None
        if msg == 0x46 and lp and restoring:  # WM_WINDOWPOSCHANGING
            # WinForms re-adds the standard caption when converting restored
            # client size to window bounds. Ignore only that nested size change.
            pos = WindowPos.from_address(lp)
            if pos.flags & 2 and (pos.cx, pos.cy - caption) == restoring:
                pos.cy = restoring[1]
        if msg == 0x83 and wp and lp:  # WM_NCCALCSIZE, first RECT in NCCALCSIZE_PARAMS
            rect = (ctypes.c_long * 4).from_address(lp)
            x, y = rect[0], rect[1]
            default(handle, msg, wp, lp)
            top = y + max(0, rect[0] - x)
            caption = rect[1] - top
            rect[1] = top
            return 0
        if msg == 0x82:  # WM_NCDESTROY
            controls.RemoveWindowSubclass(handle, frame, identifier)
            window._wolf_remove = None
        return default(handle, msg, wp, lp)

    def refresh():
        return position(hwnd, None, 0, 0, 0, 0, 0x37)  # FRAMECHANGED, no move/size/z/activation

    def remove():
        if controls.RemoveWindowSubclass(hwnd, frame, 1):
            window._wolf_remove = None
            refresh()

    if controls.SetWindowSubclass(hwnd, frame, 1, 0):
        window._wolf_remove = remove  # keep callback alive for the HWND lifetime
        if not refresh():
            remove()


def _frame_action(window, action):
    if not getattr(window, "_wolf_drag", False):
        return None
    state = {}

    def dispatch():
        native = window.native
        hwnd = ctypes.c_void_p(native.Handle.ToInt64())
        if action == "enable" and not getattr(window, "_wolf_remove", None):
            _install_frame(window, hwnd)
        if not getattr(window, "_wolf_remove", None):
            return
        if action == "disable":
            window._wolf_remove()
            return
        user = ctypes.windll.user32
        maximized = bool(user.IsZoomed(hwnd))
        state["maximized"] = maximized
        command = {"minimize": 0xF020, "toggle": 0xF120 if maximized else 0xF030,
                   "close": 0xF060}.get(action)
        if command:
            user.PostMessageW(hwnd, 0x112, command, 0)  # WM_SYSCOMMAND

    try:
        from System import Action
        window.native.Invoke(Action(dispatch))
    except Exception:
        return None
    return state or None


def _hook_winforms_dark_events(window):
    global _WINFORMS_HOOKED
    if _WINFORMS_HOOKED or os.name != "nt" or window is None:
        return
    try:
        native = getattr(window, "native", None)
        if native is None:
            return
        _WINFORMS_HOOKED = True
        act_count = {"n": 0}

        def _on_shown(_s, _e):
            apply_windows_dwm_theme(window, pulse_frame=True)

        def _on_activated(_s, _e):
            if act_count["n"] < 3:
                act_count["n"] += 1
                apply_windows_dwm_theme(window, pulse_frame=False)

        def _attach():
            try:
                native.Shown += _on_shown
                native.Activated += _on_activated
            except Exception:
                pass

        if getattr(native, "InvokeRequired", False):
            from System import Action  # type: ignore
            native.BeginInvoke(Action(_attach))
        else:
            _attach()
    except Exception:
        pass


_ICON_SMALL = None
_ICON_BIG = None
# Page, caption text and window border. Keep in sync with scripts/theme.css.
_THEMES = {
    "github": ("#010409", "#f0f6fc", "#30363d"),
    "microsoft": ("#f5f5f5", "#201f1e", "#d1d1d1"),
    "amber": ("#120d0a", "#f6efe6", "#120d0a"),
}


def _theme_path():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "WolfModEcosystem/theme.txt"


def _read_theme():
    try:
        value = _theme_path().read_text("utf-8").strip()
        if value in _THEMES:
            return value
    except (OSError, UnicodeError):
        pass
    return "github"


_active_theme = _read_theme()
_THEME_BRUSHES = {}


def _colorref(index):
    return int.from_bytes(bytes.fromhex(_THEMES[_active_theme][index][1:]), "little")


def _apply_theme(window, theme):
    global _active_theme
    _active_theme = theme
    if window is not None:
        _sync_winforms_backcolor(window)
        apply_windows_dwm_theme(window, pulse_frame=True)



def _find_icon_path() -> Path | None:
    for cand in (
        get_data_dir() / "wolf_icon.ico",
        get_bundle_dir() / "wolf_icon.ico",
        get_app_dir() / "wolf_icon.ico",
        get_data_dir() / "ui_dist" / "favicon.ico",
        get_bundle_dir() / "ui_dist" / "favicon.ico",
    ):
        if cand.exists():
            return cand
    return None


def _apply_windows_icon(hwnd: int):
    global _ICON_SMALL, _ICON_BIG
    icon_path = _find_icon_path()
    if not icon_path:
        return
    try:
        user32 = ctypes.windll.user32
        user32.LoadImageW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_uint,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.SendMessageW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_size_t,
            ctypes.c_void_p,
        ]
        user32.SendMessageW.restype = ctypes.c_void_p

        sm_w = max(16, int(user32.GetSystemMetrics(49) or 16))
        sm_h = max(16, int(user32.GetSystemMetrics(50) or 16))
        bg_w = max(48, int(user32.GetSystemMetrics(11) or 32) * 2)
        bg_h = max(48, int(user32.GetSystemMetrics(12) or 32) * 2)

        if not _ICON_SMALL:
            _ICON_SMALL = user32.LoadImageW(None, str(icon_path), 1, sm_w, sm_h, 0x0010) or user32.LoadImageW(
                None, str(icon_path), 1, 16, 16, 0x0010
            )
        if not _ICON_BIG:
            _ICON_BIG = (
                user32.LoadImageW(None, str(icon_path), 1, 256, 256, 0x0010)
                or user32.LoadImageW(None, str(icon_path), 1, bg_w, bg_h, 0x0010)
                or user32.LoadImageW(None, str(icon_path), 1, 48, 48, 0x0010)
                or user32.LoadImageW(None, str(icon_path), 1, 32, 32, 0x0010)
            )
        if _ICON_SMALL:
            user32.SendMessageW(hwnd, 0x0080, 0, _ICON_SMALL)
        if _ICON_BIG:
            user32.SendMessageW(hwnd, 0x0080, 1, _ICON_BIG)
        set_cls = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
        if set_cls:
            set_cls.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            set_cls.restype = ctypes.c_void_p
            if _ICON_BIG:
                set_cls(hwnd, -14, _ICON_BIG)
            if _ICON_SMALL:
                set_cls(hwnd, -34, _ICON_SMALL)
    except Exception:
        pass


def _sync_winforms_backcolor(window):
    try:
        native = getattr(window, "native", None)
        if native is None:
            return
        from System.Drawing import Color, Icon  # type: ignore
        page_color = Color.FromArgb(*bytes.fromhex(_THEMES[_active_theme][0][1:]))
        icon_path = _find_icon_path()

        def _apply_native():
            native.BackColor = page_color
            if icon_path and icon_path.is_file():
                try:
                    native.Icon = Icon(str(icon_path))
                    native.ShowIcon = True
                    native.ShowInTaskbar = True
                except Exception:
                    pass

        if getattr(native, "InvokeRequired", False):
            from System import Action  # type: ignore
            native.BeginInvoke(Action(_apply_native))
        else:
            _apply_native()
    except Exception:
        pass


def _apply_dwm_on_hwnd(hwnd: int, pulse_frame: bool = True):
    if not hwnd:
        return
    dwmapi = ctypes.windll.dwmapi
    dwmapi.DwmSetWindowAttribute.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

    user32 = ctypes.windll.user32
    user32.SetWindowPos.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    user32.SetWindowPos.restype = ctypes.c_bool
    user32.RedrawWindow.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    user32.RedrawWindow.restype = ctypes.c_bool
    user32.SendMessageW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_void_p,
    ]
    user32.SendMessageW.restype = ctypes.c_void_p
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.IsWindowVisible.restype = ctypes.c_bool

    try:
        uxtheme = ctypes.windll.uxtheme
        uxtheme.SetWindowTheme.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p]
        uxtheme.SetWindowTheme.restype = ctypes.c_long
        uxtheme.SetWindowTheme(hwnd, "DarkMode_Explorer", None)
    except Exception:
        pass

    # Set dark background brush on window class so non-client/resize edges never flash white
    try:
        gdi32 = ctypes.windll.gdi32
        gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint]
        gdi32.CreateSolidBrush.restype = ctypes.c_void_p
        color = _colorref(0)
        if color not in _THEME_BRUSHES:
            _THEME_BRUSHES[color] = gdi32.CreateSolidBrush(color)
        if _THEME_BRUSHES[color]:
            set_cls = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
            if set_cls is not None:
                set_cls.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
                set_cls.restype = ctypes.c_void_p
                set_cls(hwnd, -10, _THEME_BRUSHES[color])  # GCLP_HBRBACKGROUND
    except Exception:
        pass

    use_dark = ctypes.c_int(_active_theme != "microsoft")
    for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10)
        dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(use_dark), ctypes.sizeof(use_dark))

    # COLORREF = 0x00BBGGRR: #120D0A -> 0x000A0D12, #F6EFE6 -> 0x00E6EFF6 (Win11+)
    caption = ctypes.c_int(_colorref(0))
    text = ctypes.c_int(_colorref(1))
    border = ctypes.c_int(_colorref(2))
    dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text), ctypes.sizeof(text))
    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))

    _apply_windows_icon(hwnd)

    # Force Windows 10/11 DWM to drop any cached light non-client frame while preserving active state
    if pulse_frame and user32.IsWindowVisible(hwnd):
        is_fg = int(user32.GetForegroundWindow() or 0) == hwnd
        if is_fg:
            user32.SendMessageW(hwnd, 0x0086, 0, 0)  # WM_NCACTIVATE inactive
            user32.SendMessageW(hwnd, 0x0086, 1, 0)  # WM_NCACTIVATE active
        else:
            user32.SendMessageW(hwnd, 0x0086, 1, 0)
            user32.SendMessageW(hwnd, 0x0086, 0, 0)
    user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0027)  # SWP_FRAMECHANGED | NOMOVE | NOSIZE | NOZORDER | NOACTIVATE
    user32.RedrawWindow(hwnd, None, None, 0x0581)  # RDW_INVALIDATE | UPDATENOW | FRAME | ALLCHILDREN
    try:
        dwmapi.DwmFlush()
    except Exception:
        pass


def apply_windows_dwm_theme(window=None, pulse_frame: bool = True):
    if os.name != "nt":
        return
    try:
        _hook_winforms_dark_events(window)
        native = getattr(window, "native", None) if window is not None else None
        if native is not None and getattr(native, "InvokeRequired", False):
            try:
                from System import Action  # type: ignore

                def _ui_run():
                    _sync_winforms_backcolor(window)
                    h = _find_window_hwnd(window)
                    if h:
                        _apply_dwm_on_hwnd(h, pulse_frame=pulse_frame)

                native.BeginInvoke(Action(_ui_run))
                return
            except Exception:
                pass

        _sync_winforms_backcolor(window)
        hwnd = _find_window_hwnd(window)
        if hwnd:
            _apply_dwm_on_hwnd(hwnd, pulse_frame=pulse_frame)
    except Exception:
        pass


def _show_error_box(title: str, text: str):
    if os.name == "nt":
        try:
            user32 = ctypes.windll.user32
            user32.MessageBoxW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
            user32.MessageBoxW.restype = ctypes.c_int
            user32.MessageBoxW(None, text, title, 0x10)
            return
        except Exception:
            pass
    sys.stderr.write(f"{title}: {text}\n")


def _check_bc7_decoder() -> bool:
    """Test the packaged decoder and PNG writer without the game or FFmpeg."""
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "bc7.png"
        block = b"\xc0" + b"\xff" * 15  # BC7 mode 6, opaque white
        if not _try_decode_mip_with_pillow("BC7", 4, 4, block, target):
            return False
        from PIL import Image
        with Image.open(target) as image:
            return image.mode == "RGBA" and image.tobytes() == b"\xff" * 64


_OFFICIAL_UI_INTEGRITY_HASHES = {
    "ui_dist/index.html": "68404ea68e04b24505807a07be2ab4cac3b35a242e8f3214c7015a5da2b3c55d",
    "ui_dist/assets/index-BGh5pZPM.js": "4dacf20831a9b2ff1f6074aa36c302c870b2200ac3ecc15d179ba726d2024106",
    "ui_dist/assets/index-zAgTD-yr.css": "eb212639ebca33b57c508fc5bff3f2d15fce18e5fab3494dc4215b1e059b77dc",
}


def _hash_normalized_file(path: Path) -> str:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _verify_official_integrity() -> dict:
    modified: list[str] = []
    launcher_res = globals().get("_LAUNCHER_INTEGRITY_RESULT")
    if isinstance(launcher_res, dict):
        for item in launcher_res.get("modifiedFiles") or []:
            if item not in modified:
                modified.append(item)

    search_bases = (get_data_dir(), get_bundle_dir(), get_app_dir())
    for rel, expected in _OFFICIAL_UI_INTEGRITY_HASHES.items():
        if not expected:
            continue
        found = None
        for base in search_bases:
            cand = base / Path(rel)
            if cand.is_file():
                found = cand
                break
        if found is None:
            entry = f"{rel} (missing)"
            if entry not in modified:
                modified.append(entry)
            continue
        try:
            if _hash_normalized_file(found).lower() != expected.lower():
                if rel not in modified:
                    modified.append(rel)
        except OSError:
            entry = f"{rel} (unreadable)"
            if entry not in modified:
                modified.append(entry)

    verified = len(modified) == 0
    return {
        "ok": verified,
        "verified": verified,
        "modifiedFiles": modified,
        "appName": "Wolf Mod Studio",
        "author": "Minekcio",
        "discord": "minekcio",
    }


def main():
    if sys.argv[1:] == ["--check-bc7"]:
        raise SystemExit(0 if _check_bc7_decoder() else 1)

    if os.name == "nt":
        _enable_process_dark_mode()
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WolfModStudio.App.2")
        except Exception:
            pass

    ui_candidates = (
        get_data_dir() / "ui_dist" / "index.html",
        get_bundle_dir() / "ui_dist" / "index.html",
        get_app_dir() / "ui_dist" / "index.html",
    )
    ui_index = next((p for p in ui_candidates if p.exists()), ui_candidates[0])
    if not ui_index.exists():
        _show_error_box(
            _tr('Brak folderu ui_dist', 'Missing ui_dist folder'),
            _tr('Nie znaleziono interfejsu aplikacji pod ścieżką:\n{}\nUpewnij się, że folder Data\\ui_dist znajduje się obok WolfStudio.exe.',
                'Interface not found at:\n{}\nCheck that Data\\ui_dist is next to WolfStudio.exe.').format(ui_index),
        )
        sys.exit(1)

    api = DesktopApi()
    window = webview.create_window(
        WINDOW_TITLE,
        url=str(ui_index),
        js_api=api,
        width=1360,
        height=860,
        min_size=(1000, 680),
        background_color=_THEMES[_active_theme][0],
        resizable=True,
        maximized=True,
        hidden=True,
    )

    revealed = threading.Event()
    reveal_lock = threading.Lock()

    def reveal_window():
        with reveal_lock:
            if revealed.is_set():
                return
            revealed.set()
        try:
            apply_windows_dwm_theme(window, pulse_frame=False)
        except Exception:
            pass
        try:
            window.show()
        except Exception:
            pass
        try:
            window.maximize()
        except Exception:
            pass
        if os.name == "nt":
            try:
                hwnd = _find_window_hwnd(window)
                if hwnd:
                    ctypes.windll.user32.ShowWindow(hwnd, 3)
            except Exception:
                pass

        def _post_show_sync():
            for delay in (0.04, 0.22, 0.65, 1.45, 2.50):
                time.sleep(delay)
                apply_windows_dwm_theme(window, pulse_frame=True)

        threading.Thread(target=_post_show_sync, daemon=True).start()

    api.attach_window(window, reveal_cb=reveal_window)
    _prepare_frame(window)

    def on_started():
        # Pre-apply dark theme while hidden, then guarantee reveal even if JS callback is slow
        time.sleep(0.05)
        apply_windows_dwm_theme(window, pulse_frame=False)
        if not revealed.wait(timeout=1.8):
            reveal_window()

    try:
        window.events.shown += lambda: apply_windows_dwm_theme(window, pulse_frame=True)
    except Exception:
        pass
    try:
        window.events.loaded += lambda: threading.Thread(target=reveal_window, daemon=True).start()
    except Exception:
        pass
    icon_arg = str(_find_icon_path()) if _find_icon_path() else None
    try:
        if icon_arg:
            webview.start(on_started, gui="edgechromium", http_server=True, icon=icon_arg)
        else:
            webview.start(on_started, gui="edgechromium", http_server=True)
    except TypeError:
        webview.start(on_started, gui="edgechromium", http_server=True)
    except Exception as exc:
        try:
            webview.start(on_started, http_server=True)
        except Exception as exc2:
            _show_error_box(
                _tr('Błąd uruchomienia WebView2', 'WebView2 startup error'),
                _tr('Nie udało się otworzyć interfejsu Edge WebView2:\n{}\n{}\n\nZainstaluj Microsoft Edge WebView2 Runtime i uruchom ponownie.',
                    'Could not open Edge WebView2:\n{}\n{}\n\nInstall the Microsoft Edge WebView2 Runtime and restart the app.').format(exc, exc2),
            )
            sys.exit(1)


if __name__ == "__main__":
    main()

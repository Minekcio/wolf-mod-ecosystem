#!/usr/bin/env python3
"""
WolfLoader.py — Wolf Mod Loader (WML) desktop host (PyWebView / Edge WebView2)
Copyright (c) 2026 Minekcio — Wolf Mod Ecosystem
Manages .wolfmod packages, character profiles, update-proof WolfRuntime deployment,
isolated ~mods mounting, Vanilla rollback, and Steam-optional game launching.
"""
# Modular loader runtime built for clean .wolfmod deployment.
# Isolated staging keeps base game archives untouched on disk.
# Non-destructive rollback restores vanilla files in one click.
# Engine-resilient JSON rules adapt quickly after game updates.
# Key bindings trigger instant texture and movie reloads live.
# Clean desktop host wrapper with dark frame synchronization.
# Internal build revision tag maintained per release cycle.
# Output state remains portable beside the loader executable.

import base64
import errno
import tempfile
import ctypes
import hashlib
import json
import mimetypes
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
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
    from PIL import Image as _PILImage  # noqa: F401
except Exception:
    _PILImage = None

# Keep WolfMedia worker runtime dependencies alive for standalone Nuitka / PyInstaller bundling
_WORKER_RUNTIME_REFS = (struct, defaultdict, deque, ThreadPoolExecutor, _PILImage)


def _is_packaged() -> bool:
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        return True
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and "__compiled__" in vars(main_mod):
        return True
    return os.environ.get("WOLF_LOADER_PACKAGED") == "1"


def _get_real_executable() -> str:
    """Return the real path to the running executable (handles Nuitka where sys.executable is a fake python.exe)."""
    if os.name == "nt":
        try:
            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.windll.kernel32.GetModuleFileNameW(None, buf, len(buf))
            if n > 0:
                p = Path(buf.value)
                if p.is_file():
                    return str(p)
        except Exception:
            pass
    if sys.executable and Path(sys.executable).is_file():
        return str(Path(sys.executable).resolve())
    if sys.argv and sys.argv[0] and Path(sys.argv[0]).is_file():
        return str(Path(sys.argv[0]).resolve())
    return sys.executable

WINDOW_TITLE = "Wolf Mod Loader"
BUILD_SIG = "WML-IAL"
_AUTHOR_MARK = (122, 94, 89, 82, 92, 84, 94, 88)
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
COVER_MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
CRASH_MODS = ("CheatManagerEnablerMod", "ConsoleEnablerMod", "ConsoleCommandsMod")
_UE4SS_OFFICIAL_URL = "https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/experimental-latest"
_UE4SS_REL_SHA256 = "2efa823ebd54d1503daab904a169e7e721c367adb7676299b200a2576ac3a5a1"


def _resolve_verified_ue4ss_url() -> str | None:
    try:
        url = _UE4SS_OFFICIAL_URL
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or parsed.netloc.lower() != "github.com"
            or parsed.path != "/UE4SS-RE/RE-UE4SS/releases/tag/experimental-latest"
        ):
            return None
        if hashlib.sha256(url.encode("utf-8")).hexdigest() != _UE4SS_REL_SHA256:
            return None
        return url
    except Exception:
        return None


def _get_downloads_dir() -> Path:
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                raw_val, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
                if isinstance(raw_val, str) and raw_val.strip():
                    expanded = Path(os.path.expandvars(raw_val.strip()))
                    if expanded.is_dir():
                        return expanded
        except Exception:
            pass
    return Path.home() / "Downloads"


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
    if _is_packaged():
        return Path(_get_real_executable()).resolve().parent
    here = Path(__file__).resolve().parent
    if here.name.lower() == "data" and (here.parent / "WolfLoader.exe").exists():
        return here.parent
    return here


def get_bundle_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    if _is_packaged():
        return Path(_get_real_executable()).resolve().parent
    return get_app_dir()


def get_data_dir() -> Path:
    app_dir = get_app_dir()
    if _is_packaged() or (app_dir / "Data").is_dir():
        d = app_dir / "Data"
        d.mkdir(parents=True, exist_ok=True)
        return d
    return app_dir


def default_runtime_rules() -> dict:
    return {
        "schemaVersion": 2,
        "tickMs": 220,
        "scanIntervalMs": 1200,
        "toggleKey": "F8",
        "reloadKey": "F9",
        "rescanKey": "F11",
        "logDiscoveredAssets": True,
        "barOwnerPatterns": [
            "SearchMode_Fam.*LookPlayerCamera",
            "SearchMode.*LookPlayerCamera",
            "BP_Bar.*Fam",
            "Fam.*LookPlayer",
        ],
        "barComponentPatterns": ["Plane", "Sprite", "CharacterMesh"],
        "barParamNames": ["Texture", "BaseTexture", "Texture00"],
        "gameOwnerPatterns": ["BP_BT0000", "BP_BT", "BP_Table.*Fam", "BP_Drink.*Fam"],
        "gameComponentPatterns": ["PlaneMovie", "MoviePlane", "VideoPlane"],
        "gameMaterialPatterns": ["MI_Fam_Movie", "MI_Movie", "M_Fam_Movie"],
        "gameParamNames": ["Texture00", "MovieTexture", "Texture"],
        "audioClassNames": ["SoundWave", "SoundCue"],
        "extraTextureClasses": [
            "StaticMeshComponent",
            "MaterialInstanceDynamic",
            "PaperSpriteComponent",
        ],
    }


def _lua_quote(val: str) -> str:
    escaped = (
        str(val)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return f'"{escaped}"'


def _to_lua_value(val, indent: int = 0) -> str:
    pad = "    " * indent
    if val is None:
        return "nil"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        return _lua_quote(val)
    if isinstance(val, list):
        if not val:
            return "{}"
        items = [f"{pad}    {_to_lua_value(item, indent + 1)}," for item in val]
        return "{\n" + "\n".join(items) + f"\n{pad}}}"
    if isinstance(val, dict):
        if not val:
            return "{}"
        items = []
        for k, v in val.items():
            key_str = k if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(k)) else f"[{_lua_quote(str(k))}]"
            items.append(f"{pad}    {key_str} = {_to_lua_value(v, indent + 1)},")
        return "{\n" + "\n".join(items) + f"\n{pad}}}"
    return _lua_quote(str(val))


def write_lua_table_file(path: Path, data: dict, header_comment: str):
    content = f"-- {header_comment}\nreturn {_to_lua_value(data, 0)}\n"
    path.write_text(content, encoding="utf-8")


class LocalCoverServer:
    """Loopback-only read-only server for extracted .wolfmod cover images."""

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
        srv = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, _fmt, *_args):
                return

            def do_HEAD(self):
                self._serve(send_body=False)

            def do_GET(self):
                self._serve(send_body=True)

            def _serve(self, send_body: bool):
                try:
                    parsed = urlparse(self.path)
                    if parsed.path != "/cover":
                        self.send_error(404)
                        return
                    qs = parse_qs(parsed.query)
                    if qs.get("t", [""])[0] != srv.token:
                        self.send_error(403)
                        return
                    raw_p = qs.get("p", [""])[0]
                    if not raw_p:
                        self.send_error(400)
                        return
                    target = Path(unquote(raw_p))
                    if not srv._is_allowed(target):
                        self.send_error(403)
                        return
                    data = target.read_bytes()
                    ctype = COVER_MIME_MAP.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0]
                    self.send_response(200)
                    self.send_header("Content-Type", ctype or "image/png")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    if send_body:
                        self.wfile.write(data)
                except Exception:
                    try:
                        self.send_error(500)
                    except Exception:
                        pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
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
        return f"http://127.0.0.1:{self.port}/cover?t={self.token}&p={encoded}&v={ver}"


COVER_SERVER = LocalCoverServer()


_WIN_RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
}
_LUA_RULE_PATTERN_KEYS = (
    "barOwnerPatterns",
    "barComponentPatterns",
    "gameOwnerPatterns",
    "gameComponentPatterns",
    "gameMaterialPatterns",
)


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


def _validate_lua_pattern_py(raw: str) -> str | None:
    s = str(raw or "").strip()
    if not s:
        return None
    if re.search(r"[\x00-\x1f\x7f]", s):
        return _tr('Wzorzec Lua zawiera niedozwolone znaki sterujące.',
            'Lua pattern contains invalid control characters.')
    if '"' in s:
        return _tr('Wzorzec Lua nie może zawierać cudzysłowu (").',
            'Lua patterns cannot contain a double quote (").')
    depth_paren = 0
    in_class = False
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "%":
            if i + 1 >= n:
                return _tr('Samotny znak % na końcu wzorca Lua przerywa działanie skryptu.',
                    'A trailing % breaks the Lua pattern.')
            i += 2
            continue
        if in_class:
            if ch == "]":
                in_class = False
        else:
            if ch == "[":
                in_class = True
                if i + 1 < n and s[i + 1] == "^":
                    i += 1
                if i + 1 < n and s[i + 1] == "]":
                    i += 1
            elif ch == "(":
                depth_paren += 1
            elif ch == ")":
                depth_paren -= 1
                if depth_paren < 0:
                    return _tr('Niedomknięty lub zbędny nawias ) we wzorcu Lua.',
                        'Unmatched closing parenthesis in Lua pattern.')
        i += 1
    if in_class:
        return _tr('Niedomknięty nawias kwadratowy [...] we wzorcu Lua.',
            'Unclosed square bracket in Lua pattern.')
    if depth_paren != 0:
        return _tr('Niedomknięty nawias okrągły (...) we wzorcu Lua.', 'Unclosed parenthesis in Lua pattern.')
    return None


_IGNORED_GAME_EXES = {
    "ue4ss.exe",
    "crashreportclient.exe",
    "unrealcefsubprocess.exe",
    "epicwebhelper.exe",
    "dxsetup.exe",
    "ueprereqsetup_x64.exe",
    "ue4prereqsetup_x64.exe",
    "wolfloader.exe",
    "wolfstudio.exe",
}


def _is_ignored_exe(exe: Path) -> bool:
    low = exe.name.lower()
    if low in _IGNORED_GAME_EXES:
        return True
    if low.startswith(("unins", "vc_redist", "vcredist", "crashreport", "redist")):
        return True
    return False


def _pick_project_win64(root: Path) -> Path | None:
    """Find the real UE game project's Binaries/Win64, skipping Engine/Binaries/Win64."""
    candidates: list[Path] = []
    try:
        for sub in sorted(root.glob("*/Binaries/Win64")):
            if not sub.is_dir():
                continue
            proj_name = sub.parent.parent.name.lower()
            if proj_name == "engine":
                continue
            candidates.append(sub)
    except OSError:
        return None
    if not candidates:
        return None
    # 1. Prefer project Win64 that actually contains *-Win64-Shipping.exe
    for sub in candidates:
        if any(sub.glob("*-Win64-Shipping.exe")):
            return sub
    # 2. Prefer project Win64 whose parent project folder contains Content/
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

    # If path already points to .../Binaries/Win64
    if p.name.lower() == "win64" and p.parent.name.lower() == "binaries":
        proj_dir = p.parent.parent
        # Auto-heal if an older config accidentally resolved to Engine\Binaries\Win64
        if proj_dir.name.lower() == "engine" and proj_dir.parent.exists():
            better = _pick_project_win64(proj_dir.parent)
            if better:
                return better
        return p

    # If user picked <GameProject>\Binaries
    if p.name.lower() == "binaries" and (p / "Win64").is_dir():
        return resolve_win64_dir(str(p / "Win64"))

    # If user picked <GameRoot>\Engine directly, step up to <GameRoot>
    if p.name.lower() == "engine" and p.parent.exists():
        better = _pick_project_win64(p.parent)
        if better:
            return better

    # If user picked <GameProject> directly (non-Engine)
    if p.name.lower() != "engine" and (p / "Binaries" / "Win64").is_dir():
        return p / "Binaries" / "Win64"

    # If user picked <GameRoot> containing Engine/ + <GameProject>/
    better = _pick_project_win64(p)
    if better:
        return better

    return p


def _find_game_executable(w64: Path | None, raw_dir: str = "") -> Path | None:
    """Locate the game executable in Binaries/Win64 first, then parent / game root folders."""
    search_dirs: list[Path] = []
    seen: set[str] = set()

    def _add_dir(d: Path | None):
        if not d or not d.exists() or not d.is_dir():
            return
        try:
            key = str(d.resolve()).lower()
        except OSError:
            key = str(d).lower()
        if key not in seen:
            seen.add(key)
            search_dirs.append(d)

    if w64:
        _add_dir(w64)
        if w64.name.lower() == "win64" and w64.parent.name.lower() == "binaries":
            proj_dir = w64.parent.parent
            game_root = proj_dir.parent
            _add_dir(game_root)
            _add_dir(proj_dir)
        else:
            _add_dir(w64.parent)
    if raw_dir:
        rp = Path(_clean_pasted_path(raw_dir))
        if rp.is_file():
            rp = rp.parent
        _add_dir(rp)
        _add_dir(rp.parent)

    # Pass 1: Prefer *-Win64-Shipping.exe anywhere in the candidate chain
    for d in search_dirs:
        try:
            for cand in sorted(d.glob("*-Win64-Shipping.exe")):
                if cand.is_file() and not _is_ignored_exe(cand):
                    return cand
        except OSError:
            continue

    # Pass 2: Fall back to any non-utility .exe (e.g. top-level PUKEY_GODDESS_SHOT_TRICK.exe)
    for d in search_dirs:
        try:
            for cand in sorted(d.glob("*.exe")):
                if cand.is_file() and not _is_ignored_exe(cand):
                    return cand
        except OSError:
            continue

    return None


def has_ue4ss_installed(w64: Path | None) -> bool:
    """Wymaga obu bibliotek: proxy DLL (dwmapi.dll / xinput1_3.dll) oraz UE4SS.dll."""
    if not w64 or not w64.exists():
        return False
    has_proxy = (w64 / "dwmapi.dll").is_file() or (w64 / "xinput1_3.dll").is_file()
    has_core = (w64 / "ue4ss" / "UE4SS.dll").is_file() or (w64 / "UE4SS.dll").is_file()
    return has_proxy and has_core


def resolve_game_content_dir(win64_dir: Path | None) -> Path | None:
    if not win64_dir:
        return None
    # Typical UE5 layout: <GameRoot>/<ProjectName>/Binaries/Win64 -> <GameRoot>/<ProjectName>/Content
    if win64_dir.name.lower() == "win64" and win64_dir.parent.name.lower() == "binaries":
        project_root = win64_dir.parent.parent
        cand = project_root / "Content"
        if cand.exists():
            return cand
        return cand
    cand = win64_dir / "Content"
    return cand


def _steam_common_dirs():
    """Read current and legacy Steam library entries without scanning drives."""
    roots = [Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam"]
    try:
        import winreg
        for hive, subkey, valname in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    val = str(winreg.QueryValueEx(key, valname)[0] or "").strip()
                    if val:
                        roots.insert(0, Path(val))
            except OSError:
                continue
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
    seen: set[str] = set()
    common_dirs: list[Path] = []
    for lib in libraries:
        key = os.path.normcase(os.path.normpath(str(lib)))
        if key not in seen:
            seen.add(key)
            common_dirs.append(lib / "steamapps/common")
    return common_dirs


def _is_valid_game_win64(w64: Path | None) -> bool:
    if not w64 or not w64.is_dir():
        return False
    if w64.name.lower() == "win64" and w64.parent.name.lower() == "binaries":
        if any(w64.glob("*-Win64-Shipping.exe")):
            return True
        if (w64.parent.parent / "Content" / "Paks").is_dir():
            return True
    return False


def auto_detect_game_dir() -> str | None:
    try:
        full_names = (
            "PUKEY GODDESS SHOT TRICK",
            "PUKEY_GODDESS_SHOT_TRICK",
            "Drunken Goddess Reflux",
        )
        demo_names = (
            "PUKEY GODDESS SHOT TRICK Demo",
            "PUKEY_GODDESS_SHOT_TRICK_Demo",
            "Drunken Goddess Reflux Demo",
        )
        roots = [
            *_steam_common_dirs(),
            Path("C:/Games"),
            Path("D:/Games"),
            Path("E:/Games"),
        ]
        for group in (full_names, demo_names):
            for root in roots:
                if not root.exists():
                    continue
                for name in group:
                    cand = root / name
                    if cand.exists():
                        w64 = resolve_win64_dir(str(cand))
                        if _is_valid_game_win64(w64):
                            return str(w64)
    except Exception:
        pass
    return None


def _dialog_enum(name: str):
    if hasattr(webview, "FileDialog"):
        return getattr(webview.FileDialog, name)
    return getattr(webview, f"{name}_DIALOG")


def _move_replace(src: Path, dst: Path):
    """Atomic rename, or copy beside the destination before replacing across drives."""
    try:
        src.replace(dst)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV and getattr(exc, "winerror", None) != 17:
            raise
    with tempfile.TemporaryDirectory(dir=dst.parent, prefix=".wml-copy-") as folder:
        pending = Path(folder) / "pending"
        shutil.copyfile(src, pending)
        if pending.stat().st_size != src.stat().st_size:
            raise OSError(_tr('Niepełna kopia WolfMedia', 'Incomplete WolfMedia copy'))
        pending.replace(dst)
        src.unlink()


def _normalize_manifest(raw, stem):
    if not isinstance(raw, dict):
        raise ValueError(_tr('Nieprawidłowy plik wolfmod.json', 'Invalid wolfmod.json'))
    result = raw.copy()
    for key, fallback in (("name", stem), ("id", stem), ("author", "Unknown"),
                          ("version", ""), ("description", ""), ("gameEdition", "unknown")):
        value = raw.get(key)
        result[key] = (str(value).strip() if type(value) in (str, int, float) else "") or fallback
    for key in ("movies", "paks", "textures", "audio", "texts"):
        items = raw.get(key)
        result[key] = []
        if not isinstance(items, list):
            continue
        for item in items:
            if key in ("movies", "paks"):
                if isinstance(item, dict):
                    item = item.get("file") or item.get("relPath")
                if isinstance(item, str) and item.strip():
                    result[key].append(item)
                continue
            if isinstance(item, str):
                item = {"file": item}
            if not isinstance(item, dict):
                continue
            name = item.get("file") or item.get("filename") or item.get("virtualPath")
            if isinstance(name, str) and name.strip():
                entry = {**item, "file": name}
                for field in ("virtualPath", "targetKey", "targetPattern", "kind", "label"):
                    if field in entry and not isinstance(entry[field], str):
                        entry.pop(field)
                result[key].append(entry)
    return result


def _read_manifest(archive, stem):
    if archive.getinfo("wolfmod.json").file_size > 8 * 1024 * 1024:
        raise ValueError("wolfmod.json > 8 MiB")
    return _normalize_manifest(json.loads(archive.read("wolfmod.json").decode("utf-8-sig")), stem)


_RESERVED_BASE_PAKS = {
    "global.utoc",
    "global.ucas",
    "pukey_goddess_shot_trick-windows.pak",
    "pukey_goddess_shot_trick-windows.utoc",
    "pukey_goddess_shot_trick-windows.ucas",
}
_COVER_IMAGE_NAMES = {
    "cover.png",
    "cover.jpg",
    "cover.jpeg",
    "preview.png",
    "preview.jpg",
    "thumbnail.png",
    "thumb.png",
}
_TEXTURE_FOLDER_HINTS = {"textures", "texture", "famswap", "2d", "sprites"}


def _slugify_mod_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (raw or "").lower()).strip("-")[:48]
    return slug or "imported-mod"


def _infer_version_from_stem(stem: str) -> str:
    m = re.search(r"(?:^|[\s._-])v(\d+(?:\.\d+){1,3})(?:$|[\s._-])", stem, re.I)
    return m.group(1) if m else "1.0.0"


def _normalize_generic_movie_rel(raw_path: str) -> str:
    norm = raw_path.replace("\\", "/").lstrip("/")
    low = norm.lower()
    idx = low.find("bacchus/movie/")
    if idx >= 0:
        return "Bacchus/Movie/" + norm[idx + len("bacchus/movie/"):]
    parts = [p for p in norm.split("/") if p]
    for marker in ("movies", "movie"):
        for i, seg in enumerate(parts[:-1]):
            if seg.lower() == marker:
                sub = "/".join(parts[i + 1:])
                if sub:
                    return sub
    return _sanitize_filename_py(Path(norm).name, "clip.mp4")


def _find_senko_manifest(archive: zipfile.ZipFile, members: list[zipfile.ZipInfo]) -> tuple[zipfile.ZipInfo, dict] | None:
    """Detect a Senko Workshop .senkomod archive (manifest.json with format='senko.workshop')."""
    for m in members:
        if Path(m.filename).name.lower() == "manifest.json" and m.file_size <= 8 * 1024 * 1024:
            try:
                doc = json.loads(archive.read(m).decode("utf-8-sig"))
                if isinstance(doc, dict) and str(doc.get("format") or "").strip().lower().startswith("senko.workshop"):
                    return m, doc
            except Exception:
                continue
    return None


def _convert_senkomod_to_wolfmod(
    archive: zipfile.ZipFile,
    members: list[zipfile.ZipInfo],
    temp: Path,
    stem: str,
    manifest_entry: zipfile.ZipInfo,
    doc: dict,
):
    """Convert a Senko Workshop .senkomod archive into a native .wolfmod using its manifest.json asset map."""
    prefix = manifest_entry.filename[:-len(Path(manifest_entry.filename).name)]
    by_rel: dict[str, zipfile.ZipInfo] = {}
    by_stem: dict[str, list[zipfile.ZipInfo]] = defaultdict(list)
    cover_member: zipfile.ZipInfo | None = None

    for m in members:
        if prefix and not m.filename.startswith(prefix):
            continue
        rel = m.filename[len(prefix):] if prefix else m.filename
        rel_low = rel.replace("\\", "/").lstrip("/").lower()
        by_rel[rel_low] = m
        base = Path(rel_low).name
        by_stem[Path(base).stem].append(m)
        if base in _COVER_IMAGE_NAMES and cover_member is None:
            cover_member = m

    items = doc.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError(
            _tr(
                "Plik manifest.json w paczce .senkomod nie zawiera żadnych zasobów (pusta lista items).",
                "The .senkomod manifest.json contains no assets (empty items list).",
            )
        )

    movie_entries: list[tuple[zipfile.ZipInfo, str]] = []
    seen_movies: set[str] = set()
    texture_entries: list[tuple[zipfile.ZipInfo, str]] = []
    seen_textures: set[str] = set()
    audio_entries: list[tuple[zipfile.ZipInfo, str]] = []
    seen_audio: set[str] = set()
    text_entries: list[tuple[zipfile.ZipInfo, str, dict]] = []
    seen_texts: set[str] = set()
    missing_count = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        kind = str(item.get("kind") or "").strip().lower()
        raw_name = str(item.get("name") or "").strip()
        if not key or not raw_name:
            continue
        real_name = _sanitize_filename_py(Path(raw_name.replace("\\", "/")).name, "")
        if not real_name:
            continue
        ext = Path(real_name).suffix.lower()

        src_member = (
            by_rel.get(f"media/{key.lower()}{ext}")
            or by_rel.get(f"{key.lower()}{ext}")
            or next((c for c in by_stem.get(key.lower(), []) if Path(c.filename).suffix.lower() == ext), None)
            or (by_stem.get(key.lower(), [None])[0])
        )
        if src_member is None:
            missing_count += 1
            continue

        if kind == "video" or ext == ".mp4":
            if real_name.lower() not in seen_movies:
                seen_movies.add(real_name.lower())
                movie_entries.append((src_member, real_name))
        elif kind == "image" or ext in (".png", ".jpg", ".jpeg", ".webp"):
            if real_name.lower() not in seen_textures:
                seen_textures.add(real_name.lower())
                texture_entries.append((src_member, real_name))
        elif kind in ("audio", "sound", "voice", "sfx", "bgm") or ext in (".wav", ".ogg", ".mp3"):
            if real_name.lower() not in seen_audio:
                seen_audio.add(real_name.lower())
                audio_entries.append((src_member, real_name))
        elif kind == "text" or ext == ".locres":
            if real_name.lower() not in seen_texts:
                seen_texts.add(real_name.lower())
                text_entries.append((
                    src_member,
                    real_name,
                    {
                        "file": real_name,
                        "virtualPath": raw_name.replace("\\", "/"),
                        "culture": "",
                        "sourceType": "locres" if ext == ".locres" else "text",
                        "overrideCount": 0,
                    },
                ))

    if not (movie_entries or texture_entries or audio_entries or text_entries):
        raise ValueError(
            _tr(
                "Nie udało się dopasować żadnych plików z manifest.json w paczce .senkomod (brak plików w media/).",
                "Could not match any files referenced by manifest.json inside the .senkomod archive (missing media/ files).",
            )
        )

    char_name = str(doc.get("character_name") or "").strip()
    runtime_rules_doc: dict | None = None
    manifest_texts = [meta for _, _, meta in text_entries]
    if char_name and len(char_name) <= 48 and char_name.lower() not in ("fam", "femme", "femme soule"):
        rules_list = [
            {"find": "Femme Soule", "replace": char_name, "caseSensitive": False, "wholeWord": True},
            {"find": "Femme", "replace": char_name, "caseSensitive": False, "wholeWord": True},
            {"find": "FAM", "replace": char_name.upper(), "caseSensitive": True, "wholeWord": True},
        ]
        runtime_rules_doc = {"sourceType": "runtime_rules", "rules": rules_list}
        manifest_texts.append({
            "file": "runtime_rules.json",
            "virtualPath": "",
            "culture": "",
            "sourceType": "runtime_rules",
            "overrideCount": len(rules_list),
        })

    summary_parts: list[str] = []
    if movie_entries:
        summary_parts.append(f"{len(movie_entries)} MP4")
    if texture_entries:
        summary_parts.append(f"{len(texture_entries)} 2D")
    if audio_entries:
        summary_parts.append(f"{len(audio_entries)} audio")
    if char_name:
        summary_parts.append(f"name: {char_name}")

    title = str(doc.get("title") or "").strip() or (re.sub(r"[_\s]+", " ", stem).strip() or stem)
    author = str(doc.get("author") or "").strip() or "Senko Workshop"
    manifest = {
        "formatVersion": "1.0",
        "id": _slugify_mod_id(stem),
        "name": title,
        "version": _infer_version_from_stem(stem),
        "author": author,
        "description": _tr(
            f"Przekonwertowano z formatu Senko Workshop (.senkomod: {', '.join(summary_parts)}) przez Wolf Mod Loader.",
            f"Converted from Senko Workshop format (.senkomod: {', '.join(summary_parts)}) by Wolf Mod Loader.",
        ),
        "gameEdition": "both",
        "createdAt": str(doc.get("created") or datetime.now(timezone.utc).isoformat()),
        "buildSig": BUILD_SIG,
        "hasCover": cover_member is not None,
        "gameMode": "always",
        "hideFlipbooks": True,
        "movies": [rel for _, rel in movie_entries],
        "textures": [
            {
                "slotKey": "bar" if fname.lower() == "bar.png" else ("game" if fname.lower() == "game.png" else Path(fname).stem),
                "file": fname,
                "targetPattern": "bar" if fname.lower() == "bar.png" else ("game" if fname.lower() == "game.png" else Path(fname).stem),
                "componentType": "MaterialInstanceDynamic",
                "paramName": "Texture",
            }
            for _, fname in texture_entries
        ],
        "audio": [
            {
                "file": fname,
                "kind": "voice_sfx",
                "targetKey": Path(fname).stem,
                "label": Path(fname).stem,
            }
            for _, fname in audio_entries
        ],
        "texts": manifest_texts,
        "paks": [],
    }

    pending = temp / (secrets.token_hex(12) + ".tmp")
    with zipfile.ZipFile(pending, "x") as out:
        out.writestr(
            "wolfmod.json",
            json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"),
            compress_type=zipfile.ZIP_DEFLATED,
        )
        if cover_member is not None:
            cov_ext = Path(cover_member.filename).suffix.lower()
            cov_name = "cover.jpg" if cov_ext in (".jpg", ".jpeg") else "cover.png"
            with archive.open(cover_member) as r, out.open(cov_name, "w") as w:
                shutil.copyfileobj(r, w)
        for m, rel in movie_entries:
            with archive.open(m) as r, out.open(f"movies/{rel}", "w") as w:
                shutil.copyfileobj(r, w)
        for m, fname in texture_entries:
            with archive.open(m) as r, out.open(f"textures/{fname}", "w") as w:
                shutil.copyfileobj(r, w)
        for m, fname in audio_entries:
            zi = zipfile.ZipInfo(f"audio/{fname}")
            zi.compress_type = zipfile.ZIP_DEFLATED if fname.lower().endswith(".wav") else zipfile.ZIP_STORED
            with archive.open(m) as r, out.open(zi, "w") as w:
                shutil.copyfileobj(r, w)
        for m, rel_t, _ in text_entries:
            zi = zipfile.ZipInfo(f"texts/{rel_t}")
            zi.compress_type = zipfile.ZIP_DEFLATED
            with archive.open(m) as r, out.open(zi, "w") as w:
                shutil.copyfileobj(r, w)
        if runtime_rules_doc is not None:
            out.writestr(
                "texts/runtime_rules.json",
                json.dumps(runtime_rules_doc, indent=2, ensure_ascii=False).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED,
            )
    with zipfile.ZipFile(pending) as check:
        _read_manifest(check, stem)
    return pending, stem + ".wolfmod"


def _convert_generic_zip_to_wolfmod(archive: zipfile.ZipFile, members: list[zipfile.ZipInfo], temp: Path, stem: str):
    """Auto-convert third-party mod ZIPs (.pak/.utoc/.ucas, .mp4, 2D PNG, audio, .locres) into a valid .wolfmod."""
    lower_names = {Path(m.filename).name.lower() for m in members}
    if "ue4ss.dll" in lower_names or "dwmapi.dll" in lower_names:
        raise ValueError(
            _tr(
                "To jest archiwum instalacyjne UE4SS, a nie mod gry. Zainstaluj UE4SS w zakładce „Środowisko gry” → „Wybierz .zip ręcznie”.",
                "This is a UE4SS installation archive, not a game mod. Install UE4SS in the 'Game Environment' tab -> 'Pick .zip manually'.",
            )
        )

    pak_members: list[tuple[zipfile.ZipInfo, str]] = []
    seen_paks: set[str] = set()
    movie_members: list[tuple[zipfile.ZipInfo, str]] = []
    seen_movies: set[str] = set()
    audio_members: list[tuple[zipfile.ZipInfo, str]] = []
    seen_audio: set[str] = set()
    text_members: list[tuple[zipfile.ZipInfo, str, dict]] = []
    seen_texts: set[str] = set()
    candidate_images: list[zipfile.ZipInfo] = []
    cover_member: zipfile.ZipInfo | None = None

    for m in members:
        norm = m.filename.replace("\\", "/").lstrip("/")
        base = Path(norm).name
        low_base = base.lower()
        ext = Path(base).suffix.lower()

        if ext in (".pak", ".utoc", ".ucas"):
            fname = _sanitize_filename_py(base, "")
            if not fname:
                continue
            low_f = fname.lower()
            if low_f.startswith("wolfmedia_9_p.") or low_f in _RESERVED_BASE_PAKS:
                raise ValueError(
                    _tr(
                        f"Zastrzeżona nazwa archiwum gry/WML: {fname}",
                        f"Reserved base-game or WML archive name: {fname}",
                    )
                )
            if low_f in seen_paks:
                raise ValueError(_tr(f"Powtórzony plik PAK w archiwum: {fname}", f"Duplicate PAK file in archive: {fname}"))
            seen_paks.add(low_f)
            pak_members.append((m, fname))
        elif ext == ".mp4":
            rel = _normalize_generic_movie_rel(norm)
            if rel.lower() not in seen_movies:
                seen_movies.add(rel.lower())
                movie_members.append((m, rel))
        elif ext in (".wav", ".ogg", ".mp3"):
            fname = _sanitize_filename_py(base, "")
            if fname and fname.lower() not in seen_audio:
                seen_audio.add(fname.lower())
                audio_members.append((m, fname))
        elif ext == ".locres":
            fname = _sanitize_filename_py(base, "")
            if not fname:
                continue
            parts = [p for p in norm.split("/") if p]
            culture = parts[-2] if len(parts) >= 2 and 2 <= len(parts[-2]) <= 10 else ""
            low_norm = norm.lower()
            loc_idx = low_norm.find("localization/")
            vpath = norm[loc_idx:] if loc_idx >= 0 else norm
            rel_t = f"{culture}/{fname}" if culture else fname
            if rel_t.lower() not in seen_texts:
                seen_texts.add(rel_t.lower())
                text_members.append((
                    m,
                    rel_t,
                    {
                        "file": rel_t,
                        "virtualPath": vpath,
                        "culture": culture,
                        "sourceType": "locres",
                        "overrideCount": 0,
                    },
                ))
        elif ext == ".json" and m.file_size <= 8 * 1024 * 1024:
            try:
                doc = json.loads(archive.read(m).decode("utf-8-sig"))
                if isinstance(doc, dict) and (
                    isinstance(doc.get("overrides"), list) or isinstance(doc.get("rules"), list)
                ):
                    fname = _sanitize_filename_py(base, "")
                    if fname and fname.lower() not in seen_texts:
                        seen_texts.add(fname.lower())
                        text_members.append((
                            m,
                            fname,
                            {
                                "file": fname,
                                "virtualPath": str(doc.get("virtualPath") or ""),
                                "culture": str(doc.get("culture") or ""),
                                "sourceType": str(doc.get("sourceType") or "json"),
                                "overrideCount": len(doc.get("overrides") or []) + len(doc.get("rules") or []),
                            },
                        ))
            except Exception:
                pass
        elif ext in (".png", ".jpg", ".jpeg", ".webp"):
            if low_base in _COVER_IMAGE_NAMES and cover_member is None:
                cover_member = m
            else:
                candidate_images.append(m)

    texture_members: list[tuple[zipfile.ZipInfo, str]] = []
    seen_textures: set[str] = set()
    for m in candidate_images:
        norm = m.filename.replace("\\", "/").lstrip("/")
        parts = [p.lower() for p in norm.split("/")[:-1]]
        base = Path(norm).name
        low_base = base.lower()
        upper_base = base.upper()
        is_explicit_tex = (
            any(seg in _TEXTURE_FOLDER_HINTS for seg in parts)
            or low_base in ("bar.png", "game.png")
            or upper_base.startswith(("T_", "TX_", "MI_", "SPR_"))
        )
        if is_explicit_tex or not pak_members:
            fname = _sanitize_filename_py(base, "")
            if fname and fname.lower() not in seen_textures:
                seen_textures.add(fname.lower())
                texture_members.append((m, fname))

    if not (pak_members or movie_members or audio_members or text_members or texture_members):
        raise ValueError(
            _tr(
                "Nie znaleziono obsługiwanych plików moda (wolfmod.json, .wolfmod, .pak/.utoc/.ucas, .mp4, tekstur 2D, audio ani .locres). Aby spakować własne zasoby lub nietypową strukturę moda, użyj Wolf Mod Studio.",
                "No supported mod files found (wolfmod.json, .wolfmod, .pak/.utoc/.ucas, .mp4, 2D textures, audio, or .locres). To package custom assets or non-standard mod layouts, build a native .wolfmod package in Wolf Mod Studio.",
            )
        )

    summary_parts: list[str] = []
    if pak_members:
        summary_parts.append(f"{len(pak_members)} ~mods")
    if movie_members:
        summary_parts.append(f"{len(movie_members)} MP4")
    if texture_members:
        summary_parts.append(f"{len(texture_members)} 2D")
    if audio_members:
        summary_parts.append(f"{len(audio_members)} audio")
    if text_members:
        summary_parts.append(f"{len(text_members)} text")

    display_name = re.sub(r"[_\s]+", " ", stem).strip() or stem
    manifest = {
        "formatVersion": "1.0",
        "id": _slugify_mod_id(stem),
        "name": display_name,
        "version": _infer_version_from_stem(stem),
        "author": "External Mod (ZIP)",
        "description": _tr(
            f"Automatycznie skonwertowano z obcego archiwum .zip ({', '.join(summary_parts)}) przez Wolf Mod Loader. Uwaga: niezweryfikowana paczka .zip może wymagać ręcznego dopasowania — w razie błędów przebuduj ją w Wolf Mod Studio do natywnego formatu .wolfmod.",
            f"Auto-converted from third-party .zip archive ({', '.join(summary_parts)}) by Wolf Mod Loader. Note: unverified generic .zip packages may have mismatched paths or assets — if issues occur in-game, rebuild this mod in Wolf Mod Studio into a native .wolfmod.",
        ),
        "gameEdition": "both",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "buildSig": BUILD_SIG,
        "hasCover": cover_member is not None,
        "gameMode": "always",
        "hideFlipbooks": True,
        "movies": [rel for _, rel in movie_members],
        "textures": [
            {
                "slotKey": "bar" if fname.lower() == "bar.png" else ("game" if fname.lower() == "game.png" else Path(fname).stem),
                "file": fname,
                "targetPattern": "bar" if fname.lower() == "bar.png" else ("game" if fname.lower() == "game.png" else Path(fname).stem),
                "componentType": "MaterialInstanceDynamic",
                "paramName": "Texture",
            }
            for _, fname in texture_members
        ],
        "audio": [
            {
                "file": fname,
                "kind": "voice_sfx",
                "targetKey": Path(fname).stem,
                "label": Path(fname).stem,
            }
            for _, fname in audio_members
        ],
        "texts": [meta for _, _, meta in text_members],
        "paks": [fname for _, fname in pak_members],
    }

    pending = temp / (secrets.token_hex(12) + ".tmp")
    with zipfile.ZipFile(pending, "x") as out:
        out.writestr("wolfmod.json", json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        if cover_member is not None:
            cov_ext = Path(cover_member.filename).suffix.lower()
            cov_name = "cover.jpg" if cov_ext in (".jpg", ".jpeg") else "cover.png"
            with archive.open(cover_member) as r, out.open(cov_name, "w") as w:
                shutil.copyfileobj(r, w)
        for m, fname in pak_members:
            with archive.open(m) as r, out.open(f"paks/{fname}", "w") as w:
                shutil.copyfileobj(r, w)
        for m, rel in movie_members:
            with archive.open(m) as r, out.open(f"movies/{rel}", "w") as w:
                shutil.copyfileobj(r, w)
        for m, fname in texture_members:
            with archive.open(m) as r, out.open(f"textures/{fname}", "w") as w:
                shutil.copyfileobj(r, w)
        for m, fname in audio_members:
            zi = zipfile.ZipInfo(f"audio/{fname}")
            zi.compress_type = zipfile.ZIP_DEFLATED if fname.lower().endswith(".wav") else zipfile.ZIP_STORED
            with archive.open(m) as r, out.open(zi, "w") as w:
                shutil.copyfileobj(r, w)
        for m, rel_t, _ in text_members:
            zi = zipfile.ZipInfo(f"texts/{rel_t}")
            zi.compress_type = zipfile.ZIP_DEFLATED
            with archive.open(m) as r, out.open(zi, "w") as w:
                shutil.copyfileobj(r, w)
    with zipfile.ZipFile(pending) as check:
        _read_manifest(check, stem)
    return pending, stem + ".wolfmod"


def _prepare_packages(src, temp, filename, nested=True):
    """Accept a root manifest, a directory wrapper, an archive of .wolfmod packs, or a generic mod ZIP."""
    stem = Path(_sanitize_filename_py(filename, "mod.wolfmod")).stem
    with zipfile.ZipFile(src) as archive:
        members = [m for m in archive.infolist() if not m.is_dir()
                   and not m.filename.startswith("__MACOSX/")]
        if len(members) > 50000 or sum(m.file_size for m in members) > 8 * 1024**3:
            raise ValueError(_tr('Limit ZIP: 50000 plików / 8 GiB', 'ZIP limit: 50000 files / 8 GiB'))
        seen = set()
        for entry in members:
            name = entry.filename
            if (name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")
                    or name.casefold() in seen):
                raise ValueError(_tr('Nieprawidłowa ścieżka ZIP: ', 'Invalid ZIP path: ') + name)
            seen.add(name.casefold())
        manifests = [m.filename for m in members if Path(m.filename).name.lower() == "wolfmod.json"]
        if not manifests:
            senko_hit = _find_senko_manifest(archive, members)
            if senko_hit is not None:
                senko_entry, senko_doc = senko_hit
                pending, out_name = _convert_senkomod_to_wolfmod(archive, members, temp, stem, senko_entry, senko_doc)
                yield pending, out_name, "senkomod"
                return
            if nested:
                packages = [m for m in members if m.filename.lower().endswith((".wolfmod", ".senkomod"))]
                if packages:
                    if len(packages) > 100:
                        raise ValueError(_tr('Limit: maksymalnie 100 paczek .wolfmod / .senkomod w jednym archiwum', 'Limit: at most 100 .wolfmod / .senkomod files per archive'))
                    for m in packages:
                        inner = temp / (secrets.token_hex(12) + ".zip")
                        with archive.open(m) as r, inner.open("xb") as w:
                            shutil.copyfileobj(r, w)
                        yield from _prepare_packages(inner, temp, Path(m.filename).name, False)
                    return
                pending, out_name = _convert_generic_zip_to_wolfmod(archive, members, temp, stem)
                yield pending, out_name, "zip"
                return
        if len(manifests) != 1:
            raise ValueError(_tr('Wymagany jeden plik wolfmod.json', 'Expected one wolfmod.json'))
        name = manifests[0]
        pending = temp / (secrets.token_hex(12) + ".tmp")
        if name == "wolfmod.json":
            _read_manifest(archive, stem)
            if archive.testzip() is not None:
                raise zipfile.BadZipFile("CRC")
            shutil.copyfile(src, pending)
        else:
            prefix = name[:-len("wolfmod.json")]
            with zipfile.ZipFile(pending, "x") as out:
                for m in members:
                    if m.filename.startswith(prefix):
                        rel = m.filename[len(prefix):]
                        if not rel or rel.startswith("/"):
                            raise ValueError(_tr('Nieprawidłowa ścieżka ZIP', 'Invalid ZIP path'))
                        with archive.open(m) as r, out.open("wolfmod.json" if m.filename == name else rel, "w") as w:
                            shutil.copyfileobj(r, w)
            with zipfile.ZipFile(pending) as check:
                _read_manifest(check, stem)
        yield pending, stem + ".wolfmod", ""


class WolfLoaderApi:
    def __init__(self):
        self._window = None
        self._reveal_cb = None
        self._lock = threading.Lock()
        self._config_lock = threading.RLock()
        self._progress_lock = threading.Lock()
        self._pkg_cache: dict[str, tuple[int, int, dict, Path | None]] = {}
        self._deploy_progress = {
            "active": False,
            "percent": 0,
            "phase": "idle",
            "message": "",
            "detail": "",
            "current": 0,
            "total": 0,
        }
        self.app_dir = get_app_dir()
        self.data_dir = get_data_dir()
        self.library_dir = self.data_dir / "Library"
        self.covers_dir = self.data_dir / "CacheCovers"
        self.config_path = self.data_dir / "wml_config.json"
        self.library_dir.mkdir(parents=True, exist_ok=True)
        self.covers_dir.mkdir(parents=True, exist_ok=True)
        if self.data_dir != self.app_dir:
            self._migrate_legacy_root_data()
        self._state = self._load_config()
        self._register_shared_library()

    def _set_deploy_progress(
        self,
        active: bool,
        percent: int,
        phase: str,
        message: str,
        detail: str = "",
        current: int = 0,
        total: int = 0,
    ):
        with self._progress_lock:
            self._deploy_progress = {
                "active": bool(active),
                "percent": max(0, min(100, int(percent))),
                "phase": str(phase or "idle"),
                "message": str(message or ""),
                "detail": str(detail or ""),
                "current": int(current or 0),
                "total": int(total or 0),
            }

    def get_deploy_progress(self):
        with self._progress_lock:
            return dict(self._deploy_progress)

    def _migrate_legacy_root_data(self):
        """Move legacy Library / wml_config.json from root app dir into Data/."""
        try:
            legacy_cfg = self.app_dir / "wml_config.json"
            if legacy_cfg.is_file() and not self.config_path.exists():
                shutil.move(str(legacy_cfg), str(self.config_path))
        except Exception:
            pass
        try:
            legacy_lib = self.app_dir / "Library"
            if legacy_lib.is_dir():
                for item in list(legacy_lib.iterdir()):
                    dst = self.library_dir / item.name
                    if not dst.exists():
                        shutil.move(str(item), str(dst))
                try:
                    legacy_lib.rmdir()
                except OSError:
                    pass
        except Exception:
            pass
        try:
            legacy_covers = self.app_dir / "CacheCovers"
            if legacy_covers.is_dir():
                shutil.rmtree(legacy_covers, ignore_errors=True)
        except Exception:
            pass

    def attach_window(self, window, reveal_cb=None):
        self._window = window
        self._reveal_cb = reveal_cb

    def notify_ui_ready(self):
        if callable(self._reveal_cb):
            try:
                self._reveal_cb()
            except Exception:
                pass
        return {"ok": True}

    def check_integrity(self):
        return _verify_official_integrity()

    def get_shared_lang(self):
        try:
            cfg_file = self._shared_config_file()
            if cfg_file.exists():
                val = str(json.loads(cfg_file.read_text(encoding="utf-8")).get("lang") or "").strip().lower()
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
            cfg_file = self._shared_config_file()
            data = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
            if not isinstance(data, dict):
                data = {}
            data["lang"] = clean
            self._atomic_write_json(cfg_file, data)
            # Also mirror into wms_prefs.json so WMS picks up the same language on next launch
            wms_prefs = cfg_file.parent / "wms_prefs.json"
            if wms_prefs.exists():
                wp = json.loads(wms_prefs.read_text(encoding="utf-8"))
                if isinstance(wp, dict):
                    wp["lang"] = clean
                    self._atomic_write_json(wms_prefs, wp)
        except Exception:
            pass
        return {"ok": True, "lang": clean}

    def _save_shared_ffmpeg_path(self, ff_path: str):
        try:
            if not ff_path or not Path(ff_path).is_file():
                return
            cfg_file = self._shared_config_file()
            data = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
            if not isinstance(data, dict):
                data = {}
            if data.get("ffmpegPath") != ff_path:
                data["ffmpegPath"] = ff_path
                self._atomic_write_json(cfg_file, data)
        except Exception:
            pass

    def _find_ffmpeg_for_loader(self) -> str | None:
        app_dir = get_app_dir()
        sibling_wms = app_dir.parent / "Wolf Mod Studio"
        for base in (
            get_data_dir() / "tools",
            get_data_dir(),
            app_dir,
            sibling_wms,
            sibling_wms / "Data",
            sibling_wms / "Data" / "tools",
            app_dir.parent,
        ):
            if not base.is_dir():
                continue
            cand = base / "ffmpeg.exe"
            if cand.is_file():
                self._save_shared_ffmpeg_path(str(cand))
                return str(cand)
            # Also check extracted ffmpeg subfolder
            try:
                for sub in base.iterdir():
                    if sub.is_dir() and "ffmpeg" in sub.name.lower():
                        hit = next(sub.rglob("ffmpeg.exe"), None)
                        if hit and hit.is_file():
                            self._save_shared_ffmpeg_path(str(hit))
                            return str(hit)
            except OSError:
                pass
        # Check shared ecosystem config (e.g. FFmpeg placed inside WMS in another folder)
        try:
            cfg_file = self._shared_config_file()
            if cfg_file.exists():
                shared_ff = str(json.loads(cfg_file.read_text(encoding="utf-8")).get("ffmpegPath") or "").strip()
                if shared_ff and Path(shared_ff).is_file():
                    return shared_ff
        except Exception:
            pass
        ff = shutil.which("ffmpeg")
        if ff:
            self._save_shared_ffmpeg_path(ff)
            return ff
        local_app = os.environ.get("LOCALAPPDATA") or ""
        if local_app:
            wg = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
            if wg.is_dir():
                for pkg in wg.iterdir():
                    if pkg.is_dir() and "ffmpeg" in pkg.name.lower():
                        hit = next(pkg.rglob("ffmpeg.exe"), None)
                        if hit and hit.is_file():
                            self._save_shared_ffmpeg_path(str(hit))
                            return str(hit)
        return None

    def dismiss_welcome(self, app_mode: str = "loader"):
        try:
            cfg_file = self._shared_config_file()
            data = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
            if not isinstance(data, dict):
                data = {}
            data["welcomeDismissedWml"] = True
            self._atomic_write_json(cfg_file, data)
        except Exception:
            pass
        return {"ok": True}

    def get_setup_status(self):
        self._sync_wms_game_dir_if_newer()
        gd = str(self._state.get("gameDir") or "").strip()
        w64 = resolve_win64_dir(gd) if gd else None
        has_game = bool(w64 and w64.exists())
        has_ue4ss = bool(has_game and ((w64 / "dwmapi.dll").exists() or (w64 / "xinput1_3.dll").exists()) and ((w64 / "ue4ss" / "UE4SS.dll").exists() or (w64 / "UE4SS.dll").exists()))
        dismissed = False
        try:
            cfg_file = self._shared_config_file()
            if cfg_file.exists():
                dismissed = bool(json.loads(cfg_file.read_text(encoding="utf-8")).get("welcomeDismissedWml", False))
        except Exception:
            pass
        return {
            "appMode": "loader",
            "gameDir": str(w64) if has_game else gd,
            "hasGameDir": has_game,
            "hasFfmpeg": bool(self._find_ffmpeg_for_loader()),
            "hasUe4ss": has_ue4ss,
            "welcomeDismissed": dismissed,
        }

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
        return {"ok": True}

    def _shared_config_file(self) -> Path:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        cfg_dir = Path(base) / "WolfModEcosystem"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        return cfg_dir / "config.json"

    def _profiles_backup_file(self) -> Path:
        return self._shared_config_file().parent / "wml_profiles_backup.json"

    def _atomic_write_json(self, path: Path, payload: dict) -> tuple[bool, str]:
        raw = json.dumps(payload, indent=2, ensure_ascii=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        last_err = ""
        for attempt in range(5):
            tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.{attempt}.tmp")
            try:
                tmp.write_text(raw, encoding="utf-8")
                os.replace(str(tmp), str(path))
                return True, ""
            except Exception as exc:
                last_err = str(exc)
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                time.sleep(0.04 * (attempt + 1))
        return False, last_err or self._tr('Nieznany błąd zapisu pliku.', 'Unknown file write error.')

    def _register_shared_library(self):
        try:
            cfg_file = self._shared_config_file()
            data = {}
            if cfg_file.exists():
                try:
                    data = json.loads(cfg_file.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            if not isinstance(data, dict):
                data = {}
            data["wmlLibraryDir"] = str(self.library_dir.resolve())
            retoc_cand = get_data_dir() / "tools" / "retoc.exe"
            if retoc_cand.is_file():
                data["retocPath"] = str(retoc_cand.resolve())
            # One-way sync: WML never overwrites WMS's gameDir so users can test different game versions in WML safely
            self._atomic_write_json(cfg_file, data)
        except Exception:
            pass

    def _load_shared_wms_game_dir(self) -> tuple[str, float]:
        try:
            cfg_file = self._shared_config_file()
            if cfg_file.exists():
                data = json.loads(cfg_file.read_text(encoding="utf-8"))
                gd = _clean_pasted_path(data.get("wmsGameDir") or data.get("lastGameDir") or "")
                ts = float(data.get("wmsGameDirUpdatedAt") or 0.0)
                if gd and Path(gd).exists():
                    return gd, ts
        except Exception:
            pass
        return "", 0.0

    def _load_shared_game_dir(self) -> str:
        gd, _ = self._load_shared_wms_game_dir()
        return gd

    def _sync_wms_game_dir_if_newer(self) -> bool:
        try:
            wms_gd, wms_ts = self._load_shared_wms_game_dir()
            if not wms_gd or wms_ts <= 0:
                return False
            last_ts = float(self._state.get("lastSyncedWmsGameDirAt") or 0.0)
            if wms_ts > last_ts:
                healed = resolve_win64_dir(wms_gd)
                self._state["gameDir"] = str(healed) if (healed and healed.exists()) else wms_gd
                self._state["lastSyncedWmsGameDirAt"] = wms_ts
                self._save_config()
                return True
        except Exception:
            pass
        return False

    def _normalize_profiles(self, raw_profiles) -> list[dict]:
        if not isinstance(raw_profiles, list):
            return []
        cleaned: list[dict] = []
        seen_ids: set[str] = set()
        for item in raw_profiles:
            if not isinstance(item, dict):
                continue
            pid = str(item.get("id") or "").strip()
            pname = str(item.get("name") or "").strip()
            if not pid or not pname or pid in seen_ids:
                continue
            seen_ids.add(pid)
            cleaned.append(
                {
                    "id": pid,
                    "name": pname,
                    "enabledModIds": [str(x) for x in (item.get("enabledModIds") or []) if str(x).strip()],
                    "orderIds": [str(x) for x in (item.get("orderIds") or []) if str(x).strip()],
                    "enabledModFiles": [str(x) for x in (item.get("enabledModFiles") or []) if str(x).strip()],
                    "enabledModNames": [str(x) for x in (item.get("enabledModNames") or []) if str(x).strip()],
                    "updatedAt": str(item.get("updatedAt") or datetime.now(timezone.utc).isoformat()),
                }
            )
        return cleaned

    def _load_config(self) -> dict:
        base = {
            "gameDir": "",
            "modStates": {},  # unique mod id -> {enabled: bool, order: int}
            "profiles": [],
            "activeProfileId": None,
            "profilesCleared": False,
            "runtimeRules": default_runtime_rules(),
            "lastDeployAt": None,
        }
        if self.config_path.exists():
            try:
                saved = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    base.update(saved)
            except Exception:
                pass
        if not isinstance(base.get("modStates"), dict):
            base["modStates"] = {}
        base["profiles"] = self._normalize_profiles(base.get("profiles"))
        # Auto-restore saved profiles from ecosystem backup ONLY for profiles whose .wolfmod files actually exist in Library
        if not base["profiles"] and not bool(base.get("profilesCleared", False)):
            try:
                bp = self._profiles_backup_file()
                if bp.exists():
                    bdata = json.loads(bp.read_text(encoding="utf-8"))
                    if isinstance(bdata, dict) and not bool(bdata.get("profilesCleared", False)):
                        lib_files = {p.name.lower() for p in self.library_dir.glob("*.wolfmod")} if self.library_dir.is_dir() else set()
                        if lib_files:
                            restored = []
                            for prof in self._normalize_profiles(bdata.get("profiles")):
                                pfiles = {str(x).lower() for x in (prof.get("enabledModFiles") or []) if str(x).strip()}
                                if pfiles and pfiles.intersection(lib_files):
                                    restored.append(prof)
                            if restored:
                                base["profiles"] = restored
                                if not base.get("activeProfileId") and any(p["id"] == bdata.get("activeProfileId") for p in restored):
                                    base["activeProfileId"] = bdata.get("activeProfileId")
            except Exception:
                pass
        if base.get("activeProfileId") and not any(p["id"] == base["activeProfileId"] for p in base["profiles"]):
            base["activeProfileId"] = None
        if not base.get("gameDir") or not Path(base["gameDir"]).exists():
            wms_gd, wms_ts = self._load_shared_wms_game_dir()
            base["gameDir"] = wms_gd or auto_detect_game_dir() or base.get("gameDir") or ""
            if wms_gd and wms_ts > 0:
                base["lastSyncedWmsGameDirAt"] = wms_ts
        else:
            wms_gd, wms_ts = self._load_shared_wms_game_dir()
            if wms_gd and wms_ts > float(base.get("lastSyncedWmsGameDirAt") or 0.0):
                base["gameDir"] = wms_gd
                base["lastSyncedWmsGameDirAt"] = wms_ts
        if base.get("gameDir"):
            healed = resolve_win64_dir(base["gameDir"])
            if healed and healed.exists():
                base["gameDir"] = str(healed)
        if not isinstance(base.get("runtimeRules"), dict):
            base["runtimeRules"] = default_runtime_rules()
        return base

    def _save_config(self) -> tuple[bool, str]:
        with self._config_lock:
            ok, err = self._atomic_write_json(self.config_path, self._state)
            try:
                self._atomic_write_json(
                    self._profiles_backup_file(),
                    {
                        "profiles": self._state.get("profiles") or [],
                        "activeProfileId": self._state.get("activeProfileId"),
                        "profilesCleared": bool(self._state.get("profilesCleared", False)),
                        "updatedAt": datetime.now(timezone.utc).isoformat(),
                    },
                )
            except Exception:
                pass
            try:
                cfg_file = self._shared_config_file()
                data = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
                if not isinstance(data, dict):
                    data = {}
                data["wmlLibraryDir"] = str(self.library_dir.resolve())
                # One-way sync: WML does not overwrite WMS's gameDir
                self._atomic_write_json(cfg_file, data)
            except Exception:
                pass
            return ok, err

    def _compute_library_signature(self) -> tuple[str, int, dict | None]:
        entries: list[str] = []
        try:
            for pkg in sorted(self.library_dir.glob("*.wolfmod"), key=lambda p: p.name.lower()):
                try:
                    st = pkg.stat()
                    entries.append(f"{pkg.name.lower()}:{st.st_size}:{st.st_mtime_ns}")
                except OSError:
                    continue
        except OSError:
            pass
        signal_info: dict | None = None
        sig_file = self.library_dir / ".wml_inbox_signal.json"
        if sig_file.is_file():
            try:
                st_sig = sig_file.stat()
                entries.append(f"__sig__:{st_sig.st_mtime_ns}:{st_sig.st_size}")
                parsed_sig = json.loads(sig_file.read_text(encoding="utf-8"))
                if isinstance(parsed_sig, dict):
                    signal_info = parsed_sig
            except Exception:
                pass
        digest = hashlib.sha1("|".join(entries).encode("utf-8")).hexdigest()
        return digest, len([e for e in entries if not e.startswith("__sig__:")]), signal_info

    def get_library_signature(self):
        sig, count, signal_info = self._compute_library_signature()
        return {"ok": True, "signature": sig, "count": count, "signal": signal_info}

    def refresh_library(self, reason: str = ""):
        return self._build_state_payload(True, str(reason or ""))

    def _read_package_metadata_cached(self, pkg: Path) -> tuple[dict, str | None, int, int] | None:
        try:
            st = pkg.stat()
        except OSError:
            return None
        cache_key = pkg.name.lower()
        cached = self._pkg_cache.get(cache_key)
        if cached is not None:
            c_size, c_mtime, c_manifest, c_cover_path = cached
            if c_size == st.st_size and c_mtime == st.st_mtime_ns:
                if c_cover_path is None or c_cover_path.is_file():
                    cover_url = COVER_SERVER.build_url(c_cover_path) if c_cover_path else None
                    return c_manifest, cover_url, st.st_size, st.st_mtime_ns

        try:
            with zipfile.ZipFile(pkg, "r") as zf:
                names = set(zf.namelist())
                if "wolfmod.json" not in names:
                    return None
                manifest = _read_manifest(zf, pkg.stem)
                cover_path: Path | None = None
                cover_url: str | None = None
                for cname in ("cover.png", "cover.jpg", "cover.webp"):
                    if cname in names:
                        pkg_hash = hashlib.sha1(cache_key.encode("utf-8")).hexdigest()[:10]
                        safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", pkg.stem)[:48] or "mod"
                        cached_cover = self.covers_dir / f"{safe_stem}_{pkg_hash}{Path(cname).suffix}"
                        raw_bytes = zf.read(cname)
                        if not cached_cover.exists() or cached_cover.stat().st_size != len(raw_bytes):
                            cached_cover.write_bytes(raw_bytes)
                        cover_path = cached_cover
                        cover_url = COVER_SERVER.build_url(cached_cover)
                        break
            self._pkg_cache[cache_key] = (st.st_size, st.st_mtime_ns, manifest, cover_path)
            return manifest, cover_url, st.st_size, st.st_mtime_ns
        except Exception:
            return None

    def _scan_library_mods(self) -> list[dict]:
        with self._config_lock:
            mod_states: dict = self._state.setdefault("modStates", {})
            before_snapshot = json.dumps(mod_states, sort_keys=True)
            found: list[dict] = []
            seen_cache_keys: set[str] = set()
            used_ids: set[str] = set()
            next_order = max((int(v.get("order", 0)) for v in mod_states.values() if isinstance(v, dict)), default=-1) + 1

            raw_items: list[tuple[Path, dict, str | None, int, int, str, str]] = []
            for pkg in sorted(self.library_dir.glob("*.wolfmod"), key=lambda p: p.name.lower()):
                seen_cache_keys.add(pkg.name.lower())
                meta = self._read_package_metadata_cached(pkg)
                if meta is None:
                    continue
                manifest, cover_url, size_bytes, mtime_ns = meta
                base_id = str(manifest.get("id") or pkg.stem).strip() or pkg.stem
                version = str(manifest.get("version") or "").strip()
                cand_id = f"{base_id}@{version}" if version else pkg.stem
                if cand_id in used_ids:
                    cand_id = f"{cand_id}::{pkg.stem}"
                suffix_idx = 2
                while cand_id in used_ids:
                    cand_id = f"{cand_id}_{suffix_idx}"
                    suffix_idx += 1
                used_ids.add(cand_id)
                raw_items.append((pkg, manifest, cover_url, size_bytes, mtime_ns, cand_id, base_id))

            # Prune removed files from package cache
            for stale_key in [k for k in self._pkg_cache if k not in seen_cache_keys]:
                self._pkg_cache.pop(stale_key, None)

            migrated_legacy_keys: set[str] = set()
            for pkg, manifest, cover_url, size_bytes, mtime_ns, mod_id, base_id in raw_items:
                st = mod_states.get(mod_id)
                if not isinstance(st, dict):
                    legacy = mod_states.get(base_id) if (base_id != mod_id and base_id not in used_ids) else None
                    if isinstance(legacy, dict):
                        st = {"enabled": bool(legacy.get("enabled", True)), "order": next_order}
                        migrated_legacy_keys.add(base_id)
                    else:
                        st = {"enabled": True, "order": next_order}
                    mod_states[mod_id] = st
                    next_order += 1

                found.append(
                    {
                        "id": mod_id,
                        "baseId": base_id,
                        "filename": pkg.name,
                        "packagePath": str(pkg.resolve()),
                        "sizeKb": round(size_bytes / 1024.0, 1),
                        "mtimeMs": int(mtime_ns // 1_000_000),
                        "enabled": bool(st.get("enabled", True)),
                        "order": int(st.get("order", 0)),
                        "coverUrl": cover_url,
                        "manifest": manifest,
                    }
                )

            for leg_key in migrated_legacy_keys:
                mod_states.pop(leg_key, None)

            found.sort(key=lambda m: (m["order"], m["mtimeMs"], m["filename"].lower()))
            for idx, m in enumerate(found):
                m["order"] = idx
                mod_states[m["id"]] = {"enabled": m["enabled"], "order": idx}

            after_snapshot = json.dumps(mod_states, sort_keys=True)
            if after_snapshot != before_snapshot:
                self._save_config()
            return found

    def _compute_conflicts(self, mods: list[dict]) -> list[dict]:
        active = [m for m in sorted(mods, key=lambda x: x["order"]) if m["enabled"]]

        def _base_label(m: dict) -> str:
            man = m.get("manifest") or {}
            name = str(man.get("name") or m.get("filename") or m.get("id") or "Mod").strip()
            ver = str(man.get("version") or "").strip()
            return f"{name} v{ver}" if ver else name

        label_counts: dict[str, int] = {}
        for m in active:
            lbl = _base_label(m).lower()
            label_counts[lbl] = label_counts.get(lbl, 0) + 1

        def _mod_label(m: dict) -> str:
            lbl = _base_label(m)
            if label_counts.get(lbl.lower(), 0) > 1 and m.get("filename"):
                return f"{lbl} ({m['filename']})"
            return lbl

        claims: dict[str, dict] = {}

        def reg(asset_type: str, key: str, mod: dict):
            clean_key = str(key or "").strip()
            if not clean_key:
                return
            mk = f"{asset_type}::{clean_key.lower()}"
            entry = claims.get(mk)
            if entry is None:
                entry = {"assetType": asset_type, "assetKey": clean_key, "mods": [], "seenIds": set()}
                claims[mk] = entry
            # Never report a self-conflict when one package lists the same asset key twice
            if mod["id"] in entry["seenIds"]:
                return
            entry["seenIds"].add(mod["id"])
            entry["mods"].append(mod)

        for mod in active:
            man = mod.get("manifest") or {}
            for mv in man.get("movies") or []:
                reg("movie", str(mv), mod)
            for tx in man.get("textures") or []:
                if isinstance(tx, dict) and tx.get("file"):
                    reg("texture", str(tx["file"]), mod)
            for au in man.get("audio") or []:
                if isinstance(au, dict):
                    reg("audio", f"{au.get('kind', 'audio')}:{au.get('targetKey', au.get('file', ''))}", mod)
            for txt in man.get("texts") or []:
                if isinstance(txt, dict) and (txt.get("virtualPath") or txt.get("file")):
                    reg("text", str(txt.get("virtualPath") or txt.get("file")), mod)
            for pk in man.get("paks") or []:
                reg("pak", str(pk), mod)

        conflicts = []
        for entry in claims.values():
            if len(entry["mods"]) < 2:
                continue
            winner = entry["mods"][-1]
            overridden = entry["mods"][:-1]
            conflicts.append(
                {
                    "assetType": entry["assetType"],
                    "assetKey": entry["assetKey"],
                    "winnerModId": winner["id"],
                    "winnerModName": _mod_label(winner),
                    "winnerFilename": winner["filename"],
                    "winnerVersion": str((winner.get("manifest") or {}).get("version") or ""),
                    "winnerBaseId": str(winner.get("baseId") or ""),
                    "overriddenModIds": [m["id"] for m in overridden],
                    "overriddenModNames": [_mod_label(m) for m in overridden],
                    "overriddenFilenames": [m["filename"] for m in overridden],
                    "overriddenBaseIds": [str(m.get("baseId") or "") for m in overridden],
                }
            )
        return conflicts

    def _inspect_game_env(self, raw_dir: str) -> tuple[dict, list[str]]:
        w64 = resolve_win64_dir(raw_dir) if raw_dir else None
        exe_path: Path | None = None
        edition = "unknown"
        has_ue4ss = False
        mods_txt_path: Path | None = None
        mods_txt_safe = False
        mods_txt_issues: list[str] = []
        wolf_runtime_installed = False
        deployed_paks = 0
        discovered: list[str] = []

        if w64 and w64.exists():
            # Find game executable (Binaries\Win64 Shipping exe first, then game root / parent folders)
            exe_path = _find_game_executable(w64, raw_dir)
            if exe_path:
                edition = "demo" if "demo" in exe_path.name.lower() else "full"

            ue4ss_dir = w64 / "ue4ss"
            has_ue4ss = has_ue4ss_installed(w64)
            mt = ue4ss_dir / "Mods" / "mods.txt"
            if mt.exists():
                mods_txt_path = mt
                txt = mt.read_text(encoding="utf-8", errors="ignore")
                for mod_name in CRASH_MODS:
                    if re.search(rf"^\s*{mod_name}\s*:\s*1\b", txt, flags=re.IGNORECASE | re.MULTILINE):
                        mods_txt_issues.append(f"{mod_name}:1")
                mods_txt_safe = len(mods_txt_issues) == 0

            rt_dir = ue4ss_dir / "Mods" / "WolfRuntime"
            wolf_runtime_installed = (rt_dir / "Scripts" / "main.lua").exists()
            disc_file = rt_dir / "discovered_assets.txt"
            if disc_file.exists():
                discovered = [
                    ln.strip()
                    for ln in disc_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                    if ln.strip()
                ]

            content_dir = resolve_game_content_dir(w64)
            if content_dir:
                manifest_f = content_dir / "Paks" / "~mods" / "wml_deploy_manifest.json"
                if manifest_f.exists():
                    try:
                        dm = json.loads(manifest_f.read_text(encoding="utf-8"))
                        deployed_paks = len(dm.get("paks") or [])
                    except Exception:
                        pass

        env_info = {
            "gameDir": str(w64) if w64 else str(raw_dir or ""),
            "gameRootDir": str(w64.parent.parent) if (w64 and w64.name.lower() == "win64") else "",
            "detectedEdition": edition,
            "executablePath": str(exe_path) if exe_path else None,
            "executableName": exe_path.name if exe_path else None,
            "hasUe4ss": has_ue4ss,
            "modsTxtPath": str(mods_txt_path) if mods_txt_path else None,
            "modsTxtSafe": mods_txt_safe,
            "modsTxtIssues": mods_txt_issues,
            "wolfRuntimeInstalled": wolf_runtime_installed,
            "deployedPaksCount": deployed_paks,
            "discoveredAssetsCount": len(discovered),
            "libraryDir": str(self.library_dir.resolve()),
        }
        return env_info, discovered

    def _compute_desired_deploy_stamp(self, mods: list[dict]) -> str:
        active = [m for m in sorted(mods, key=lambda x: x["order"]) if m.get("enabled")]
        items = []
        for m in active:
            pkg = Path(str(m.get("packagePath") or ""))
            try:
                st = pkg.stat()
                sz, mt = st.st_size, st.st_mtime_ns
            except OSError:
                sz, mt = 0, 0
            items.append([m["id"], m.get("filename", ""), sz, mt])
        override_lua = next(
            (
                cand
                for cand in (
                    self.data_dir / "WolfRuntime_main.lua",
                    self.app_dir / "WolfRuntime_main.lua",
                )
                if cand.is_file()
            ),
            None,
        )
        lua_sig = ""
        if override_lua is not None:
            try:
                lst = override_lua.stat()
                lua_sig = f"{lst.st_size}:{lst.st_mtime_ns}"
            except OSError:
                pass
        payload = {
            "v": 1,
            "active": items,
            "rules": self._state.get("runtimeRules") or default_runtime_rules(),
            "lua": lua_sig,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def _compute_deploy_status(self, w64: Path | None, mods: list[dict]) -> dict:
        active = [m for m in sorted(mods, key=lambda x: x["order"]) if m.get("enabled")]
        desired_count = len(active)
        if not w64 or not w64.exists():
            return {
                "status": "no_game_dir",
                "isUpToDate": False,
                "deployedActiveCount": 0,
                "desiredActiveCount": desired_count,
                "deployedModNames": [],
                "deployedAt": None,
            }

        rt_dir = w64 / "ue4ss" / "Mods" / "WolfRuntime"
        state_file = rt_dir / "wml_deployed_state.json"
        content_dir = resolve_game_content_dir(w64)
        tilde_mods = (content_dir / "Paks" / "~mods") if content_dir else None
        wolfmedia_marker = (tilde_mods / "WolfMedia.json") if tilde_mods else None

        if desired_count == 0:
            rt_enabled = (rt_dir / "enabled.txt").is_file()
            has_overlay = bool(wolfmedia_marker and wolfmedia_marker.is_file())
            if not rt_enabled and not has_overlay and not state_file.is_file():
                return {
                    "status": "vanilla_clean",
                    "isUpToDate": True,
                    "deployedActiveCount": 0,
                    "desiredActiveCount": 0,
                    "deployedModNames": [],
                    "deployedAt": None,
                }
            return {
                "status": "needs_deploy",
                "isUpToDate": False,
                "deployedActiveCount": 0,
                "desiredActiveCount": 0,
                "deployedModNames": [],
                "deployedAt": None,
            }

        saved_state = None
        if state_file.is_file():
            try:
                saved_state = json.loads(state_file.read_text(encoding="utf-8"))
            except Exception:
                saved_state = None

        desired_stamp = self._compute_desired_deploy_stamp(mods)
        runtime_ready = (rt_dir / "Scripts" / "main.lua").is_file() and (rt_dir / "enabled.txt").is_file()
        needs_overlay = any(
            bool(
                (m.get("manifest") or {}).get("movies")
                or (m.get("manifest") or {}).get("textures")
                or (m.get("manifest") or {}).get("audio")
                or (m.get("manifest") or {}).get("texts")
            )
            for m in active
        )
        overlay_ready = True
        if needs_overlay and tilde_mods is not None:
            overlay_ready = bool(wolfmedia_marker and wolfmedia_marker.is_file()) and all(
                (tilde_mods / f"WolfMedia_9_P{ext}").is_file() for ext in (".ucas", ".utoc", ".pak")
            )

        if (
            isinstance(saved_state, dict)
            and saved_state.get("deployStamp") == desired_stamp
            and runtime_ready
            and overlay_ready
        ):
            return {
                "status": "up_to_date",
                "isUpToDate": True,
                "deployedActiveCount": int(saved_state.get("activeCount") or desired_count),
                "desiredActiveCount": desired_count,
                "deployedModNames": list(saved_state.get("activeModNames") or []),
                "deployedAt": saved_state.get("deployedAt"),
            }

        return {
            "status": "needs_deploy",
            "isUpToDate": False,
            "deployedActiveCount": int(saved_state.get("activeCount") or 0) if isinstance(saved_state, dict) else 0,
            "desiredActiveCount": desired_count,
            "deployedModNames": list(saved_state.get("activeModNames") or []) if isinstance(saved_state, dict) else [],
            "deployedAt": saved_state.get("deployedAt") if isinstance(saved_state, dict) else None,
        }

    def _build_state_payload(self, ok: bool = True, message: str = "") -> dict:
        mods = self._scan_library_mods()
        conflicts = self._compute_conflicts(mods)
        raw_game_dir = self._state.get("gameDir", "")
        env_info, discovered = self._inspect_game_env(raw_game_dir)
        w64 = resolve_win64_dir(raw_game_dir) if raw_game_dir else None
        deploy_status = self._compute_deploy_status(w64, mods)
        lib_sig, _, _ = self._compute_library_signature()
        return {
            "ok": ok,
            "env": env_info,
            "mods": mods,
            "profiles": self._state.get("profiles") or [],
            "activeProfileId": self._state.get("activeProfileId"),
            "conflicts": conflicts,
            "runtimeRules": self._state.get("runtimeRules") or default_runtime_rules(),
            "lastDeployAt": self._state.get("lastDeployAt"),
            "discoveredAssets": discovered,
            "librarySignature": lib_sig,
            "deployStatus": deploy_status,
            "message": message,
        }

    def get_loader_state(self):
        self._sync_wms_game_dir_if_newer()
        return self._build_state_payload(True, "")

    def detect_game_env(self, game_dir: str = ""):
        clean = _clean_pasted_path(game_dir)
        if clean:
            w64 = resolve_win64_dir(clean)
            self._state["gameDir"] = str(w64) if w64 else clean
        else:
            detected = auto_detect_game_dir()
            if detected:
                self._state["gameDir"] = detected
        self._save_config()
        return self._build_state_payload(True, self._tr('Zaktualizowano diagnostykę środowiska gry.', 'Game environment diagnostics refreshed.'))

    def pick_game_dir(self):
        if not self._window:
            return self._build_state_payload(False, self._tr("Okno nie jest gotowe.", "Window is not ready."))
        start_dir = ""
        cur_gd = str(self._state.get("gameDir") or "").strip()
        if cur_gd and Path(cur_gd).exists():
            start_dir = cur_gd
        else:
            steam_common = next((d for d in _steam_common_dirs() if d.is_dir()), None)
            if steam_common and steam_common.is_dir():
                start_dir = str(steam_common)
        try:
            res = (
                self._window.create_file_dialog(_dialog_enum("FOLDER"), directory=start_dir)
                if start_dir
                else self._window.create_file_dialog(_dialog_enum("FOLDER"))
            )
        except Exception:
            res = self._window.create_file_dialog(_dialog_enum("FOLDER"))
        if not res:
            return self._build_state_payload(True, "")
        chosen = str(res[0]) if isinstance(res, (list, tuple)) else str(res)
        w64 = resolve_win64_dir(chosen)
        self._state["gameDir"] = str(w64) if w64 else chosen
        self._save_config()
        return self._build_state_payload(
            True,
            self._tr(f"Ustawiono folder gry: {self._state['gameDir']}", f"Game folder set: {self._state['gameDir']}"),
        )

    def pick_and_import_wolfmod(self):
        if not self._window:
            return self._build_state_payload(False, self._tr('Okno nie jest gotowe.', 'The window is not ready.'))
        res = self._window.create_file_dialog(
            _dialog_enum("OPEN"),
            allow_multiple=True,
            file_types=("Mod Packages (*.wolfmod;*.zip;*.senkomod)", self._tr('Wszystkie pliki (*.*)', 'All files (*.*)')),
        )
        if not res:
            return self._build_state_payload(True, "")
        paths = list(res) if isinstance(res, (list, tuple)) else [res]
        return self._import_packages([(Path(p), Path(p).name) for p in paths])

    def _import_packages(self, sources):
        try:
            converted_zip = 0
            converted_senko = 0
            with tempfile.TemporaryDirectory(dir=self.library_dir) as tmp:
                prepared = {}
                for src, filename in sources:
                    for pending, name, conv_kind in _prepare_packages(src, Path(tmp), filename):
                        if name.casefold() in prepared:
                            raise ValueError(self._tr(f"Powtórzona nazwa: {name}", f"Duplicate name: {name}"))
                        prepared[name.casefold()] = (pending, name)
                        if conv_kind == "senkomod":
                            converted_senko += 1
                        elif conv_kind:
                            converted_zip += 1
                for pending, name in prepared.values():
                    pending.replace(self.library_dir / name)
                    self._pkg_cache.pop(name.lower(), None)
            count = len(prepared)
            if converted_zip > 0:
                return self._build_state_payload(True, self._tr(
                    "Zaimportowano paczki: {} (automatycznie przekonwertowano {} z obcego .zip -> .wolfmod). Uwaga: paczki z niezweryfikowanych archiwów .zip mogą powodować błędy w grze, w razie problemów przebuduj moda w Wolf Mod Studio do czystego formatu .wolfmod.",
                    "Imported packages: {} (auto-converted {} from third-party .zip -> .wolfmod). Warning: auto-converted generic .zip packages are unverified and may cause issues in-game. If problems occur, rebuild the mod into a native .wolfmod package in Wolf Mod Studio.",
                ).format(count, converted_zip))
            if converted_senko > 0:
                return self._build_state_payload(True, self._tr(
                    "Zaimportowano paczki: {} (przekonwertowano {} z Senko Workshop .senkomod -> .wolfmod z pełnym mapowaniem nazw zasobów).",
                    "Imported packages: {} (converted {} from Senko Workshop .senkomod -> .wolfmod with full asset name mapping).",
                ).format(count, converted_senko))
            return self._build_state_payload(True, self._tr(
                f"Zaimportowano paczki: {count}.", f"Imported packages: {count}."))
        except zipfile.BadZipFile:
            return self._build_state_payload(False, self._tr(
                "Błąd importu paczki: plik archiwum jest uszkodzony lub nie jest prawidłowym plikiem ZIP/.wolfmod (np. przerwane pobieranie albo archiwum RAR/7z ze zmienionym rozszerzeniem).",
                "Package import failed: archive is corrupted or not a valid ZIP/.wolfmod file (for example, an incomplete download or a RAR/7z archive renamed to .zip).",
            ))
        except json.JSONDecodeError as exc:
            return self._build_state_payload(False, self._tr(
                "Błąd importu paczki: plik wolfmod.json zawiera błędną składnię JSON (linia {}, kolumna {}). Przebuduj paczkę w Wolf Mod Studio.",
                "Package import failed: wolfmod.json contains invalid JSON syntax (line {}, column {}). Rebuild the package in Wolf Mod Studio.",
            ).format(exc.lineno, exc.colno))
        except UnicodeDecodeError:
            return self._build_state_payload(False, self._tr(
                "Błąd importu paczki: plik wolfmod.json ma nieprawidłowe kodowanie znaków (wymagane UTF-8).",
                "Package import failed: wolfmod.json has invalid character encoding (UTF-8 required).",
            ))
        except PermissionError:
            return self._build_state_payload(False, self._tr(
                "Błąd importu paczki: brak uprawnień zapisu do folderu biblioteki Data\\Library (plik może być zablokowany przez inny proces).",
                "Package import failed: cannot write to Data\\Library (file may be locked by another process or antivirus).",
            ))
        except Exception as exc:
            return self._build_state_payload(False, self._tr(
                f"Błąd importu paczki: {exc}", f"Package import failed: {exc}"))

    def import_wolfmod_base64(self, filename: str, base64_data: str):
        try:
            with tempfile.TemporaryDirectory(dir=self.library_dir) as tmp:
                src = Path(tmp) / "upload.zip"
                src.write_bytes(base64.b64decode(base64_data, validate=True))
                return self._import_packages([(src, filename or "mod.wolfmod")])
        except Exception as exc:
            return self._build_state_payload(False, self._tr(
                f"Błąd importu paczki: {exc}", f"Package import failed: {exc}"))

    def remove_wolfmod(self, mod_id: str):
        with self._config_lock:
            mods = self._scan_library_mods()
            target = next(
                (m for m in mods if m["id"] == mod_id or m["filename"] == mod_id),
                None,
            )
            if target:
                pkg_path = Path(target["packagePath"])
                try:
                    pkg_path.unlink(missing_ok=True)
                except Exception:
                    pass
                self._pkg_cache.pop(target["filename"].lower(), None)
                pkg_hash = hashlib.sha1(target["filename"].lower().encode("utf-8")).hexdigest()[:10]
                safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", pkg_path.stem)[:48] or "mod"
                legacy_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(target.get("baseId") or mod_id))
                for stem in (f"{safe_stem}_{pkg_hash}", legacy_stem):
                    for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                        try:
                            (self.covers_dir / f"{stem}{ext}").unlink(missing_ok=True)
                        except Exception:
                            pass
                self._state.get("modStates", {}).pop(target["id"], None)
                self._save_config()
                return self._build_state_payload(True, self._tr('Usunięto paczkę {}.', 'Removed package {}.').format(target['filename']))
            return self._build_state_payload(False, self._tr('Nie znaleziono wskazanej paczki.', 'Package not found.'))

    def set_mod_enabled(self, mod_id: str, enabled: bool):
        with self._config_lock:
            st = self._state.setdefault("modStates", {}).setdefault(mod_id, {"enabled": True, "order": 0})
            st["enabled"] = bool(enabled)
            self._save_config()
        return self._build_state_payload(True, "")

    def reorder_mods(self, ordered_ids: list):
        with self._config_lock:
            mod_states = self._state.setdefault("modStates", {})
            for idx, mid in enumerate(ordered_ids):
                st = mod_states.setdefault(str(mid), {"enabled": True, "order": idx})
                st["order"] = idx
            self._save_config()
        return self._build_state_payload(True, "")

    def _build_profile_snapshot(self, mods: list[dict]) -> dict:
        enabled_ids: list[str] = []
        order_ids: list[str] = []
        enabled_files: list[str] = []
        enabled_names: list[str] = []
        for m in mods:
            mid = str(m["id"])
            if mid not in order_ids:
                order_ids.append(mid)
            if m.get("enabled"):
                if mid not in enabled_ids:
                    enabled_ids.append(mid)
                fname = str(m.get("filename") or "")
                if fname and fname not in enabled_files:
                    enabled_files.append(fname)
                man = m.get("manifest") or {}
                mname = str(man.get("name") or fname).strip()
                mver = str(man.get("version") or "").strip()
                label = f"{mname} v{mver}" if mver else mname
                if label and label not in enabled_names:
                    enabled_names.append(label)
        return {
            "enabledModIds": enabled_ids,
            "orderIds": order_ids,
            "enabledModFiles": enabled_files,
            "enabledModNames": enabled_names,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }

    def save_profile(self, name: str):
        clean = str(name or "").strip()
        if not clean:
            return self._build_state_payload(False, self._tr('Podaj nazwę profilu.', 'Enter a profile name.'))
        if re.search(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", clean):
            return self._build_state_payload(False, self._tr('Nazwa profilu zawiera niedozwolone znaki sterujące.',
                'Profile name contains invalid control characters.'))
        with self._config_lock:
            mods = self._scan_library_mods()
            snap = self._build_profile_snapshot(mods)
            profiles = self._state.setdefault("profiles", [])
            existing = next((p for p in profiles if str(p.get("name") or "").strip().casefold() == clean.casefold()), None)
            if existing is not None:
                existing["name"] = clean
                existing.update(snap)
                prof_id = existing["id"]
                msg = self._tr('Zaktualizowano profil postaci „{}”.', 'Updated character profile “{}”.').format(clean)
            else:
                prof = {
                    "id": f"prof_{int(time.time() * 1000)}",
                    "name": clean,
                    **snap,
                }
                profiles.append(prof)
                prof_id = prof["id"]
                msg = self._tr('Zapisano profil postaci „{}”.', 'Saved character profile “{}”.').format(clean)
            self._state["activeProfileId"] = prof_id
            self._state["profilesCleared"] = False
            saved_ok, save_err = self._save_config()
            if not saved_ok:
                return self._build_state_payload(
                    False,
                    self._tr('Nie udało się zapisać profilu na dysku ({}): {}',
                        'Could not save the profile to disk ({}): {}').format(self.config_path, save_err),
                )
        return self._build_state_payload(True, msg)

    def update_profile(self, profile_id: str):
        with self._config_lock:
            profiles = self._state.get("profiles") or []
            prof = next((p for p in profiles if p.get("id") == profile_id), None)
            if not prof:
                return self._build_state_payload(False, self._tr('Nie znaleziono profilu.', 'Profile not found.'))
            mods = self._scan_library_mods()
            prof.update(self._build_profile_snapshot(mods))
            self._state["activeProfileId"] = profile_id
            self._state["profilesCleared"] = False
            saved_ok, save_err = self._save_config()
            if not saved_ok:
                return self._build_state_payload(
                    False,
                    self._tr('Nie udało się zapisać aktualizacji profilu na dysku: {}',
                        'Could not save profile changes: {}').format(save_err),
                )
            pname = prof.get("name") or profile_id
        return self._build_state_payload(True, self._tr('Zaktualizowano profil „{}” bieżącym zestawem modów.',
            'Updated “{}” with the current mod selection.').format(pname))

    def apply_profile(self, profile_id: str):
        with self._config_lock:
            profiles = self._state.get("profiles") or []
            prof = next((p for p in profiles if p.get("id") == profile_id), None)
            if not prof:
                return self._build_state_payload(False, self._tr("Nie znaleziono profilu.", "Profile not found."))
            enabled_list = [str(x) for x in (prof.get("enabledModIds") or [])]
            enabled_set = set(enabled_list)
            enabled_files = set(str(x).lower() for x in (prof.get("enabledModFiles") or []))
            expected_names = [str(x) for x in (prof.get("enabledModFiles") or prof.get("enabledModNames") or enabled_list) if str(x).strip()]
            has_legacy_ids = any("@" not in eid for eid in enabled_list)
            order_map = {str(mid): i for i, mid in enumerate(prof.get("orderIds") or [])}
            mods = self._scan_library_mods()
            mod_states = self._state.setdefault("modStates", {})
            matched_count = 0
            matched_files_low: set[str] = set()
            for idx, m in enumerate(mods):
                mid = m["id"]
                base_id = str(m.get("baseId") or "")
                fname_low = str(m.get("filename") or "").lower()
                is_enabled = (
                    mid in enabled_set
                    or (bool(enabled_files) and fname_low in enabled_files)
                    or (has_legacy_ids and base_id in enabled_set)
                )
                if is_enabled:
                    matched_count += 1
                    matched_files_low.add(fname_low)
                ord_val = order_map.get(mid)
                if ord_val is None and has_legacy_ids:
                    ord_val = order_map.get(base_id)
                mod_states[mid] = {
                    "enabled": is_enabled,
                    "order": ord_val if ord_val is not None else (1000 + idx),
                }
            pname = prof.get("name") or profile_id
            if expected_names and matched_count == 0:
                missing_preview = ", ".join(expected_names[:4])
                return self._build_state_payload(
                    False,
                    self._tr(
                        f"Nie można wczytać profilu „{pname}” - brak plików .wolfmod w Data\\Library\\ (brakuje: {missing_preview}). Dodaj najpierw paczkę .wolfmod do Biblioteki.",
                        f"Cannot load profile '{pname}' - none of its .wolfmod files are in Data\\Library\\ (missing: {missing_preview}). Add the .wolfmod file(s) to Library first.",
                    ),
                )
            self._state["activeProfileId"] = profile_id
            saved_ok, save_err = self._save_config()
            if not saved_ok:
                return self._build_state_payload(
                    False,
                    self._tr(
                        f"Wczytano profil w pamięci, ale zapis konfiguracji nie powiódł się: {save_err}",
                        f"Loaded profile in memory, but failed to save config: {save_err}",
                    ),
                )
            missing_files = [fn for fn in (prof.get("enabledModFiles") or []) if str(fn).lower() not in matched_files_low]
            if missing_files:
                return self._build_state_payload(
                    True,
                    self._tr(
                        f"Wczytano profil „{pname}” (aktywnych: {matched_count}; brak w Bibliotece: {', '.join(missing_files[:3])}).",
                        f"Loaded profile '{pname}' ({matched_count} mod(s) enabled; missing from Library: {', '.join(missing_files[:3])}).",
                    ),
                )
        return self._build_state_payload(
            True,
            self._tr(
                f"Wczytano profil „{pname}” (aktywnych modów: {matched_count}).",
                f"Loaded profile '{pname}' ({matched_count} active mod(s)).",
            ),
        )

    def delete_profile(self, profile_id: str):
        with self._config_lock:
            remaining = [
                p for p in (self._state.get("profiles") or []) if p.get("id") != profile_id
            ]
            self._state["profiles"] = remaining
            if self._state.get("activeProfileId") == profile_id:
                self._state["activeProfileId"] = None
            if not remaining:
                self._state["profilesCleared"] = True
            saved_ok, save_err = self._save_config()
            if not saved_ok:
                return self._build_state_payload(
                    False,
                    self._tr('Nie udało się zapisać usunięcia profilu na dysku: {}',
                        'Could not save the profile deletion: {}').format(save_err),
                )
        return self._build_state_payload(True, self._tr('Usunięto profil.', 'Profile deleted.'))

    def fix_mods_txt(self, game_dir: str = ""):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return self._build_state_payload(False, self._tr('Najpierw wskaż poprawny folder gry.', 'Select a valid game folder first.'))
        mods_dir = w64 / "ue4ss" / "Mods"
        mods_dir.mkdir(parents=True, exist_ok=True)
        mt = mods_dir / "mods.txt"
        lines = mt.read_text(encoding="utf-8", errors="ignore").splitlines() if mt.exists() else []

        desired = {name: "0" for name in CRASH_MODS}
        desired["WolfRuntime"] = "1"
        seen = set()
        out_lines = []
        for ln in lines:
            replaced = False
            for k, v in desired.items():
                if re.match(rf"^\s*{k}\s*:", ln, flags=re.IGNORECASE):
                    out_lines.append(f"{k} : {v}")
                    seen.add(k)
                    replaced = True
                    break
            if not replaced:
                out_lines.append(ln)
        for k, v in desired.items():
            if k not in seen:
                out_lines.append(f"{k} : {v}")
        mt.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        return self._build_state_payload(True, self._tr('Naprawiono mods.txt (wyłączono moduły crashujące + włączono WolfRuntime): {}',
            'Repaired mods.txt by disabling unstable modules and enabling WolfRuntime: {}').format(mt))

    def _extract_ue4ss_zip(self, zip_path: Path, w64: Path) -> tuple[bool, str]:
        try:
            w64_resolved = w64.resolve()
            with zipfile.ZipFile(zip_path, "r") as zf:
                names_low = [m.filename.replace("\\", "/").lower() for m in zf.infolist() if not m.is_dir()]
                has_core = bool({"ue4ss/ue4ss.dll","ue4ss.dll"}.intersection(names_low) and
                                {"dwmapi.dll","xinput1_3.dll"}.intersection(names_low))
                if not has_core:
                    return False, self._tr('Plik „{}” nie wygląda na archiwum UE4SS (brak UE4SS.dll / dwmapi.dll).',
                        '“{}” is not a UE4SS archive (missing UE4SS.dll or dwmapi.dll).').format(zip_path.name)
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    rel = Path(member.filename)
                    if rel.is_absolute() or ".." in rel.parts:
                        continue
                    dest = (w64_resolved / rel).resolve()
                    try:
                        dest.relative_to(w64_resolved)
                    except ValueError:
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member, "r") as src_f, open(dest, "wb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f)
            return True, self._tr('Zainstalowano UE4SS z „{}”.', 'Installed UE4SS from “{}”.').format(zip_path.name)
        except zipfile.BadZipFile:
            return False, self._tr('Plik „{}” jest uszkodzonym archiwum ZIP (pobierz go ponownie).',
                '“{}” is a corrupt ZIP archive. Download it again.').format(zip_path.name)
        except PermissionError:
            return False, self._tr('Brak uprawnień do zapisu w Binaries\\Win64 (zamknij grę przed instalacją UE4SS).',
                'Cannot write to Binaries\\Win64. Close the game before installing UE4SS.')
        except Exception as exc:
            return False, self._tr('Błąd instalacji UE4SS: {}', 'UE4SS installation failed: {}').format(exc)

    def open_ue4ss_download_page(self):
        url = _resolve_verified_ue4ss_url()
        if not url:
            return {
                "ok": False,
                "message": self._tr('Wykryto naruszenie integralności linku UE4SS — otwieranie zablokowane ze względów bezpieczeństwa.',
                    'The UE4SS link failed verification and was blocked.'),
            }
        try:
            if os.name == "nt":
                os.startfile(url)
            else:
                subprocess.Popen(["xdg-open", url])
            return {
                "ok": True,
                "message": self._tr(
                    "Otwarto oficjalną stronę UE4SS (github.com/UE4SS-RE/RE-UE4SS). Pobierz standardowy plik UE4SS_v3.x.zip z wydania 'experimental-latest' (NIE wersję zDEV!), a następnie kliknij „2. Zainstaluj z Pobranych”.",
                    "Opened the official UE4SS GitHub releases page (github.com/UE4SS-RE/RE-UE4SS). Download the standard UE4SS_v3.x.zip from 'experimental-latest' (NOT the zDEV build!), then click '2. Install from Downloads'.",
                ),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr(f"Nie udało się otworzyć przeglądarki: {exc}", f"Failed to open browser: {exc}")}

    def install_ue4ss_from_downloads(self, game_dir: str = ""):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return self._build_state_payload(False, self._tr("Najpierw wskaż poprawny folder gry (Binaries\\Win64).", "Please select a valid game folder (Binaries\\Win64) first."))
        dl_dir = _get_downloads_dir()
        if not dl_dir.exists():
            return self._build_state_payload(False, self._tr(f"Nie znaleziono folderu Pobrane: {dl_dir}", f"Downloads folder not found: {dl_dir}"))

        candidates = []
        try:
            for item in dl_dir.iterdir():
                low = item.name.lower()
                if item.is_file() and low.endswith(".zip") and "ue4ss" in low:
                    candidates.append(item)
        except OSError as exc:
            return self._build_state_payload(False, self._tr('Nie można przeskanować folderu Pobrane: {}', 'Could not scan Downloads: {}').format(exc))

        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        chosen: Path | None = None
        for cand in candidates:
            try:
                with zipfile.ZipFile(cand, "r") as zf:
                    names_low = [m.filename.replace("\\", "/").lower() for m in zf.infolist() if not m.is_dir()]
                    if {"ue4ss/ue4ss.dll","ue4ss.dll"}.intersection(names_low) and {"dwmapi.dll","xinput1_3.dll"}.intersection(names_low):
                        chosen = cand
                        break
            except Exception:
                continue

        if not chosen:
            return self._build_state_payload(
                False,
                self._tr(
                    f"Nie znaleziono paczki UE4SS*.zip w folderze Pobrane ({dl_dir}). Kliknij najpierw „1. Pobierz UE4SS (GitHub)” (zwykły ZIP z experimental-latest, NIE zDEV) albo użyj „Wybierz .zip ręcznie”.",
                    f"No UE4SS*.zip archive found in Downloads ({dl_dir}). Click '1. Download UE4SS (GitHub)' first (choose the standard experimental-latest ZIP, NOT zDEV) or use 'Pick .zip manually'.",
                ),
            )

        ok, msg = self._extract_ue4ss_zip(chosen, w64)
        if not ok:
            return self._build_state_payload(False, msg)
        res = self.fix_mods_txt(str(w64))
        res["message"] = self._tr(
            f"Zainstalowano UE4SS z Pobranych ({chosen.name}) i skonfigurowano mods.txt (anti-crash).",
            f"Installed UE4SS from Downloads ({chosen.name}) and configured mods.txt (anti-crash).",
        )
        return res

    def pick_and_install_ue4ss_zip(self, game_dir: str = ""):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return self._build_state_payload(False, self._tr("Najpierw wskaż poprawny folder gry (Binaries\\Win64).", "Please select a valid game folder (Binaries\\Win64) first."))
        if not self._window:
            return self._build_state_payload(False, self._tr("Okno nie jest gotowe.", "Window is not ready."))
        res = self._window.create_file_dialog(
            _dialog_enum("OPEN"),
            allow_multiple=False,
            file_types=("UE4SS Archive (*.zip)", "All files (*.*)"),
        )
        if not res:
            return self._build_state_payload(True, "")
        zip_path = Path(str(res[0]) if isinstance(res, (list, tuple)) else str(res))
        if not zip_path.is_file():
            return self._build_state_payload(False, self._tr("Wskazany plik ZIP nie istnieje.", "Selected ZIP file does not exist."))
        ok, msg = self._extract_ue4ss_zip(zip_path, w64)
        if not ok:
            return self._build_state_payload(False, msg)
        state = self.fix_mods_txt(str(w64))
        state["message"] = self._tr(
            f"Zainstalowano UE4SS ({zip_path.name}) i skonfigurowano mods.txt (anti-crash).",
            f"Installed UE4SS ({zip_path.name}) and configured mods.txt (anti-crash).",
        )
        return state

    def save_runtime_rules(self, rules_json: str):
        try:
            parsed = json.loads(rules_json)
            if not isinstance(parsed, dict):
                return self._build_state_payload(False, self._tr('Reguły muszą być obiektem JSON.', 'Rules must be a JSON object.'))
            for key in _LUA_RULE_PATTERN_KEYS:
                val = parsed.get(key)
                if val is None:
                    continue
                if not isinstance(val, list):
                    return self._build_state_payload(False, self._tr('Pole „{}” musi być listą wzorców tekstowych.', '“{}” must be a list of text patterns.').format(key))
                for item in val:
                    if not isinstance(item, str):
                        return self._build_state_payload(False, self._tr('Pole „{}” zawiera wpis niebędący tekstem.', '“{}” contains a non-text entry.').format(key))
                    pat_err = _validate_lua_pattern_py(item)
                    if pat_err:
                        return self._build_state_payload(False, f"{key} („{item}”): {pat_err}")
            self._state["runtimeRules"] = parsed
            self._save_config()
            return self._build_state_payload(True, self._tr('Zapisano reguły runtime_rules.json.', 'Saved runtime_rules.json.'))
        except Exception as exc:
            return self._build_state_payload(False, self._tr('Błąd składni JSON: {}', 'JSON syntax error: {}').format(exc))

    def reset_runtime_rules(self):
        self._state["runtimeRules"] = default_runtime_rules()
        self._save_config()
        return self._build_state_payload(True, self._tr('Przywrócono domyślne reguły runtime_rules.json.',
            'Restored default runtime_rules.json rules.'))

    def _sync_media(self, w64, active):
        """Create and verify the overlay before touching the currently installed one."""
        paks = resolve_game_content_dir(w64) / "Paks"
        dest = paks / "~mods"
        marker = dest / "WolfMedia.json"
        filenames = ["WolfMedia_9_P" + ext for ext in (".ucas", ".utoc", ".pak")]
        old = json.loads(marker.read_text("utf-8")) if marker.is_file() else {}
        if not old and any((dest / name).exists() for name in filenames):
            raise ValueError(self._tr('WolfMedia_9_P już istnieje bez manifestu WolfMedia.json. Nie nadpisano plików.',
                'WolfMedia_9_P exists without WolfMedia.json. No files were overwritten.'))
        mods = []
        for mod in active:
            package = Path(mod["packagePath"])
            with zipfile.ZipFile(package) as archive:
                needs_native = False
                for n in archive.namelist():
                    if n.endswith("/"):
                        continue
                    if n.startswith(("textures/", "audio/", "movies/")):
                        needs_native = True
                        break
                    if n.startswith("texts/"):
                        if n.lower().endswith(".locres"):
                            needs_native = True
                            break
                        if n.lower().endswith(".json"):
                            try:
                                tdoc = json.loads(archive.read(n).decode("utf-8-sig"))
                                if str(tdoc.get("sourceType") or "") not in ("ue_runtime_text", "runtime_rules"):
                                    needs_native = True
                                    break
                            except Exception:
                                needs_native = True
                                break
                if needs_native:
                    mods.append(package)
        if not mods:
            if old:
                for name in reversed(filenames):
                    (dest / name).unlink(missing_ok=True)
                marker.unlink()
            return {"audio":0,"textures":0,"movies":0,"texts":0,"textOverrides":0,"skipped":[],"duplicates":0}
        toc = paks / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
        if not toc.is_file():
            raise ValueError(self._tr('Brak kontenera gry ', 'Missing game container: ')+str(toc))
        worker = next(
            (
                cand
                for cand in (
                    get_bundle_dir() / "WolfMedia.py",
                    get_data_dir() / "WolfMedia.py",
                    get_app_dir() / "WolfMedia.py",
                )
                if cand.is_file()
            ),
            get_bundle_dir() / "WolfMedia.py",
        )
        if not worker.is_file():
            raise RuntimeError(self._tr('Brak pliku WolfMedia.py ({}).', 'Missing WolfMedia.py ({}).').format(worker))
        self._set_deploy_progress(True, 3, "check", self._tr('Weryfikacja podpisu SHA-256 aktywnych paczek...',
            'Checking SHA-256 hashes of active packages...'))
        signature = hashlib.sha256(worker.read_bytes()+toc.read_bytes())
        for path in mods:
            with path.open("rb") as f:
                for block in iter(lambda:f.read(2**20), b""):
                    signature.update(block)
        stamp = signature.hexdigest()
        def digest(path):
            h = hashlib.sha256()
            with path.open("rb") as f:
                for block in iter(lambda:f.read(2**20), b""):
                    h.update(block)
            return h.hexdigest()
        if old.get("signature")==stamp and all((dest/n).is_file() and digest(dest/n)==old["files"].get(n) for n in filenames):
            self._set_deploy_progress(True, 78, "cached", self._tr('Nakładka WolfMedia_9_P jest już aktualna (cache SHA-256).',
                'WolfMedia_9_P is up to date (SHA-256 cache).'))
            return old
        local_tools = next(
            (
                cand
                for cand in (
                    self.data_dir / "tools",
                    get_bundle_dir() / "tools",
                    self.app_dir / "tools",
                )
                if (cand / "retoc.exe").is_file()
            ),
            None,
        )
        root = next((p for p in self.app_dir.parents if (p / "ComfyUI/python_embeded/python.exe").is_file()), None)
        tools = local_tools or (root / "Senko-1.5.0-beta/Workshop/tools" if root else None)
        if not tools or not tools.is_dir():
            raise RuntimeError(
                self._tr('Brak narzędzi budowy WolfMedia w Data\\tools\\ (retoc.exe, repak.exe, binka.dll).',
                    'Missing WolfMedia tools in Data\\tools\\ (retoc.exe, repak.exe, binka.dll).')
            )
        # Always run self-worker when packaged (Nuitka or PyInstaller) so WML is 100% standalone
        packaged = _is_packaged()
        use_self = True
        self._set_deploy_progress(True, 6, "wolfmedia_start", self._tr("Uruchamianie generatora nakładki WolfMedia...", "Starting WolfMedia overlay builder..."))
        with tempfile.TemporaryDirectory(prefix="wml-", dir=self.data_dir) as tmp:
            stage = Path(tmp)
            job = stage / "job.json"
            job.write_text(json.dumps(dict(tools=str(tools), utoc=str(toc), mods=list(map(str, mods)), lang=self.get_shared_lang()["lang"])), encoding="utf-8")
            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
            real_exe = _get_real_executable()
            if packaged:
                cmd = [real_exe, "--wolfmedia-worker", str(job), str(worker)]
            else:
                cmd = [real_exe, "-I", "-X", "utf8", str(worker), str(job)]
            pyinstaller_frozen = bool(getattr(sys, "frozen", False))
            if pyinstaller_frozen:
                ctypes.windll.kernel32.SetDllDirectoryW(None)
            try:
                proc=subprocess.Popen(cmd,cwd=stage,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=0x08000000)
            finally:
                if pyinstaller_frozen:
                    ctypes.windll.kernel32.SetDllDirectoryW(str(get_bundle_dir()))
            log_chunks: list[str] = []
            if proc.stdout is not None:
                for raw_line in iter(proc.stdout.readline, b""):
                    line = raw_line.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("@@WML_PROGRESS@@"):
                        try:
                            ev = json.loads(line[len("@@WML_PROGRESS@@"):])
                            wm_pct = max(0, min(100, int(ev.get("percent", 0))))
                            scaled = 6 + int(wm_pct * 0.72)
                            self._set_deploy_progress(
                                True,
                                scaled,
                                str(ev.get("phase") or "wolfmedia"),
                                str(ev.get("message") or self._tr('Budowanie nakładki WolfMedia...', 'Building the WolfMedia overlay...')),
                                str(ev.get("detail") or ""),
                                int(ev.get("current") or 0),
                                int(ev.get("total") or 0),
                            )
                        except Exception:
                            pass
                    else:
                        log_chunks.append(line)
            proc.wait()
            log = "\n".join(log_chunks)
            if proc.returncode:
                raise RuntimeError("WolfMedia: "+(log[-600:] or str(proc.returncode)))
            info=json.loads((stage/"result.json").read_text("utf-8"))
            if not (info["audio"] or info["textures"] or info.get("movies") or info.get("texts")):
                if any(m["manifest"].get("audio") for m in active):
                    raise ValueError(self._tr('Brak zgodnych nazw SoundWave: ', 'No matching SoundWave names: ')+", ".join(info["skipped"][:4]))
                self._sync_media(w64, [])
                return info
            self._set_deploy_progress(True, 79, "install_overlay", self._tr('Zapisywanie i weryfikacja sum kontrolnych WolfMedia_9_P w ~mods...',
                'Writing and verifying WolfMedia_9_P checksums in ~mods...'))
            info.update(signature=stamp,files={n:digest(stage/n) for n in filenames})
            (stage/marker.name).write_text(json.dumps(info,indent=2),encoding="utf-8")
            dest.mkdir(parents=True,exist_ok=True)
            # Keep worker scratch files outside the game. Stage only the verified
            # outputs beside the live files so install and rollback stay local.
            with tempfile.TemporaryDirectory(prefix=".wml-", dir=dest) as tmp_install:
                local = Path(tmp_install)
                for name in [*filenames, marker.name]:
                    _move_replace(stage / name, local / name)
                    if name in filenames and digest(local / name) != info["files"][name]:
                        raise OSError(self._tr(f"Niezgodna suma kontrolna WolfMedia: {name}", f"WolfMedia checksum mismatch: {name}"))
                saved, installed = [], []
                try:
                    for name in [*reversed(filenames), marker.name]:
                        if (dest / name).exists():
                            _move_replace(dest / name, local / ("old-" + name))
                            saved.append(name)
                    for name in [*filenames, marker.name]:
                        _move_replace(local / name, dest / name)
                        installed.append(name)
                except Exception:
                    for name in reversed(installed):
                        (dest / name).unlink(missing_ok=True)
                    for name in reversed(saved):
                        _move_replace(local / ("old-" + name), dest / name)
                    raise
            return info



    def _clean_deployed_files(self, w64: Path):
        rt_dir = w64 / "ue4ss" / "Mods" / "WolfRuntime"
        for sub in ("Movies", "Textures", "Audio"):
            sub_dir = rt_dir / sub
            if sub_dir.exists():
                shutil.rmtree(sub_dir, ignore_errors=True)
        for stale in ("text_overrides.lua", "text_overrides.json"):
            f_stale = rt_dir / stale
            if f_stale.exists():
                f_stale.unlink(missing_ok=True)

        content_dir = resolve_game_content_dir(w64)
        if content_dir:
            tilde_mods = content_dir / "Paks" / "~mods"
            manifest_f = tilde_mods / "wml_deploy_manifest.json"
            if manifest_f.exists():
                try:
                    dm = json.loads(manifest_f.read_text(encoding="utf-8"))
                    for fname in dm.get("paks") or []:
                        cand = tilde_mods / Path(str(fname)).name
                        if cand.exists() and cand.is_file():
                            cand.unlink(missing_ok=True)
                except Exception:
                    pass
                manifest_f.unlink(missing_ok=True)

    def deploy_active_mods(self, game_dir: str = "", runtime_main_lua: str = ""):
        with self._lock:
            return self._deploy_locked(game_dir,runtime_main_lua)

    def _deploy_locked(self, game_dir, runtime_main_lua):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return self._build_state_payload(False, self._tr('Wskaż najpierw poprawny folder gry w Środowisku gry.',
                'Select a valid game folder in Game Environment first.'))

        self._set_deploy_progress(True, 1, "start", self._tr('Przygotowywanie wdrażania aktywnych paczek...', 'Preparing to deploy active packages...'))
        try:
            mods = self._scan_library_mods()
            active = [m for m in sorted(mods, key=lambda x: x["order"]) if m["enabled"]]

            media = self._sync_media(w64,active)
            self._set_deploy_progress(True, 81, "clean", self._tr('Czyszczenie poprzednich plików WolfRuntime...', 'Cleaning up previous WolfRuntime files...'))
            self._clean_deployed_files(w64)

            rt_dir = w64 / "ue4ss" / "Mods" / "WolfRuntime"
            (rt_dir / "Scripts").mkdir(parents=True, exist_ok=True)
            (rt_dir / "Movies").mkdir(parents=True, exist_ok=True)
            (rt_dir / "Textures").mkdir(parents=True, exist_ok=True)
            (rt_dir / "Audio").mkdir(parents=True, exist_ok=True)
            (rt_dir / "enabled.txt").write_text("", encoding="utf-8")

            override_lua = next(
                (
                    cand
                    for cand in (
                        self.data_dir / "WolfRuntime_main.lua",
                        self.app_dir / "WolfRuntime_main.lua",
                    )
                    if cand.is_file()
                ),
                None,
            )
            if override_lua is not None:
                (rt_dir / "Scripts" / "main.lua").write_text(
                    override_lua.read_text(encoding="utf-8", errors="ignore"),
                    encoding="utf-8",
                )
            elif runtime_main_lua and runtime_main_lua.strip():
                (rt_dir / "Scripts" / "main.lua").write_text(runtime_main_lua, encoding="utf-8")

            if not (rt_dir / "Scripts" / "main.lua").is_file():
                raise RuntimeError(self._tr('Brak skryptu WolfRuntime.', 'WolfRuntime script is missing.'))
            rules = self._state.get("runtimeRules") or default_runtime_rules()
            (rt_dir / "runtime_rules.json").write_text(json.dumps(rules, indent=2), encoding="utf-8")
            write_lua_table_file(rt_dir / "runtime_rules.lua", rules, f"Generated by Wolf Mod Loader ({BUILD_SIG})")

            merged_textures: list[dict] = []
            merged_audio: list[dict] = []
            deployed_paks: list[str] = []
            final_game_mode = "idle"
            final_hide_flipbooks = True

            content_dir = resolve_game_content_dir(w64)
            tilde_mods = (content_dir / "Paks" / "~mods") if content_dir else None

            movies_count = 0
            textures_count = 0
            audio_count = 0
            movie_index: dict[str, str] = {}
            runtime_text_exact: dict[str, str] = {}
            runtime_text_rules: list[dict] = []
            seen_rule_keys: dict[tuple[str, bool, bool], int] = {}

            total_runtime_files = 0
            for mod in active:
                pkg = Path(mod["packagePath"])
                if not pkg.is_file():
                    continue
                try:
                    with zipfile.ZipFile(pkg, "r") as zf:
                        for member in zf.infolist():
                            if member.is_dir():
                                continue
                            norm = member.filename.replace("\\", "/").lstrip("/")
                            if norm.startswith(("movies/", "textures/", "audio/", "paks/")):
                                total_runtime_files += 1
                except zipfile.BadZipFile:
                    pass
            extracted_files = 0
            last_copy_emit = 0.0
            if total_runtime_files > 0:
                self._set_deploy_progress(
                    True,
                    82,
                    "copy_runtime",
                    self._tr('Kopiowanie plików do WolfRuntime (0 / {})...', 'Copying files to WolfRuntime (0 / {})...').format(total_runtime_files),
                    "",
                    0,
                    total_runtime_files,
                )

            for mod in active:
                pkg = Path(mod["packagePath"])
                if not pkg.is_file():
                    continue
                man = mod.get("manifest") or {}
                if man.get("gameMode") in ("always", "idle"):
                    final_game_mode = man["gameMode"]
                if isinstance(man.get("hideFlipbooks"), bool):
                    final_hide_flipbooks = man["hideFlipbooks"]

                for tx in man.get("textures") or []:
                    if isinstance(tx, dict) and tx.get("file"):
                        merged_textures = [t for t in merged_textures if t.get("file") != tx.get("file")]
                        merged_textures.append(tx)
                for au in man.get("audio") or []:
                    if isinstance(au, dict) and au.get("file"):
                        merged_audio.append(au)

                try:
                    with zipfile.ZipFile(pkg, "r") as zf:
                        for member in zf.infolist():
                            if member.is_dir():
                                continue
                            norm = member.filename.replace("\\", "/").lstrip("/")
                            if ".." in norm.split("/"):
                                continue
                            copied_name = None
                            if norm.startswith("movies/"):
                                sub_rel = norm[len("movies/") :]
                                if not sub_rel:
                                    continue
                                dst = rt_dir / "Movies" / sub_rel
                                dst.parent.mkdir(parents=True, exist_ok=True)
                                with zf.open(member, "r") as sf, open(dst, "wb") as df:
                                    shutil.copyfileobj(sf, df)
                                movie_index[Path(sub_rel).name.lower()] = sub_rel
                                movies_count += 1
                                copied_name = Path(sub_rel).name
                            elif norm.startswith("textures/"):
                                fname = _sanitize_filename_py(Path(norm).name, "")
                                if not fname:
                                    continue
                                dst = rt_dir / "Textures" / fname
                                with zf.open(member, "r") as sf, open(dst, "wb") as df:
                                    shutil.copyfileobj(sf, df)
                                textures_count += 1
                                copied_name = fname
                            elif norm.startswith("audio/"):
                                fname = _sanitize_filename_py(Path(norm).name, "")
                                if not fname:
                                    continue
                                dst = rt_dir / "Audio" / fname
                                with zf.open(member, "r") as sf, open(dst, "wb") as df:
                                    shutil.copyfileobj(sf, df)
                                audio_count += 1
                                copied_name = fname
                            elif norm.startswith("texts/") and norm.lower().endswith(".json"):
                                try:
                                    tdoc = json.loads(zf.read(member).decode("utf-8-sig"))
                                    if isinstance(tdoc, dict):
                                        for ov in tdoc.get("overrides") or []:
                                            if isinstance(ov, dict) and "text" in ov:
                                                orig_s = str(ov.get("original") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
                                                new_s = str(ov.get("text") if ov.get("text") is not None else "").replace("\r\n", "\n").replace("\r", "\n")
                                                if orig_s and new_s != orig_s:
                                                    runtime_text_exact[orig_s] = new_s
                                        for rl in tdoc.get("rules") or []:
                                            if isinstance(rl, dict) and str(rl.get("find") or "").strip():
                                                find_s = str(rl.get("find") or "")
                                                rep_s = str(rl.get("replace") if rl.get("replace") is not None else "")
                                                cs = bool(rl.get("caseSensitive", False))
                                                ww = bool(rl.get("wholeWord", False))
                                                rk = (find_s if cs else find_s.lower(), cs, ww)
                                                entry_obj = {
                                                    "find": find_s,
                                                    "replace": rep_s,
                                                    "caseSensitive": cs,
                                                    "wholeWord": ww,
                                                }
                                                if rk in seen_rule_keys:
                                                    runtime_text_rules[seen_rule_keys[rk]] = entry_obj
                                                else:
                                                    seen_rule_keys[rk] = len(runtime_text_rules)
                                                    runtime_text_rules.append(entry_obj)
                                except Exception:
                                    pass
                            elif norm.startswith("paks/") and tilde_mods is not None:
                                fname = _sanitize_filename_py(Path(norm).name, "")
                                if not fname or Path(fname).suffix.lower() not in (".pak", ".utoc", ".ucas"):
                                    continue
                                if fname.lower().startswith("wolfmedia_9_p."):
                                    raise ValueError(self._tr('Zastrzeżona nazwa WolfMedia_9_P', 'WolfMedia_9_P is a reserved name.'))
                                tilde_mods.mkdir(parents=True, exist_ok=True)
                                dst = tilde_mods / fname
                                with zf.open(member, "r") as sf, open(dst, "wb") as df:
                                    shutil.copyfileobj(sf, df)
                                if fname not in deployed_paks:
                                    deployed_paks.append(fname)
                                copied_name = fname
                            if copied_name and total_runtime_files > 0:
                                extracted_files += 1
                                now_m = time.monotonic()
                                if (
                                    extracted_files == 1
                                    or extracted_files == total_runtime_files
                                    or (now_m - last_copy_emit) >= 0.12
                                ):
                                    last_copy_emit = now_m
                                    pct_copy = 82 + int((extracted_files / max(1, total_runtime_files)) * 13)
                                    self._set_deploy_progress(
                                        True,
                                        pct_copy,
                                        "copy_runtime",
                                        self._tr('Kopiowanie plików do WolfRuntime ({} / {})...', 'Copying files to WolfRuntime ({} / {})...').format(extracted_files, total_runtime_files),
                                        copied_name,
                                        extracted_files,
                                        total_runtime_files,
                                    )
                except zipfile.BadZipFile:
                    return self._build_state_payload(
                        False,
                        self._tr('Uszkodzona paczka .wolfmod: „{}”. Usuń ją z biblioteki i wygeneruj ponownie.',
                            'Corrupt .wolfmod package “{}”. Remove it from the library and rebuild it.').format(pkg.name),
                    )

            self._set_deploy_progress(True, 97, "finalize", self._tr('Zapisywanie manifestu WolfRuntime i konfiguracji mods.txt...',
                'Saving the WolfRuntime manifest and mods.txt...'))
            active_manifest = {
                "gameMode": final_game_mode,
                "hideFlipbooks": final_hide_flipbooks,
                "activeMods": [m["id"] for m in active],
                "nativeMedia": media,
                "textures": [tx for tx in merged_textures if tx.get("file") in media["skipped"] or tx.get("file") in ("bar.png","game.png")],
                "audio": merged_audio,
                "movieIndex": movie_index,
            }
            (rt_dir / "active_manifest.json").write_text(json.dumps(active_manifest, indent=2), encoding="utf-8")
            write_lua_table_file(rt_dir / "active_manifest.lua", active_manifest, f"Generated by Wolf Mod Loader ({BUILD_SIG})")

            text_overrides_payload = {
                "exact": runtime_text_exact,
                "rules": runtime_text_rules,
            }
            (rt_dir / "text_overrides.json").write_text(
                json.dumps(text_overrides_payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            write_lua_table_file(
                rt_dir / "text_overrides.lua",
                text_overrides_payload,
                f"Generated by Wolf Mod Loader ({BUILD_SIG}) — Live UE4SS Text Overrides",
            )

            if tilde_mods is not None and deployed_paks:
                (tilde_mods / "wml_deploy_manifest.json").write_text(
                    json.dumps({"paks": deployed_paks, "deployedAt": datetime.now(timezone.utc).isoformat()}, indent=2),
                    encoding="utf-8",
                )

            # Ensure mods.txt enables WolfRuntime and disables crash-prone UE4SS modules
            if (w64 / "ue4ss" / "Mods").exists():
                self.fix_mods_txt(str(w64))

            now_iso = datetime.now(timezone.utc).isoformat()
            deploy_stamp = self._compute_desired_deploy_stamp(mods)
            deployed_names = []
            for m in active:
                man = m.get("manifest") or {}
                nm = str(man.get("name") or m.get("filename") or m["id"]).strip()
                vr = str(man.get("version") or "").strip()
                deployed_names.append(f"{nm} v{vr}" if vr else nm)
            self._atomic_write_json(
                rt_dir / "wml_deployed_state.json",
                {
                    "deployStamp": deploy_stamp,
                    "activeModIds": [m["id"] for m in active],
                    "activeModNames": deployed_names,
                    "activeCount": len(active),
                    "deployedAt": now_iso,
                },
            )
            self._state["lastDeployAt"] = now_iso
            self._save_config()
            ue4ss_warn = (
                ""
                if has_ue4ss_installed(w64)
                else self._tr(' UWAGA: brak bibliotek UE4SS (dwmapi.dll + UE4SS.dll) w Binaries\\Win64 — mody nie załadują się w grze!',
                    ' Warning: UE4SS libraries (dwmapi.dll and UE4SS.dll) are missing from Binaries\\Win64. Mods will not load in the game!')
            )
            text_parts: list[str] = []
            if media.get("texts", 0) > 0:
                text_parts.append(self._tr('PAK .locres: {} plików ({} wpisów)', 'PAK .locres: {} files ({} entries)').format(media.get('texts', 0), media.get('textOverrides', 0)))
            if runtime_text_exact or runtime_text_rules:
                text_parts.append(self._tr('UE4SS teksty na żywo: {} kwestii, {} reguł', 'Live UE4SS text: {} lines, {} rules').format(len(runtime_text_exact), len(runtime_text_rules)))
            text_summary = f", {', '.join(text_parts)}" if text_parts else ""
            if len(active) == 0:
                if len(mods) == 0:
                    empty_msg = self._tr(
                        f"Brak aktywnych modów (wdrożono 0 paczek) - Twoja Biblioteka jest pusta. Dodaj najpierw plik .wolfmod, zaznacz go i kliknij „Zastosuj mody”.{ue4ss_warn}",
                        f"No active mods (0 packages deployed) - your Library is empty. Add a .wolfmod file first, enable it, and click 'Deploy Mods'.{ue4ss_warn}"
                    )
                else:
                    empty_msg = self._tr(
                        f"Brak aktywnych modów (wdrożono 0 paczek) - zaznacz co najmniej jedną paczkę .wolfmod w Bibliotece, a następnie kliknij „Zastosuj mody”.{ue4ss_warn}",
                        f"No active mods selected (0 packages deployed) - check at least one .wolfmod package in Library, then click 'Deploy Mods'.{ue4ss_warn}"
                    )
                return self._build_state_payload(True, empty_msg)
            paks_summary = (
                self._tr(', ~mods: {}', ', ~mods: {}').format(len(deployed_paks))
                if deployed_paks
                else ""
            )
            return self._build_state_payload(
                True,
                self._tr('Wdrożono {} paczek ({} MP4, PAK: {} MP4{}{}, IoStore: {} tekstur, {} dźwięków, powtórzenia: {}).{}',
                    'Deployed {} packages ({} MP4, PAK: {} MP4{}{}, IoStore: {} textures, {} audio files, duplicates: {}).{}').format(len(active), movies_count, media.get('movies', 0), text_summary, paks_summary, media['textures'], media['audio'], media['duplicates'], ue4ss_warn) + (self._tr(' Poza IoStore: {} ({}).', ' Outside IoStore: {} ({}).').format(len(media['skipped']), ', '.join(media['skipped'][:3])) if media["skipped"] else ""),
            )
        except PermissionError:
            return self._build_state_payload(
                False,
                self._tr('Brak uprawnień do zapisu w folderze gry (zamknij grę przed wdrożeniem modów lub uruchom Loader z uprawnieniami zapisu).',
                    'Cannot write to the game folder. Close the game and check folder permissions.'),
            )
        except Exception as exc:
            return self._build_state_payload(False, self._tr('Błąd wdrażania paczek: {}', 'Package deployment failed: {}').format(exc))
        finally:
            self._set_deploy_progress(False, 100, "done", "")

    def restore_vanilla(self, game_dir: str = ""):
        with self._lock:
            return self._restore_locked(game_dir)

    def _restore_locked(self, game_dir):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return self._build_state_payload(False, self._tr('Wskaż folder gry, aby przywrócić oryginał (Vanilla).',
                'Select the game folder to restore the original game.'))
        self._set_deploy_progress(True, 20, "vanilla", self._tr('Usuwanie nakładki WolfMedia i wdrożonych plików modów...',
            'Removing the WolfMedia overlay and deployed mod files...'))
        try:
            self._sync_media(w64,[])
            self._set_deploy_progress(True, 65, "vanilla", self._tr('Czyszczenie plików WolfRuntime i przywracanie mods.txt...',
                'Cleaning up WolfRuntime and restoring mods.txt...'))
            self._clean_deployed_files(w64)
            rt_dir = w64 / "ue4ss" / "Mods" / "WolfRuntime"
            en_file = rt_dir / "enabled.txt"
            mt = rt_dir.parent / "mods.txt"
            if mt.is_file():
                mt.write_text(re.sub(r"(?im)^\s*WolfRuntime\s*:\s*1\b","WolfRuntime : 0",mt.read_text("utf-8")),encoding="utf-8")
            if en_file.exists():
                en_file.unlink(missing_ok=True)
            state_f = rt_dir / "wml_deployed_state.json"
            if state_f.exists():
                state_f.unlink(missing_ok=True)
            for mid, st in self._state.setdefault("modStates", {}).items():
                st["enabled"] = False
            self._save_config()
            return self._build_state_payload(
                True,
                self._tr('Przywrócono czystą grę (Vanilla). Usunięto pliki WolfRuntime oraz wdrożone ~mods — bazowe pliki gry pozostały nietknięte.',
                    'Restored vanilla mode. Removed deployed WolfRuntime and ~mods files. Base game files are unchanged.'),
            )
        except Exception as exc:
            return self._build_state_payload(False, self._tr('Błąd przywracania Vanilla: {}', 'Could not restore vanilla mode: {}').format(exc))
        finally:
            self._set_deploy_progress(False, 100, "done", "")

    def launch_game(self, game_dir: str = "", deploy_first: bool = True, runtime_main_lua: str = ""):
        w64 = resolve_win64_dir(game_dir or self._state.get("gameDir", ""))
        if not w64 or not w64.exists():
            return {"ok": False, "message": self._tr('Nie wskazano folderu gry. Ustaw go w zakładce Środowisko gry.',
                'Set the game folder in Game Environment first.')}

        state = None
        skipped_deploy = False
        auto_deployed = False
        if deploy_first:
            mods_now = self._scan_library_mods()
            d_status = self._compute_deploy_status(w64, mods_now)
            if d_status.get("status") in ("up_to_date", "vanilla_clean"):
                skipped_deploy = True
            else:
                state = self.deploy_active_mods(str(w64), runtime_main_lua)
                if not state.get("ok"):
                    return {"ok": False, "message": state.get("message", self._tr('Błąd wdrażania.', 'Deployment failed.')), "state": state}
                auto_deployed = True

        env_info, _ = self._inspect_game_env(str(w64))
        exe_str = env_info.get("executablePath")
        if not exe_str or not Path(exe_str).is_file():
            return {
                "ok": False,
                "message": self._tr('Nie znaleziono pliku uruchomieniowego (.exe) w folderze gry ani w {}.',
                    'Game executable not found in the game folder or {}.').format(w64),
                "state": state or self._build_state_payload(False, ""),
            }
        try:
            subprocess.Popen([exe_str], cwd=str(Path(exe_str).parent))
            if skipped_deploy:
                launch_msg = self._tr('Mody są już wdrożone i aktualne — uruchomiono grę od razu: {}',
                    'Mods are up to date. Launched the game directly: {}').format(Path(exe_str).name)
            elif auto_deployed:
                launch_msg = self._tr('Automatycznie wdrożono wybrane mody i uruchomiono grę: {}',
                    'Deployed the selected mods and launched the game: {}').format(Path(exe_str).name)
            else:
                launch_msg = self._tr('Uruchomiono bezpośrednio (bez wymogu Steama): {}',
                    'Launched directly without requiring Steam: {}').format(Path(exe_str).name)
            return {
                "ok": True,
                "message": launch_msg,
                "state": state or self._build_state_payload(True, ""),
            }
        except Exception as exc:
            return {"ok": False, "message": self._tr('Nie udało się uruchomić gry: {}', 'Could not launch the game: {}').format(exc)}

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


_MAIN_HWND: int | None = None
_WINFORMS_HOOKED = False


def _enable_process_dark_mode():
    if os.name != "nt":
        return
    try:
        uxtheme = ctypes.WinDLL("uxtheme.dll")
        fn_pref = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(135, uxtheme)
        fn_pref(1)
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
_DARK_BRUSH = None
_WINFORMS_STYLE_APPLIED = False
_ICON_APPLIED_HWNDS: set[int] = set()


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
    if not hwnd or hwnd in _ICON_APPLIED_HWNDS:
        return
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
        user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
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
        # Also bind the window class icons (GCLP_HICON = -14, GCLP_HICONSM = -34) so Windows taskbar & Alt+Tab stay consistent
        set_cls = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
        if set_cls:
            set_cls.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            set_cls.restype = ctypes.c_void_p
            if _ICON_BIG:
                set_cls(hwnd, -14, _ICON_BIG)
            if _ICON_SMALL:
                set_cls(hwnd, -34, _ICON_SMALL)
        _ICON_APPLIED_HWNDS.add(hwnd)
    except Exception:
        pass


def _sync_winforms_backcolor(window):
    global _WINFORMS_STYLE_APPLIED
    if _WINFORMS_STYLE_APPLIED:
        return
    try:
        native = getattr(window, "native", None)
        if native is None:
            return
        _WINFORMS_STYLE_APPLIED = True
        from System.Drawing import Color, Icon  # type: ignore

        dark_col = Color.FromArgb(18, 13, 10)
        icon_path = _find_icon_path()

        def _apply_native():
            native.BackColor = dark_col
            if icon_path and icon_path.is_file():
                try:
                    native.Icon = Icon(str(icon_path))
                    native.ShowIcon = True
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
    global _DARK_BRUSH
    if not hwnd:
        return
    dwmapi = ctypes.windll.dwmapi
    dwmapi.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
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
    user32.RedrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    user32.RedrawWindow.restype = ctypes.c_bool
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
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

    try:
        gdi32 = ctypes.windll.gdi32
        gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint]
        gdi32.CreateSolidBrush.restype = ctypes.c_void_p
        if not _DARK_BRUSH:
            _DARK_BRUSH = gdi32.CreateSolidBrush(0x000A0D12)
        if _DARK_BRUSH:
            set_cls = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
            if set_cls is not None:
                set_cls.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
                set_cls.restype = ctypes.c_void_p
                set_cls(hwnd, -10, _DARK_BRUSH)
    except Exception:
        pass

    use_dark = ctypes.c_int(1)
    for attr in (20, 19):
        dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(use_dark), ctypes.sizeof(use_dark))

    caption = ctypes.c_int(0x000A0D12)
    text = ctypes.c_int(0x00E6EFF6)
    border = ctypes.c_int(0x000A0D12)
    dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text), ctypes.sizeof(text))
    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))

    _apply_windows_icon(hwnd)
    if pulse_frame and user32.IsWindowVisible(hwnd):
        is_fg = int(user32.GetForegroundWindow() or 0) == hwnd
        if is_fg:
            user32.SendMessageW(hwnd, 0x0086, 0, 0)
            user32.SendMessageW(hwnd, 0x0086, 1, 0)
    user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0027)
    user32.RedrawWindow(hwnd, None, None, 0x0401)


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


_OFFICIAL_INTEGRITY_HASHES = {
    "WolfMedia.py": "a9df1d2eafcf3aa745a585c88297ccb3299f84df2ecd45cee0101c7e03e7b15e",
    "WolfRuntime_main.lua": "d9a561ab808053fa2fff0c242700a0c7734bdb70be65747ac68f8071c247cfbb",
    "ui_dist/index.html": "3eb40a7383cd626257aa02182c3e39c0fa63d2f465b59d3c7c2a146a379998ca",
    "ui_dist/assets/index-CTv5W0Qs.js": "526a013ffa204718144e78bc05a16d11b2088b999de5ef1b7e32d8a9ba7ce62d",
    "ui_dist/assets/index-yKhu_zo8.css": "de0491b6851f2e4394b1372180564fef93a7a116dfa3938b0b0b5066a39c6abf",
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
    for rel, expected in _OFFICIAL_INTEGRITY_HASHES.items():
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
            actual = _hash_normalized_file(found)
            if actual.lower() != expected.lower():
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
        "appName": "Wolf Mod Loader",
        "author": "Minekcio",
        "discord": "minekcio",
    }


def main():
    if os.name == "nt":
        _enable_process_dark_mode()
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WolfModLoader.App.1")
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
            _tr('Nie znaleziono interfejsu aplikacji pod ścieżką:\n{}\nUpewnij się, że folder Data\\ui_dist znajduje się obok WolfLoader.exe.',
                'Interface not found at:\n{}\nCheck that Data\\ui_dist is next to WolfLoader.exe.').format(ui_index),
        )
        sys.exit(1)

    api = WolfLoaderApi()
    window = webview.create_window(
        WINDOW_TITLE,
        url=str(ui_index),
        js_api=api,
        width=1280,
        height=820,
        min_size=(980, 640),
        background_color="#120D0A",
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

        def _post_show_sync():
            for delay in (0.06, 0.35):
                time.sleep(delay)
                apply_windows_dwm_theme(window, pulse_frame=True)

        threading.Thread(target=_post_show_sync, daemon=True).start()

    api.attach_window(window, reveal_cb=reveal_window)

    def on_started():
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
    if len(sys.argv) >= 3 and sys.argv[1] == "--wolfmedia-worker":
        import importlib.util
        _job = Path(sys.argv[2]).resolve()
        _wpy = Path(sys.argv[3]).resolve() if len(sys.argv) >= 4 else (get_data_dir() / "WolfMedia.py")
        _spec = importlib.util.spec_from_file_location("WolfMedia", str(_wpy))
        _mod = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        _mod.main(_job)
        sys.exit(0)
    main()

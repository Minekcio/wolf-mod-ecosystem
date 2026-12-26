"""Offline release checks. No game installation, WebView2, or external downloads needed."""
import ast
import base64
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / app) for app in ("Studio", "Loader")]
with patch.dict(sys.modules, {"webview": ModuleType("webview")}):
    import wolf_loader_core as loader
    import wolf_studio_core as studio
    with patch.dict(sys.modules, {"PIL": SimpleNamespace(Image=None)}):
        import WolfMedia as media


def archive(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        env = patch.dict(os.environ, LOCALAPPDATA=str(self.root))
        env.start()
        self.addCleanup(env.stop)
        self.api = loader.WolfLoaderApi.__new__(loader.WolfLoaderApi)
        self.studio = studio.DesktopApi.__new__(studio.DesktopApi)
        self.api.library_dir = self.root
        self.api._pkg_cache = {}
        self.api._build_state_payload = lambda ok, message: (ok, message)
        self.api._state = {}

    def test_shared_theme_roundtrip(self):
        self.api._window = self.studio._window = None
        with patch.object(loader, "_active_theme", "github"), patch.object(studio, "_active_theme", "github"):
            self.assertEqual(self.api.get_shared_theme(), "github")
            self.assertTrue(self.api.set_shared_theme("microsoft"))
            self.assertEqual(self.studio.get_shared_theme(), "microsoft")
            self.assertEqual(studio._colorref(0), 0xf5f5f5)
            self.assertTrue(self.studio.set_shared_theme("amber"))
            self.assertEqual(self.api.get_shared_theme(), "amber")
            self.assertFalse(self.api.set_shared_theme("invalid"))
            self.assertEqual(studio._read_theme(), "amber")
            self.assertTrue(self.studio.set_shared_theme("github"))
            self.assertEqual(self.api.get_shared_theme(), "github")
            self.assertEqual(loader._colorref(0), 0x090401)
            self.assertFalse(self.api._shared_config_file().exists())

    def test_language_switch(self):
        for lang, profile, folder, error, detail in [
            ("en", "Enter a profile name.", "Folder does not exist.", "Package deployment failed", "Lua pattern"),
            ("pl", "Podaj nazwę profilu.", "Folder nie istnieje.", "Błąd wdrażania paczek", "Wzorzec Lua"),
        ]:
            self.api._shared_config_file().write_text(json.dumps({"lang":lang}), "utf-8")
            self.assertEqual(self.api.save_profile("")[1], profile)
            self.assertEqual(self.studio.scan_image_gallery(str(self.root / "missing"))["message"], folder)
            self.assertIn(detail, loader._validate_lua_pattern_py('a"b'))
            self.api._set_deploy_progress = lambda *args: None
            with patch.object(loader, "resolve_win64_dir", return_value=self.root), \
                 patch.object(self.api, "_scan_library_mods", side_effect=OSError("disk")):
                self.assertIn(error, self.api._deploy_locked("game","")[1])
            with patch.object(media, "_language", lang):
                with self.assertRaisesRegex(Exception, "IoStore") as err:
                    media.make_header(b"", [])
                self.assertIn("Unknown" if lang == "en" else "Nieznana", str(err.exception))

    def test_templates(self):
        import string
        def fields(s):
            return [key for _, key, _, _ in string.Formatter().parse(s) if key is not None]
        for module in (loader, studio, media):
            tree = ast.parse(Path(module.__file__).read_text("utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("_tr"):
                    if all(isinstance(a, ast.Constant) for a in node.args):
                        pl, en = (a.value for a in node.args)
                        self.assertEqual(fields(pl), fields(en), node.lineno)

    def test_manifest(self):
        raw = {"version": 2, "author": {}, "movies": None, "textures": [None, "A.png", {"file": []}]}
        m = loader._normalize_manifest(raw, "test")
        self.assertEqual((m["name"],m["author"],m["version"],m["gameEdition"]), ("test","Unknown","2","unknown"))
        self.assertEqual(m["textures"], [{"file":"A.png"}])
        self.assertEqual(m["movies"], [])
        self.assertRaises(ValueError, loader._normalize_manifest, [], "test")

    def test_import_variants(self):
        mod = archive({"wolfmod.json": "{}", "textures/A.png": b"fixture"})
        wrapped = archive({"wrapper/wolfmod.json": "{}", "wrapper/textures/A.png": b"fixture"})
        outer = archive({"dir/mod.wolfmod": mod, "other.wolfmod": mod})
        for filename, data in [("root.zip",mod),("wrapped.zip",wrapped),("outer.zip",outer)]:
            ok, message = self.api.import_wolfmod_base64(filename,base64.b64encode(data))
            self.assertTrue(ok,message)
        for name in ("root", "wrapped", "mod", "other"):
            pkg = self.root / (name + ".wolfmod")
            self.assertEqual(self.api._read_package_metadata_cached(pkg)[0]["name"], name)
            with zipfile.ZipFile(pkg) as z:
                self.assertEqual(z.read("textures/A.png"), b"fixture")
        self.api._window = SimpleNamespace(create_file_dialog=lambda *a,**kw: [str(self.root / "pick.zip")])
        (self.root / "pick.zip").write_bytes(wrapped)
        with patch.object(loader, "_dialog_enum", return_value=0):
            self.assertTrue(self.api.pick_and_import_wolfmod()[0])

    def test_invalid_import_keeps_existing_package(self):
        target = self.root / "keep.wolfmod"
        target.write_bytes(b"previous")
        for data in [b"broken", archive({"wolfmod.json":"["}), archive({"wolfmod.json":"[]"}),
                     archive({"wolfmod.json":"{}", "../outside":b"x"}), archive({"a.txt":b"x"})]:
            self.assertFalse(self.api.import_wolfmod_base64("keep.zip",base64.b64encode(data))[0])
            self.assertEqual(target.read_bytes(),b"previous")

    def test_move_fallback(self):
        source = self.root / "from"
        dest = self.root / "to"
        source.write_bytes(b"new")
        dest.write_bytes(b"old")
        orig = Path.replace
        def cross(path, target):
            if path == source:
                raise OSError(errno.EXDEV, "different disk")
            return orig(path, target)
        with patch.object(Path, "replace", cross):
            with patch.object(loader.shutil, "copyfile", side_effect=OSError("full")):
                self.assertRaises(OSError, loader._move_replace, source, dest)
            self.assertEqual(dest.read_bytes(), b"old")
            self.assertEqual(source.read_bytes(), b"new")
            loader._move_replace(source, dest)
        self.assertEqual(dest.read_bytes(), b"new")
        self.assertFalse(source.exists())
        with patch.object(Path, "replace", side_effect=PermissionError("locked")):
            self.assertRaises(PermissionError, loader._move_replace, dest, source)

    def test_overlay_rollback_and_retry(self):
        self.api.data_dir = self.api.app_dir = self.root
        self.api._set_deploy_progress = lambda *args: None
        dest = self.root / "Paks/~mods"
        dest.mkdir(parents=True)
        (dest.parent / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc").write_bytes(b"test")
        mod = self.root / "test.wolfmod"
        mod.write_bytes(archive({"wolfmod.json":"{}", "textures/A.png":b"fixture"}))
        files = ["WolfMedia_9_P" + ext for ext in (".ucas", ".utoc", ".pak")]
        for name in files:
            (dest / name).write_bytes(b"old")
        (dest / "WolfMedia.json").write_text('{"signature":"old"}')
        active = [{"packagePath":str(mod)}]

        def worker(cmd, cwd, **kwargs):
            self.assertEqual(json.loads((cwd / "job.json").read_text())["lang"], "en")
            for name in files:
                (cwd / name).write_bytes(b"new")
            (cwd / "result.json").write_text('{"audio":0,"textures":1}')
            return SimpleNamespace(stdout=io.BytesIO(), wait=lambda:0, returncode=0)

        move = loader._move_replace
        def locked(src, dst):
            if dst == dest / files[1] and src.name == files[1]:
                raise PermissionError("locked")
            move(src, dst)

        with patch.object(loader, "resolve_game_content_dir", return_value=self.root), \
             patch.object(loader.subprocess, "Popen", side_effect=worker) as spawn:
            with patch.object(loader, "_move_replace", side_effect=locked):
                self.assertRaises(PermissionError, self.api._sync_media, self.root, active)
            self.assertTrue(all((dest / name).read_bytes() == b"old" for name in files))
            self.assertEqual(json.loads((dest / "WolfMedia.json").read_text())["signature"],"old")
            result = self.api._sync_media(self.root, active)
            self.assertEqual(result, self.api._sync_media(self.root, active))
            self.assertEqual(spawn.call_count, 2)
            self.assertTrue(all((dest / name).read_bytes() == b"new" for name in files))
            self.assertFalse(list(dest.glob(".wml-*")))

    def test_integrity_and_build_guards(self):
        for app in ("Loader", "Studio"):
            folder = ROOT / app
            for code in (folder / f"Wolf{app}.py", folder / f"wolf_{app.lower()}_core.py"):
                tree = ast.parse(code.read_text("utf-8"))
                hashes = next(ast.literal_eval(node.value) for node in tree.body
                              if isinstance(node, ast.Assign) and "INTEGRITY_HASHES" in ast.unparse(node.targets[0]))
                for entry, expected in hashes.items():
                    actual = hashlib.sha256((folder / entry).read_bytes().replace(b"\r\n",b"\n")).hexdigest()
                    self.assertEqual(actual, expected, entry)
        for bat in ROOT.glob("**/Zbuduj*.bat"):
            text = bat.read_text("utf-8").lower()
            self.assertNotIn("clean_repo_clutter", text)
            self.assertNotIn("taskkill", text)
            self.assertNotIn('del /f /q "%~f0"', text)

    def test_steam_libraries(self):
        folder = self.root / "Steam/steamapps"
        folder.mkdir(parents=True)
        custom = self.root / "Games with spaces"
        old = self.root / "legacy"
        (folder / "libraryfolders.vdf").write_text(
            '"libraryfolders" { "0" { "path" ' + json.dumps(str(custom)) + ' } "1" ' +
            json.dumps(str(old)) + ' }', "utf-8")
        with patch.dict(os.environ, {"ProgramFiles(x86)":str(self.root)}):
            for app in (loader, studio):
                roots = app._steam_common_dirs()
                self.assertIn(custom / "steamapps/common", roots)
                self.assertIn(old / "steamapps/common", roots)

    def test_oodle_pak_fallback(self):
        pak = self.root / "test.pak"
        pak.write_bytes(struct.pack("<QQQi",0,2,4,1) + bytes(20) +
                        struct.pack("<IQQBI",1,73,75,0,4) + b"xy")
        r = studio.UEPakReader(pak)
        r.version = 11
        r.compression_methods = ["None","Oodle"]
        entry = {"encrypted":False,"offset":0,"uncompressedSize":4}
        r._entry_map["test/image"] = entry
        with patch.object(studio, "_find_repak_exe", return_value="repak.exe"), \
             patch.object(studio.subprocess, "run") as run:
            run.return_value = SimpleNamespace(returncode=0,stdout=b"good",stderr=b"")
            self.assertEqual(r.read_entry_bytes("test/image"), b"good")
            self.assertEqual(run.call_args.args[0][1:], ["get",str(pak),"test/image"])
            run.return_value.stdout = b"bad"
            self.assertRaises(RuntimeError, r.read_entry_bytes,"test/image")
            entry["encrypted"] = True
            self.assertRaises(RuntimeError, r.read_entry_bytes,"test/image")
            self.assertEqual(run.call_count,2)


if __name__ == "__main__":
    unittest.main()

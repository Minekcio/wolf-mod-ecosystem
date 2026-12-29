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
            self.assertNotIn("taskkill", text)
            if "clean_extracted_sources" in text:
                self.assertIn('if exist "%root_dir%\\.git" exit /b 0', text)
                self.assertIn('if not exist "%root_dir%\\.git"', text)
            else:
                self.assertNotIn("clean_repo_clutter", text)
                self.assertNotIn('del /f /q "%~f0"', text)
        for app, exe, bat_name in (
            ("Studio", "WolfStudio.exe.config", "Zbuduj_EXE.bat"),
            ("Loader", "WolfLoader.exe.config", "Zbuduj_Loader_EXE.bat"),
        ):
            cfg = ROOT / app / exe
            self.assertTrue(cfg.is_file(), f"Missing {cfg}")
            self.assertIn('loadFromRemoteSources enabled="true"', cfg.read_text("utf-8"))
            self.assertIn(exe.lower(), (ROOT / app / bat_name).read_text("utf-8").lower())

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

    def test_auto_detect_prefers_full_across_drives_and_skips_empty_leftovers(self):
        lib_a = self.root / "SteamA/steamapps/common"
        lib_b = self.root / "SteamB/steamapps/common"
        # Empty leftover FULL folder + real Demo in Library A; real FULL in Library B
        (lib_a / "PUKEY GODDESS SHOT TRICK").mkdir(parents=True)
        demo_bin = lib_a / "PUKEY GODDESS SHOT TRICK Demo/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64"
        demo_bin.mkdir(parents=True)
        (demo_bin / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe").write_bytes(b"MZ")
        full_bin = lib_b / "PUKEY GODDESS SHOT TRICK/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64"
        full_bin.mkdir(parents=True)
        (full_bin / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe").write_bytes(b"MZ")
        for app in (loader, studio):
            with patch.object(app, "_steam_common_dirs", return_value=[lib_a, lib_b]):
                found = app.auto_detect_game_dir()
                self.assertEqual(Path(found).resolve(), full_bin.resolve())

    def test_zip_slip_rejected_on_import(self):
        for bad_name in ("../../evil.txt", "..\\..\\evil.txt", "C:/Windows/evil.txt"):
            payload = archive({
                "wolfmod.json": json.dumps({"id": "bad", "name": "Bad", "version": "1.0"}),
                bad_name: b"x",
            })
            ok, msg = self.api.import_wolfmod_base64("bad.wolfmod", base64.b64encode(payload).decode())
            self.assertFalse(ok, f"Expected rejection for {bad_name}, got: {msg}")

    def test_generic_third_party_zip_auto_converts_to_wolfmod(self):
        # 1. Standard NexusMods UE5 ~mods ZIP (.pak/.utoc/.ucas + screenshot.png + cover.png + README.txt)
        nexus_pak_zip = archive({
            "CoolOutfit_v1.2/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/~mods/CoolOutfit_P.pak": b"PAKDATA",
            "CoolOutfit_v1.2/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/~mods/CoolOutfit_P.utoc": b"UTOCDATA",
            "CoolOutfit_v1.2/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/~mods/CoolOutfit_P.ucas": b"UCASDATA",
            "CoolOutfit_v1.2/preview.png": b"\x89PNG\r\n\x1a\nPREVIEW",
            "CoolOutfit_v1.2/screenshot.png": b"\x89PNG\r\n\x1a\nSCREENSHOT",
            "CoolOutfit_v1.2/README.txt": b"Install in ~mods",
        })
        ok, msg = self.api.import_wolfmod_base64("CoolOutfit_v1.2.zip", base64.b64encode(nexus_pak_zip).decode())
        self.assertTrue(ok, msg)
        self.assertIn("auto-converted", msg.lower())
        out_pkg = self.root / "CoolOutfit_v1.2.wolfmod"
        self.assertTrue(out_pkg.is_file())
        with zipfile.ZipFile(out_pkg) as zf:
            names = set(zf.namelist())
            self.assertIn("wolfmod.json", names)
            self.assertIn("cover.png", names)
            self.assertIn("paks/CoolOutfit_P.pak", names)
            self.assertIn("paks/CoolOutfit_P.utoc", names)
            self.assertIn("paks/CoolOutfit_P.ucas", names)
            # Random screenshot.png beside PAKs must NOT pollute textures/
            self.assertFalse(any(n.startswith("textures/") for n in names))
            man = json.loads(zf.read("wolfmod.json").decode("utf-8"))
            self.assertEqual(man["version"], "1.2")
            self.assertEqual(sorted(man["paks"]), ["CoolOutfit_P.pak", "CoolOutfit_P.ucas", "CoolOutfit_P.utoc"])
            self.assertTrue(man["hasCover"])

        # 2. Loose assets ZIP (MP4 + 2D textures + audio + .locres)
        loose_zip = archive({
            "MyPack/Content/Bacchus/Movie/Fam/T_FAM_DRINK_A.mp4": b"MP4DATA",
            "MyPack/Textures/bar.png": b"\x89PNG",
            "MyPack/Textures/T_FAM_CHEERS_0001.png": b"\x89PNG",
            "MyPack/Audio/VO_Fam_01.wav": b"RIFF",
            "MyPack/Localization/Game/pl/Game.locres": b"LOCRES",
        })
        ok2, msg2 = self.api.import_wolfmod_base64("LoosePack.zip", base64.b64encode(loose_zip).decode())
        self.assertTrue(ok2, msg2)
        with zipfile.ZipFile(self.root / "LoosePack.wolfmod") as zf:
            man2 = json.loads(zf.read("wolfmod.json").decode("utf-8"))
            self.assertEqual(man2["movies"], ["Bacchus/Movie/Fam/T_FAM_DRINK_A.mp4"])
            self.assertEqual(len(man2["textures"]), 2)
            self.assertEqual(len(man2["audio"]), 1)
            self.assertEqual(len(man2["texts"]), 1)

        # 3. UE4SS installer ZIP must be rejected with clear guidance
        ue4ss_zip = archive({"UE4SS.dll": b"MZ", "dwmapi.dll": b"MZ"})
        ok3, msg3 = self.api.import_wolfmod_base64("UE4SS_v3.zip", base64.b64encode(ue4ss_zip).decode())
        self.assertFalse(ok3)
        self.assertIn("UE4SS", msg3)

        # 4. Reserved base game or WolfMedia_9_P archives must be rejected
        for reserved in ("WolfMedia_9_P.pak", "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"):
            bad_pak = archive({reserved: b"BAD"})
            ok4, _ = self.api.import_wolfmod_base64("bad_pak.zip", base64.b64encode(bad_pak).decode())
            self.assertFalse(ok4)

    def test_senkomod_direct_and_zip_wrapped_conversion(self):
        senko_manifest = {
            "format": "senko.workshop",
            "version": 2,
            "game": "PUKEY_GODDESS_SHOT_TRICK",
            "title": "Miku Teal | Workshop 1.5.1",
            "author": "TestAuthor",
            "character_name": "Miku",
            "items": [
                {"key": "ad51bfa540dbe95e00000001", "kind": "Image", "name": "T_FamMouth_STANDBY_A_TYPEA_01_A1.png"},
                {"key": "1d822d429dd60017d02f8a38", "kind": "Video", "name": "T_EVENT_010_090.mp4"},
                {"key": "99887766554433221100aabb", "kind": "Audio", "name": "VO_Fam_01.wav"},
            ],
        }
        senko_bytes = archive({
            "manifest.json": json.dumps(senko_manifest),
            "media/ad51bfa540dbe95e00000001.png": b"\x89PNG\r\n\x1a\nIMG",
            "media/1d822d429dd60017d02f8a38.mp4": b"MP4BYTES",
            "media/99887766554433221100aabb.wav": b"RIFFWAVE",
        })
        # 1. Direct .senkomod import
        ok, msg = self.api.import_wolfmod_base64("Miku-Teal-1.5.1.senkomod", base64.b64encode(senko_bytes).decode())
        self.assertTrue(ok, msg)
        self.assertIn("senkomod", msg.lower())
        pkg = self.root / "Miku-Teal-1.5.1.wolfmod"
        self.assertTrue(pkg.is_file())
        with zipfile.ZipFile(pkg) as zf:
            names = set(zf.namelist())
            self.assertIn("wolfmod.json", names)
            self.assertIn("textures/T_FamMouth_STANDBY_A_TYPEA_01_A1.png", names)
            self.assertIn("movies/T_EVENT_010_090.mp4", names)
            self.assertIn("audio/VO_Fam_01.wav", names)
            self.assertIn("texts/runtime_rules.json", names)
            man = json.loads(zf.read("wolfmod.json").decode("utf-8"))
            self.assertEqual(man["name"], "Miku Teal | Workshop 1.5.1")
            self.assertEqual(man["author"], "TestAuthor")
            self.assertEqual(man["movies"], ["T_EVENT_010_090.mp4"])
            self.assertEqual(man["textures"][0]["file"], "T_FamMouth_STANDBY_A_TYPEA_01_A1.png")
            self.assertEqual(man["textures"][0]["targetPattern"], "T_FamMouth_STANDBY_A_TYPEA_01_A1")
            rules_doc = json.loads(zf.read("texts/runtime_rules.json").decode("utf-8"))
            self.assertEqual(rules_doc["sourceType"], "runtime_rules")
            self.assertTrue(any(r["replace"] == "Miku" for r in rules_doc["rules"]))

        # 2. Outer NexusMods .zip wrapping 154/Miku-Teal-1.5.1.senkomod
        outer_zip = archive({
            "154/Miku-Wrapped-1.5.1.senkomod": senko_bytes,
            "Description.txt": b"readme",
        })
        ok2, msg2 = self.api.import_wolfmod_base64("Miku_Nexus.zip", base64.b64encode(outer_zip).decode())
        self.assertTrue(ok2, msg2)
        self.assertTrue((self.root / "Miku-Wrapped-1.5.1.wolfmod").is_file())


if __name__ == "__main__":
    unittest.main()

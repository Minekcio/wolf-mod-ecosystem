"""Check a generated fixture with Loader's real manifest reader, without starting the GUI."""
import sys
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Loader"))
sys.modules["webview"] = ModuleType("webview")
from wolf_loader_core import WolfLoaderApi

loader = WolfLoaderApi.__new__(WolfLoaderApi)
loader._pkg_cache = {}
metadata = loader._read_package_metadata_cached(Path(sys.argv[1]))
assert metadata is not None
manifest = metadata[0]
assert manifest["id"] == "icon"
assert manifest["textures"] == [{"file": "Icon.png", "targetPattern": "Icon"}]

if len(sys.argv) > 2:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Studio"))
    from wolf_studio_core import DesktopApi

    studio = DesktopApi.__new__(DesktopApi)
    studio.load_user_prefs = lambda: {}
    scan = studio.scan_ready_textures_for_package(sys.argv[2])
    assert scan["ok"]
    assert scan["items"][0]["targetPattern"] == manifest["textures"][0]["targetPattern"]
    assert scan["items"][0]["relPath"] == "UI/Icon.png"

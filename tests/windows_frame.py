"""Interactive Windows smoke test. Uses a temporary blank WebView2 window."""
import sys
import tempfile
import time
from pathlib import Path

import webview

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from window_frame import _frame_action, _prepare_frame


def wait_until(predicate):
    deadline = time.monotonic() + 5
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("Window did not reach expected state")
        time.sleep(0.05)


def exercise():
    try:
        wait_until(lambda: getattr(window, "_wolf_drag", False))
        form = window.native
        standard = form.ClientSize.Height
        assert _frame_action(window, "enable") == {"maximized": False}
        assert form.ClientSize.Height > standard
        original = (form.Width, form.Height)
        for _ in range(3):
            _frame_action(window, "toggle")
            wait_until(lambda: str(form.WindowState) == "Maximized")
            _frame_action(window, "toggle")
            wait_until(lambda: str(form.WindowState) == "Normal")
            time.sleep(0.15)
            assert (form.Width, form.Height) == original
        _frame_action(window, "disable")
        assert form.ClientSize.Height == standard
        passed.append(True)
    finally:
        window.destroy()


if __name__ == "__main__":
    passed = []
    with tempfile.TemporaryDirectory() as directory:
        page = Path(directory) / "index.html"
        page.write_text("<style>body{app-region:drag}</style>Window frame test")
        window = webview.create_window("Wolf frame test", url=str(page), width=800, height=560)
        _prepare_frame(window)
        webview.start(exercise, gui="edgechromium", http_server=True)
    if not passed:
        raise SystemExit("Frame check failed")
    print("PASS native frame")

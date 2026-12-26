# v1.0.1 release checks

Run these from the repository root. The Python tests use temporary folders and stub the GUI and media converter. They do not change your game or library.

    python -B -m unittest discover -s tests

For the UI smoke tests, make Playwright available to Node and install Edge, or set WOLF_BROWSER to an installed Chromium channel. The test serves the checked-in distribution in memory and blocks external requests.

    node tests/ui.cjs

The public tree contains compiled UI bundles only. The recovery boundary and defensive manifest handling are reproduced by running `python scripts/patch_ui.py` against the original v1.0.0 bundles. Run `python scripts/apply_themes.py` after that step to apply the theme mapping and inject the picker from `scripts/theme.js` and `scripts/theme.css`. Port the guards to the JSX source before rebuilding that frontend. The script rejects unknown bundle anchors. The integrity test checks both launchers and both core modules against normalized file hashes.

## Manual smoke checks

- Build from a fresh source ZIP and a Git checkout. Check that both application folders contain the executables, Data folders and tools. Check that Git metadata and source files remain.
- Import a package without author or gameEdition, a ZIP with a containing folder, and a ZIP of multiple packages. Select a mod, filter by author, and reopen the library.
- Select EN, then PL. Trigger a missing-folder message and run a deployment. Check the progress messages, including WolfMedia output, in both languages.
- With Loader on a different volume from the game, deploy once, deploy again to use the cache, then restore vanilla mode. Verify the original game archives are unchanged.
- With a Steam library on a custom drive, check game detection in both apps. Test a non-encrypted Oodle PAK with repak available and native decoding unavailable.
- With pywebview installed on Windows, run `python tests/windows_frame.py` to open a temporary window, verify native drag support, check repeated maximize/restore for size drift and exercise the caption fallback. The shared frame implementation lives in `scripts/window_frame.py`. Run `scripts/apply_themes.py` to copy it into both standalone cores before updating the integrity hashes.
- In each packaged app, compare the regular launch with `--native-titlebar`. Check Alt+Tab, taskbar restoration, Alt+F4, dragging a maximized window, right-click system menu, edge resizing, Win+Z and mixed-DPI displays. Check that the header controls remain clickable in both languages.

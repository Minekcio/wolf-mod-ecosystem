# v1.0.1 release checks

Run these from the repository root. The Python tests use temporary folders and stub the GUI and media converter. They do not change your game or library.

    python -B -m unittest discover -s tests

For the UI smoke tests, make Playwright available to Node and install Edge, or set WOLF_BROWSER to an installed Chromium channel. The test serves the checked-in distribution in memory and blocks external requests.

    node tests/ui.cjs

The public tree contains compiled UI bundles built directly from the React/TypeScript source (including `WolfErrorBoundary` and defensive manifest normalization). The integrity test checks both launchers and both core modules against normalized SHA-256 file hashes.

## Manual smoke checks

- Build from a fresh source ZIP and a Git checkout. Check that both application folders contain the executables, Data folders and tools. Check that Git metadata and source files remain intact in Git checkouts.
- Import a package without author or gameEdition, a ZIP with a containing folder, a ZIP of multiple `.wolfmod` packages, and a third-party mod ZIP (`.pak`/`.utoc`/`.ucas` or loose assets). Select a mod, filter by author, and reopen the library.
- Select EN, then PL. Trigger a missing-folder message and run a deployment. Check the progress messages, including WolfMedia output, in both languages.
- With Loader on a different volume from the game, deploy once, deploy again to use the cache, then restore vanilla mode. Verify the original game archives are unchanged.
- With a Steam library on a custom drive, check game detection in both apps. Test a non-encrypted Oodle PAK with repak available and native decoding unavailable.

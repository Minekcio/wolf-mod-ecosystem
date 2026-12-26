# Wolf Mod MCP

Use a local MCP client to search an existing Studio project, preview textures and build texture-only mods. This optional Node.js server uses stdio. It does not start a network listener or require changes to the Windows apps.

## Setup

Install Node.js 22 or later. In this directory run:

    npm ci --ignore-scripts

In Studio, extract 2D textures first. Point the server at the project containing the numbered folders. Optionally supply an existing Loader Data/Library directory to enable library tools. Example for Codex on Windows:

    codex mcp add wolf-mod -- node "C:\path\to\MCP\server.js" "C:\path\to\project" "C:\path\to\Wolf Mod Loader\Data\Library"

Restart the MCP client to pick up new tools. Other stdio clients can use the same command after the double dash. To remove the registration run 'codex mcp remove wolf-mod'. Only register a trusted checkout and use trusted project files.

## First mod

1. Ask the client to use search_assets with kind original and a few words from the filename or folder. Use preview_textures with up to 12 result IDs. Catalog matches are game paths only and cannot be previewed.
2. Save edited PNGs in 08_Gotowe_Tekstury_2D with the same subpath, name and dimensions as the original under 05_Referencje/Tekstury_2D.
3. Call refresh_index after adding files. Search again with kind ready. The in-memory index rebuilds on startup. Search returns 12 matches by default, up to 50 per page using limit and offset.
4. Use build_texture_mod with the ready IDs, display name, lowercase slug and optional numeric version like 1.0.0. Inspect the new slug-version.wolfmod in the project root and import it in Loader.
5. Alternatively, import_texture_mod with the same inputs and confirm set to true builds directly in the configured library. Loader normally enables newly discovered packages. Review load order before deploying in Loader. list_mods returns library filenames only.

Targets use the PNG stem. For reliable matching, use unique names containing only letters A-Z, digits and underscores. The server rejects duplicate targets, missing originals, size mismatches and existing output filenames. It accepts up to 32 PNGs per package, 16 megapixels and 64 MiB per PNG, and 128 MiB of PNG data per package. Output requires a filesystem supporting hard links, such as NTFS.

The server does not extract archives, edit images, deploy mods, launch the game or change Loader settings. A successful build does not guarantee an in-game match.

## Tests

Run npm test for a temporary project and library exercise using an MCP client over stdio. Set WOLF_TEST_PYTHON to a Python 3.10+ executable to also verify the fixture through the repository's Loader metadata reader. Set WOLF_TEST_PROJECT to an extracted project containing a catalog and original PNGs for an additional read-only search and preview test. No game files belong in this repository.

Wolf Mod Studio (WMS) — Character, 2D, Video, Audio & Dialogue Modding Suite
=============================================================================
Part of the Wolf Mod Ecosystem for Drunken Goddess Reflux (PUKEY GODDESS SHOT TRICK / UE 5.8.3).
To install and play your exported .wolfmod packages in-game, use Wolf Mod Loader (WML)!

[ENGLISH]
-----------------------------------------------------------------------------
1. Quick Start (Ready-to-Run .EXE Version):
   - Extract the archive to any folder (outside Program Files).
   - Run WolfStudio.exe (starts in English by default; switch EN / PL anytime using the top-bar toggle).
   - Select your game folder and click "Create / Link 01–10" to initialize your non-destructive workspace.

2. External Requirements & Copyright Compliance:
   - FFmpeg (required for MovieSwap video rebuilding, texture decoding, and AudioSwap comparison):
     Recommended (works on all Windows PCs): download ffmpeg-release-essentials.zip from
     https://www.gyan.dev/ffmpeg/builds/ and extract bin\ffmpeg.exe into Data\ffmpeg.exe
     (or next to WolfStudio.exe / WolfLoader.exe - one single copy is shared by both apps!).
     Restart WMS. (On Windows 11 with WinGet you can also run: winget install Gyan.FFmpeg).
   - Support / Bug Reports: Contact Minekcio on Discord (minekcio) and attach any error
     screenshot or log file for faster troubleshooting.
   - oo2core_9_win64.dll (Oodle): Not bundled with WMS for copyright compliance.
     WMS automatically detects oo2core_9_win64.dll from Steam games / FModel / shared cache,
     or automatically uses sibling retoc.exe when Wolf Mod Loader is installed alongside WMS.
   - Optional: vgmstream-cli.exe to decode BinkA / Wwise / CRI audio to WAV.

3. Non-Destructive Project Workspace (01–10 Ecosystem):
   "Create / Link 01–10" ONLY creates missing folders and NEVER deletes or overwrites your work:
   - 01_Oryginalne_MP4         — original game MP4 clips extracted from archives
   - 02_Unikalne_Do_Przerobki  — deduplicated PNG frames + frame_map.json (MovieSwap)
   - 03_Gotowe_Klatki          — your edited frames (mirrors 02_ subfolders)
   - 04_Gotowe_MP4             — rebuilt 24 FPS MP4 clips ready for .wolfmod
   - 05_Referencje/Tekstury_2D — original extracted 2D PNG textures (FamSwap 2D source)
   - 06_Audio_Z_Gry            — original dialogues, character voices, SFX, BGM & MP4 demux
   - 07_Gotowe_Audio           — your modded audio (e.g. Applio / RVC output) mirroring 06_
   - 08_Gotowe_Tekstury_2D     — your modded 2D PNG textures mirroring 05_
   - 09_Teksty_Z_Gry           — extracted dialogues (.uasset), localization (.locres) & live UE4SS captures
   - 10_Gotowe_Teksty          — only your edited text entries & live UE4SS word rules for .wolfmod

4. Key Studios Inside WMS:
   - FamSwap 2D (05_ vs 08_): Side-by-Side & interactive A/B Wipe Slider, Alpha/Dark/Green backdrops,
     and resolution mismatch alerts.
   - MovieSwap (01_ -> 04_): Frame deduplication, preview player, and 24 FPS MP4 rebuilder with audio.
   - AudioSwap (06_ vs 07_): Stacked A/B audio comparator (Solo Orig / Both / Solo Mod) with automatic
     "% Match Score" (speech timing + pitch intonation contour + duration: >=75% green, 55-74% amber, <55% red).
   - TextSwap (09_ -> 10_): Edit .uasset / .locres lines, add live UE4SS word-replacement rules, and
     import lines captured during gameplay (discovered_texts.txt).
   - Delta .wolfmod Export: Only your modified files are bundled — untouched assets stay 100% vanilla.

5. Building From Source (Only if you downloaded the Source/Builder package):
   - Requires Python 3.10+ (with "Add Python to PATH" enabled).
   - Run Zbuduj_Aplikacje.bat (or Studio\Zbuduj_EXE.bat) and choose PyInstaller or Nuitka.


[POLSKI]
-----------------------------------------------------------------------------
1. Szybki start (gotowa wersja .EXE):
   - Wypakuj archiwum do dowolnego folderu (poza Program Files).
   - Uruchom WolfStudio.exe (domyślnie startuje po angielsku — w każdej chwili możesz
     przełączyć język na Polski przyciskiem EN / PL w górnym pasku).
   - Wskaż folder gry i kliknij „Utwórz / Podłącz 01–10”, aby utworzyć bezpieczną strukturę projektu.

2. Zewnętrzne narzędzia i prawa autorskie:
   - FFmpeg (wymagany do MovieSwap, dekodowania tekstur i porównywarki AudioSwap):
     Najprościej (działa na każdym Windows): pobierz ffmpeg-release-essentials.zip z
     https://www.gyan.dev/ffmpeg/builds/, wypakuj bin\ffmpeg.exe do Data\ffmpeg.exe
     (albo obok WolfStudio.exe / WolfLoader.exe - 1 kopia działa jednocześnie w obu programach!)
     i zrestartuj WMS. (Na Windows 11 z WinGet możesz też użyć: winget install Gyan.FFmpeg).
   - Pomoc / zgłoszenia błędów: napisz do Minekcio na Discordzie (minekcio) i dołącz
     zrzut błędu lub plik z logami (logs/error).
   - oo2core_9_win64.dll (Oodle): Nie jest dołączany ze względów licencyjnych - WMS wykrywa go
     automatycznie (m.in. z innych gier Steam / FModel / pamięci podręcznej) lub automatycznie
     korzysta z retoc.exe z sąsiedniego Wolf Mod Loadera.
   - Opcjonalnie: vgmstream-cli.exe do dekodowania BinkA / Wwise / CRI na WAV.

3. Struktura projektu (ekosystem 01–10, bez nadpisywania plików):
   - 01_Oryginalne_MP4 / 02_Unikalne_Do_Przerobki / 03_Gotowe_Klatki / 04_Gotowe_MP4 (MovieSwap)
   - 05_Referencje/Tekstury_2D / 08_Gotowe_Tekstury_2D (FamSwap 2D — porównywarka A/B z suwakiem)
   - 06_Audio_Z_Gry / 07_Gotowe_Audio (AudioSwap — odtwarzacz A/B i % pokrycia intonacji/timingu)
   - 09_Teksty_Z_Gry / 10_Gotowe_Teksty (TextSwap — edycja .uasset/.locres + reguły UE4SS na żywo)
   - Do paczki .wolfmod trafiają WYŁĄCZNIE zmodyfikowane pliki; reszta gry pozostaje oryginalna (Vanilla).

4. Instalacja gotowych paczek w grze:
   - Wyeksportowane pliki .wolfmod zainstalujesz w grze za pomocą Wolf Mod Loader (WML).

5. Budowanie ze źródeł (tylko jeśli pobrałeś paczkę źródłową / instalator):
   - Wymaga Python 3.10+ (z opcją "Add Python to PATH").
   - Uruchom Zbuduj_Aplikacje.bat (lub Studio\Zbuduj_EXE.bat).

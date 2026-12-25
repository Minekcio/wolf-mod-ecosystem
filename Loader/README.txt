Wolf Mod Loader (WML) — .wolfmod Mod Manager & Non-Destructive Runtime Loader
=============================================================================
Part of the Wolf Mod Ecosystem for Drunken Goddess Reflux (PUKEY GODDESS SHOT TRICK).
Want to CREATE your own .wolfmod character/media/dialogue mods? Use Wolf Mod Studio (WMS)!

[ENGLISH]
-----------------------------------------------------------------------------
1. Quick Start (Ready-to-Run .EXE Version):
   - Extract the archive to any folder (do NOT extract inside the game folder or Program Files).
   - Run WolfLoader.exe (starts in English by default; you can switch EN / PL anytime using the top-bar toggle).
   - Select your game folder (PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64).

2. Installing UE4SS (Required for live 2D, MP4 & dialogue overrides):
   Step 1: Inside WML, click "1. Download UE4SS (GitHub)" — this opens the official
           https://github.com/UE4SS-RE/RE-UE4SS/releases page.
           Download the standard UE4SS_v3.x.zip under "experimental-latest"
           (IMPORTANT: Do NOT download the "zDEV" build!).
   Step 2: Back in WML, click "2. Install from Downloads" (or "Pick .zip manually").
           WML automatically extracts UE4SS into Binaries\Win64 and configures mods.txt (anti-crash).
   Step 3: If UE4SS was already installed manually, click "Fix mods.txt (1-click)" to ensure safe settings.

3. Installing & Managing .wolfmod Packages:
   - Drag and drop (or add) .wolfmod files into your WML library.
   - Enable desired mods, set load order or switch Mod Profiles, and click Deploy.
   - Base game files in Content\Paks\ are NEVER modified — click "Restore Vanilla" anytime
     for a 100% clean game state.
   - In-game UE4SS hotkeys:
       F8  — Toggle 2D & live text overrides on/off
       F9  — Reload textures and text rules
       F11 — Rescan MP4 movies and visible UI texts

4. External Requirements & Copyright Compliance:
   - FFmpeg (required ONLY if deploying .wolfmod packs that include custom voice/audio):
     Recommended (works on all Windows PCs): download ffmpeg-release-essentials.zip from
     https://www.gyan.dev/ffmpeg/builds/ and extract bin\ffmpeg.exe into Data\tools\ffmpeg.exe
     (or next to WolfLoader.exe / WolfStudio.exe - one single copy is shared by both apps!).
     Restart WML. (On Windows 11 with WinGet you can also run: winget install Gyan.FFmpeg).
   - Support / Bug Reports: Contact Minekcio on Discord (minekcio) and attach any error
     screenshot or log file for faster troubleshooting.
   - oo2core_9_win64.dll (Oodle): Not bundled with WML for copyright compliance.
     WML automatically detects it from your game / FModel folders, and retoc.exe can fetch it automatically.

5. Building From Source (Only if you downloaded the Source/Builder package):
   - Requires Python 3.10+ (with "Add Python to PATH" enabled).
   - Run Zbuduj_Aplikacje.bat (or Loader\Zbuduj_Loader_EXE.bat) and choose PyInstaller or Nuitka.


[POLSKI]
-----------------------------------------------------------------------------
1. Szybki start (gotowa wersja .EXE):
   - Wypakuj archiwum do dowolnego folderu (poza folderem gry i Program Files).
   - Uruchom WolfLoader.exe (domyślnie startuje po angielsku — w każdej chwili możesz
     przełączyć język na Polski przyciskiem EN / PL w górnym pasku).
   - Wskaż folder gry (PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64).

2. Instalacja UE4SS (wymagane dla podmian 2D, MP4 i dialogów na żywo):
   Krok 1: W WML kliknij „1. Pobierz UE4SS (GitHub)” — otworzy oficjalną stronę
           https://github.com/UE4SS-RE/RE-UE4SS/releases.
           Pobierz standardowy plik UE4SS_v3.x.zip z wydania „experimental-latest”
           (WAŻNE: NIE pobieraj wersji „zDEV”!).
   Krok 2: Wróć do WML i kliknij „2. Zainstaluj z Pobranych” (albo „Wybierz .zip ręcznie”).
           WML sam wypakuje UE4SS do Binaries\Win64 i skonfiguruje mods.txt (anti-crash).
   Krok 3: Jeśli miałeś już UE4SS, kliknij „Napraw mods.txt (1-click)”.

3. Instalacja i zarządzanie paczkami .wolfmod:
   - Dodaj paczki .wolfmod do biblioteki, zaznacz aktywne mody i kliknij Wdróż (Deploy).
   - 5 bazowych plików gry w Content\Paks\ NIGDY nie jest modyfikowanych — jednym kliknięciem
     wrócisz do czystej gry (Vanilla).
   - Skróty w grze (UE4SS): F8 (włącz/wyłącz podmiany), F9 (przeładuj), F11 (przeskanuj MP4/napisy).

4. Zewnętrzne narzędzia i prawa autorskie:
   - FFmpeg (wymagany TYLKO przy modach z własnym audio/głosem):
     Najprościej (działa na każdym Windows): pobierz ffmpeg-release-essentials.zip z
     https://www.gyan.dev/ffmpeg/builds/, wypakuj bin\ffmpeg.exe do Data\tools\ffmpeg.exe
     (albo obok WolfLoader.exe / WolfStudio.exe - 1 kopia działa jednocześnie w obu programach!)
     i zrestartuj WML. (Na Windows 11 z WinGet możesz też użyć: winget install Gyan.FFmpeg).
   - Pomoc / zgłoszenia błędów: napisz do Minekcio na Discordzie (minekcio) i dołącz
     zrzut błędu lub plik z logami (logs/error).
   - oo2core_9_win64.dll (Oodle): Nie jest dołączany ze względów licencyjnych — WML sam go
     wykrywa z folderów gry / FModel, a retoc.exe potrafi pobrać go automatycznie.

5. Budowanie ze źródeł (tylko jeśli pobrałeś paczkę źródłową / instalator):
   - Wymaga Python 3.10+ (z opcją "Add Python to PATH").
   - Uruchom Zbuduj_Aplikacje.bat (lub Loader\Zbuduj_Loader_EXE.bat).

@echo off
setlocal
cd /d "%~dp0"

set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"

set "TARGET_DIR=%~1"
if "%TARGET_DIR%"=="" set "TARGET_DIR=%SCRIPT_DIR%"
if "%TARGET_DIR:~-1%"=="\" set "TARGET_DIR=%TARGET_DIR:~0,-1%"

set "BUILD_MODE=%~2"
set "UI_LANG=%~3"
set "NO_PAUSE=%~4"

echo ========================================================================
echo   Wolf Mod Loader (WML) - Builder (WolfLoader.exe + Data\)
echo ========================================================================
echo.

if "%UI_LANG%"=="" (
    echo Choose language / Wybierz jezyk:
    echo   [1] English ^(default / domyslny^)
    echo   [2] Polski
    echo.
    set "LANG_CHOICE=1"
    set /p "LANG_CHOICE=Choice / Wybor [1]: "
)
if "%UI_LANG%"=="" (
    if "%LANG_CHOICE%"=="2" (
        set "UI_LANG=PL"
    ) else (
        set "UI_LANG=EN"
    )
)

if /I "%UI_LANG%"=="EN" goto LANG_EN
goto LANG_PL

:LANG_PL
set "MSG_TARGET=Folder docelowy"
set "MSG_MODE_TITLE=Wybierz tryb kompilacji:"
set "MSG_MODE_1=  [1] PyInstaller - szybki build ~25 s - czyste EXE + Data\"
set "MSG_MODE_2=  [2] Nuitka - natywny C/C++, ok. 2-4 min, najlepszy wynik VirusTotal"
set "MSG_MODE_PROMPT=Wybierz 1 lub 2 [domyslnie 1]: "
set "MSG_ERR_PY_SRC=BLAD: Brak aktualnego pliku WolfLoader.py w folderze Loader."
set "MSG_ERR_MEDIA_SRC=BLAD: Brak pliku WolfMedia.py w folderze Loader."
set "MSG_ERR_UNPACK=Rozpakuj paczke do nowego folderu i uruchom skrypt ponownie."
set "MSG_ERR_UIDIST=BLAD: Brak folderu ui_dist\index.html obok WolfLoader.py!"
set "MSG_BUILD_UI=Brak ui_dist\index.html - probuje automatycznie zbudowac interfejs przez npm..."
set "MSG_ERR_LOCK_EXE=BLAD: Nie mozna nadpisac WolfLoader.exe - program jest uruchomiony."
set "MSG_ERR_CLOSE_EXE=Zamknij WolfLoader.exe w Menedzerze Zadan i sprobuj ponownie."
set "MSG_ERR_LOCK_DATA=BLAD: Nie mozna usunac starego folderu Data - zablokowany plik."
set "MSG_ERR_NO_PY=Nie znaleziono Pythona! Zainstaluj Python 3.10+ z python.org i zaznacz Add Python to PATH."
set "MSG_VENV=Przygotowywanie czystego srodowiska budowania [.venv_wml]..."
set "MSG_NUITKA_PIP=[Nuitka] Instalacja pywebview i nuitka w czystym venv..."
set "MSG_NUITKA_PIP_ERR=Blad instalacji pakietow dla Nuitka. Sprawdz polaczenie z internetem lub wersje Pythona."
set "MSG_NUITKA_BUILD=[Nuitka] Kompilacja natywnego WolfLoader.exe - przy 1. uruchomieniu moze pobrac MinGW64..."
set "MSG_NUITKA_ERR=BLAD kompilacji Nuitka! Sprzatam pliki tymczasowe..."
set "MSG_NUITKA_RETRY=Mozesz sprobowac ponownie wybierajac tryb [1] PyInstaller."
set "MSG_ERR_NO_DIST=BLAD: Nie utworzono pliku wynikowego WolfLoader.exe."
set "MSG_ERR_COPY=BLAD: Nie udalo sie przeniesc gotowych plikow do folderu docelowego."
set "MSG_PI_PIP=[PyInstaller] Instalacja pywebview i pyinstaller w czystym venv..."
set "MSG_PI_PIP_ERR=Blad instalacji pakietow Python. Sprawdz polaczenie z internetem lub wersje Pythona."
set "MSG_PI_ERR=BLAD kompilacji PyInstaller! Sprzatam pliki tymczasowe..."
set "MSG_SUCCESS=SUKCES! Zbudowano czysty folder programu:"
set "MSG_CLEANING=Sprzatanie plikow zrodlowych budowania..."
set "MSG_BACKUP_NOTE=Zachowano Twoja biblioteke modow i profile w folderze .wml_user_backup\."
set "MSG_FAIL_CLEAN=Posprzatano niedokonczone pliki budowania."
goto AFTER_LANG

:LANG_EN
set "MSG_TARGET=Target folder"
set "MSG_MODE_TITLE=Choose build mode:"
set "MSG_MODE_1=  [1] PyInstaller - fast build ~25 s - clean EXE + Data\"
set "MSG_MODE_2=  [2] Nuitka - native C/C++, ~2-4 min, best VirusTotal score"
set "MSG_MODE_PROMPT=Choose 1 or 2 [default 1]: "
set "MSG_ERR_PY_SRC=ERROR: Missing up-to-date WolfLoader.py in the Loader folder."
set "MSG_ERR_MEDIA_SRC=ERROR: Missing WolfMedia.py in the Loader folder."
set "MSG_ERR_UNPACK=Extract the package into a fresh folder and run this script again."
set "MSG_ERR_UIDIST=ERROR: Missing ui_dist\index.html next to WolfLoader.py!"
set "MSG_BUILD_UI=Missing ui_dist\index.html - attempting automatic UI build via npm..."
set "MSG_ERR_LOCK_EXE=ERROR: Cannot overwrite WolfLoader.exe - the app is still running."
set "MSG_ERR_CLOSE_EXE=Close WolfLoader.exe in Task Manager and try again."
set "MSG_ERR_LOCK_DATA=ERROR: Cannot remove old Data folder - file is in use."
set "MSG_ERR_NO_PY=Python not found! Install Python 3.10+ from python.org and check Add Python to PATH."
set "MSG_VENV=Preparing clean build environment [.venv_wml]..."
set "MSG_NUITKA_PIP=[Nuitka] Installing pywebview and nuitka in clean venv..."
set "MSG_NUITKA_PIP_ERR=Failed to install Nuitka packages. Check your internet connection or Python version."
set "MSG_NUITKA_BUILD=[Nuitka] Compiling native WolfLoader.exe - may download MinGW64 on first run..."
set "MSG_NUITKA_ERR=Nuitka compilation ERROR! Cleaning up temporary files..."
set "MSG_NUITKA_RETRY=You can retry using mode [1] PyInstaller."
set "MSG_ERR_NO_DIST=ERROR: Output executable WolfLoader.exe was not created."
set "MSG_ERR_COPY=ERROR: Failed to move built files into the target folder."
set "MSG_PI_PIP=[PyInstaller] Installing pywebview and pyinstaller in clean venv..."
set "MSG_PI_PIP_ERR=Failed to install Python packages. Check your internet connection or Python version."
set "MSG_PI_ERR=PyInstaller compilation ERROR! Cleaning up temporary files..."
set "MSG_SUCCESS=SUCCESS! Built clean application folder:"
set "MSG_CLEANING=Cleaning up build source files..."
set "MSG_BACKUP_NOTE=Your mod library and profiles were kept in .wml_user_backup\."
set "MSG_FAIL_CLEAN=Cleaned up incomplete build files."
goto AFTER_LANG

:AFTER_LANG
echo %MSG_TARGET%: %TARGET_DIR%
echo.

if "%BUILD_MODE%"=="" (
    echo %MSG_MODE_TITLE%
    echo %MSG_MODE_1%
    echo %MSG_MODE_2%
    echo.
    set "BUILD_MODE=1"
    set /p "BUILD_MODE=%MSG_MODE_PROMPT%"
)
if "%BUILD_MODE%"=="" set "BUILD_MODE=1"
echo.

taskkill /F /IM WolfLoader.exe >nul 2>nul

if not exist "WolfLoader.py" (
    echo %MSG_ERR_PY_SRC%
    echo %MSG_ERR_UNPACK%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

findstr /C:"webview.create_window" "wolf_loader_core.py" >nul 2>nul
if errorlevel 1 (
    echo %MSG_ERR_PY_SRC%
    echo %MSG_ERR_UNPACK%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

if not exist "WolfMedia.py" (
    echo %MSG_ERR_MEDIA_SRC%
    echo %MSG_ERR_UNPACK%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

if not exist "ui_dist\index.html" (
    if exist "..\package.json" (
        where npm >nul 2>nul
        if not errorlevel 1 (
            echo %MSG_BUILD_UI%
            pushd ".."
            if not exist "node_modules" call npm install
            call npm run build
            popd
        )
    )
)

if not exist "ui_dist\index.html" (
    echo %MSG_ERR_UIDIST%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%" >nul 2>nul

set "BACKUP_DIR=%SCRIPT_DIR%\.wml_user_backup"
if exist "%BACKUP_DIR%" rmdir /S /Q "%BACKUP_DIR%" 2>nul

call :BACKUP_WML_USER_FILES "%TARGET_DIR%\Data"
call :BACKUP_WML_USER_FILES "%TARGET_DIR%\WolfLoader"
call :BACKUP_WML_USER_FILES "%TARGET_DIR%"
if /I not "%TARGET_DIR%"=="%SCRIPT_DIR%" (
    call :BACKUP_WML_USER_FILES "%SCRIPT_DIR%\Data"
    call :BACKUP_WML_USER_FILES "%SCRIPT_DIR%\WolfLoader"
)

if exist "%TARGET_DIR%\WolfLoader.exe" del /F /Q "%TARGET_DIR%\WolfLoader.exe" >nul 2>nul
if exist "%TARGET_DIR%\WolfLoader.exe" (
    echo %MSG_ERR_LOCK_EXE%
    echo %MSG_ERR_CLOSE_EXE%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

if exist "%TARGET_DIR%\Data" (
    rmdir /S /Q "%TARGET_DIR%\Data"
    if exist "%TARGET_DIR%\Data" (
        echo %MSG_ERR_LOCK_DATA%
        if not "%NO_PAUSE%"=="1" pause
        exit /b 1
    )
)
if exist "%TARGET_DIR%\_internal" rmdir /S /Q "%TARGET_DIR%\_internal" 2>nul
if exist "%TARGET_DIR%\WolfLoader" rmdir /S /Q "%TARGET_DIR%\WolfLoader" 2>nul
if exist "%TARGET_DIR%\CacheCovers" rmdir /S /Q "%TARGET_DIR%\CacheCovers" 2>nul
if exist "%TARGET_DIR%\Library" rmdir /S /Q "%TARGET_DIR%\Library" 2>nul
if exist "%TARGET_DIR%\wml_config.json" del /F /Q "%TARGET_DIR%\wml_config.json" >nul 2>nul
if exist "%SCRIPT_DIR%\WolfLoader" rmdir /S /Q "%SCRIPT_DIR%\WolfLoader" 2>nul

call :CLEANUP_TEMP

set "PY_CMD="
where py >nul 2>nul && set "PY_CMD=py"
if not defined PY_CMD (
    where python >nul 2>nul && set "PY_CMD=python"
)
if not defined PY_CMD (
    echo %MSG_ERR_NO_PY%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

echo %MSG_VENV%
%PY_CMD% -m venv .venv_wml
set "BUILD_PY=%PY_CMD%"
if exist ".venv_wml\Scripts\python.exe" (
    set "BUILD_PY=.venv_wml\Scripts\python.exe"
)

if "%BUILD_MODE%"=="2" goto BUILD_NUITKA
goto BUILD_PYINSTALLER

:BUILD_NUITKA
echo.
echo %MSG_NUITKA_PIP%
"%BUILD_PY%" -m pip install --upgrade pip pywebview pillow nuitka ordered-set
if errorlevel 1 (
    echo %MSG_NUITKA_PIP_ERR%
    goto BUILD_FAIL
)

set "NUITKA_ICON="
if exist "wolf_icon.ico" (
    set "NUITKA_ICON=--windows-icon-from-ico=wolf_icon.ico --include-data-file=wolf_icon.ico=Data/wolf_icon.ico"
)

set "NUITKA_CC="
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if exist "%VSWHERE%" (
    for /f "usebackq delims=" %%V in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2^>nul`) do (
        if not "%%V"=="" set "NUITKA_CC=--msvc=latest"
    )
)
if "%NUITKA_CC%"=="" (
    where cl.exe >nul 2>nul && set "NUITKA_CC=--msvc=latest"
)
if not "%NUITKA_CC%"=="" (
    echo [Nuitka] Wykryto MSVC ^(Visual Studio Build Tools^) - uzywam --msvc=latest ^(optymalny wynik VirusTotal^).
) else (
    echo [Nuitka] Brak MSVC ^(Visual Studio Build Tools^) - uzywam MinGW64. Dla najlepszego wyniku VirusTotal mozesz doinstalowac Visual Studio Build Tools ^(C++^).
)

set "NUITKA_SLIM=--nofollow-import-to=pydoc --nofollow-import-to=doctest --nofollow-import-to=pdb --nofollow-import-to=test --nofollow-import-to=xmlrpc --nofollow-import-to=ftplib --nofollow-import-to=smtplib --nofollow-import-to=imaplib --nofollow-import-to=poplib --nofollow-import-to=telnetlib"

echo.
echo %MSG_NUITKA_BUILD%
"%BUILD_PY%" -m nuitka --standalone %NUITKA_CC% --windows-console-mode=disable --assume-yes-for-downloads %NUITKA_SLIM% --include-data-dir=ui_dist=Data/ui_dist --include-data-file=wolf_loader_core.py=Data/wolf_loader_core.py --include-data-file=WolfMedia.py=Data/WolfMedia.py %NUITKA_ICON% --company-name="Minekcio" --product-name="Wolf Mod Loader" --file-description="Wolf Mod Loader - Mod Manager & Game Launcher" --copyright="Copyright 2026 Minekcio" --file-version=1.0.0.0 --product-version=1.0.0.0 --output-filename=WolfLoader.exe WolfLoader.py
if errorlevel 1 (
    echo %MSG_NUITKA_ERR%
    echo %MSG_NUITKA_RETRY%
    goto BUILD_FAIL
)

if not exist "WolfLoader.dist\WolfLoader.exe" (
    echo %MSG_ERR_NO_DIST%
    goto BUILD_FAIL
)

rem Ensure python3.dll (abi3 forwarder required by _etcpak_none.pyd / ispc_texcomp) is present beside WolfLoader.exe
if not exist "WolfLoader.dist\python3.dll" (
    "%BUILD_PY%" -c "import sys, shutil, pathlib; src = pathlib.Path(sys.base_prefix) / 'python3.dll'; dst = pathlib.Path('WolfLoader.dist/python3.dll'); src.is_file() and shutil.copy2(src, dst)" >nul 2>nul
)

if not exist "WolfLoader.dist\WebView2Loader.dll" (
    if exist "WolfLoader.dist\webview\lib\x64\WebView2Loader.dll" (
        copy /Y "WolfLoader.dist\webview\lib\x64\WebView2Loader.dll" "WolfLoader.dist\WebView2Loader.dll" >nul
    )
)
if not exist "WolfLoader.dist\WebView2Loader.dll" (
    if exist "WolfLoader.dist\webview\lib\runtimes\win-x64\native\WebView2Loader.dll" (
        copy /Y "WolfLoader.dist\webview\lib\runtimes\win-x64\native\WebView2Loader.dll" "WolfLoader.dist\WebView2Loader.dll" >nul
    )
)
if not exist "WolfLoader.dist\WebView2Loader.dll" (
    if exist ".venv_wml\Lib\site-packages\webview\lib\x64\WebView2Loader.dll" (
        copy /Y ".venv_wml\Lib\site-packages\webview\lib\x64\WebView2Loader.dll" "WolfLoader.dist\WebView2Loader.dll" >nul
    )
)

xcopy /E /I /Y /Q "WolfLoader.dist\*" "%TARGET_DIR%\" >nul
if not exist "%TARGET_DIR%\Data" mkdir "%TARGET_DIR%\Data" >nul 2>nul
if not exist "%TARGET_DIR%\WolfLoader.exe" (
    echo %MSG_ERR_COPY%
    goto BUILD_FAIL
)

call :CLEANUP_TEMP
goto BUILD_DONE

:BUILD_PYINSTALLER
echo.
echo %MSG_PI_PIP%
"%BUILD_PY%" -m pip install --upgrade pip pywebview pillow pyinstaller
if errorlevel 1 (
    echo %MSG_PI_PIP_ERR%
    goto BUILD_FAIL
)

set "EXTRA_ARGS="
if exist "wolf_icon.ico" (
    set "EXTRA_ARGS=%EXTRA_ARGS% --icon wolf_icon.ico --add-data wolf_icon.ico;."
)
if exist "version_info.txt" (
    set "EXTRA_ARGS=%EXTRA_ARGS% --version-file version_info.txt"
)

"%BUILD_PY%" -m PyInstaller --onedir --contents-directory Data --noconsole --noupx --clean --name WolfLoader %EXTRA_ARGS% --add-data "ui_dist;ui_dist" --add-data "wolf_loader_core.py;." --add-data "WolfMedia.py;." --collect-all webview WolfLoader.py
if errorlevel 1 (
    echo %MSG_PI_ERR%
    goto BUILD_FAIL
)

if not exist "dist\WolfLoader\WolfLoader.exe" (
    echo %MSG_ERR_NO_DIST%
    goto BUILD_FAIL
)

move /Y "dist\WolfLoader\WolfLoader.exe" "%TARGET_DIR%\WolfLoader.exe" >nul
if exist "dist\WolfLoader\Data" (
    move /Y "dist\WolfLoader\Data" "%TARGET_DIR%\Data" >nul
)
if not exist "%TARGET_DIR%\Data" (
    if exist "dist\WolfLoader\Data" (
        xcopy /E /I /Y /Q "dist\WolfLoader\Data\*" "%TARGET_DIR%\Data\" >nul
    )
)
if not exist "%TARGET_DIR%\WolfLoader.exe" (
    echo %MSG_ERR_COPY%
    goto BUILD_FAIL
)

call :CLEANUP_TEMP
goto BUILD_DONE

:BUILD_DONE
if not exist "%TARGET_DIR%\Data" mkdir "%TARGET_DIR%\Data" >nul 2>nul
if exist "README.txt" (
    copy /Y "README.txt" "%TARGET_DIR%\Data\README.txt" >nul 2>nul
)
if exist "WolfRuntime_main.lua" (
    copy /Y "WolfRuntime_main.lua" "%TARGET_DIR%\Data\WolfRuntime_main.lua" >nul 2>nul
)
if exist "tools" (
    if not exist "%TARGET_DIR%\Data\tools" mkdir "%TARGET_DIR%\Data\tools" >nul 2>nul
    xcopy /E /I /Y /Q "tools\*" "%TARGET_DIR%\Data\tools\" >nul 2>nul
)

if exist "%BACKUP_DIR%\Library" (
    if not exist "%TARGET_DIR%\Data\Library" mkdir "%TARGET_DIR%\Data\Library" >nul 2>nul
    xcopy /E /I /Y /Q "%BACKUP_DIR%\Library\*" "%TARGET_DIR%\Data\Library\" >nul 2>nul
)
if exist "%BACKUP_DIR%\wml_config.json" (
    copy /Y "%BACKUP_DIR%\wml_config.json" "%TARGET_DIR%\Data\wml_config.json" >nul 2>nul
)
if exist "%BACKUP_DIR%" rmdir /S /Q "%BACKUP_DIR%" 2>nul

echo.
echo ========================================================================
echo %MSG_SUCCESS%
echo   %TARGET_DIR%\WolfLoader.exe
echo   %TARGET_DIR%\Data\
echo ========================================================================

if "%NO_PAUSE%"=="1" exit /b 0

echo %MSG_CLEANING%
if exist "%SCRIPT_DIR%\WolfLoader.py" del /F /Q "%SCRIPT_DIR%\WolfLoader.py" >nul 2>nul
if exist "%TARGET_DIR%\Data\wolf_loader_core.py" (
    if exist "%SCRIPT_DIR%\wolf_loader_core.py" del /F /Q "%SCRIPT_DIR%\wolf_loader_core.py" >nul 2>nul
)
if exist "%TARGET_DIR%\Data\WolfMedia.py" (
    if exist "%SCRIPT_DIR%\WolfMedia.py" del /F /Q "%SCRIPT_DIR%\WolfMedia.py" >nul 2>nul
)
if exist "%TARGET_DIR%\Data\ui_dist\index.html" (
    if exist "%SCRIPT_DIR%\ui_dist" rmdir /S /Q "%SCRIPT_DIR%\ui_dist" 2>nul
)
if exist "%SCRIPT_DIR%\version_info.txt" del /F /Q "%SCRIPT_DIR%\version_info.txt" >nul 2>nul
if exist "%SCRIPT_DIR%\wolf_icon.ico" del /F /Q "%SCRIPT_DIR%\wolf_icon.ico" >nul 2>nul
if exist "%SCRIPT_DIR%\README.txt" del /F /Q "%SCRIPT_DIR%\README.txt" >nul 2>nul
if exist "%TARGET_DIR%\Data\WolfRuntime_main.lua" (
    if exist "%SCRIPT_DIR%\WolfRuntime_main.lua" del /F /Q "%SCRIPT_DIR%\WolfRuntime_main.lua" >nul 2>nul
)
if exist "%TARGET_DIR%\Data\tools\retoc.exe" (
    if exist "%SCRIPT_DIR%\tools" rmdir /S /Q "%SCRIPT_DIR%\tools" 2>nul
)
start "" "%TARGET_DIR%\WolfLoader.exe"
start "" /b cmd /c "ping -n 3 127.0.0.1 >nul & del /f /q "%~f0" >nul 2>nul"
exit /b 0

:BUILD_FAIL
call :CLEANUP_TEMP
if exist "%BACKUP_DIR%" (
    echo %MSG_BACKUP_NOTE%
)
echo.
echo %MSG_FAIL_CLEAN%
if not "%NO_PAUSE%"=="1" pause
exit /b 1

:BACKUP_WML_USER_FILES
set "SRC_B=%~1"
if not exist "%SRC_B%" exit /b 0
if exist "%SRC_B%\Library" (
    if not exist "%BACKUP_DIR%\Library" mkdir "%BACKUP_DIR%\Library" >nul 2>nul
    xcopy /E /I /Y /Q "%SRC_B%\Library\*" "%BACKUP_DIR%\Library\" >nul 2>nul
)
if exist "%SRC_B%\wml_config.json" (
    if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%" >nul 2>nul
    if not exist "%BACKUP_DIR%\wml_config.json" copy /Y "%SRC_B%\wml_config.json" "%BACKUP_DIR%\wml_config.json" >nul 2>nul
)
exit /b 0

:CLEANUP_TEMP
if exist "WolfLoader.build" rmdir /S /Q "WolfLoader.build" 2>nul
if exist "WolfLoader.dist" rmdir /S /Q "WolfLoader.dist" 2>nul
if exist "WolfLoader.onefile-build" rmdir /S /Q "WolfLoader.onefile-build" 2>nul
if exist "build" rmdir /S /Q "build" 2>nul
if exist "dist" rmdir /S /Q "dist" 2>nul
if exist ".venv_wml" rmdir /S /Q ".venv_wml" 2>nul
if exist "WolfLoader.spec" del /F /Q "WolfLoader.spec" 2>nul
if exist "nuitka-crash-report.xml" del /F /Q "nuitka-crash-report.xml" 2>nul
exit /b 0

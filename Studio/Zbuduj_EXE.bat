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
echo   Wolf Mod Studio (WMS) - Builder (WolfStudio.exe + Data\)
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
set "MSG_ERR_PY_SRC=BLAD: Brak aktualnego pliku WolfStudio.py w folderze Studio."
set "MSG_ERR_CORE_SRC=BLAD: Brak aktualnego pliku wolf_studio_core.py w folderze Studio."
set "MSG_ERR_UNPACK=Rozpakuj paczke do nowego folderu i uruchom skrypt ponownie."
set "MSG_ERR_UIDIST=BLAD: Brak folderu ui_dist\index.html obok WolfStudio.py!"
set "MSG_BUILD_UI=Brak ui_dist\index.html - probuje automatycznie zbudowac interfejs przez npm..."
set "MSG_ERR_LOCK_EXE=BLAD: Nie mozna nadpisac WolfStudio.exe - program jest uruchomiony."
set "MSG_ERR_CLOSE_EXE=Zamknij WolfStudio.exe w Menedzerze Zadan i sprobuj ponownie."
set "MSG_ERR_LOCK_DATA=BLAD: Nie mozna usunac starego folderu Data - zablokowany plik."
set "MSG_ERR_NO_PY=Nie znaleziono Pythona! Zainstaluj Python 3.10+ z python.org i zaznacz Add Python to PATH."
set "MSG_VENV=Przygotowywanie czystego srodowiska budowania [.venv_wms]..."
set "MSG_NUITKA_PIP=[Nuitka] Instalacja pywebview i nuitka w czystym venv..."
set "MSG_NUITKA_PIP_ERR=Blad instalacji pakietow dla Nuitka. Sprawdz polaczenie z internetem lub wersje Pythona."
set "MSG_NUITKA_BUILD=[Nuitka] Kompilacja natywnego WolfStudio.exe - przy 1. uruchomieniu moze pobrac MinGW64..."
set "MSG_NUITKA_ERR=BLAD kompilacji Nuitka! Sprzatam pliki tymczasowe..."
set "MSG_NUITKA_RETRY=Mozesz sprobowac ponownie wybierajac tryb [1] PyInstaller."
set "MSG_ERR_NO_DIST=BLAD: Nie utworzono pliku wynikowego WolfStudio.exe."
set "MSG_ERR_COPY=BLAD: Nie udalo sie przeniesc gotowych plikow do folderu docelowego."
set "MSG_PI_PIP=[PyInstaller] Instalacja pywebview i pyinstaller w czystym venv..."
set "MSG_PI_PIP_ERR=Blad instalacji pakietow Python. Sprawdz polaczenie z internetem lub wersje Pythona."
set "MSG_PI_ERR=BLAD kompilacji PyInstaller! Sprzatam pliki tymczasowe..."
set "MSG_SUCCESS=SUKCES! Zbudowano czysty folder programu:"
set "MSG_CLEANING=Sprzatanie plikow zrodlowych budowania..."
set "MSG_BACKUP_NOTE=Zachowano Twoje poprzednie pliki - ffmpeg.exe / AudioOutput w folderze .wms_user_backup\."
set "MSG_FAIL_CLEAN=Posprzatano niedokonczone pliki budowania."
goto AFTER_LANG

:LANG_EN
set "MSG_TARGET=Target folder"
set "MSG_MODE_TITLE=Choose build mode:"
set "MSG_MODE_1=  [1] PyInstaller - fast build ~25 s - clean EXE + Data\"
set "MSG_MODE_2=  [2] Nuitka - native C/C++, ~2-4 min, best VirusTotal score"
set "MSG_MODE_PROMPT=Choose 1 or 2 [default 1]: "
set "MSG_ERR_PY_SRC=ERROR: Missing up-to-date WolfStudio.py in the Studio folder."
set "MSG_ERR_CORE_SRC=ERROR: Missing up-to-date wolf_studio_core.py in the Studio folder."
set "MSG_ERR_UNPACK=Extract the package into a fresh folder and run this script again."
set "MSG_ERR_UIDIST=ERROR: Missing ui_dist\index.html next to WolfStudio.py!"
set "MSG_BUILD_UI=Missing ui_dist\index.html - attempting automatic UI build via npm..."
set "MSG_ERR_LOCK_EXE=ERROR: Cannot overwrite WolfStudio.exe - the app is still running."
set "MSG_ERR_CLOSE_EXE=Close WolfStudio.exe in Task Manager and try again."
set "MSG_ERR_LOCK_DATA=ERROR: Cannot remove old Data folder - file is in use."
set "MSG_ERR_NO_PY=Python not found! Install Python 3.10+ from python.org and check Add Python to PATH."
set "MSG_VENV=Preparing clean build environment [.venv_wms]..."
set "MSG_NUITKA_PIP=[Nuitka] Installing pywebview and nuitka in clean venv..."
set "MSG_NUITKA_PIP_ERR=Failed to install Nuitka packages. Check your internet connection or Python version."
set "MSG_NUITKA_BUILD=[Nuitka] Compiling native WolfStudio.exe - may download MinGW64 on first run..."
set "MSG_NUITKA_ERR=Nuitka compilation ERROR! Cleaning up temporary files..."
set "MSG_NUITKA_RETRY=You can retry using mode [1] PyInstaller."
set "MSG_ERR_NO_DIST=ERROR: Output executable WolfStudio.exe was not created."
set "MSG_ERR_COPY=ERROR: Failed to move built files into the target folder."
set "MSG_PI_PIP=[PyInstaller] Installing pywebview and pyinstaller in clean venv..."
set "MSG_PI_PIP_ERR=Failed to install Python packages. Check your internet connection or Python version."
set "MSG_PI_ERR=PyInstaller compilation ERROR! Cleaning up temporary files..."
set "MSG_SUCCESS=SUCCESS! Built clean application folder:"
set "MSG_CLEANING=Cleaning up build source files..."
set "MSG_BACKUP_NOTE=Your previous user files - ffmpeg.exe / AudioOutput were kept in .wms_user_backup\."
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

taskkill /F /IM WolfStudio.exe >nul 2>nul

if not exist "WolfStudio.py" (
    echo %MSG_ERR_PY_SRC%
    echo %MSG_ERR_UNPACK%
    if not "%NO_PAUSE%"=="1" pause
    exit /b 1
)

findstr /C:"webview.create_window" "wolf_studio_core.py" >nul 2>nul
if errorlevel 1 (
    echo %MSG_ERR_CORE_SRC%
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

set "BACKUP_DIR=%SCRIPT_DIR%\.wms_user_backup"
if exist "%BACKUP_DIR%" rmdir /S /Q "%BACKUP_DIR%" 2>nul

call :BACKUP_WMS_USER_FILES "%TARGET_DIR%\Data"
call :BACKUP_WMS_USER_FILES "%TARGET_DIR%"
call :BACKUP_WMS_USER_FILES "%TARGET_DIR%\WolfStudio"
if /I not "%TARGET_DIR%"=="%SCRIPT_DIR%" (
    call :BACKUP_WMS_USER_FILES "%SCRIPT_DIR%\WolfStudio"
    call :BACKUP_WMS_USER_FILES "%SCRIPT_DIR%\Data"
)

if exist "%TARGET_DIR%\WolfStudio.exe" del /F /Q "%TARGET_DIR%\WolfStudio.exe" >nul 2>nul
if exist "%TARGET_DIR%\WolfStudio.exe" (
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
if exist "%TARGET_DIR%\WolfStudio" rmdir /S /Q "%TARGET_DIR%\WolfStudio" 2>nul
if exist "%SCRIPT_DIR%\WolfStudio" rmdir /S /Q "%SCRIPT_DIR%\WolfStudio" 2>nul

for %%F in ("%TARGET_DIR%\ff*.exe") do (
    if exist "%%~fF" del /F /Q "%%~fF" >nul 2>nul
)
for /D %%D in ("%TARGET_DIR%\*ffmpeg*") do (
    if exist "%%~fD" rmdir /S /Q "%%~fD" 2>nul
)
if exist "%TARGET_DIR%\AudioOutput" rmdir /S /Q "%TARGET_DIR%\AudioOutput" 2>nul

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
%PY_CMD% -m venv .venv_wms
set "BUILD_PY=%PY_CMD%"
if exist ".venv_wms\Scripts\python.exe" (
    set "BUILD_PY=.venv_wms\Scripts\python.exe"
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
"%BUILD_PY%" -m nuitka --standalone %NUITKA_CC% --windows-console-mode=disable --assume-yes-for-downloads %NUITKA_SLIM% --include-data-dir=ui_dist=Data/ui_dist --include-data-file=wolf_studio_core.py=Data/wolf_studio_core.py %NUITKA_ICON% --company-name="Minekcio" --product-name="Wolf Mod Studio" --file-description="Wolf Mod Studio - Character Mod Workshop" --copyright="Copyright 2026 Minekcio" --file-version=1.0.0.0 --product-version=1.0.0.0 --output-filename=WolfStudio.exe WolfStudio.py
if errorlevel 1 (
    echo %MSG_NUITKA_ERR%
    echo %MSG_NUITKA_RETRY%
    goto BUILD_FAIL
)

if not exist "WolfStudio.dist\WolfStudio.exe" (
    echo %MSG_ERR_NO_DIST%
    goto BUILD_FAIL
)

if not exist "WolfStudio.dist\WebView2Loader.dll" (
    if exist "WolfStudio.dist\webview\lib\x64\WebView2Loader.dll" (
        copy /Y "WolfStudio.dist\webview\lib\x64\WebView2Loader.dll" "WolfStudio.dist\WebView2Loader.dll" >nul
    )
)
if not exist "WolfStudio.dist\WebView2Loader.dll" (
    if exist "WolfStudio.dist\webview\lib\runtimes\win-x64\native\WebView2Loader.dll" (
        copy /Y "WolfStudio.dist\webview\lib\runtimes\win-x64\native\WebView2Loader.dll" "WolfStudio.dist\WebView2Loader.dll" >nul
    )
)
if not exist "WolfStudio.dist\WebView2Loader.dll" (
    if exist ".venv_wms\Lib\site-packages\webview\lib\x64\WebView2Loader.dll" (
        copy /Y ".venv_wms\Lib\site-packages\webview\lib\x64\WebView2Loader.dll" "WolfStudio.dist\WebView2Loader.dll" >nul
    )
)

xcopy /E /I /Y /Q "WolfStudio.dist\*" "%TARGET_DIR%\" >nul
if not exist "%TARGET_DIR%\Data" mkdir "%TARGET_DIR%\Data" >nul 2>nul
if not exist "%TARGET_DIR%\WolfStudio.exe" (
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

"%BUILD_PY%" -m PyInstaller --onedir --contents-directory Data --noconsole --noupx --clean --name WolfStudio %EXTRA_ARGS% --add-data "ui_dist;ui_dist" --add-data "wolf_studio_core.py;." --collect-all webview WolfStudio.py
if errorlevel 1 (
    echo %MSG_PI_ERR%
    goto BUILD_FAIL
)

if not exist "dist\WolfStudio\WolfStudio.exe" (
    echo %MSG_ERR_NO_DIST%
    goto BUILD_FAIL
)

move /Y "dist\WolfStudio\WolfStudio.exe" "%TARGET_DIR%\WolfStudio.exe" >nul
if exist "dist\WolfStudio\Data" (
    move /Y "dist\WolfStudio\Data" "%TARGET_DIR%\Data" >nul
)
if not exist "%TARGET_DIR%\Data" (
    if exist "dist\WolfStudio\Data" (
        xcopy /E /I /Y /Q "dist\WolfStudio\Data\*" "%TARGET_DIR%\Data\" >nul
    )
)
if not exist "%TARGET_DIR%\WolfStudio.exe" (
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

if exist "%BACKUP_DIR%" (
    for %%F in ("%BACKUP_DIR%\ff*.exe") do (
        if exist "%%~fF" copy /Y "%%~fF" "%TARGET_DIR%\Data\%%~nxF" >nul 2>nul
    )
    for /D %%D in ("%BACKUP_DIR%\*ffmpeg*") do (
        if exist "%%~fD" (
            if not exist "%TARGET_DIR%\Data\%%~nxD" mkdir "%TARGET_DIR%\Data\%%~nxD" >nul 2>nul
            xcopy /E /I /Y /Q "%%~fD\*" "%TARGET_DIR%\Data\%%~nxD\" >nul 2>nul
        )
    )
    if exist "%BACKUP_DIR%\AudioOutput" (
        if not exist "%TARGET_DIR%\Data\AudioOutput" mkdir "%TARGET_DIR%\Data\AudioOutput" >nul 2>nul
        xcopy /E /I /Y /Q "%BACKUP_DIR%\AudioOutput\*" "%TARGET_DIR%\Data\AudioOutput\" >nul 2>nul
    )
    rmdir /S /Q "%BACKUP_DIR%" 2>nul
)

echo.
echo ========================================================================
echo %MSG_SUCCESS%
echo   %TARGET_DIR%\WolfStudio.exe
echo   %TARGET_DIR%\Data\
echo ========================================================================

if "%NO_PAUSE%"=="1" exit /b 0

echo %MSG_CLEANING%
if exist "%SCRIPT_DIR%\WolfStudio.py" del /F /Q "%SCRIPT_DIR%\WolfStudio.py" >nul 2>nul
if exist "%TARGET_DIR%\Data\wolf_studio_core.py" (
    if exist "%SCRIPT_DIR%\wolf_studio_core.py" del /F /Q "%SCRIPT_DIR%\wolf_studio_core.py" >nul 2>nul
)
if exist "%TARGET_DIR%\Data\ui_dist\index.html" (
    if exist "%SCRIPT_DIR%\ui_dist" rmdir /S /Q "%SCRIPT_DIR%\ui_dist" 2>nul
)
if exist "%SCRIPT_DIR%\version_info.txt" del /F /Q "%SCRIPT_DIR%\version_info.txt" >nul 2>nul
if exist "%SCRIPT_DIR%\wolf_icon.ico" del /F /Q "%SCRIPT_DIR%\wolf_icon.ico" >nul 2>nul
if exist "%SCRIPT_DIR%\README.txt" del /F /Q "%SCRIPT_DIR%\README.txt" >nul 2>nul
start "" "%TARGET_DIR%\WolfStudio.exe"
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

:BACKUP_WMS_USER_FILES
set "SRC_B=%~1"
if not exist "%SRC_B%" exit /b 0
for %%F in ("%SRC_B%\ff*.exe") do (
    if exist "%%~fF" (
        if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%" >nul 2>nul
        if not exist "%BACKUP_DIR%\%%~nxF" copy /Y "%%~fF" "%BACKUP_DIR%\%%~nxF" >nul 2>nul
    )
)
for /D %%D in ("%SRC_B%\*ffmpeg*") do (
    if exist "%%~fD" (
        if not exist "%BACKUP_DIR%\%%~nxD" (
            mkdir "%BACKUP_DIR%\%%~nxD" >nul 2>nul
            xcopy /E /I /Y /Q "%%~fD\*" "%BACKUP_DIR%\%%~nxD\" >nul 2>nul
        )
    )
)
if exist "%SRC_B%\AudioOutput" (
    if not exist "%BACKUP_DIR%\AudioOutput" mkdir "%BACKUP_DIR%\AudioOutput" >nul 2>nul
    xcopy /E /I /Y /Q "%SRC_B%\AudioOutput\*" "%BACKUP_DIR%\AudioOutput\" >nul 2>nul
)
exit /b 0

:CLEANUP_TEMP
if exist "WolfStudio.build" rmdir /S /Q "WolfStudio.build" 2>nul
if exist "WolfStudio.dist" rmdir /S /Q "WolfStudio.dist" 2>nul
if exist "WolfStudio.onefile-build" rmdir /S /Q "WolfStudio.onefile-build" 2>nul
if exist "build" rmdir /S /Q "build" 2>nul
if exist "dist" rmdir /S /Q "dist" 2>nul
if exist ".venv_wms" rmdir /S /Q ".venv_wms" 2>nul
if exist "WolfStudio.spec" del /F /Q "WolfStudio.spec" 2>nul
if exist "nuitka-crash-report.xml" del /F /Q "nuitka-crash-report.xml" 2>nul
exit /b 0

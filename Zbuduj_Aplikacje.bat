@echo off
setlocal
cd /d "%~dp0"

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

set "WMS_OUT=%ROOT_DIR%\Wolf Mod Studio"
set "WML_OUT=%ROOT_DIR%\Wolf Mod Loader"

echo ========================================================================
echo   Wolf Mod Ecosystem - Quick Installer (WolfStudio / WolfLoader)
echo ========================================================================
echo.
echo Choose language / Wybierz jezyk:
echo   [1] English ^(default / domyslny^)
echo   [2] Polski
echo.
set "LANG_CHOICE=1"
set /p "LANG_CHOICE=Choice / Wybor [1]: "
if "%LANG_CHOICE%"=="2" (
    set "UI_LANG=PL"
    goto LANG_PL
)
set "UI_LANG=EN"
goto LANG_EN

:LANG_PL
set "MSG_DIR=Katalog"
set "MSG_APP_TITLE=Co chcesz zbudowac?"
set "MSG_APP_1=  [1] Wolf Mod Studio - WMS - WolfStudio.exe + Data\"
set "MSG_APP_2=  [2] Wolf Mod Loader - WML - WolfLoader.exe + Data\"
set "MSG_APP_3=  [3] Oba programy - WMS + WML w czystych folderach"
set "MSG_APP_PROMPT=Wybierz 1, 2 lub 3 [domyslnie 1]: "
set "MSG_MODE_TITLE=Tryb kompilacji:"
set "MSG_MODE_1=  [1] PyInstaller - szybki build ~25 s - czyste EXE + Data\"
set "MSG_MODE_2=  [2] Nuitka - natywny C/C++, ok. 2-4 min, najlepszy wynik VirusTotal"
set "MSG_MODE_PROMPT=Wybierz 1 lub 2 [domyslnie 1]: "
set "MSG_INVALID=Nieprawidlowy wybor."
set "MSG_ERR_STUDIO=BLAD: Brak folderu Studio\Zbuduj_EXE.bat!"
set "MSG_ERR_LOADER=BLAD: Brak folderu Loader\Zbuduj_Loader_EXE.bat!"
set "MSG_TARGETS=Foldery docelowe:"
set "MSG_DONE_BOTH=GOTOWE! Oba programy zostaly zbudowane:"
set "MSG_CLEAN_PROMPT=Usunac pliki zrodlowe po zbudowaniu (zostana tylko czyste foldery aplikacji)? [T/N, domyslnie T]: "
set "MSG_CLEANING=Sprzatanie plikow zrodlowych (zostaja tylko gotowe foldery aplikacji)..."
goto SHOW_MENU

:LANG_EN
set "MSG_DIR=Directory"
set "MSG_APP_TITLE=What would you like to build?"
set "MSG_APP_1=  [1] Wolf Mod Studio - WMS - WolfStudio.exe + Data\"
set "MSG_APP_2=  [2] Wolf Mod Loader - WML - WolfLoader.exe + Data\"
set "MSG_APP_3=  [3] Both apps - WMS + WML in clean folders"
set "MSG_APP_PROMPT=Choose 1, 2 or 3 [default 1]: "
set "MSG_MODE_TITLE=Build mode:"
set "MSG_MODE_1=  [1] PyInstaller - fast build ~25 s - clean EXE + Data\"
set "MSG_MODE_2=  [2] Nuitka - native C/C++, ~2-4 min, best VirusTotal score"
set "MSG_MODE_PROMPT=Choose 1 or 2 [default 1]: "
set "MSG_INVALID=Invalid choice."
set "MSG_ERR_STUDIO=ERROR: Missing Studio\Zbuduj_EXE.bat!"
set "MSG_ERR_LOADER=ERROR: Missing Loader\Zbuduj_Loader_EXE.bat!"
set "MSG_TARGETS=Target folders:"
set "MSG_DONE_BOTH=DONE! Both applications were built:"
set "MSG_CLEAN_PROMPT=Clean up source files after build (keep only clean application folders)? [Y/N, default Y]: "
set "MSG_CLEANING=Cleaning up source files (keeping only clean application folders)..."
goto SHOW_MENU

:SHOW_MENU
echo.
echo %MSG_DIR%: %ROOT_DIR%
echo.
echo %MSG_APP_TITLE%
echo %MSG_APP_1%
echo %MSG_APP_2%
echo %MSG_APP_3%
echo.
set "APP_CHOICE=1"
set /p "APP_CHOICE=%MSG_APP_PROMPT%"
if "%APP_CHOICE%"=="" set "APP_CHOICE=1"

echo.
echo %MSG_MODE_TITLE%
echo %MSG_MODE_1%
echo %MSG_MODE_2%
set "BUILD_MODE=1"
set /p "BUILD_MODE=%MSG_MODE_PROMPT%"
if "%BUILD_MODE%"=="" set "BUILD_MODE=1"
echo.

set "CLEAN_AFTER_BUILD=0"
if not exist "%ROOT_DIR%\.git" (
    set "CLEAN_CHOICE=Y"
    set /p "CLEAN_CHOICE=%MSG_CLEAN_PROMPT%"
    if /I "%CLEAN_CHOICE%"=="" set "CLEAN_CHOICE=Y"
    if /I "%CLEAN_CHOICE%"=="Y" set "CLEAN_AFTER_BUILD=1"
    if /I "%CLEAN_CHOICE%"=="T" set "CLEAN_AFTER_BUILD=1"
    if /I "%CLEAN_CHOICE%"=="YES" set "CLEAN_AFTER_BUILD=1"
    if /I "%CLEAN_CHOICE%"=="TAK" set "CLEAN_AFTER_BUILD=1"
    echo.
)

if "%APP_CHOICE%"=="1" goto BUILD_WMS
if "%APP_CHOICE%"=="2" goto BUILD_WML
if "%APP_CHOICE%"=="3" goto BUILD_BOTH

echo %MSG_INVALID%
pause
exit /b 1

:BUILD_WMS
if not exist "%ROOT_DIR%\Studio\Zbuduj_EXE.bat" (
    echo %MSG_ERR_STUDIO%
    pause
    exit /b 1
)
call "%ROOT_DIR%\Studio\Zbuduj_EXE.bat" "%WMS_OUT%" "%BUILD_MODE%" "%UI_LANG%" 1
if errorlevel 1 (
    pause
    exit /b 1
)
call :COPY_LEGAL_TO_DATA "%WMS_OUT%\Data"
start "" "%WMS_OUT%\WolfStudio.exe"
if "%CLEAN_AFTER_BUILD%"=="1" (
    call :CLEAN_EXTRACTED_SOURCES
    (goto) 2>nul & del "%~f0"
)
exit /b 0

:BUILD_WML
if not exist "%ROOT_DIR%\Loader\Zbuduj_Loader_EXE.bat" (
    echo %MSG_ERR_LOADER%
    pause
    exit /b 1
)
call "%ROOT_DIR%\Loader\Zbuduj_Loader_EXE.bat" "%WML_OUT%" "%BUILD_MODE%" "%UI_LANG%" 1
if errorlevel 1 (
    pause
    exit /b 1
)
call :COPY_LEGAL_TO_DATA "%WML_OUT%\Data"
start "" "%WML_OUT%\WolfLoader.exe"
if "%CLEAN_AFTER_BUILD%"=="1" (
    call :CLEAN_EXTRACTED_SOURCES
    (goto) 2>nul & del "%~f0"
)
exit /b 0

:BUILD_BOTH
if not exist "%ROOT_DIR%\Studio\Zbuduj_EXE.bat" (
    echo %MSG_ERR_STUDIO%
    pause
    exit /b 1
)
if not exist "%ROOT_DIR%\Loader\Zbuduj_Loader_EXE.bat" (
    echo %MSG_ERR_LOADER%
    pause
    exit /b 1
)
echo %MSG_TARGETS%
echo   WMS: %WMS_OUT%
echo   WML: %WML_OUT%
echo.
call "%ROOT_DIR%\Studio\Zbuduj_EXE.bat" "%WMS_OUT%" "%BUILD_MODE%" "%UI_LANG%" 1
if errorlevel 1 (
    pause
    exit /b 1
)
call "%ROOT_DIR%\Loader\Zbuduj_Loader_EXE.bat" "%WML_OUT%" "%BUILD_MODE%" "%UI_LANG%" 1
if errorlevel 1 (
    pause
    exit /b 1
)
call :COPY_LEGAL_TO_DATA "%WMS_OUT%\Data"
call :COPY_LEGAL_TO_DATA "%WML_OUT%\Data"
echo.
echo ========================================================================
echo %MSG_DONE_BOTH%
echo   WMS: %WMS_OUT%\WolfStudio.exe
echo   WML: %WML_OUT%\WolfLoader.exe
echo ========================================================================
start "" "%WMS_OUT%\WolfStudio.exe"
if "%CLEAN_AFTER_BUILD%"=="1" (
    call :CLEAN_EXTRACTED_SOURCES
    (goto) 2>nul & del "%~f0"
)
exit /b 0

:COPY_LEGAL_TO_DATA
if not exist "%~1" exit /b 0
if exist "%ROOT_DIR%\LICENSE" copy /Y "%ROOT_DIR%\LICENSE" "%~1\LICENSE" >nul 2>nul
if exist "%ROOT_DIR%\THIRD-PARTY-LICENSES.md" copy /Y "%ROOT_DIR%\THIRD-PARTY-LICENSES.md" "%~1\THIRD-PARTY-LICENSES.md" >nul 2>nul
exit /b 0

:CLEAN_EXTRACTED_SOURCES
if exist "%ROOT_DIR%\.git" exit /b 0
echo %MSG_CLEANING%
for %%D in (Studio Loader tests docs src public Tools node_modules dist .vscode .github) do (
    if exist "%ROOT_DIR%\%%D" rmdir /S /Q "%ROOT_DIR%\%%D" 2>nul
)
for %%F in (.gitignore README.md LICENSE THIRD-PARTY-LICENSES.md package.json package-lock.json tsconfig.json vite.config.ts vite.config.js index.html) do (
    if exist "%ROOT_DIR%\%%F" del /F /Q "%ROOT_DIR%\%%F" >nul 2>nul
)
exit /b 0

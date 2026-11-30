@echo off
rem ---------------------------------------------------------------------------
rem  NYSTAGMUS ANALYSIS  -  Windows
rem
rem  Double-click this file to start the program.
rem  Full instructions are in "READ ME FIRST.txt".
rem
rem  The first run installs a private Python environment in
rem  %LOCALAPPDATA%\NystagmusAnalysis and needs an internet connection.
rem  Later runs start the program straight away and work offline.
rem ---------------------------------------------------------------------------
setlocal enabledelayedexpansion
title Nystagmus Analysis

set "HERE=%~dp0"
rem A release bundle puts the sources in "program" beside this file; a git
rem checkout has them in the folder above "launchers". Accept both.
set "PROG=%HERE%program"
if not exist "%PROG%\mp-analysis.py" if exist "%HERE%..\mp-analysis.py" (
    for %%I in ("%HERE%..") do set "PROG=%%~fI"
)

set "SUPPORT=%LOCALAPPDATA%\NystagmusAnalysis"
set "TOOLS=%SUPPORT%\tools"
set "VENV=%SUPPORT%\venv"
set "PY=%VENV%\Scripts\python.exe"
set "STAMP=%SUPPORT%\.setup_done"
set "LOG=%SUPPORT%\nystagmus.log"

if not exist "%SUPPORT%" mkdir "%SUPPORT%" >nul 2>&1
if not exist "%TOOLS%"   mkdir "%TOOLS%"   >nul 2>&1

rem ------------------------------------------------------------- sanity ---
if not exist "%PROG%\mp-analysis.py" (
    set "WHY=This file cannot find its 'program' folder. Keep start-nystagmus.bat and the 'program' folder together, in the same place."
    goto :fail
)
rem Where the downloads are pinned. Generated from bootstrap/assets.json.
if not exist "%PROG%\bootstrap\assets.bat" (
    set "WHY=The file bootstrap\assets.bat is missing, so this script does not know what to download or how to check it."
    goto :fail
)
call "%PROG%\bootstrap\assets.bat"

rem The face model. Kept in the support folder, so the program folder can be
rem read-only; the program looks there too.
set "MODEL=%SUPPORT%\face_landmarker.task"
if exist "%PROG%\face_landmarker.task" set "MODEL=%PROG%\face_landmarker.task"
if not exist "%MODEL%" (
    echo.
    echo   Fetching the face model ^(about 4 MB^), once ...
    set "FETCH_URL=%MODEL_URL%"
    set "FETCH_DEST=%MODEL%"
    set "FETCH_SHA=%MODEL_SHA256%"
    set "FETCH_WHAT=the face model"
    call :fetch_verified || goto :fail
)
set "NYSTAGMUS_MODEL=%MODEL%"

rem --------------------------------------------------------- which uv ---
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" (
    set "UV_ASSET=uv-x86_64-pc-windows-msvc"
) else if /i "%PROCESSOR_ARCHITEW6432%"=="AMD64" (
    set "UV_ASSET=uv-x86_64-pc-windows-msvc"
) else if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" (
    echo.
    echo   This computer has an ARM processor. The analysis libraries
    echo   ^(MediaPipe^) are not published for Windows on ARM, so this program
    echo   cannot run here. A normal Intel or AMD PC, or a Mac, will work.
    echo.
    pause
    exit /b 1
) else (
    set "WHY=Unsupported processor type: %PROCESSOR_ARCHITECTURE%"
    goto :fail
)
set "UV=%TOOLS%\%UV_ASSET%\uv.exe"

rem -------------------------------------------------------------- setup ---
if exist "%STAMP%" if exist "%PY%" goto :launch

cls
echo ------------------------------------------------------------
echo   NYSTAGMUS ANALYSIS - FIRST-TIME SETUP
echo ------------------------------------------------------------
echo.
echo   This happens once. It takes 5 to 15 minutes.
echo.
echo     - keep this computer connected to the internet and to power
echo     - do not close this window, do not let the computer go to sleep
echo     - about 3 GB of disk space is needed
echo.
echo   Date        : %DATE% %TIME%
echo   Windows     : %OS%  %PROCESSOR_ARCHITECTURE%
echo.
echo   Press any key to begin, or close this window to stop.
pause >nul

echo [%DATE% %TIME%] setup started >> "%LOG%"

echo.
echo   [1/4] Fetching the installer ^(uv %UV_VERSION%, about 25 MB^) ...
set "UV_ZIP=%PROG%\vendor\uv\%UV_ASSET%.zip"
if not exist "%UV_ZIP%" (
    set "UV_ZIP=%TOOLS%\%UV_ASSET%.zip"
    set "FETCH_URL=%UV_BASE_URL%/%UV_ASSET%.zip"
    set "FETCH_DEST=%TOOLS%\%UV_ASSET%.zip"
    if /i "%UV_ASSET%"=="uv-x86_64-pc-windows-msvc" set "FETCH_SHA=%UV_SHA256_X86_64_PC_WINDOWS_MSVC%"
    if /i "%UV_ASSET%"=="uv-aarch64-pc-windows-msvc" set "FETCH_SHA=%UV_SHA256_AARCH64_PC_WINDOWS_MSVC%"
    set "FETCH_WHAT=the installer"
    if not exist "%UV%" call :fetch_verified || goto :fail
)
if not exist "%UV%" (
    if not exist "%TOOLS%\%UV_ASSET%" mkdir "%TOOLS%\%UV_ASSET%" >nul 2>&1
    tar -xf "%UV_ZIP%" -C "%TOOLS%\%UV_ASSET%" >nul 2>&1
)
rem Windows before 1803 has no tar: fall back to PowerShell. Kept out of the
rem block above because a rem line inside parentheses upsets some versions of
rem the command interpreter, and a caret continuation there is worse.
if not exist "%UV%" powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%UV_ZIP%' -DestinationPath '%TOOLS%\%UV_ASSET%' -Force" >nul 2>&1
if not exist "%UV%" (
    set "WHY=The installer could not be unpacked. Your Windows may be too old - Windows 10 or newer is needed."
    goto :fail
)

set "UV_PYTHON_INSTALL_DIR=%SUPPORT%\python"
set "UV_CACHE_DIR=%SUPPORT%\cache"
set "UV_TOOL_DIR=%SUPPORT%\uvtools"
set "UV_NO_MODIFY_PATH=1"
set "UV_PYTHON_PREFERENCE=only-managed"

echo.
echo   [2/4] Downloading Python 3.11 ^(about 30 MB^) ...
"%UV%" python install 3.11
if errorlevel 1 (
    set "WHY=Python could not be downloaded. Check the internet connection and run this file again."
    goto :fail
)

echo.
echo   [3/4] Creating the private environment ...
if exist "%VENV%" rmdir /s /q "%VENV%" >nul 2>&1
"%UV%" venv --python 3.11 "%VENV%"
if errorlevel 1 (
    set "WHY=The private Python environment could not be created."
    goto :fail
)

echo.
echo   [4/4] Downloading the analysis libraries ^(about 700 MB^).
echo         This is the long step.
echo.
"%UV%" pip install --python "%PY%" --only-binary :all: -r "%PROG%\requirements.txt"
if errorlevel 1 (
    set "WHY=The analysis libraries could not be installed. This is almost always a network problem - a hospital firewall may be blocking it. Try again on another network, for example a phone hotspot."
    goto :fail
)

echo.
echo   Checking the installation ...
"%PY%" "%PROG%\selfcheck.py"
if errorlevel 1 (
    set "WHY=The installation finished but the self-check did not pass."
    goto :fail
)

echo setup finished > "%STAMP%"
echo [%DATE% %TIME%] setup finished >> "%LOG%"
echo.
echo ------------------------------------------------------------
echo   SETUP COMPLETE
echo ------------------------------------------------------------
echo.
echo   Starting the program. From now on this file opens it straight
echo   away, with no internet needed.
echo.
timeout /t 3 >nul

rem ------------------------------------------------------------- launch ---
:launch
echo.
echo Nystagmus Analysis is starting. Leave this window open while you use it.
echo (To stop the program, close its window, or press Control-C here.)
echo.

rem MediaPipe and TensorFlow print a wall of startup lines that mean nothing
rem here. The program keeps its own readable record in the log file.
set "GLOG_minloglevel=2"
set "GLOG_stderrthreshold=2"
set "TF_CPP_MIN_LOG_LEVEL=3"
set "PYTHONWARNINGS=ignore"
set "PYTHONDONTWRITEBYTECODE=1"

cd /d "%PROG%"
"%PY%" "%PROG%\mp-analysis.py"
set "STATUS=%ERRORLEVEL%"

echo.
if "%STATUS%"=="0" (
    echo Nystagmus Analysis has closed. You can close this window.
) else (
    echo Nystagmus Analysis stopped unexpectedly ^(code %STATUS%^).
    echo A report was saved to:
    echo %LOG%
    echo.
    echo Please send that file to the person who gave you this program.
)
echo.
pause
exit /b %STATUS%

rem ------------------------------------------------------ fetch_verified ---
rem Downloads FETCH_URL to FETCH_DEST and keeps it only if its sha256 matches
rem FETCH_SHA. A wrong file is worse than a missing one, because the program
rem would go on using it. curl.exe ships with Windows 10 1803 and later.
:fetch_verified
if exist "%FETCH_DEST%" (
    call :sha_of "%FETCH_DEST%"
    if /i "!SHA_OUT!"=="%FETCH_SHA%" exit /b 0
    echo         the copy already here is damaged, fetching it again
    del /q "%FETCH_DEST%" >nul 2>&1
)
curl.exe -fL --retry 3 --connect-timeout 30 -o "%FETCH_DEST%.part" "%FETCH_URL%" >>"%LOG%" 2>&1
if errorlevel 1 (
    del /q "%FETCH_DEST%.part" >nul 2>&1
    set "WHY=Could not download %FETCH_WHAT%. This is almost always a network problem - a hospital firewall may be blocking it. Try again on another network, for example a phone hotspot."
    exit /b 1
)
call :sha_of "%FETCH_DEST%.part"
if /i not "!SHA_OUT!"=="%FETCH_SHA%" (
    del /q "%FETCH_DEST%.part" >nul 2>&1
    set "WHY=The downloaded %FETCH_WHAT% does not match its expected fingerprint. It was deleted and nothing was installed. Either the download was corrupted, or what is published at that address has changed."
    exit /b 1
)
move /y "%FETCH_DEST%.part" "%FETCH_DEST%" >nul 2>&1
exit /b 0

rem Sets SHA_OUT to the lowercase sha256 of %1.
:sha_of
set "SHA_OUT="
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%~1" SHA256 ^| findstr /r "^[0-9a-fA-F ]*$"') do (
    if not defined SHA_OUT set "SHA_OUT=%%H"
)
set "SHA_OUT=!SHA_OUT: =!"
exit /b 0

rem --------------------------------------------------------------- fail ---
:fail
echo. >> "%LOG%"
echo [%DATE% %TIME%] FAILED: %WHY% >> "%LOG%"
echo.
echo ------------------------------------------------------------
echo   SOMETHING WENT WRONG
echo ------------------------------------------------------------
echo.
echo   %WHY%
echo.
echo   A full report was saved to:
echo   %LOG%
echo.
echo   Please send that file to the person who gave you this program.
echo.
pause
exit /b 1

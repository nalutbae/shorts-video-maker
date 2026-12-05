@echo off
rem Build a standalone Windows app: dist\ShortsVideoMaker\ShortsVideoMaker.exe
rem Usage:  build_windows.bat                    (CPU build)
rem         build_windows.bat cuda               (NVIDIA GPU build, much larger)
rem         build_windows.bat nowatermark        (no "nalutbae" watermark in videos)
rem         build_windows.bat cuda nowatermark   (options can be combined;
rem                                              --no-watermark also works)
rem Set PYTHON=C:\path\to\python.exe to build with a specific Python.
rem Needs Inno Setup 6.3+ (winget install JRSoftware.InnoSetup) or set ISCC=...\ISCC.exe
rem Result: dist\ShortsVideoMaker-<version>-windows-x64[-cuda][-nowatermark]-setup.exe
rem         one installer file to hand to users
setlocal
cd /d "%~dp0"

set TORCH=cpu
set SHORTS_WATERMARK=1
:args
if "%~1"=="" goto :argsdone
if /i "%~1"=="cuda" (set TORCH=cuda) else if /i "%~1"=="nowatermark" (set SHORTS_WATERMARK=0) else if /i "%~1"=="--no-watermark" (set SHORTS_WATERMARK=0) else (
    echo Unknown option: %~1
    exit /b 2
)
shift
goto :args
:argsdone

if not exist ".venv-build\Scripts\python.exe" (
    if defined PYTHON (
        "%PYTHON%" -m venv .venv-build
    ) else (
        py -3 -m venv .venv-build 2>nul || python -m venv .venv-build
    )
    if errorlevel 1 goto :fail
)
set PY=.venv-build\Scripts\python.exe
%PY% -m pip install --upgrade pip || goto :fail

if /i "%TORCH%"=="cuda" (
    %PY% -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124 || goto :fail
) else (
    %PY% -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu || goto :fail
)
%PY% -m pip install -r requirements-dev.txt || goto :fail

rem Run the tests before packaging
set QT_QPA_PLATFORM=offscreen
%PY% -m pytest -q || goto :fail
set QT_QPA_PLATFORM=

%PY% -m PyInstaller --noconfirm --clean shorts_video_maker.spec || goto :fail

rem Verify the bundle (models, tracker config, YOLO, ffmpeg) before distributing
start "" /wait "dist\ShortsVideoMaker\ShortsVideoMaker.exe" --self-test
if errorlevel 1 (
    type "%LOCALAPPDATA%\ShortsVideoMaker\self_test.txt"
    goto :fail
)
type "%LOCALAPPDATA%\ShortsVideoMaker\self_test.txt"
if "%SHORTS_WATERMARK%"=="1" (set EXPECTED=watermark ON) else (set EXPECTED=watermark OFF)
findstr /c:"%EXPECTED%" "%LOCALAPPDATA%\ShortsVideoMaker\self_test.txt" >nul || (
    echo The bundle does not match the watermark option.
    goto :fail
)

rem --- installer: one setup.exe for users (Inno Setup) ---
if not defined ISCC (
    for %%d in ("%ProgramFiles(x86)%" "%ProgramFiles%" "%LOCALAPPDATA%\Programs") do (
        if exist "%%~d\Inno Setup 6\ISCC.exe" set "ISCC=%%~d\Inno Setup 6\ISCC.exe"
    )
)
if not defined ISCC (
    echo Inno Setup 6 was not found. Install it with:  winget install JRSoftware.InnoSetup
    echo or set ISCC=C:\path\to\ISCC.exe, then run this script again.
    goto :fail
)
for /f "tokens=3" %%v in ('findstr /b "__version__" shorts_gui\__init__.py') do set VERSION=%%~v
set SETUP=ShortsVideoMaker-%VERSION%-windows-x64
set SPAN=
if /i "%TORCH%"=="cuda" (
    set SETUP=%SETUP%-cuda
    rem the CUDA build is larger than one setup.exe can hold: adds setup-N.bin files
    set SPAN=/DDiskSpanning
)
if "%SHORTS_WATERMARK%"=="0" set SETUP=%SETUP%-nowatermark
set SETUP=%SETUP%-setup
rem README and LICENSE as UTF-8 with BOM + CRLF so Notepad and the installer show Korean text
copy /y "packaging\windows\README.txt" "dist\ShortsVideoMaker\README.txt" >nul || goto :fail
%PY% -c "import pathlib;t=pathlib.Path('../LICENSE').read_text(encoding='utf-8');open('dist/ShortsVideoMaker/LICENSE.txt','w',encoding='utf-8-sig',newline='\r\n').write(t)" || goto :fail
del /q "dist\%SETUP%.exe" "dist\%SETUP%-*.bin" 2>nul
"%ISCC%" /Q /DAppVersion=%VERSION% "/DAppDir=%CD%\dist\ShortsVideoMaker" "/DLicenseFile=%CD%\dist\ShortsVideoMaker\LICENSE.txt" "/DOutputDir=%CD%\dist" /DOutputName=%SETUP% %SPAN% packaging\windows\installer.iss || goto :fail
if not exist "dist\%SETUP%.exe" goto :fail

echo.
echo Build finished: dist\ShortsVideoMaker\ShortsVideoMaker.exe
echo Installer for users: dist\%SETUP%.exe
if defined SPAN echo   (hand out the setup-*.bin files next to it as well)
if "%SHORTS_WATERMARK%"=="1" (echo Watermark in output videos: ON) else (echo Watermark in output videos: OFF)
exit /b 0

:fail
echo.
echo Build FAILED.
exit /b 1

@echo off
rem Build a standalone Windows app: dist\ShortsVideoMaker\ShortsVideoMaker.exe
rem Usage:  build_windows.bat          (CPU build)
rem         build_windows.bat cuda     (NVIDIA GPU build, much larger)
setlocal
cd /d "%~dp0"

if not exist ".venv-build\Scripts\python.exe" (
    py -3 -m venv .venv-build 2>nul || python -m venv .venv-build
    if errorlevel 1 goto :fail
)
set PY=.venv-build\Scripts\python.exe
%PY% -m pip install --upgrade pip || goto :fail

if /i "%1"=="cuda" (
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

echo.
echo Build finished: dist\ShortsVideoMaker\ShortsVideoMaker.exe
echo Distribute the whole dist\ShortsVideoMaker folder (zip it).
exit /b 0

:fail
echo.
echo Build FAILED.
exit /b 1

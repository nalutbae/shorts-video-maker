# PyInstaller spec for the GUI.
#   Windows: build_windows.bat -> dist/ShortsVideoMaker/ShortsVideoMaker.exe
#   macOS:   ./build_macos.sh  -> dist/Shorts Video Maker.app
# One-folder build (one-file builds of PyTorch apps start very slowly because
# everything is unpacked on each run).
import os
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

GUI = Path(SPECPATH)
CLI = GUI.parent / "cli"
sys.path[:0] = [str(GUI), str(CLI)]  # so collect_submodules("src") can import it

VERSION = re.search(
    r'__version__ = "([^"]+)"', (GUI / "shorts_gui" / "__init__.py").read_text()
).group(1)
IS_MAC = sys.platform == "darwin"
ICON = str(GUI / "assets" / ("icon.icns" if IS_MAC else "icon.ico"))

datas = [
    (str(CLI / "src" / "config" / "bytetrack_dance.yaml"), "src/config"),
    (str(GUI / "assets" / "icon.png"), "assets"),  # window icon
]
# YOLO weights shipped with the repository (others are downloaded on first use)
for weights in ("yolov8n-pose.pt", "yolov8n.pt"):
    if (CLI / weights).exists():
        datas.append((str(CLI / weights), "models"))
datas += collect_data_files("ultralytics")  # model/tracker YAML configs
datas += collect_data_files("imageio_ffmpeg")  # bundled ffmpeg executable

binaries = collect_dynamic_libs("imageio_ffmpeg")

# torchvision loads its native ops (NMS, used by YOLO) by *file name* from its
# package folder. The PyInstaller hook only knows the old names (_C, image);
# torchvision >= 0.26 ships _C_stable / image_stable instead, which would be
# left out silently ("operator torchvision::nms does not exist" at run time).
import importlib.util

_tv = Path(importlib.util.find_spec("torchvision").origin).parent
for ext in ("*.so", "*.pyd", "*.dylib", "*.dll"):
    binaries += [(str(f), "torchvision") for f in _tv.glob(ext)]

hiddenimports = (
    collect_submodules("src")
    + collect_submodules("ultralytics")
    + ["lap", "scipy.ndimage", "scipy.optimize"]
)

a = Analysis(
    [str(GUI / "main.py")],
    pathex=[str(GUI), str(CLI)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["mediapipe", "tensorflow", "matplotlib.tests", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ShortsVideoMaker",
    console=False,  # windowed app; logs go to the user data folder
    upx=False,
    icon=ICON,
    argv_emulation=False,  # Qt receives macOS open-file events itself
    # macOS: ad-hoc signature unless build_macos.sh is given a Developer ID
    codesign_identity=os.environ.get("CODESIGN_IDENTITY") or None,
    entitlements_file=str(GUI / "entitlements.plist") if IS_MAC else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="ShortsVideoMaker", upx=False)

def _min_macos() -> str:
    """Highest macOS version required by the bundled wheels (torch,
    opencv... raise it over time), so older systems get a clear "needs a
    newer macOS" message instead of a crash."""
    from importlib import metadata

    best = (11, 0)
    for dist in metadata.distributions():
        wheel = dist.read_text("WHEEL") or ""
        for major, minor in re.findall(r"macosx_(\d+)_(\d+)_", wheel):
            best = max(best, (int(major), int(minor)))
    return f"{best[0]}.{best[1]}"


if IS_MAC:
    VIDEO_TYPES = ["public.mpeg-4", "com.apple.quicktime-movie", "public.avi",
                   "org.matroska.mkv", "com.apple.m4v-video", "public.movie"]
    app = BUNDLE(
        coll,
        name="Shorts Video Maker.app",
        icon=ICON,
        bundle_identifier="com.nalutbae.shortsvideomaker",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": "Shorts Video Maker",
            "CFBundleName": "Shorts Video Maker",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "CFBundleDevelopmentRegion": "ko",
            "LSMinimumSystemVersion": _min_macos(),
            "LSApplicationCategoryType": "public.app-category.video",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,  # follow dark mode
            "NSAppSleepDisabled": True,  # no App Nap during long renders
            "NSHumanReadableCopyright": "nalutbae",
            # Finder "Open With" / drop a video on the Dock icon
            "CFBundleDocumentTypes": [
                {
                    "CFBundleTypeName": "Video",
                    "CFBundleTypeRole": "Viewer",
                    "LSHandlerRank": "Alternate",
                    "LSItemContentTypes": VIDEO_TYPES,
                }
            ],
        },
    )

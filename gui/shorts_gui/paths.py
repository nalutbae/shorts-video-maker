"""Locations of the shared core code, models and per-user data.

The GUI does not copy the processing code: it imports the package in
``../cli/src`` so the CLI and the GUI always behave identically. In a
PyInstaller build that package is bundled next to the executable.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

APP_NAME = "ShortsVideoMaker"
ORG_NAME = "nalutbae"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """Folder with bundled resources (PyInstaller) or the gui/ folder."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def cli_dir() -> Path:
    """Folder that contains the shared ``src`` package."""
    if is_frozen():
        return bundle_dir()
    override = os.environ.get("SHORTS_CLI_DIR")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "cli"


def ensure_core_importable() -> None:
    """Put the CLI project on ``sys.path`` so ``import src...`` works."""
    path = str(cli_dir())
    if path not in sys.path:
        sys.path.insert(0, path)


def app_data_dir() -> Path:
    """Per-user writable folder (models, logs).

    - Windows: ``%LOCALAPPDATA%\\ShortsVideoMaker``
    - macOS:   ``~/Library/Application Support/ShortsVideoMaker``
    - Linux:   ``$XDG_DATA_HOME/ShortsVideoMaker`` (``~/.local/share``)
    """
    override = os.environ.get("SHORTS_APP_DATA")
    if override:
        path = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        path = base / APP_NAME
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def asset_path(name: str) -> Path:
    """Bundled resource from ``gui/assets`` (icons)."""
    return bundle_dir() / "assets" / name


def models_dir() -> Path:
    path = app_data_dir() / "models"
    path.mkdir(parents=True, exist_ok=True)
    return path


def model_search_dirs() -> list[Path]:
    dirs = [models_dir(), bundle_dir() / "models"]
    if is_frozen():
        dirs.append(Path(sys.executable).parent / "models")
    else:
        dirs.append(cli_dir())  # cli/yolov8n-pose.pt in the repository
    return dirs


def find_model(name: str) -> Path | None:
    """Find a model file by absolute path or file name, without downloading."""
    p = Path(name)
    if p.is_absolute() or p.parent != Path("."):
        return p if p.is_file() else None
    for d in model_search_dirs():
        cand = d / name
        if cand.is_file():
            return cand
    return None


def resolve_model(name: str) -> str:
    """Return a local path for ``name``, downloading official YOLO weights
    into the user's model folder on first use."""
    found = find_model(name)
    if found is not None:
        return str(found)
    p = Path(name)
    if p.is_absolute() or p.parent != Path("."):
        raise FileNotFoundError(f"Model file not found: {name}")
    target = models_dir() / name
    logger.info(f"Downloading model {name} to {target} (first use only)...")
    from ultralytics.utils.downloads import attempt_download_asset

    path = Path(attempt_download_asset(str(target)))
    if not path.is_file():
        raise FileNotFoundError(
            f"Could not download model {name}. Check the internet connection, "
            f"or copy the file into {models_dir()}"
        )
    return str(path)

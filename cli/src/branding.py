"""Product identity and build-time switches.

The "nalutbae" watermark is drawn on every short by default. It is not a
user option (there is no CLI flag or GUI control for it); a distribution
build can remove it with ``build_macos.sh --no-watermark`` /
``build_windows.bat nowatermark``, which makes the PyInstaller spec bundle a
generated ``shorts_build_flags`` module containing ``WATERMARK = False``.
"""

from __future__ import annotations

APP_DISPLAY_NAME = "Shorts Video Maker"
DEVELOPER = "서도영 (Do-young Seo)"
DEVELOPER_URL = "https://github.com/nalutbae"
DEVELOPER_EMAIL = "nalutbae@gmail.com"

WATERMARK_TEXT = "nalutbae"


def watermark_enabled() -> bool:
    """False only in builds made with the no-watermark build option."""
    try:
        from shorts_build_flags import WATERMARK  # type: ignore[import-not-found]
    except ImportError:
        return True
    return bool(WATERMARK)


def default_watermark_text() -> str | None:
    """Text to stamp on output shorts, or None when this build has none."""
    return WATERMARK_TEXT if watermark_enabled() else None

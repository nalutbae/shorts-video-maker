"""Generate the app icons (run on macOS after changing the design):

    python assets/make_icons.py

Writes icon.png (1024 px), icon.icns (macOS, needs ``iconutil``) and
icon.ico (Windows) next to this script.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPen

HERE = Path(__file__).resolve().parent
SIZE = 1024


def draw_icon(size: int = SIZE) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 1024.0

    # macOS icon grid: 824 px rounded square centred on a 1024 canvas
    body = QRectF(100 * s, 100 * s, 824 * s, 824 * s)
    grad = QLinearGradient(body.topLeft(), body.bottomRight())
    grad.setColorAt(0.0, QColor("#5b2bff"))
    grad.setColorAt(1.0, QColor("#ff3d7f"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(body, 185 * s, 185 * s)

    # vertical 9:16 "short" frame
    fw, fh = 360 * s, 640 * s
    frame = QRectF(512 * s - fw / 2, 512 * s - fh / 2, fw, fh)
    p.setBrush(QColor(255, 255, 255, 38))
    p.setPen(QPen(QColor("white"), 30 * s))
    p.drawRoundedRect(frame, 48 * s, 48 * s)

    # dancer: head + body + arms up + legs apart (each limb one polyline)
    pen = QPen(QColor("white"), 42 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    def limb(*pts: tuple[float, float]) -> None:
        p.drawPolyline([QPointF(x * s, y * s) for x, y in pts])

    limb((512, 455), (512, 600))  # torso
    limb((512, 480), (430, 430), (405, 335))  # left arm up
    limb((512, 480), (595, 440), (630, 350))  # right arm up
    limb((512, 600), (455, 690), (440, 775))  # left leg
    limb((512, 600), (575, 685), (610, 770))  # right leg
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(512 * s, 388 * s), 40 * s, 40 * s)
    p.end()
    return img


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    master = draw_icon()
    master.save(str(HERE / "icon.png"))

    # Windows .ico (multi-resolution) via Pillow
    try:
        from PIL import Image

        im = Image.open(HERE / "icon.png")
        im.save(
            HERE / "icon.ico",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    except ImportError:
        print("Pillow not installed: icon.ico not updated")

    # macOS .icns via iconutil
    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "icon.iconset"
            iconset.mkdir()
            for base in (16, 32, 128, 256, 512):
                for scale in (1, 2):
                    px = base * scale
                    name = f"icon_{base}x{base}{'@2x' if scale == 2 else ''}.png"
                    draw_icon(px).save(str(iconset / name))
            subprocess.run(
                ["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / "icon.icns")],
                check=True,
            )
    else:
        print("iconutil not found (macOS only): icon.icns not updated")
    print("icons written to", HERE)
    return 0


if __name__ == "__main__":
    sys.exit(main())

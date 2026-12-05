"""Reusable widgets: image preview and stage-region (ROI) selection."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr

Roi = tuple[float, float, float, float]


def bgr_to_qimage(frame: np.ndarray) -> QImage:
    """Convert an OpenCV BGR image to a QImage (copies the data)."""
    if frame.ndim == 2:
        frame = np.stack([frame] * 3, axis=-1)
    rgb = np.ascontiguousarray(frame[:, :, ::-1])
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


class ImageView(QWidget):
    """Shows an image scaled to fit (aspect ratio preserved), with an
    optional normalised ROI rectangle drawn on top."""

    def __init__(self, parent: QWidget | None = None, placeholder: str = ""):
        super().__init__(parent)
        self._image: QImage | None = None
        self._roi: Roi | None = None
        self._placeholder = placeholder
        self.setMinimumSize(240, 135)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_image(self, image: QImage | None) -> None:
        self._image = image
        self.update()

    def set_placeholder(self, text: str) -> None:
        self._placeholder = text
        self.update()

    def set_roi(self, roi: Roi | None) -> None:
        self._roi = roi
        self.update()

    def has_image(self) -> bool:
        return self._image is not None

    def image_rect(self) -> QRectF:
        """Where the image is drawn inside the widget."""
        if self._image is None or self._image.isNull():
            return QRectF()
        iw, ih = self._image.width(), self._image.height()
        scale = min(self.width() / iw, self.height() / ih)
        w, h = iw * scale, ih * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt API
        return QSize(640, 360)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt API
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(24, 24, 28))
        if self._image is None or self._image.isNull():
            p.setPen(QColor(150, 150, 150))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._placeholder)
            return
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = self.image_rect()
        p.drawImage(target, self._image)
        if self._roi is not None:
            self._draw_roi(p, target, self._roi)

    @staticmethod
    def _draw_roi(p: QPainter, target: QRectF, roi: Roi) -> None:
        x1, y1, x2, y2 = roi
        r = QRectF(
            target.left() + x1 * target.width(),
            target.top() + y1 * target.height(),
            (x2 - x1) * target.width(),
            (y2 - y1) * target.height(),
        )
        shade = QColor(0, 0, 0, 140)
        # darken everything outside the region
        p.fillRect(
            QRectF(target.left(), target.top(), target.width(), r.top() - target.top()),
            shade,
        )
        p.fillRect(
            QRectF(target.left(), r.bottom(), target.width(), target.bottom() - r.bottom()),
            shade,
        )
        p.fillRect(QRectF(target.left(), r.top(), r.left() - target.left(), r.height()), shade)
        p.fillRect(QRectF(r.right(), r.top(), target.right() - r.right(), r.height()), shade)
        p.setPen(QPen(QColor(0, 220, 255), 2, Qt.PenStyle.DashLine))
        p.drawRect(r)


class RoiCanvas(ImageView):
    """ImageView on which the user drags a rectangle with the mouse."""

    roiChanged = Signal(object)  # Roi | None

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._anchor: QPointF | None = None
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(False)

    def roi(self) -> Roi | None:
        return self._roi

    def _to_norm(self, pos: QPointF) -> tuple[float, float]:
        r = self.image_rect()
        if r.isEmpty():
            return 0.0, 0.0
        x = (pos.x() - r.left()) / r.width()
        y = (pos.y() - r.top()) / r.height()
        return min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton and self.has_image():
            self._anchor = e.position()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._anchor is not None:
            self._update_from_drag(e.position())

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._anchor is not None:
            self._update_from_drag(e.position())
            self._anchor = None

    def _update_from_drag(self, pos: QPointF) -> None:
        assert self._anchor is not None
        ax, ay = self._to_norm(self._anchor)
        bx, by = self._to_norm(pos)
        x1, x2 = sorted((ax, bx))
        y1, y2 = sorted((ay, by))
        if x2 - x1 < 0.02 or y2 - y1 < 0.02:
            return  # ignore clicks / tiny drags
        self.set_roi((x1, y1, x2, y2))
        self.roiChanged.emit(self._roi)


class RoiDialog(QDialog):
    """Let the user draw the stage region on a frame of the video."""

    def __init__(self, image: QImage, roi: Roi | None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("무대 영역 지정"))
        self.resize(960, 640)
        self.canvas = RoiCanvas(self)
        self.canvas.set_image(image)
        self.canvas.set_roi(roi)

        help_text = QLabel(
            tr(
                "마우스로 드래그해서 <b>댄서가 서 있는 무대 영역</b>을 지정하세요. "
                "발 위치(사람 박스의 아래쪽 중앙)가 이 영역 밖인 사람은 무시됩니다. "
                "관객이 많은 영상에서는 무대 바닥선 바로 아래까지만 지정하면 효과적입니다."
            )
        )
        help_text.setWordWrap(True)
        self.info = QLabel()
        self.canvas.roiChanged.connect(self._update_info)

        preset = QPushButton(tr("하단 15% 제외"))
        preset.clicked.connect(lambda: self._set((0.0, 0.0, 1.0, 0.85)))
        clear = QPushButton(tr("영역 해제 (전체 화면)"))
        clear.clicked.connect(lambda: self._set(None))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr("확인"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("취소"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        row = QHBoxLayout()
        row.addWidget(preset)
        row.addWidget(clear)
        row.addStretch(1)
        row.addWidget(self.info)

        layout = QVBoxLayout(self)
        layout.addWidget(help_text)
        layout.addWidget(self.canvas, 1)
        layout.addLayout(row)
        layout.addWidget(buttons)
        self._update_info(roi)

    def _set(self, roi: Roi | None) -> None:
        self.canvas.set_roi(roi)
        self._update_info(roi)

    def _update_info(self, roi: Roi | None) -> None:
        if roi is None:
            self.info.setText(tr("영역: 전체 화면"))
        else:
            self.info.setText(tr("영역: {roi}", roi=", ".join(f"{v:.2f}" for v in roi)))

    def roi(self) -> Roi | None:
        return self.canvas.roi()

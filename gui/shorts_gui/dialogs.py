"""About and user-guide windows."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

import PySide6
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .i18n import language, tr
from .paths import asset_path, ensure_core_importable

ensure_core_importable()

from src import branding  # noqa: E402


def guide_path(lang: str | None = None) -> Path:
    """User guide HTML for ``lang`` (falls back to Korean)."""
    path = asset_path(f"help/guide_{lang or language()}.html")
    return path if path.is_file() else asset_path("help/guide_ko.html")


class HelpDialog(QDialog):
    """Step-by-step user guide for people new to video editing."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("사용 방법"))
        self.resize(940, 780)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        path = guide_path()
        self.browser.setSearchPaths([str(path.parent)])
        self.browser.setHtml(path.read_text(encoding="utf-8"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(tr("닫기"))
        buttons.rejected.connect(self.close)
        layout = QVBoxLayout(self)
        layout.addWidget(self.browser, 1)
        layout.addWidget(buttons)


def about_html() -> str:
    watermark = tr("표시") if branding.watermark_enabled() else tr("없음 (워터마크 제거 빌드)")
    third_party = tr(
        "이 프로그램은 다음 오픈 소스 소프트웨어를 사용합니다. "
        "각 구성 요소에는 해당 라이선스가 적용됩니다."
    )
    return f"""
<h2 style="margin-bottom:0">{tr("쇼츠 비디오 메이커")}</h2>
<p style="margin-top:4px">{tr("버전")} <b>{__version__}</b></p>
<p>{tr("가로로 찍은 춤 영상에서 댄서마다 세로 쇼츠(9:16) 영상을 자동으로 만듭니다.")}</p>
<table cellspacing="0" cellpadding="3">
<tr><td><b>{tr("개발자")}</b></td><td>{branding.DEVELOPER}</td></tr>
<tr><td><b>GitHub</b></td>
<td><a href="{branding.DEVELOPER_URL}">{branding.DEVELOPER_URL}</a></td></tr>
<tr><td><b>{tr("이메일")}</b></td>
<td><a href="mailto:{branding.DEVELOPER_EMAIL}">{branding.DEVELOPER_EMAIL}</a></td></tr>
</table>
<h3>{tr("라이선스")}</h3>
<p>{tr("상업적 목적이 아니라면 누구나 무료로 사용할 수 있습니다.")}<br>
{tr("상업적으로 이용하려면 개발자에게 이메일로 문의해 주세요.")}</p>
<p style="color:#888">{third_party}<br>
Ultralytics YOLO (AGPL-3.0) · PyTorch (BSD-3-Clause) · Qt / PySide6 (LGPL-3.0) ·
OpenCV (Apache-2.0) · FFmpeg (LGPL/GPL) · NumPy, SciPy (BSD)</p>
<p style="color:#888">{tr("워터마크")}: {watermark} ·
Python {platform.python_version()} · Qt {PySide6.__version__} · {_platform_name()}</p>
"""


def _platform_name() -> str:
    if sys.platform == "darwin":
        return f"macOS {platform.mac_ver()[0]} ({platform.machine()})"
    if sys.platform == "win32":
        return f"Windows {platform.release()} ({platform.machine()})"
    return f"{platform.system()} {platform.release()}"


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("쇼츠 비디오 메이커 정보"))
        icon = QLabel()
        pm = QPixmap(str(asset_path("icon.png")))
        if not pm.isNull():
            icon.setPixmap(
                pm.scaled(
                    96,
                    96,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.text = QLabel(about_html())
        self.text.setWordWrap(True)
        self.text.setOpenExternalLinks(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.text.setMinimumWidth(460)
        row = QHBoxLayout()
        row.addWidget(icon)
        row.addSpacing(12)
        row.addWidget(self.text, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr("확인"))
        buttons.accepted.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(buttons)

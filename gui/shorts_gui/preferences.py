"""Application preferences (Settings menu): language and default behaviour.

These are settings of the app itself. Processing options live in
``RunOptions`` / the options form, so the CLI and the GUI stay identical.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import DEFAULT_LANGUAGE, LANGUAGES, tr

OUTPUT_BESIDE_VIDEO = "beside_video"
OUTPUT_FIXED = "fixed"
AUTO_OUTPUT_FOLDER = "shorts_output"


@dataclass
class Preferences:
    language: str = DEFAULT_LANGUAGE
    output_mode: str = OUTPUT_BESIDE_VIDEO
    output_folder: str = ""  # used when output_mode == OUTPUT_FIXED
    restore_last_video: bool = True
    open_folder_when_done: bool = False
    notify_when_done: bool = True
    keep_awake: bool = True

    _PREFIX = "preferences/"

    @classmethod
    def load(cls, settings: QSettings) -> Preferences:
        p = cls()
        for f in dataclasses.fields(cls):
            raw = settings.value(cls._PREFIX + f.name)
            if raw is None:
                continue
            default = getattr(p, f.name)
            if isinstance(default, bool):
                # QSettings returns "true"/"false" strings from INI/plist files
                value = raw if isinstance(raw, bool) else str(raw).lower() == "true"
            else:
                value = str(raw)
            setattr(p, f.name, value)
        if p.language not in LANGUAGES:
            p.language = DEFAULT_LANGUAGE
        if p.output_mode not in (OUTPUT_BESIDE_VIDEO, OUTPUT_FIXED):
            p.output_mode = OUTPUT_BESIDE_VIDEO
        return p

    def save(self, settings: QSettings) -> None:
        for f in dataclasses.fields(self):
            settings.setValue(self._PREFIX + f.name, getattr(self, f.name))
        settings.sync()

    def default_output_dir(self, video_path: str) -> str:
        """Output folder proposed for a newly opened video."""
        if self.output_mode == OUTPUT_FIXED and self.output_folder.strip():
            return self.output_folder.strip()
        return str(Path(video_path).parent / AUTO_OUTPUT_FOLDER)


class PreferencesDialog(QDialog):
    """Settings window. ``preferences()`` returns the edited values."""

    def __init__(
        self,
        prefs: Preferences,
        parent: QWidget | None = None,
        open_models=None,
        open_data=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(tr("환경설정"))
        self.setMinimumWidth(560)

        # ---- general
        self.language = QComboBox()
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.restore_last_video = QCheckBox(tr("시작할 때 마지막으로 작업한 영상 다시 열기"))
        general = QGroupBox(tr("일반"))
        gl = QFormLayout(general)
        gl.addRow(tr("언어 (Language · 语言)"), self.language)
        lang_note = QLabel(tr("언어를 바꾸면 창이 바로 새 언어로 다시 표시됩니다."))
        lang_note.setStyleSheet("color: #777;")
        gl.addRow("", lang_note)
        gl.addRow(self.restore_last_video)

        # ---- output
        self.mode_beside = QRadioButton(
            tr("영상이 있는 폴더 안의 '{folder}' 폴더", folder=AUTO_OUTPUT_FOLDER)
        )
        self.mode_fixed = QRadioButton(tr("항상 이 폴더에 저장:"))
        group = QButtonGroup(self)
        group.addButton(self.mode_beside)
        group.addButton(self.mode_fixed)
        self.output_folder = QLineEdit()
        self.output_folder.setPlaceholderText(tr("결과를 모아 둘 폴더"))
        browse = QPushButton(tr("찾아보기…"))
        browse.clicked.connect(self._browse_folder)
        self.mode_fixed.toggled.connect(self.output_folder.setEnabled)
        self.mode_fixed.toggled.connect(browse.setEnabled)
        fixed_row = QHBoxLayout()
        fixed_row.addWidget(self.mode_fixed)
        fixed_row.addWidget(self.output_folder, 1)
        fixed_row.addWidget(browse)
        self.open_folder_when_done = QCheckBox(tr("영상을 다 만들면 출력 폴더 열기"))
        self.notify_when_done = QCheckBox(
            tr("작업이 끝나면 알림 (알림음, 작업 표시줄/Dock 아이콘 깜빡임)")
        )
        output = QGroupBox(tr("출력"))
        ol = QVBoxLayout(output)
        ol.addWidget(QLabel(tr("새 영상을 열 때 기본 출력 폴더:")))
        ol.addWidget(self.mode_beside)
        ol.addLayout(fixed_row)
        ol.addWidget(self.open_folder_when_done)
        ol.addWidget(self.notify_when_done)

        # ---- processing
        self.keep_awake = QCheckBox(tr("작업 중에는 컴퓨터가 잠자기 모드로 들어가지 않게 하기"))
        self.keep_awake.setToolTip(
            tr("긴 영상을 처리하는 도중 컴퓨터가 잠들면 작업이 멈춥니다. 화면은 꺼질 수 있습니다.")
        )
        processing = QGroupBox(tr("작업"))
        pl = QVBoxLayout(processing)
        pl.addWidget(self.keep_awake)

        # ---- folders
        folders = QGroupBox(tr("폴더"))
        fl = QHBoxLayout(folders)
        models_btn = QPushButton(tr("모델 폴더 열기"))
        data_btn = QPushButton(tr("로그·데이터 폴더 열기"))
        if open_models:
            models_btn.clicked.connect(open_models)
        if open_data:
            data_btn.clicked.connect(open_data)
        fl.addWidget(models_btn)
        fl.addWidget(data_btn)
        fl.addStretch(1)

        # ---- buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr("확인"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("취소"))
        restore = buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults)
        restore.setText(tr("기본값 복원"))
        restore.clicked.connect(lambda: self._load(Preferences()))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        for box in (general, output, processing, folders):
            layout.addWidget(box)
        layout.addWidget(buttons)
        self._load(prefs)

    def _browse_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, tr("출력 폴더 선택"), self.output_folder.text()
        )
        if path:
            self.output_folder.setText(path)

    def _load(self, p: Preferences) -> None:
        self.language.setCurrentIndex(max(0, self.language.findData(p.language)))
        self.restore_last_video.setChecked(p.restore_last_video)
        fixed = p.output_mode == OUTPUT_FIXED
        (self.mode_fixed if fixed else self.mode_beside).setChecked(True)
        self.output_folder.setText(p.output_folder)
        self.output_folder.setEnabled(fixed)
        self.open_folder_when_done.setChecked(p.open_folder_when_done)
        self.notify_when_done.setChecked(p.notify_when_done)
        self.keep_awake.setChecked(p.keep_awake)

    def preferences(self) -> Preferences:
        fixed = self.mode_fixed.isChecked() and bool(self.output_folder.text().strip())
        return Preferences(
            language=self.language.currentData(),
            output_mode=OUTPUT_FIXED if fixed else OUTPUT_BESIDE_VIDEO,
            output_folder=self.output_folder.text().strip(),
            restore_last_video=self.restore_last_video.isChecked(),
            open_folder_when_done=self.open_folder_when_done.isChecked(),
            notify_when_done=self.notify_when_done.isChecked(),
            keep_awake=self.keep_awake.isChecked(),
        )

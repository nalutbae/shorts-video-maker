"""Settings form: one widget per CLI option, mapped to/from ``RunOptions``.

Every option of ``cli/scripts/process_video.py`` has a control here; the
mapping is tested in ``gui/tests/test_gui.py`` so the two stay in sync.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .paths import ensure_core_importable

ensure_core_importable()

from src.app_options import (  # noqa: E402
    POSE_MODELS,
    X264_PRESETS,
    RunOptions,
    format_roi,
)

RESOLUTIONS = [("1080 × 1920 (Full HD)", 1080, 1920), ("720 × 1280 (HD)", 720, 1280)]


def _dspin(
    lo: float, hi: float, step: float, decimals: int = 2, suffix: str = ""
) -> QDoubleSpinBox:
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setSingleStep(step)
    w.setDecimals(decimals)
    if suffix:
        w.setSuffix(suffix)
    return w


def _spin(lo: int, hi: int, step: int = 1, suffix: str = "") -> QSpinBox:
    w = QSpinBox()
    w.setRange(lo, hi)
    w.setSingleStep(step)
    if suffix:
        w.setSuffix(suffix)
    return w


def _tip(widget: QWidget, text: str) -> QWidget:
    widget.setToolTip(text)
    return widget


class OptionsForm(QTabWidget):
    """Tabbed settings form.

    Signals:
        analysisSettingsChanged: settings that need a new detection pass.
        selectionSettingsChanged: settings that need dancer re-selection.
        legacyToggled(bool)
        roiRequested: the user wants to draw the stage region.
        roiChanged(object): new ROI (or None).
    """

    analysisSettingsChanged = Signal()
    selectionSettingsChanged = Signal()
    legacyToggled = Signal(bool)
    roiRequested = Signal()
    roiChanged = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._roi = None
        self.addTab(self._build_output_tab(), tr("출력 · 카메라"))
        self.addTab(self._build_selection_tab(), tr("댄서 선별"))
        self.addTab(self._build_analysis_tab(), tr("분석"))
        self.addTab(self._build_legacy_tab(), tr("레거시 모드"))
        self.set_options(RunOptions())
        self._connect_change_signals()

    # ------------------------------------------------------------- tabs
    def _build_output_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        self.resolution = QComboBox()
        for label, w, h in RESOLUTIONS:
            self.resolution.addItem(label, (w, h))
        self.resolution.addItem(tr("직접 입력"), None)
        self.width_spin = _spin(16, 4320, 2)
        self.height_spin = _spin(16, 7680, 2)
        size_row = QHBoxLayout()
        size_row.addWidget(self.resolution, 1)
        size_row.addWidget(self.width_spin)
        size_row.addWidget(QLabel("×"))
        size_row.addWidget(self.height_spin)
        self.resolution.currentIndexChanged.connect(self._on_resolution_preset)
        self.width_spin.valueChanged.connect(self._sync_resolution_combo)
        self.height_spin.valueChanged.connect(self._sync_resolution_combo)
        form.addRow(tr("출력 해상도"), size_row)

        self.mode_follow = QRadioButton(tr("따라가기 (몸 크기에 맞춤)"))
        self.mode_zoom = QRadioButton(tr("다이내믹 줌 (동작 크기에 따라 줌인/아웃)"))
        self.mode_follow.setToolTip(
            tr("사람의 키와 폭에 여백 비율을 곱한 크기로 화면을 잡습니다. (--disable-zoom)")
        )
        self.mode_zoom.setToolTip(
            tr(
                "사람의 몸 폭 × 줌 배율로 화면 폭을 정합니다. 팔을 펼치면 줌아웃, "
                "모으면 줌인됩니다. (--enable-zoom)"
            )
        )
        group = QButtonGroup(page)
        group.addButton(self.mode_follow)
        group.addButton(self.mode_zoom)
        mode_box = QVBoxLayout()
        mode_box.addWidget(self.mode_follow)
        mode_box.addWidget(self.mode_zoom)
        form.addRow(tr("카메라 모드"), mode_box)

        self.padding_ratio = _tip(
            _dspin(1.0, 5.0, 0.1),
            tr(
                "따라가기 모드에서 사람 크기 대비 화면 크기. 1.0은 여백 없음, "
                "클수록 여백이 많아집니다. (--padding-ratio)"
            ),
        )
        form.addRow(tr("여백 비율"), self.padding_ratio)
        self.zoom_factor = _tip(
            _dspin(1.0, 10.0, 0.1),
            tr("다이내믹 줌 모드에서 몸 폭 대비 화면 폭 배율. (--zoom-factor)"),
        )
        form.addRow(tr("줌 배율"), self.zoom_factor)
        self.smoothing = _tip(
            _dspin(0.0, 3.0, 0.05, suffix=tr(" 초")),
            tr("카메라 이동(패닝)을 얼마나 부드럽게 할지. 클수록 차분합니다. (--smoothing)"),
        )
        form.addRow(tr("이동 부드러움"), self.smoothing)
        self.zoom_smoothing = _tip(
            _dspin(0.0, 5.0, 0.05, suffix=tr(" 초")),
            tr("줌 변화를 얼마나 부드럽게 할지. (--zoom-smoothing)"),
        )
        form.addRow(tr("줌 부드러움"), self.zoom_smoothing)

        self.group_shot = _tip(
            QCheckBox(tr("그룹샷도 만들기 (모든 댄서를 한 화면에)")),
            tr("댄서 전체를 함께 담은 세로 영상을 추가로 만듭니다. (--group-shot)"),
        )
        self.full_length = _tip(
            QCheckBox(tr("모든 영상을 원본 전체 길이로 (편집용 동기화)")),
            tr(
                "각 댄서가 보이는 구간만이 아니라 원본 전체 길이로 출력합니다. "
                "여러 영상을 나란히 편집할 때 싱크가 맞습니다. (--full-length)"
            ),
        )
        self.include_audio = _tip(
            QCheckBox(tr("원본 오디오 포함")),
            tr("원본 영상의 음악을 결과 영상에 넣습니다. (해제 시 --no-audio)"),
        )
        self.debug_video = _tip(
            QCheckBox(tr("디버그 영상 만들기 (검출 결과·카메라 영역 표시)")),
            tr(
                "모든 검출 결과와 각 댄서의 카메라 영역을 표시한 확인용 영상을 만듭니다. "
                "(--debug-video)"
            ),
        )
        for w in (
            self.group_shot,
            self.full_length,
            self.include_audio,
            self.debug_video,
        ):
            form.addRow(w)

        self.crf = _tip(
            _spin(0, 51),
            tr(
                "H.264 화질. 낮을수록 고화질·대용량입니다. 18 ≈ 원본과 구분 어려움, "
                "23 = 일반 화질. (--crf)"
            ),
        )
        form.addRow(tr("화질 (CRF)"), self.crf)
        self.preset = QComboBox()
        self.preset.addItems(X264_PRESETS)
        self.preset.setToolTip(
            tr("인코딩 속도. 느릴수록 같은 화질에서 파일이 작아집니다. (--preset)")
        )
        form.addRow(tr("인코딩 속도"), self.preset)
        return page

    def _build_selection_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        self.auto_dancers = QCheckBox(tr("자동 감지"))
        self.auto_dancers.setToolTip(tr("영상 전체를 보고 댄서 수를 자동으로 판단합니다."))
        self.num_dancers = _tip(
            _spin(1, 20, suffix=tr(" 명")),
            tr("점수가 높은 순으로 이 인원만 댄서로 출력합니다. (--num-dancers)"),
        )
        self.auto_dancers.toggled.connect(lambda on: self.num_dancers.setEnabled(not on))
        row = QHBoxLayout()
        row.addWidget(self.auto_dancers)
        row.addWidget(self.num_dancers)
        row.addStretch(1)
        form.addRow(tr("댄서 수"), row)

        self.min_coverage = _tip(
            _spin(0, 100, 5, suffix=" %"),
            tr(
                "영상 길이 중 이 비율 이상 등장해야 댄서로 인정합니다. 잠깐 지나가는 "
                "스태프 등을 걸러냅니다. 자동 감지일 때만 적용됩니다. (--min-coverage)"
            ),
        )
        form.addRow(tr("최소 등장 비율"), self.min_coverage)

        self.roi_label = QLabel()
        self.roi_button = QPushButton(tr("영역 지정…"))
        self.roi_button.clicked.connect(self.roiRequested)
        self.roi_clear = QPushButton(tr("해제"))
        self.roi_clear.clicked.connect(lambda: self.set_roi(None))
        roi_row = QHBoxLayout()
        roi_row.addWidget(self.roi_label, 1)
        roi_row.addWidget(self.roi_button)
        roi_row.addWidget(self.roi_clear)
        form.addRow(tr("무대 영역"), roi_row)

        note = QLabel(
            tr(
                "관객은 화면 아래쪽에 잘려 보이는 특징으로 자동 제외됩니다. 그래도 관객이 "
                "섞이면 <b>무대 영역</b>을 지정하거나 <b>댄서 수</b>를 직접 정해 주세요.<br>"
                "선별 설정은 분석을 다시 하지 않고 즉시 다시 적용할 수 있습니다."
            )
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #777;")
        form.addRow(note)
        return page

    def _build_analysis_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(POSE_MODELS)
        self.model.setToolTip(
            tr(
                "사람 검출용 YOLO 포즈 모델. n(빠름) < s < m(정확). 처음 사용 시 자동으로 "
                "내려받습니다. (--model)"
            )
        )
        browse = QPushButton(tr("파일…"))
        browse.clicked.connect(self._browse_model)
        row = QHBoxLayout()
        row.addWidget(self.model, 1)
        row.addWidget(browse)
        form.addRow(tr("검출 모델"), row)

        self.imgsz = QComboBox()
        for v in (640, 960, 1280, 1600, 1920):
            self.imgsz.addItem(f"{v}", v)
        self.imgsz.setToolTip(
            tr("검출 해상도. 4K처럼 사람이 작게 나오는 영상은 1280 이상을 권장합니다. (--imgsz)")
        )
        form.addRow(tr("분석 해상도"), self.imgsz)
        self.analysis_stride = _tip(
            _spin(1, 10, suffix=tr(" 프레임마다")),
            tr(
                "N 프레임마다 한 번만 분석해 속도를 높입니다. 사이 프레임은 보간됩니다. "
                "(--analysis-stride)"
            ),
        )
        form.addRow(tr("분석 간격"), self.analysis_stride)
        self.use_cache = _tip(
            QCheckBox(tr("분석 결과 캐시 사용")),
            tr(
                "출력 폴더의 .cache에 분석 결과를 저장해 두고, 같은 영상은 다시 분석하지 "
                "않습니다. (해제 시 --no-cache)"
            ),
        )
        form.addRow(self.use_cache)
        self.reanalyze = _tip(
            QCheckBox(tr("캐시를 무시하고 다시 분석")),
            tr("저장된 분석 결과가 있어도 처음부터 다시 검출합니다. (--reanalyze)"),
        )
        form.addRow(self.reanalyze)
        return page

    def _build_legacy_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.legacy = QCheckBox(tr("레거시(단일 패스) 방식 사용"))
        self.legacy.setToolTip(
            tr(
                "이전 버전의 처리 방식입니다. 한 명이 나오는 영상 비교용으로 남겨 두었습니다. "
                "(--legacy)"
            )
        )
        self.legacy.toggled.connect(self._on_legacy_toggled)
        layout.addWidget(self.legacy)
        note = QLabel(
            tr(
                "여러 명·관객이 있는 영상에는 기본(멀티 댄서) 방식을 권장합니다. "
                "레거시 방식은 오디오를 넣지 않습니다."
            )
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #777;")
        layout.addWidget(note)

        self.legacy_box = QGroupBox(tr("레거시 설정"))
        form = QFormLayout(self.legacy_box)
        self.person_id_enabled = QCheckBox(tr("특정 ID만"))
        self.person_id = _tip(_spin(0, 999), tr("이 ID의 사람만 처리합니다. (--person-id)"))
        self.person_id_enabled.toggled.connect(self.person_id.setEnabled)
        row = QHBoxLayout()
        row.addWidget(self.person_id_enabled)
        row.addWidget(self.person_id)
        row.addStretch(1)
        form.addRow(tr("인물 ID"), row)
        self.confidence = _tip(_dspin(0.05, 1.0, 0.05), tr("검출 신뢰도 하한 (--confidence)"))
        form.addRow(tr("검출 신뢰도"), self.confidence)
        self.max_persons = _tip(_spin(1, 50), tr("동시에 추적할 최대 인원 (--max-persons)"))
        form.addRow(tr("최대 인원"), self.max_persons)
        self.iou_threshold = _tip(
            _dspin(0.05, 1.0, 0.05), tr("겹친 검출을 하나로 볼 IoU 기준 (--iou-threshold)")
        )
        form.addRow(tr("겹침 기준 (IoU)"), self.iou_threshold)
        self.frame_skip = _tip(
            _spin(0, 30), tr("N 프레임씩 건너뛰며 처리 (0 = 전부) (--frame-skip)")
        )
        form.addRow(tr("프레임 건너뛰기"), self.frame_skip)
        self.require_full_body = _tip(
            QCheckBox(tr("전신이 보이는 사람만 추적")), "(--require-full-body)"
        )
        form.addRow(self.require_full_body)
        self.min_body_height_ratio = _tip(
            _dspin(0.05, 1.0, 0.05),
            tr("전신 판단 기준: 화면 높이 대비 사람 키 비율 (--min-body-height-ratio)"),
        )
        form.addRow(tr("최소 키 비율"), self.min_body_height_ratio)
        self.active_track_window = _tip(
            _spin(1, 1000, suffix=tr(" 프레임")),
            tr("사람이 안 보여도 추적을 유지할 프레임 수 (--active-track-window)"),
        )
        form.addRow(tr("추적 유지"), self.active_track_window)
        self.max_missed_frames = _tip(
            _spin(1, 1000, suffix=tr(" 프레임")),
            tr("이 이상 놓치면 추적을 종료 (--max-missed-frames)"),
        )
        form.addRow(tr("최대 미검출"), self.max_missed_frames)
        self.cost_threshold = _tip(
            _dspin(0.0, 1000.0, 5.0, 1),
            tr("추적 매칭 비용 기준. 클수록 느슨하게 매칭 (--cost-threshold)"),
        )
        form.addRow(tr("매칭 비용 기준"), self.cost_threshold)
        self.legacy_model = QComboBox()
        self.legacy_model.setEditable(True)
        self.legacy_model.addItems(["yolov8n.pt", "yolov8s.pt"])
        self.legacy_model.setToolTip(tr("레거시 방식용 YOLO 검출 모델 (--legacy-model)"))
        form.addRow(tr("검출 모델"), self.legacy_model)
        layout.addWidget(self.legacy_box)
        layout.addStretch(1)
        return page

    # ----------------------------------------------------------- helpers
    def _browse_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("YOLO 포즈 모델 선택"), "", tr("PyTorch 모델 (*.pt)")
        )
        if path:
            self.model.setCurrentText(path)

    def _on_resolution_preset(self, index: int) -> None:
        data = self.resolution.itemData(index)
        if data:
            self.width_spin.setValue(data[0])
            self.height_spin.setValue(data[1])

    def _sync_resolution_combo(self) -> None:
        size = (self.width_spin.value(), self.height_spin.value())
        idx = next(
            (i for i in range(self.resolution.count()) if self.resolution.itemData(i) == size),
            self.resolution.count() - 1,
        )
        self.resolution.blockSignals(True)
        self.resolution.setCurrentIndex(idx)
        self.resolution.blockSignals(False)

    def _on_legacy_toggled(self, on: bool) -> None:
        self.legacy_box.setEnabled(on)
        self.legacyToggled.emit(on)

    def _connect_change_signals(self) -> None:
        for w in (self.model, self.legacy_model):
            w.currentTextChanged.connect(self.analysisSettingsChanged)
        self.imgsz.currentIndexChanged.connect(self.analysisSettingsChanged)
        self.analysis_stride.valueChanged.connect(self.analysisSettingsChanged)
        self.use_cache.toggled.connect(self.analysisSettingsChanged)
        self.auto_dancers.toggled.connect(self.selectionSettingsChanged)
        self.num_dancers.valueChanged.connect(self.selectionSettingsChanged)
        self.min_coverage.valueChanged.connect(self.selectionSettingsChanged)

    def set_roi(self, roi) -> None:
        self._roi = tuple(roi) if roi is not None else None
        self.roi_label.setText(tr("전체 화면") if self._roi is None else format_roi(self._roi))
        self.roi_clear.setEnabled(self._roi is not None)
        self.roiChanged.emit(self._roi)
        self.selectionSettingsChanged.emit()

    def roi(self):
        return self._roi

    # ------------------------------------------------- RunOptions mapping
    def apply_to(self, o: RunOptions) -> RunOptions:
        """Write the form values into ``o`` (video/output paths untouched)."""
        o.width = self.width_spin.value()
        o.height = self.height_spin.value()
        o.enable_zoom = self.mode_zoom.isChecked()
        o.zoom_factor = self.zoom_factor.value()
        o.padding_ratio = self.padding_ratio.value()
        o.num_dancers = None if self.auto_dancers.isChecked() else self.num_dancers.value()
        o.min_coverage = self.min_coverage.value() / 100.0
        o.roi = self._roi
        o.group_shot = self.group_shot.isChecked()
        o.full_length = self.full_length.isChecked()
        o.smoothing = self.smoothing.value()
        o.zoom_smoothing = self.zoom_smoothing.value()
        o.model = self.model.currentText().strip()
        o.imgsz = int(self.imgsz.currentData())
        o.analysis_stride = self.analysis_stride.value()
        o.reanalyze = self.reanalyze.isChecked()
        o.use_cache = self.use_cache.isChecked()
        o.include_audio = self.include_audio.isChecked()
        o.debug_video = self.debug_video.isChecked()
        o.crf = self.crf.value()
        o.preset = self.preset.currentText()
        o.legacy = self.legacy.isChecked()
        o.person_id = self.person_id.value() if self.person_id_enabled.isChecked() else None
        o.confidence = self.confidence.value()
        o.max_persons = self.max_persons.value()
        o.iou_threshold = self.iou_threshold.value()
        o.frame_skip = self.frame_skip.value()
        o.require_full_body = self.require_full_body.isChecked()
        o.min_body_height_ratio = self.min_body_height_ratio.value()
        o.active_track_window = self.active_track_window.value()
        o.max_missed_frames = self.max_missed_frames.value()
        o.cost_threshold = self.cost_threshold.value()
        o.legacy_model = self.legacy_model.currentText().strip()
        return o

    def set_options(self, o: RunOptions) -> None:
        self.width_spin.setValue(o.width)
        self.height_spin.setValue(o.height)
        self._sync_resolution_combo()
        (self.mode_zoom if o.enable_zoom else self.mode_follow).setChecked(True)
        self.zoom_factor.setValue(o.zoom_factor)
        self.padding_ratio.setValue(o.padding_ratio)
        self.auto_dancers.setChecked(o.num_dancers is None)
        self.num_dancers.setValue(o.num_dancers or 3)
        self.num_dancers.setEnabled(o.num_dancers is not None)
        self.min_coverage.setValue(round(o.min_coverage * 100))
        self.set_roi(o.roi)
        self.group_shot.setChecked(o.group_shot)
        self.full_length.setChecked(o.full_length)
        self.smoothing.setValue(o.smoothing)
        self.zoom_smoothing.setValue(o.zoom_smoothing)
        self.model.setCurrentText(o.model)
        idx = self.imgsz.findData(o.imgsz)
        if idx < 0:
            self.imgsz.addItem(str(o.imgsz), o.imgsz)
            idx = self.imgsz.count() - 1
        self.imgsz.setCurrentIndex(idx)
        self.analysis_stride.setValue(o.analysis_stride)
        self.reanalyze.setChecked(o.reanalyze)
        self.use_cache.setChecked(o.use_cache)
        self.include_audio.setChecked(o.include_audio)
        self.debug_video.setChecked(o.debug_video)
        self.crf.setValue(o.crf)
        self.preset.setCurrentText(o.preset)
        self.legacy.setChecked(o.legacy)
        self.legacy_box.setEnabled(o.legacy)
        self.person_id_enabled.setChecked(o.person_id is not None)
        self.person_id.setValue(o.person_id or 0)
        self.person_id.setEnabled(o.person_id is not None)
        self.confidence.setValue(o.confidence)
        self.max_persons.setValue(o.max_persons)
        self.iou_threshold.setValue(o.iou_threshold)
        self.frame_skip.setValue(o.frame_skip)
        self.require_full_body.setChecked(o.require_full_body)
        self.min_body_height_ratio.setValue(o.min_body_height_ratio)
        self.active_track_window.setValue(o.active_track_window)
        self.max_missed_frames.setValue(o.max_missed_frames)
        self.cost_threshold.setValue(o.cost_threshold)
        self.legacy_model.setCurrentText(o.legacy_model)

"""Main window of the Shorts Video Maker GUI."""

from __future__ import annotations

import copy
import json
import logging
import time
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .options_form import OptionsForm
from .paths import (
    APP_NAME,
    ORG_NAME,
    ensure_core_importable,
    models_dir,
    resolve_model,
)
from .widgets import ImageView, RoiDialog, bgr_to_qimage
from .worker import JobThread, QtLogHandler

ensure_core_importable()

from src.app_options import RunOptions, run  # noqa: E402
from src.dance_pipeline import PALETTE, PreparedVideo  # noqa: E402
from src.utils.ffmpeg_writer import find_ffmpeg  # noqa: E402
from src.utils.video_utils import (  # noqa: E402
    get_video_info,
    imread_unicode,
    load_video,
    read_frame,
)

logger = logging.getLogger(__name__)

VIDEO_FILTER = "동영상 (*.mp4 *.mov *.m4v *.avi *.mkv *.MP4 *.MOV);;모든 파일 (*)"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".mkv"}

STAGE_LABELS = {
    "model": "모델 준비 중",
    "analyze": "① 분석 중 (사람 검출·추적)",
    "select": "댄서 선별 중",
    "render": "② 쇼츠 영상 만드는 중",
    "legacy": "레거시 방식으로 처리 중",
}


def _fmt_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _open_path(path: str | Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None):
        super().__init__()
        self.setWindowTitle(f"쇼츠 비디오 메이커 {__version__}")
        self.setAcceptDrops(True)
        self.settings = settings or QSettings(ORG_NAME, APP_NAME)

        self.job: JobThread | None = None
        self.prepared: PreparedVideo | None = None
        self.prepared_key: tuple | None = None
        self.prepared_selection: tuple | None = None
        self.frame_image = None  # QImage of a raw frame (for ROI drawing)
        self._stage = ""
        self._stage_started = 0.0

        self._build_ui()
        self._build_menu()
        self._attach_logging()
        self._restore_settings()
        self._update_ffmpeg_status()
        self._refresh_state()

    # =============================================================== UI
    def _build_ui(self) -> None:
        # ---- left: files + options
        self.video_edit = QLineEdit()
        self.video_edit.setPlaceholderText("영상 파일을 선택하거나 창에 끌어다 놓으세요")
        self.video_edit.editingFinished.connect(self._on_video_changed)
        video_btn = QPushButton("찾아보기…")
        video_btn.clicked.connect(self._browse_video)
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("결과를 저장할 폴더")
        self.output_edit.editingFinished.connect(self._invalidate_analysis)
        output_btn = QPushButton("찾아보기…")
        output_btn.clicked.connect(self._browse_output)
        self.video_info = QLabel()
        self.video_info.setStyleSheet("color: #777;")

        files = QGroupBox("파일")
        fl = QVBoxLayout(files)
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("입력 영상"))
        r1.addWidget(self.video_edit, 1)
        r1.addWidget(video_btn)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("출력 폴더"))
        r2.addWidget(self.output_edit, 1)
        r2.addWidget(output_btn)
        fl.addLayout(r1)
        fl.addLayout(r2)
        fl.addWidget(self.video_info)

        self.form = OptionsForm()
        self.form.analysisSettingsChanged.connect(self._invalidate_analysis)
        self.form.selectionSettingsChanged.connect(self._refresh_state)
        self.form.legacyToggled.connect(lambda _: self._refresh_state())
        self.form.roiRequested.connect(self._pick_roi)
        self.form.roiChanged.connect(lambda roi: self.preview.set_roi(roi))

        reset_btn = QPushButton("기본값으로 되돌리기")
        reset_btn.clicked.connect(self._reset_options)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(files)
        ll.addWidget(self.form, 1)
        ll.addWidget(reset_btn, 0, Qt.AlignmentFlag.AlignLeft)
        scroll = QScrollArea()
        scroll.setWidget(left)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(440)

        # ---- right: preview, dancers, actions, progress, results/log
        self.preview = ImageView(placeholder="영상을 선택하면 미리보기가 표시됩니다")

        self.dancer_status = QLabel()
        self.dancer_status.setWordWrap(True)
        self.dancer_list = QListWidget()
        self.dancer_list.setMaximumHeight(150)
        self.dancer_list.itemChanged.connect(lambda _: self._refresh_state())
        self.check_all = QPushButton("전체 선택")
        self.check_all.clicked.connect(lambda: self._set_all_checked(True))
        self.check_none = QPushButton("전체 해제")
        self.check_none.clicked.connect(lambda: self._set_all_checked(False))
        self.reselect_btn = QPushButton("선별 다시 적용")
        self.reselect_btn.setToolTip("분석을 반복하지 않고 '댄서 선별' 설정만 다시 적용합니다.")
        self.reselect_btn.clicked.connect(self._start_reselect)
        self.preview_open_btn = QPushButton("미리보기 크게 보기")
        self.preview_open_btn.clicked.connect(self._open_preview_image)
        dancer_box = QGroupBox("댄서")
        dl = QVBoxLayout(dancer_box)
        dl.addWidget(self.dancer_status)
        dl.addWidget(self.dancer_list)
        dr = QHBoxLayout()
        for b in (self.check_all, self.check_none, self.reselect_btn):
            dr.addWidget(b)
        dr.addStretch(1)
        dr.addWidget(self.preview_open_btn)
        dl.addLayout(dr)

        self.analyze_btn = QPushButton("① 분석 · 댄서 찾기")
        self.analyze_btn.setToolTip(
            "영상 전체에서 사람을 검출·추적하고 댄서를 골라 미리보기를 보여 줍니다. "
            "결과를 확인한 뒤 원하는 댄서만 골라 영상을 만들 수 있습니다."
        )
        self.analyze_btn.clicked.connect(self._start_analysis)
        self.render_btn = QPushButton("② 쇼츠 만들기")
        self.render_btn.setToolTip("분석하지 않았다면 분석부터 자동으로 진행합니다.")
        self.render_btn.clicked.connect(self._start_render)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.clicked.connect(self._cancel_job)
        for b in (self.analyze_btn, self.render_btn):
            b.setMinimumHeight(38)
            f = b.font()
            f.setBold(True)
            b.setFont(f)
        actions = QHBoxLayout()
        actions.addWidget(self.analyze_btn, 1)
        actions.addWidget(self.render_btn, 1)
        actions.addWidget(self.cancel_btn)

        self.stage_label = QLabel("대기 중")
        self.eta_label = QLabel()
        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        prow = QHBoxLayout()
        prow.addWidget(self.stage_label, 1)
        prow.addWidget(self.eta_label)

        self.results = QListWidget()
        self.results.itemDoubleClicked.connect(
            lambda it: _open_path(it.data(Qt.ItemDataRole.UserRole))
        )
        open_file = QPushButton("파일 열기")
        open_file.clicked.connect(self._open_selected_result)
        open_dir = QPushButton("출력 폴더 열기")
        open_dir.clicked.connect(self._open_output_dir)
        results_page = QWidget()
        rl = QVBoxLayout(results_page)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.results)
        rb = QHBoxLayout()
        rb.addWidget(open_file)
        rb.addWidget(open_dir)
        rb.addStretch(1)
        rl.addLayout(rb)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.addTab(results_page, "결과")
        self.bottom_tabs.addTab(self.log_view, "로그")

        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.addWidget(self.preview, 3)
        rlay.addWidget(dancer_box)
        rlay.addLayout(actions)
        rlay.addLayout(prow)
        rlay.addWidget(self.progress)
        rlay.addWidget(self.bottom_tabs, 2)

        self.splitter = QSplitter()
        self.splitter.addWidget(scroll)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(1, 1)
        self.setCentralWidget(self.splitter)
        self.resize(1360, 900)

    def _build_menu(self) -> None:
        m = self.menuBar().addMenu("파일(&F)")
        act = QAction("영상 열기…", self)
        act.setShortcut("Ctrl+O")
        act.triggered.connect(self._browse_video)
        m.addAction(act)
        act = QAction("출력 폴더 열기", self)
        act.triggered.connect(self._open_output_dir)
        m.addAction(act)
        m.addSeparator()
        act = QAction("종료", self)
        act.setMenuRole(QAction.MenuRole.QuitRole)  # macOS: app menu, ⌘Q
        act.setShortcut("Ctrl+Q")
        act.triggered.connect(self.close)
        m.addAction(act)

        t = self.menuBar().addMenu("도구(&T)")
        act = QAction("모델 폴더 열기", self)
        act.triggered.connect(lambda: _open_path(models_dir()))
        t.addAction(act)
        act = QAction("설정 기본값으로 되돌리기", self)
        act.triggered.connect(self._reset_options)
        t.addAction(act)

        h = self.menuBar().addMenu("도움말(&H)")
        act = QAction("사용 방법", self)
        act.triggered.connect(self._show_help)
        h.addAction(act)
        act = QAction("정보", self)
        act.setMenuRole(QAction.MenuRole.AboutRole)  # macOS: app menu
        act.triggered.connect(
            lambda: QMessageBox.about(
                self,
                "정보",
                f"<b>쇼츠 비디오 메이커</b> {__version__}<br>"
                "춤 영상에서 댄서별 세로 쇼츠(9:16)를 자동으로 만듭니다.<br>"
                "처리 엔진은 CLI(<code>cli/</code>)와 동일합니다.",
            )
        )
        h.addAction(act)

    def _attach_logging(self) -> None:
        self.log_handler = QtLogHandler()
        self.log_handler.emitter.message.connect(self._append_log)
        logging.getLogger().addHandler(self.log_handler)

    def _append_log(self, text: str, level: int) -> None:
        if level >= logging.ERROR:
            self.log_view.appendHtml(f'<span style="color:#d33">{_html(text)}</span>')
        elif level >= logging.WARNING:
            self.log_view.appendHtml(f'<span style="color:#c80">{_html(text)}</span>')
        else:
            self.log_view.appendPlainText(text)

    def _update_ffmpeg_status(self) -> None:
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            self.statusBar().showMessage(f"ffmpeg: {ffmpeg}")
        else:
            self.statusBar().showMessage(
                "⚠ ffmpeg를 찾지 못했습니다 — 결과에 오디오가 들어가지 않습니다. "
                "(pip install imageio-ffmpeg 또는 ffmpeg 설치)"
            )

    # ========================================================= options
    def current_options(self) -> RunOptions:
        o = RunOptions(
            video_path=self.video_edit.text().strip(),
            output_dir=self.output_edit.text().strip() or "output",
        )
        return self.form.apply_to(o)

    def _analysis_key(self, o: RunOptions) -> tuple:
        return (
            str(Path(o.video_path).resolve()) if o.video_path else "",
            str(Path(o.output_dir).resolve()),
            Path(o.model).name,
            o.imgsz,
            o.analysis_stride,
            o.use_cache,
        )

    @staticmethod
    def _selection_key(o: RunOptions) -> tuple:
        return (o.num_dancers, round(o.min_coverage, 4), o.roi)

    def analysis_valid(self) -> bool:
        return self.prepared is not None and self.prepared_key == self._analysis_key(
            self.current_options()
        )

    def selection_stale(self) -> bool:
        return self.analysis_valid() and self.prepared_selection != self._selection_key(
            self.current_options()
        )

    def _reset_options(self) -> None:
        self.form.set_options(RunOptions())
        self._invalidate_analysis()

    # ========================================================= files
    def _browse_video(self) -> None:
        start = str(Path(self.video_edit.text()).parent) if self.video_edit.text() else ""
        path, _ = QFileDialog.getOpenFileName(self, "입력 영상 선택", start, VIDEO_FILTER)
        if path:
            self.set_video(path)

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "출력 폴더 선택", self.output_edit.text())
        if path:
            self.output_edit.setText(path)
            self._invalidate_analysis()

    def open_external(self, path: str) -> None:
        """A file given on the command line, dropped on the Dock icon or
        opened with Finder's "Open With"."""
        if not Path(path).is_file() or Path(path).suffix.lower() not in VIDEO_EXTS:
            return
        if self.job is not None:
            self.statusBar().showMessage("작업 중에는 다른 영상을 열 수 없습니다", 5000)
            return
        self.set_video(path)
        self.raise_()
        self.activateWindow()

    def set_video(self, path: str) -> None:
        self.video_edit.setText(path)
        if not self.output_edit.text().strip():
            self.output_edit.setText(str(Path(path).parent / "shorts_output"))
        self._on_video_changed()

    def _on_video_changed(self) -> None:
        self._invalidate_analysis()
        self.frame_image = None
        self.preview.set_image(None)
        self.video_info.clear()
        path = self.video_edit.text().strip()
        if not path:
            return
        if not Path(path).is_file():
            self.video_info.setText("⚠ 파일을 찾을 수 없습니다")
            return
        try:
            cap = load_video(path)
            try:
                info = get_video_info(cap)
            finally:
                cap.release()
            frame = read_frame(path, int(info["frame_count"] * 0.1))
        except Exception as e:
            self.video_info.setText(f"⚠ 영상을 열 수 없습니다: {e}")
            return
        dur = info["frame_count"] / info["fps"] if info["fps"] else 0
        self.video_info.setText(
            f"{info['width']}×{info['height']} · {info['fps']:.2f} fps · {_fmt_time(dur)}"
        )
        if frame is not None:
            self.frame_image = bgr_to_qimage(frame)
            self.preview.set_image(self.frame_image)
            self.preview.set_roi(self.form.roi())

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:  # noqa: N802
        if any(Path(u.toLocalFile()).suffix.lower() in VIDEO_EXTS for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e: QDropEvent) -> None:  # noqa: N802
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if Path(p).suffix.lower() in VIDEO_EXTS:
                if self.job is None:
                    self.set_video(p)
                break

    def _pick_roi(self) -> None:
        if self.frame_image is None:
            QMessageBox.information(self, "무대 영역", "먼저 입력 영상을 선택하세요.")
            return
        dlg = RoiDialog(self.frame_image, self.form.roi(), self)
        if dlg.exec():
            self.form.set_roi(dlg.roi())

    # ======================================================= dancers
    def _invalidate_analysis(self) -> None:
        if self.prepared is not None and not self.analysis_valid():
            self.prepared = None
            self.prepared_key = None
            self.prepared_selection = None
            self.dancer_list.clear()
            if self.frame_image is not None:
                self.preview.set_image(self.frame_image)
        self._refresh_state()

    def _show_prepared(self, prepared: PreparedVideo, options: RunOptions) -> None:
        self.prepared = prepared
        self.prepared_key = self._analysis_key(options)
        self.prepared_selection = self._selection_key(options)
        self.dancer_list.blockSignals(True)
        self.dancer_list.clear()
        fps = prepared.analysis.fps or 30.0
        for d in prepared.dancers:
            b, g, r = PALETTE[d.dancer_id % len(PALETTE)]
            pm = QPixmap(14, 14)
            pm.fill(QColor(r, g, b))
            item = QListWidgetItem(
                QIcon(pm),
                f"댄서 {d.dancer_id}    {d.start / fps:6.1f}초 – {d.end / fps:6.1f}초    "
                f"등장 {d.stats['coverage']:.0%}    전신 {d.stats['full_body_ratio']:.0%}",
            )
            item.setData(Qt.ItemDataRole.UserRole, d.dancer_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.dancer_list.addItem(item)
        self.dancer_list.blockSignals(False)
        if prepared.preview_path:
            img = imread_unicode(prepared.preview_path)
            if img is not None:
                self.preview.set_image(bgr_to_qimage(img))
        self._refresh_state()

    def checked_dancer_ids(self) -> list[int]:
        ids = []
        for i in range(self.dancer_list.count()):
            it = self.dancer_list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                ids.append(int(it.data(Qt.ItemDataRole.UserRole)))
        return ids

    def _set_all_checked(self, on: bool) -> None:
        state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        for i in range(self.dancer_list.count()):
            self.dancer_list.item(i).setCheckState(state)

    def _open_preview_image(self) -> None:
        if self.prepared and self.prepared.preview_path:
            _open_path(self.prepared.preview_path)

    # ========================================================== state
    def _refresh_state(self) -> None:
        running = self.job is not None
        o = self.current_options()
        legacy = o.legacy
        has_video = bool(o.video_path)
        valid = self.analysis_valid()
        stale = self.selection_stale()

        self.form.setEnabled(not running)
        self.video_edit.setEnabled(not running)
        self.output_edit.setEnabled(not running)
        self.analyze_btn.setEnabled(not running and has_video and not legacy)
        self.render_btn.setEnabled(not running and has_video)
        self.cancel_btn.setEnabled(running)
        dancers_on = not running and valid and not legacy
        self.dancer_list.setEnabled(dancers_on and not stale)
        for b in (self.check_all, self.check_none):
            b.setEnabled(dancers_on and not stale and self.dancer_list.count() > 0)
        self.reselect_btn.setEnabled(dancers_on and stale)
        self.preview_open_btn.setEnabled(
            bool(valid and self.prepared and self.prepared.preview_path)
        )

        if legacy:
            self.dancer_status.setText(
                "레거시 모드에서는 댄서 선별을 사용하지 않습니다. '② 쇼츠 만들기'를 누르세요."
            )
        elif not valid:
            self.dancer_status.setText(
                "'① 분석 · 댄서 찾기'를 누르면 영상 속 댄서를 찾아 여기에 보여 줍니다. "
                "바로 '② 쇼츠 만들기'를 눌러도 됩니다(모든 댄서 출력)."
            )
        elif not self.prepared.dancers:
            self.dancer_status.setText(
                "⚠ 댄서를 찾지 못했습니다. '댄서 선별' 탭에서 댄서 수를 직접 지정하거나 "
                "최소 등장 비율을 낮춘 뒤 '선별 다시 적용'을 눌러 보세요."
            )
        elif stale:
            self.dancer_status.setText(
                "⚠ 선별 설정이 바뀌었습니다. '선별 다시 적용'을 누르세요 "
                "(쇼츠 만들기를 누르면 자동으로 다시 적용 후 모든 댄서를 만듭니다)."
            )
        else:
            n = len(self.prepared.dancers)
            k = len(self.checked_dancer_ids())
            self.dancer_status.setText(
                f"댄서 {n}명을 찾았습니다 (번호는 왼쪽부터). 만들 댄서를 체크하세요 — "
                f"{k}명 선택됨. 회색 박스는 제외된 사람(관객 등)입니다."
            )

    # =========================================================== jobs
    def _start_job(self, fn, on_success) -> None:
        self.job = JobThread(fn, self)
        self.job.progressed.connect(self._on_progress)
        self.job.succeeded.connect(on_success)
        self.job.failed.connect(self._on_failed)
        self.job.cancelled.connect(self._on_cancelled)
        self.job.finished.connect(self._on_job_finished)
        self._stage = ""
        self.progress.setRange(0, 0)
        self.stage_label.setText("시작하는 중…")
        self.eta_label.clear()
        self._refresh_state()
        self.job.start()

    def _validated_options(self) -> RunOptions | None:
        o = self.current_options()
        try:
            o.validate()
            if not Path(o.video_path).is_file():
                raise ValueError(f"입력 영상을 찾을 수 없습니다: {o.video_path}")
        except ValueError as e:
            QMessageBox.warning(self, "설정 확인", str(e))
            return None
        Path(o.output_dir).mkdir(parents=True, exist_ok=True)
        return copy.deepcopy(o)

    def _start_analysis(self) -> None:
        o = self._validated_options()
        if o is None:
            return
        self.bottom_tabs.setCurrentWidget(self.log_view)

        def job(progress):
            progress("model", 0, 0)
            o.model = resolve_model(o.model)
            proc = o.build_multi_dancer_processor()
            prepared = proc.prepare(
                o.video_path, o.output_dir, o.use_cache, o.reanalyze, progress=progress
            )
            return prepared, o

        self._start_job(job, lambda res: self._show_prepared(*res))

    def _start_reselect(self) -> None:
        if self.prepared is None:
            return
        o = self.current_options()
        prepared = self.prepared

        def job(progress):
            proc = o.build_multi_dancer_processor()
            proc.select_dancers(prepared, progress=progress)
            return prepared, o

        self._start_job(job, lambda res: self._show_prepared(*res))

    def _start_render(self) -> None:
        o = self._validated_options()
        if o is None:
            return
        if o.legacy:
            self._start_legacy(o)
            return
        prepared = self.prepared if self.analysis_valid() else None
        reselect = prepared is not None and self.selection_stale()
        dancer_ids = None
        if prepared is not None and not reselect:
            ids = self.checked_dancer_ids()
            if not ids:
                QMessageBox.warning(self, "댄서 선택", "만들 댄서를 한 명 이상 체크하세요.")
                return
            if len(ids) < len(prepared.dancers):
                dancer_ids = ids
        self.results.clear()
        self.bottom_tabs.setCurrentWidget(self.log_view)

        def job(progress):
            nonlocal prepared
            if prepared is None:
                progress("model", 0, 0)
                o.model = resolve_model(o.model)
            proc = o.build_multi_dancer_processor()
            if prepared is None:
                prepared = proc.prepare(
                    o.video_path,
                    o.output_dir,
                    o.use_cache,
                    o.reanalyze,
                    progress=progress,
                )
            elif reselect:
                proc.select_dancers(prepared, progress=progress)
            results = proc.render_prepared(
                prepared, dancer_ids, debug_video=o.debug_video, progress=progress
            )
            return prepared, o, results

        self._start_job(job, self._on_rendered)

    def _start_legacy(self, o: RunOptions) -> None:
        self.results.clear()
        self.bottom_tabs.setCurrentWidget(self.log_view)

        def job(progress):
            progress("model", 0, 0)
            o.legacy_model = resolve_model(o.legacy_model)
            return None, o, run(o, progress=progress)

        self._start_job(job, self._on_rendered)

    def _cancel_job(self) -> None:
        if self.job is not None:
            self.job.cancel()
            self.stage_label.setText("취소하는 중… (진행 중인 프레임을 마무리합니다)")
            self.cancel_btn.setEnabled(False)

    # ------------------------------------------------------ job events
    def _on_progress(self, stage: str, done: int, total: int) -> None:
        now = time.monotonic()
        if stage != self._stage:
            self._stage = stage
            self._stage_started = now
        label = STAGE_LABELS.get(stage, stage)
        if total > 0:
            self.progress.setRange(0, total)
            self.progress.setValue(min(done, total))
            self.progress.setFormat(f"%p%  ({done}/{total})")
            elapsed = now - self._stage_started
            if done > 0 and elapsed > 2:
                remaining = elapsed / done * (total - done)
                self.eta_label.setText(f"남은 시간 약 {_fmt_time(remaining)}")
            else:
                self.eta_label.clear()
        else:
            self.progress.setRange(0, 0)
            self.eta_label.clear()
        self.stage_label.setText(label)

    def _on_rendered(self, res) -> None:
        prepared, o, results = res
        if prepared is not None:
            self._show_prepared(prepared, o)
        self.results.clear()
        paths = dict(results)
        if o.debug_video and prepared is not None:
            dbg = prepared.output_dir / f"{prepared.stem}_debug.mp4"
            if dbg.exists():
                paths["debug"] = str(dbg)
        for name, path in paths.items():
            item = QListWidgetItem(f"{_result_label(name)}    {path}")
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.results.addItem(item)
        self.bottom_tabs.setCurrentIndex(0)
        if results:
            self.stage_label.setText(f"완료 — 영상 {len(results)}개를 만들었습니다")
        else:
            self.stage_label.setText("완료 — 만들어진 영상이 없습니다 (로그를 확인하세요)")

    def _on_failed(self, message: str, details: str) -> None:
        self.stage_label.setText("오류가 발생했습니다")
        self.log_view.appendPlainText(details)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle("오류")
        box.setText(f"처리 중 오류가 발생했습니다.\n\n{message}")
        box.setDetailedText(details)
        box.exec()

    def _on_cancelled(self) -> None:
        self.stage_label.setText("취소되었습니다 (미완성 파일은 삭제됨)")

    def _on_job_finished(self) -> None:
        self.job = None
        if self.progress.maximum() == 0:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
        self.eta_label.clear()
        self._refresh_state()

    # ======================================================== results
    def _open_selected_result(self) -> None:
        it = self.results.currentItem() or (self.results.item(0) if self.results.count() else None)
        if it is not None:
            _open_path(it.data(Qt.ItemDataRole.UserRole))

    def _open_output_dir(self) -> None:
        d = self.output_edit.text().strip()
        if d and Path(d).is_dir():
            _open_path(d)

    def _show_help(self) -> None:
        QMessageBox.information(
            self,
            "사용 방법",
            "<ol>"
            "<li><b>입력 영상</b>을 선택하거나 창에 끌어다 놓습니다.</li>"
            "<li><b>① 분석 · 댄서 찾기</b>: 영상 전체를 분석해 댄서를 찾습니다. "
            "결과는 출력 폴더에 캐시되어 다음에는 바로 불러옵니다.</li>"
            "<li>미리보기에서 댄서 번호를 확인하고 만들 댄서를 체크합니다. 관객이 섞이면 "
            "'댄서 선별' 탭에서 무대 영역이나 댄서 수를 정하고 <b>선별 다시 적용</b>.</li>"
            "<li><b>② 쇼츠 만들기</b>: 댄서별 9:16 세로 영상(+ 선택 시 그룹샷)이 "
            "오디오와 함께 저장됩니다.</li>"
            "</ol>"
            "카메라 움직임·화질 등 출력 설정은 분석을 다시 하지 않고 바꿀 수 있습니다.",
        )

    # ======================================================= settings
    def _restore_settings(self) -> None:
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        state = self.settings.value("splitter")
        if state is not None:
            self.splitter.restoreState(state)
        raw = self.settings.value("options")
        if raw:
            try:
                o = RunOptions.from_dict(json.loads(str(raw)))
                o.reanalyze = False  # one-shot flag, never restored
                self.form.set_options(o)
                self.output_edit.setText(o.output_dir if o.output_dir != "output" else "")
                if o.video_path and Path(o.video_path).is_file():
                    self.video_edit.setText(o.video_path)
                    QTimer.singleShot(0, self._on_video_changed)
            except Exception as e:  # corrupt settings: start fresh
                logger.warning(f"Ignoring saved settings: {e}")

    def save_settings(self) -> None:
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("splitter", self.splitter.saveState())
        self.settings.setValue("options", json.dumps(self.current_options().to_dict()))
        self.settings.sync()

    def closeEvent(self, e: QCloseEvent) -> None:  # noqa: N802
        if self.job is not None:
            answer = QMessageBox.question(
                self,
                "종료",
                "작업이 진행 중입니다. 취소하고 종료할까요?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            self.job.cancel()
            self.job.wait(30000)
        self.save_settings()
        logging.getLogger().removeHandler(self.log_handler)
        super().closeEvent(e)


def _result_label(name: str) -> str:
    if name.startswith("dancer_"):
        return f"댄서 {name.split('_', 1)[1]}"
    if name.startswith("person_"):
        return f"인물 {name.split('_', 1)[1]}"
    return {"group": "그룹샷", "debug": "디버그"}.get(name, name)


def _html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

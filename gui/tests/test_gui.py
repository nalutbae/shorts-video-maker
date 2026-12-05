"""Headless tests of the GUI (run with QT_QPA_PLATFORM=offscreen)."""

import dataclasses
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, QSettings, Qt
from PySide6.QtGui import QImage, QMouseEvent

from shorts_gui import paths
from shorts_gui.options_form import OptionsForm
from shorts_gui.widgets import RoiCanvas, bgr_to_qimage
from shorts_gui.worker import JobThread
from src.app_options import RunOptions
from src.dance_pipeline import MultiDancerProcessor
from src.scene_analyzer import HIST_DIM, SceneAnalysis
from src.utils.ffmpeg_writer import ffmpeg_available

NOT_IN_FORM = {"video_path", "output_dir", "dancer_ids", "extra"}


def non_default_options() -> RunOptions:
    """A RunOptions where every form-controlled field differs from default."""
    return RunOptions(
        width=720,
        height=1280,
        enable_zoom=True,
        zoom_factor=2.5,
        padding_ratio=1.8,
        num_dancers=4,
        min_coverage=0.35,
        roi=(0.1, 0.0, 0.9, 0.85),
        group_shot=True,
        full_length=True,
        smoothing=0.5,
        zoom_smoothing=1.25,
        model="yolov8s-pose.pt",
        imgsz=960,
        analysis_stride=2,
        reanalyze=True,
        use_cache=False,
        include_audio=False,
        debug_video=True,
        crf=23,
        preset="medium",
        legacy=True,
        person_id=3,
        confidence=0.65,
        max_persons=7,
        iou_threshold=0.45,
        frame_skip=2,
        require_full_body=True,
        min_body_height_ratio=0.7,
        active_track_window=90,
        max_missed_frames=45,
        cost_threshold=85.0,
        legacy_model="yolov8s.pt",
    )


class TestOptionsForm:
    def test_every_option_has_a_control(self, qapp):
        default, custom = RunOptions(), non_default_options()
        for f in dataclasses.fields(RunOptions):
            if f.name in NOT_IN_FORM:
                continue
            assert getattr(default, f.name) != getattr(custom, f.name), (
                f"test data must change '{f.name}'"
            )

    def test_round_trip(self, qapp):
        form = OptionsForm()
        custom = non_default_options()
        form.set_options(custom)
        assert form.apply_to(RunOptions()) == custom

    def test_defaults_round_trip(self, qapp):
        form = OptionsForm()
        assert form.apply_to(RunOptions()) == RunOptions()

    def test_auto_dancers_maps_to_none(self, qapp):
        form = OptionsForm()
        form.auto_dancers.setChecked(False)
        form.num_dancers.setValue(2)
        assert form.apply_to(RunOptions()).num_dancers == 2
        form.auto_dancers.setChecked(True)
        assert form.apply_to(RunOptions()).num_dancers is None

    def test_resolution_preset(self, qapp):
        form = OptionsForm()
        form.resolution.setCurrentIndex(1)
        o = form.apply_to(RunOptions())
        assert (o.width, o.height) == (720, 1280)


class TestRoiCanvas:
    def test_drag_creates_normalised_roi(self, qapp):
        canvas = RoiCanvas()
        canvas.resize(400, 225)
        canvas.set_image(bgr_to_qimage(np.zeros((90, 160, 3), np.uint8)))
        got = []
        canvas.roiChanged.connect(got.append)

        def mouse(kind, x, y):
            ev = QMouseEvent(
                kind,
                QPointF(x, y),
                QPointF(x, y),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            {
                QEvent.Type.MouseButtonPress: canvas.mousePressEvent,
                QEvent.Type.MouseMove: canvas.mouseMoveEvent,
                QEvent.Type.MouseButtonRelease: canvas.mouseReleaseEvent,
            }[kind](ev)

        mouse(QEvent.Type.MouseButtonPress, 0, 0)
        mouse(QEvent.Type.MouseMove, 200, 100)
        mouse(QEvent.Type.MouseButtonRelease, 400, 180)
        x1, y1, x2, y2 = canvas.roi()
        assert (x1, y1, x2) == (0.0, 0.0, 1.0)
        assert y2 == pytest.approx(0.8, abs=0.01)
        assert got and got[-1] == canvas.roi()

    def test_bgr_conversion(self, qapp):
        img = np.zeros((2, 3, 3), np.uint8)
        img[..., 2] = 255  # red in BGR
        q = bgr_to_qimage(img)
        assert isinstance(q, QImage) and q.pixelColor(1, 1).red() == 255


class TestJobThread:
    def test_success(self, qapp, wait_until):
        job = JobThread(lambda progress: (progress("render", 1, 1), 42)[1])
        got, stages = [], []
        job.succeeded.connect(got.append)
        job.progressed.connect(lambda s, d, t: stages.append(s))
        job.start()
        assert wait_until(lambda: got)
        job.wait()
        assert got == [42] and stages == ["render"]

    def test_failure(self, qapp, wait_until):
        def boom(progress):
            raise ValueError("bad input")

        job = JobThread(boom)
        errors = []
        job.failed.connect(lambda msg, details: errors.append(msg))
        job.start()
        assert wait_until(lambda: errors)
        job.wait()
        assert errors == ["bad input"]

    def test_cancel(self, qapp, wait_until):
        def slow(progress):
            for i in range(1000):
                progress("render", i, 1000)
                QThreadSleep(0.005)
            return "done"

        job = JobThread(slow)
        cancelled, done = [], []
        job.cancelled.connect(lambda: cancelled.append(True))
        job.succeeded.connect(done.append)
        job.start()
        wait_until(lambda: False, timeout=0.1)
        job.cancel()
        assert wait_until(lambda: cancelled)
        job.wait()
        assert not done


def QThreadSleep(sec):  # noqa: N802
    import time

    time.sleep(sec)


class TestPaths:
    def test_find_model_in_user_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(paths, "models_dir", lambda: tmp_path)
        (tmp_path / "custom-pose.pt").write_bytes(b"x")
        assert paths.find_model("custom-pose.pt") == tmp_path / "custom-pose.pt"
        assert paths.find_model(str(tmp_path / "custom-pose.pt")) is not None
        assert paths.find_model(str(tmp_path / "missing.pt")) is None

    def test_repository_model_is_found(self):
        # cli/yolov8n-pose.pt ships with the repository
        assert paths.find_model("yolov8n-pose.pt") is not None

    def test_missing_absolute_model_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            paths.resolve_model(str(tmp_path / "nope.pt"))


# --------------------------------------------------------------- window
W, H, N = 640, 360, 45


def _synthetic_video(path: Path) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (W, H))
    for i in range(N):
        frame = np.full((H, W, 3), 40, np.uint8)
        cv2.rectangle(frame, (150 + i, 100), (200 + i, 280), (0, 200, 255), -1)
        cv2.rectangle(frame, (420, 100), (470, 280), (255, 120, 0), -1)
        writer.write(frame)
    writer.release()


def _synthetic_analysis(video: Path) -> SceneAnalysis:
    rows = []
    for f in range(N):
        for tid, cx, colour in ((1, 175 + f, 3), (2, 445, 40)):
            bbox = np.array([cx - 25, 100, cx + 25, 280], np.float32)
            kp = np.zeros((17, 3), np.float32)
            kp[:, 0] = cx
            kp[:, 1] = np.linspace(100, 280, 17)
            kp[:, 2] = 0.9
            hist = np.full(HIST_DIM, 0.002, np.float32)
            hist[colour] = 1.0
            rows.append((f, tid, bbox, kp, hist / hist.sum()))
    n = len(rows)
    return SceneAnalysis(
        video_path=str(video),
        frame_count=N,
        fps=30.0,
        width=W,
        height=H,
        analyzed_frames=np.arange(N, dtype=np.int32),
        frame_idx=np.array([r[0] for r in rows], np.int32),
        track_id=np.array([r[1] for r in rows], np.int32),
        bbox=np.array([r[2] for r in rows]),
        conf=np.full(n, 0.9, np.float32),
        keypoints=np.array([r[3] for r in rows]),
        hist=np.array([r[4] for r in rows]),
    )


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    from shorts_gui import main_window

    video = tmp_path / "무대 영상.mp4"  # non-ASCII name on purpose
    _synthetic_video(video)
    analysis = _synthetic_analysis(video)
    monkeypatch.setattr(main_window, "resolve_model", lambda name: name)
    monkeypatch.setattr(MultiDancerProcessor, "analyze", lambda self, *a, **k: analysis)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    w = main_window.MainWindow(settings)
    form = w.form
    form.width_spin.setValue(216)
    form.height_spin.setValue(384)
    form.include_audio.setChecked(False)
    w.output_edit.setText(str(tmp_path / "out"))
    w.set_video(str(video))
    yield w
    w.close()
    w.deleteLater()


class TestMainWindow:
    def test_video_loaded(self, window):
        assert window.preview.has_image()
        assert "640×360" in window.video_info.text()
        assert window.analyze_btn.isEnabled() and window.render_btn.isEnabled()

    def test_analyze_lists_dancers(self, window, wait_until):
        window.analyze_btn.click()
        assert wait_until(lambda: window.job is None and window.prepared is not None)
        assert window.dancer_list.count() == 2
        assert window.checked_dancer_ids() == [0, 1]
        assert window.analysis_valid() and not window.selection_stale()

    def test_selection_change_marks_stale_and_reselects(self, window, wait_until):
        window.analyze_btn.click()
        assert wait_until(lambda: window.job is None and window.prepared is not None)
        window.form.auto_dancers.setChecked(False)
        window.form.num_dancers.setValue(1)
        assert window.selection_stale() and window.reselect_btn.isEnabled()
        window.reselect_btn.click()
        assert wait_until(lambda: window.job is None and not window.selection_stale())
        assert window.dancer_list.count() == 1

    def test_analysis_setting_change_invalidates(self, window, wait_until):
        window.analyze_btn.click()
        assert wait_until(lambda: window.job is None and window.prepared is not None)
        window.form.analysis_stride.setValue(3)
        assert window.prepared is None and window.dancer_list.count() == 0

    @pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
    def test_render_checked_dancers_only(self, window, wait_until, tmp_path):
        window.form.group_shot.setChecked(True)
        window.analyze_btn.click()
        assert wait_until(lambda: window.job is None and window.prepared is not None)
        window.dancer_list.item(0).setCheckState(Qt.CheckState.Unchecked)
        window.render_btn.click()
        assert wait_until(lambda: window.job is None, timeout=60)
        out = tmp_path / "out"
        names = sorted(p.name for p in out.glob("*.mp4"))
        assert names == ["무대 영상_dancer_1.mp4", "무대 영상_group.mp4"]
        assert window.results.count() == 2
        assert "완료" in window.stage_label.text()

    @pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
    def test_render_without_analysis_runs_everything(self, window, wait_until, tmp_path):
        window.render_btn.click()
        assert wait_until(lambda: window.job is None, timeout=60)
        names = sorted(p.name for p in (tmp_path / "out").glob("*_dancer_*.mp4"))
        assert len(names) == 2
        assert window.dancer_list.count() == 2  # dancer list filled afterwards

    def test_settings_persist(self, window, tmp_path, qapp):
        window.form.crf.setValue(26)
        window.form.set_roi((0.0, 0.0, 1.0, 0.8))
        window.save_settings()
        from shorts_gui.main_window import MainWindow

        again = MainWindow(QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat))
        o = again.current_options()
        assert o.crf == 26 and o.roi == (0.0, 0.0, 1.0, 0.8)
        assert o.video_path == window.current_options().video_path
        again.close()

    def test_invalid_options_are_reported(self, window, monkeypatch):
        from PySide6.QtWidgets import QMessageBox

        shown = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
        window.form.width_spin.setValue(215)  # odd width is not allowed
        window.render_btn.click()
        assert shown and window.job is None


class TestPlatformIntegration:
    def test_file_open_event_is_forwarded(self, qapp, tmp_path):
        from PySide6.QtGui import QFileOpenEvent
        from PySide6.QtWidgets import QApplication

        received = []
        qapp.fileOpenRequested.connect(received.append)
        try:
            path = str(tmp_path / "clip.mov")
            QApplication.sendEvent(qapp, QFileOpenEvent(path))
            assert received == [path]
            assert qapp.take_pending_files() == [path]
            assert qapp.take_pending_files() == []
        finally:
            qapp.fileOpenRequested.disconnect(received.append)

    def test_open_external_loads_videos_only(self, window, tmp_path):
        other = tmp_path / "두번째.mp4"
        _synthetic_video(other)
        window.open_external(str(tmp_path / "notes.txt"))
        window.open_external(str(tmp_path / "missing.mp4"))
        assert window.video_edit.text().endswith("무대 영상.mp4")
        window.open_external(str(other))
        assert window.video_edit.text() == str(other)

    def test_app_data_dir_override_and_platform_default(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHORTS_APP_DATA", str(tmp_path / "data"))
        assert paths.app_data_dir() == tmp_path / "data"
        assert (tmp_path / "data").is_dir()
        monkeypatch.delenv("SHORTS_APP_DATA")
        monkeypatch.setattr(paths.Path, "home", lambda: tmp_path)
        monkeypatch.setattr(paths.sys, "platform", "darwin")
        expected = tmp_path / "Library" / "Application Support" / paths.APP_NAME
        assert paths.app_data_dir() == expected

    def test_icon_asset_exists(self):
        assert paths.asset_path("icon.png").is_file()

    def test_keep_awake_runs_and_cleans_up(self):
        import subprocess
        import sys

        from shorts_gui.power import keep_awake

        with keep_awake():
            if sys.platform == "darwin":
                out = subprocess.run(
                    ["pgrep", "-f", "caffeinate -i -w"], capture_output=True, text=True
                ).stdout
                assert out.strip()
        # no exception and nothing left to clean up on any platform

    def test_writable_cwd_keeps_file_arguments(self, tmp_path, monkeypatch):
        import os

        from shorts_gui import app

        video = tmp_path / "v.mp4"
        video.write_bytes(b"")
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SHORTS_APP_DATA", str(tmp_path / "data"))
        argv = ["prog", "v.mp4", "--self-test"]
        app._use_writable_cwd(argv)
        try:
            assert argv == ["prog", str(video), "--self-test"]
            assert Path(os.getcwd()).resolve() == (tmp_path / "data").resolve()
        finally:
            os.chdir(tmp_path)


class TestPreferences:
    def test_save_load_round_trip(self, tmp_path):
        from shorts_gui.preferences import OUTPUT_FIXED, Preferences

        settings = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
        p = Preferences(
            language="zh",
            output_mode=OUTPUT_FIXED,
            output_folder=str(tmp_path / "all"),
            restore_last_video=False,
            open_folder_when_done=True,
            notify_when_done=False,
            keep_awake=False,
        )
        p.save(settings)
        again = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
        assert Preferences.load(again) == p

    def test_defaults_and_bad_values(self, tmp_path):
        from shorts_gui.preferences import Preferences

        settings = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
        assert Preferences.load(settings) == Preferences()
        assert Preferences().language == "ko"
        settings.setValue("preferences/language", "xx")
        settings.setValue("preferences/output_mode", "bogus")
        p = Preferences.load(settings)
        assert p.language == "ko" and p.output_mode == "beside_video"

    def test_dialog_round_trip(self, qapp, tmp_path):
        from shorts_gui.preferences import OUTPUT_FIXED, Preferences, PreferencesDialog

        p = Preferences(
            language="en",
            output_mode=OUTPUT_FIXED,
            output_folder=str(tmp_path),
            open_folder_when_done=True,
            keep_awake=False,
        )
        dlg = PreferencesDialog(p)
        assert dlg.preferences() == p
        dlg.mode_beside.setChecked(True)
        assert dlg.preferences().output_mode == "beside_video"
        # "fixed" without a folder falls back to beside-video
        dlg.mode_fixed.setChecked(True)
        dlg.output_folder.clear()
        assert dlg.preferences().output_mode == "beside_video"

    def test_default_output_dir(self, tmp_path):
        from shorts_gui.preferences import OUTPUT_FIXED, Preferences

        video = str(tmp_path / "a" / "v.mp4")
        assert Preferences().default_output_dir(video) == str(tmp_path / "a" / "shorts_output")
        fixed = Preferences(output_mode=OUTPUT_FIXED, output_folder=str(tmp_path / "all"))
        assert fixed.default_output_dir(video) == str(tmp_path / "all")


class TestWindowPreferences:
    def test_output_folder_follows_the_video_until_changed_by_hand(self, qapp, tmp_path):
        from shorts_gui.main_window import MainWindow

        w = MainWindow(QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
        try:
            (tmp_path / "a").mkdir()
            (tmp_path / "b").mkdir()
            v1, v2 = tmp_path / "a" / "1.mp4", tmp_path / "b" / "2.mp4"
            _synthetic_video(v1)
            _synthetic_video(v2)
            w.set_video(str(v1))
            assert w.output_edit.text() == str(tmp_path / "a" / "shorts_output")
            w.set_video(str(v2))  # follows the new video's folder
            assert w.output_edit.text() == str(tmp_path / "b" / "shorts_output")
            w.output_edit.setText(str(tmp_path / "mine"))  # chosen by hand: kept
            w.set_video(str(v1))
            assert w.output_edit.text() == str(tmp_path / "mine")
        finally:
            w.close()
            w.deleteLater()

    def test_fixed_output_folder_preference(self, qapp, tmp_path):
        from shorts_gui.main_window import MainWindow
        from shorts_gui.preferences import OUTPUT_FIXED, Preferences

        settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
        Preferences(output_mode=OUTPUT_FIXED, output_folder=str(tmp_path / "all")).save(settings)
        w = MainWindow(settings)
        try:
            video = tmp_path / "v.mp4"
            _synthetic_video(video)
            w.set_video(str(video))
            assert w.output_edit.text() == str(tmp_path / "all")
        finally:
            w.close()
            w.deleteLater()

    def test_restore_last_video_can_be_turned_off(self, qapp, tmp_path, wait_until):
        from shorts_gui.main_window import MainWindow
        from shorts_gui.preferences import Preferences

        settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
        video = tmp_path / "v.mp4"
        _synthetic_video(video)
        w = MainWindow(settings)
        w.set_video(str(video))
        w.close()
        w.deleteLater()
        again = MainWindow(settings)
        assert again.video_edit.text() == str(video)
        again.close()
        again.deleteLater()
        Preferences(restore_last_video=False).save(settings)
        third = MainWindow(settings)
        assert third.video_edit.text() == ""
        third.close()
        third.deleteLater()

    def test_keep_awake_preference_reaches_the_job(self, window, wait_until):
        window.prefs.keep_awake = False
        window.analyze_btn.click()
        assert window.job is not None and window.job._keep_awake is False
        assert wait_until(lambda: window.job is None)

    def test_open_folder_and_notify_after_render(self, window, wait_until, monkeypatch):
        from shorts_gui import main_window

        opened, beeps = [], []
        monkeypatch.setattr(main_window, "_open_path", lambda p: opened.append(str(p)))
        monkeypatch.setattr(main_window.QApplication, "beep", lambda: beeps.append(1))
        window.prefs.open_folder_when_done = True
        window.prefs.notify_when_done = True
        if not ffmpeg_available():
            pytest.skip("ffmpeg not installed")
        window.render_btn.click()
        assert wait_until(lambda: window.job is None, timeout=60)
        assert window.results.count() >= 1
        assert window.output_edit.text() in opened and beeps


class TestLanguageSwitch:
    def test_switch_rebuilds_window_in_new_language(self, qapp, tmp_path, wait_until, monkeypatch):
        from shorts_gui import main_window
        from shorts_gui.app import WindowManager, apply_language

        video = tmp_path / "v.mp4"
        _synthetic_video(video)
        analysis = _synthetic_analysis(video)
        monkeypatch.setattr(main_window, "resolve_model", lambda name: name)
        monkeypatch.setattr(MultiDancerProcessor, "analyze", lambda self, *a, **k: analysis)
        settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
        manager = WindowManager(qapp, settings)
        try:
            first = manager.open()
            first.output_edit.setText(str(tmp_path / "out"))
            first.set_video(str(video))
            first.analyze_btn.click()
            assert wait_until(lambda: first.job is None and first.prepared is not None)
            first.dancer_list.item(0).setCheckState(Qt.CheckState.Unchecked)
            assert first.analyze_btn.text() == "① 분석 · 댄서 찾기"

            first.set_language("en")
            second = manager.window
            assert second is not first
            assert second.analyze_btn.text() == "① Analyse · find dancers"
            assert second.windowTitle().startswith("Shorts Video Maker")
            # work in progress is carried over
            assert second.video_edit.text() == str(video)
            assert second.analysis_valid() and second.dancer_list.count() == 2
            assert second.checked_dancer_ids() == [1]
            assert second.preview.has_image()
            qapp.processEvents()  # deferred restore must not reset anything
            assert second.analysis_valid()
            assert manager.window.prefs.language == "en"

            second.set_language("zh")
            assert manager.window.analyze_btn.text() == "① 分析 · 查找舞者"
        finally:
            apply_language(qapp, "ko")
            manager.window.close()

    def test_language_menu_is_disabled_while_a_job_runs(self, window, wait_until):
        window.analyze_btn.click()
        assert not window.language_menu.isEnabled()
        assert wait_until(lambda: window.job is None)
        assert window.language_menu.isEnabled()


class TestAboutAndHelp:
    @pytest.mark.parametrize("lang", ["ko", "en", "zh"])
    def test_about_shows_version_developer_and_license(self, qapp, lang):
        from shorts_gui import __version__, i18n
        from shorts_gui.dialogs import AboutDialog

        i18n.set_language(lang)
        dlg = AboutDialog()
        text = dlg.text.text()
        assert __version__ in text
        assert "서도영" in text and "Do-young Seo" in text
        assert "https://github.com/nalutbae" in text
        assert "mailto:nalutbae@gmail.com" in text
        license_line = {"ko": "상업적 목적이 아니라면", "en": "non-commercial", "zh": "非商业"}
        assert license_line[lang] in text

    @pytest.mark.parametrize("lang", ["ko", "en", "zh"])
    def test_help_shows_the_guide_in_the_ui_language(self, qapp, lang):
        from shorts_gui import i18n
        from shorts_gui.dialogs import HelpDialog

        i18n.set_language(lang)
        dlg = HelpDialog()
        text = dlg.browser.toPlainText()
        title = {"ko": "사용 방법", "en": "User Guide", "zh": "使用说明"}[lang]
        assert title in text and len(text) > 5000

    def test_menus(self, window):
        titles = [a.text() for a in window.menuBar().actions()]
        assert titles == ["파일(&F)", "설정(&S)", "도움말(&H)"]
        roles = {a.menuRole() for m in window.menuBar().actions() for a in m.menu().actions()}
        from PySide6.QtGui import QAction

        assert QAction.MenuRole.PreferencesRole in roles
        assert QAction.MenuRole.AboutRole in roles
        assert QAction.MenuRole.QuitRole in roles

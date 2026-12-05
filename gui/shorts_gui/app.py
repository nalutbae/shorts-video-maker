"""Application entry point."""

from __future__ import annotations

import logging
import multiprocessing
import os
import sys
from logging.handlers import RotatingFileHandler


def _fix_windowed_streams() -> None:
    """In a windowed (no console) Windows build sys.stdout/stderr are None;
    libraries that print progress (ultralytics, tqdm) would then crash."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))  # noqa: SIM115


def _use_writable_cwd(argv: list[str]) -> None:
    """Run from the per-user data folder.

    An app started from Finder / the Dock gets ``/`` as working directory,
    which is read-only; ultralytics creates ``runs/...`` relative to the
    working directory and would crash. File arguments are made absolute
    first so they still point at the same files.
    """
    from .paths import app_data_dir

    for i, arg in enumerate(argv[1:], start=1):
        if not arg.startswith("-") and os.path.exists(arg):
            argv[i] = os.path.abspath(arg)
    os.chdir(app_data_dir())


def _setup_logging() -> None:
    from .paths import app_data_dir

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    log_file = app_data_dir() / "shorts_video_maker.log"
    fh = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=2, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)
    # ultralytics is chatty at INFO level
    logging.getLogger("ultralytics").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()
    _fix_windowed_streams()
    _setup_logging()

    argv = list(sys.argv if argv is None else argv)
    args = argv[1:]
    _use_writable_cwd(argv)
    if "--self-test" in args:
        from .selftest import run_self_test

        return run_self_test()

    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QIcon

    from .paths import APP_NAME, ORG_NAME, asset_path
    from .preferences import Preferences

    app = create_application(argv)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName(APP_NAME)
    icon = asset_path("icon.png")
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    if sys.platform != "darwin":
        app.setStyle("Fusion")
    # macOS keeps its native style (light/dark mode follow the system)
    apply_language(app, Preferences.load(QSettings(ORG_NAME, APP_NAME)).language)

    windows = WindowManager(app)
    window = windows.open()
    args = app.arguments()[1:]
    if args and os.path.isfile(args[0]):  # "Open with..." / drag onto the exe
        window.open_external(args[0])
    # macOS delivers Finder "Open With" / Dock drops as FileOpen events
    app.fileOpenRequested.connect(lambda path: windows.window.open_external(path))
    for path in app.take_pending_files():
        window.open_external(path)
    return app.exec()


def apply_language(app, code: str) -> None:
    """Switch the UI language (text, Qt's standard dialogs, Windows font)."""
    from .i18n import install_qt_translations, set_language, tr, ui_font_family

    set_language(code)
    install_qt_translations(app)
    app.setApplicationDisplayName(tr("쇼츠 비디오 메이커"))
    family = ui_font_family()
    if family:
        font = app.font()
        font.setFamily(family)
        app.setFont(font)


class WindowManager:
    """Owns the main window; rebuilds it when the UI language changes, so
    every label is created in the new language (keeping the open video,
    analysis results and the result list)."""

    def __init__(self, app, settings=None):
        self.app = app
        self.settings = settings
        self.window = None

    def open(self, previous=None):
        from .main_window import MainWindow

        window = MainWindow(self.settings)
        window.languageChanged.connect(self.switch_language)
        if previous is not None:
            window.take_over(previous)
        window.show()
        self.window = window
        return window

    def switch_language(self, code: str) -> None:
        old = self.window
        apply_language(self.app, code)
        old.save_settings()
        self.open(previous=old)
        old.close()
        old.deleteLater()


def create_application(argv: list[str]):
    """QApplication that also forwards macOS open-document events.

    Finder "Open With" and dropping a file on the Dock icon do not pass the
    path in argv; Qt delivers them as ``QEvent.FileOpen``, possibly before
    the main window exists, so paths are kept until ``take_pending_files``.
    Qt is imported here so ``--self-test`` runs without it.
    """
    from PySide6.QtCore import QEvent, Signal
    from PySide6.QtWidgets import QApplication

    class ShortsApplication(QApplication):
        fileOpenRequested = Signal(str)

        def __init__(self, args: list[str]):
            super().__init__(args)
            self._pending: list[str] = []

        def event(self, e: QEvent) -> bool:
            if e.type() == QEvent.Type.FileOpen:
                path = e.file()
                if path:
                    self._pending.append(path)
                    self.fileOpenRequested.emit(path)
                return True
            return super().event(e)

        def take_pending_files(self) -> list[str]:
            files, self._pending = self._pending, []
            return files

    return ShortsApplication(argv)


if __name__ == "__main__":
    sys.exit(main())

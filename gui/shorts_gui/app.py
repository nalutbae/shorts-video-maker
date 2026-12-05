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

    from PySide6.QtGui import QIcon

    from .main_window import MainWindow
    from .paths import APP_NAME, ORG_NAME, asset_path

    app = create_application(argv)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName("쇼츠 비디오 메이커")
    icon = asset_path("icon.png")
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    if sys.platform == "win32":
        app.setStyle("Fusion")
        font = app.font()
        font.setFamily("Malgun Gothic")  # 맑은 고딕: clean Korean UI text
        app.setFont(font)
    elif sys.platform != "darwin":
        app.setStyle("Fusion")
    # macOS keeps its native style (light/dark mode follow the system)

    window = MainWindow()
    window.show()
    args = app.arguments()[1:]
    if args and os.path.isfile(args[0]):  # "Open with..." / drag onto the exe
        window.open_external(args[0])
    # macOS delivers Finder "Open With" / Dock drops as FileOpen events
    app.fileOpenRequested.connect(window.open_external)
    for path in app.take_pending_files():
        window.open_external(path)
    return app.exec()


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

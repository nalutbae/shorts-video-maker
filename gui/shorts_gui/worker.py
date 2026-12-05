"""Background jobs and log forwarding for the Qt UI.

Processing runs in a :class:`JobThread` so the window stays responsive.
Progress is reported through Qt signals (delivered on the UI thread) and a
job is cancelled through :class:`src.progress.CancelToken`.
"""

from __future__ import annotations

import contextlib
import logging
import time
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from .paths import ensure_core_importable
from .power import keep_awake

ensure_core_importable()

from src.progress import (  # noqa: E402
    CancelToken,
    ProcessingCancelled,
    ProgressCallback,
)

JobFunction = Callable[[ProgressCallback], Any]


class JobThread(QThread):
    """Runs ``fn(progress)`` in a worker thread.

    Signals:
        progressed(stage, done, total): throttled to ~10 updates/second.
        succeeded(result)
        failed(message, details)
        cancelled()
    """

    progressed = Signal(str, int, int)
    succeeded = Signal(object)
    failed = Signal(str, str)
    cancelled = Signal()

    def __init__(self, fn: JobFunction, parent: QObject | None = None, keep_awake: bool = True):
        super().__init__(parent)
        self._fn = fn
        self._keep_awake = keep_awake
        self.token = CancelToken()
        self._last_emit = 0.0
        self._last_stage = ""

    def cancel(self) -> None:
        self.token.cancel()

    def _progress(self, stage: str, done: int, total: int) -> None:
        self.token.check()
        now = time.monotonic()
        if stage != self._last_stage or done >= total or now - self._last_emit >= 0.1:
            self._last_emit = now
            self._last_stage = stage
            self.progressed.emit(stage, int(done), int(total))

    def run(self) -> None:  # noqa: D401 - Qt API
        try:
            with keep_awake() if self._keep_awake else contextlib.nullcontext():
                result = self._fn(self._progress)
        except ProcessingCancelled:
            self.cancelled.emit()
        except Exception as e:  # shown to the user
            if self.token.cancelled:
                self.cancelled.emit()
            else:
                logging.getLogger(__name__).error(f"Job failed: {e}")
                self.failed.emit(str(e), traceback.format_exc())
        else:
            self.succeeded.emit(result)


class _LogEmitter(QObject):
    message = Signal(str, int)


class QtLogHandler(logging.Handler):
    """logging handler that forwards formatted records to a Qt signal.

    Records may come from any thread; Qt queues the signal to the UI thread.
    """

    def __init__(self, level: int = logging.INFO):
        super().__init__(level)
        self.emitter = _LogEmitter()
        self.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.emitter.message.emit(self.format(record), record.levelno)
        except RuntimeError:  # emitter deleted during shutdown
            pass

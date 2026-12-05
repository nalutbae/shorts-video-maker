"""Progress reporting and cancellation shared by the CLI and the GUI.

Long-running steps accept an optional ``progress`` callback
``progress(stage, done, total)``. A front-end cancels work by raising
:class:`ProcessingCancelled` from inside that callback; every loop releases
its video captures / writers in ``finally`` blocks, so cancelling is safe.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

ProgressCallback = Callable[[str, int, int], None]

STAGE_ANALYZE = "analyze"
STAGE_SELECT = "select"
STAGE_RENDER = "render"
STAGE_LEGACY = "legacy"


class ProcessingCancelled(Exception):  # noqa: N818 - reads better at call sites
    """Raised (usually from a progress callback) to abort processing."""


def report(
    progress: ProgressCallback | None, stage: str, done: int, total: int
) -> None:
    """Call ``progress`` if one was given."""
    if progress is not None:
        progress(stage, done, total)


class CancelToken:
    """Thread-safe cancel flag that can wrap another progress callback."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise ProcessingCancelled("Processing was cancelled")

    def wrap(self, progress: ProgressCallback | None = None) -> ProgressCallback:
        """Return a callback that forwards to ``progress`` and aborts once
        :meth:`cancel` has been called."""

        def callback(stage: str, done: int, total: int) -> None:
            self.check()
            if progress is not None:
                progress(stage, done, total)

        return callback

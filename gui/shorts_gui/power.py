"""Keep the computer awake while a long job runs.

Analysing / rendering a 4K video can take tens of minutes; if the machine
goes to idle sleep the job simply stops. The display may still turn off.

- macOS: runs ``caffeinate -i -w <pid>`` (also ends if the app crashes).
- Windows: ``SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)``;
  the state belongs to the calling thread, so use it in the worker thread.
- Other platforms: no-op.
"""

from __future__ import annotations

import contextlib
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator

logger = logging.getLogger(__name__)

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


@contextlib.contextmanager
def keep_awake(reason: str = "Shorts Video Maker is processing a video") -> Iterator[None]:
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        proc = None
        try:
            proc = subprocess.Popen(
                ["caffeinate", "-i", "-w", str(os.getpid())],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as e:  # pragma: no cover - unusual system setup
            logger.debug(f"caffeinate unavailable: {e}")
        try:
            yield
        finally:
            if proc is not None:
                proc.terminate()
                with contextlib.suppress(Exception):
                    proc.wait(timeout=2)
    elif sys.platform == "win32":  # pragma: no cover - Windows only
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetThreadExecutionState(_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED)
        try:
            yield
        finally:
            kernel32.SetThreadExecutionState(_ES_CONTINUOUS)
    else:
        yield

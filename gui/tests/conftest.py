import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# keep tests out of the real ~/Library/Application Support / %LOCALAPPDATA%
os.environ["SHORTS_APP_DATA"] = tempfile.mkdtemp(prefix="shorts_gui_test_")
GUI_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GUI_DIR))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from shorts_gui.app import create_application  # noqa: E402
from shorts_gui.paths import ensure_core_importable  # noqa: E402

ensure_core_importable()


@pytest.fixture(scope="session")
def qapp():
    # the real application class, so macOS file-open handling is tested too
    app = QApplication.instance() or create_application(["shorts-gui-test"])
    yield app
    # delete windows while the application still exists (otherwise Python's
    # exit-time GC may destroy them after it: "shared QObject was deleted")
    from PySide6.QtCore import QEvent

    for w in app.topLevelWidgets():
        w.close()
        w.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def wait_until(qapp):
    import time

    def _wait(predicate, timeout=30.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            qapp.processEvents()
            if predicate():
                return True
            time.sleep(0.01)
        qapp.processEvents()
        return predicate()

    return _wait


@pytest.fixture(autouse=True)
def korean_ui():
    """Every test starts (and ends) with the default Korean UI."""
    from shorts_gui.i18n import set_language

    set_language("ko")
    yield
    set_language("ko")

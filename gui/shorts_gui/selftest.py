"""``ShortsVideoMaker --self-test``: verify a (frozen) installation without UI.

Checks everything the app needs at run time - the shared engine, bundled
model and tracker config, a real YOLO-pose + ByteTrack call and an ffmpeg
encode. ``build_windows.bat`` runs it right after building, so a broken
bundle is caught before it is distributed. Results go to stdout and to
``self_test.txt`` in the user data folder (a windowed .exe has no console).
"""

from __future__ import annotations

import tempfile
import time
import traceback
from collections.abc import Callable
from pathlib import Path


def _check_core() -> str:
    from .paths import ensure_core_importable

    ensure_core_importable()
    from src.app_options import RunOptions

    RunOptions(video_path="x.mp4").validate()
    return "engine (cli/src) importable"


def _check_tracker_cfg() -> str:
    from src.scene_analyzer import DEFAULT_TRACKER_CFG

    if not Path(DEFAULT_TRACKER_CFG).is_file():
        raise FileNotFoundError(DEFAULT_TRACKER_CFG)
    return DEFAULT_TRACKER_CFG


def _check_model() -> str:
    from .paths import find_model

    path = find_model("yolov8n-pose.pt")
    if path is None:
        raise FileNotFoundError("yolov8n-pose.pt is not bundled")
    return str(path)


def _check_detection() -> str:
    import numpy as np
    from ultralytics import YOLO

    from src.scene_analyzer import DEFAULT_TRACKER_CFG, select_device

    from .paths import find_model

    device = select_device()
    model = YOLO(str(find_model("yolov8n-pose.pt")))
    frame = np.zeros((360, 640, 3), np.uint8)
    model.track(
        frame,
        persist=True,
        tracker=DEFAULT_TRACKER_CFG,
        imgsz=320,
        device=device,
        verbose=False,
    )
    return f"YOLO-pose + ByteTrack OK on {device}"


def _check_ffmpeg() -> str:
    import numpy as np

    from src.utils.ffmpeg_writer import VideoWriter, find_ffmpeg

    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise FileNotFoundError("ffmpeg not found (audio would be missing)")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src.mp4"
        out = Path(tmp) / "out.mp4"
        with VideoWriter(str(src), 30.0, (64, 112)) as w:
            for i in range(10):
                w.write(np.full((112, 64, 3), i * 20, np.uint8))
        # second pass exercises audio muxing from a source (no audio -> skipped)
        with VideoWriter(str(out), 30.0, (64, 112), audio_source=str(src)) as w:
            for _ in range(10):
                w.write(np.zeros((112, 64, 3), np.uint8))
        if out.stat().st_size < 100:
            raise RuntimeError("ffmpeg produced an empty file")
    return ffmpeg


def _check_build_flags() -> str:
    import numpy as np

    from src.branding import default_watermark_text
    from src.utils.watermark import Watermark

    text = default_watermark_text()
    if text is None:
        return "watermark OFF (no-watermark build)"
    frame = np.zeros((1920, 1080, 3), np.uint8)
    if not Watermark(text, (1080, 1920)).apply(frame)[-120:, :400].any():
        raise RuntimeError("watermark is enabled but was not drawn")
    return f"watermark ON ({text!r})"


def _check_guides() -> str:
    from .paths import asset_path

    missing = [
        lang for lang in ("ko", "en", "zh") if not asset_path(f"help/guide_{lang}.html").is_file()
    ]
    if missing:
        raise FileNotFoundError(f"user guide missing: {missing}")
    return "user guides ko/en/zh"


CHECKS: list[tuple[str, Callable[[], str]]] = [
    ("core", _check_core),
    ("tracker config", _check_tracker_cfg),
    ("model", _check_model),
    ("detection", _check_detection),
    ("ffmpeg", _check_ffmpeg),
    ("guides", _check_guides),
    ("build flags", _check_build_flags),
]


def run_self_test() -> int:
    from .paths import app_data_dir

    lines, ok = [], True
    for name, check in CHECKS:
        t0 = time.monotonic()
        try:
            detail = check()
            lines.append(f"PASS  {name:15s} {detail}  ({time.monotonic() - t0:.1f}s)")
        except Exception as e:
            ok = False
            lines.append(f"FAIL  {name:15s} {e}")
            lines.append(traceback.format_exc())
    lines.append("SELF-TEST " + ("PASSED" if ok else "FAILED"))
    report = "\n".join(lines)
    print(report)
    (app_data_dir() / "self_test.txt").write_text(report, encoding="utf-8")
    return 0 if ok else 1

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def opencv_safe_path(path: str) -> str:
    """Return a path OpenCV can open.

    On Windows, OpenCV cannot open files whose path contains non-ASCII
    characters (e.g. Korean folder names). The 8.3 short path of such a file
    is pure ASCII, so it is used when available.
    """
    if sys.platform != "win32" or str(path).isascii():
        return str(path)
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, len(buf))
        if 0 < n < len(buf) and buf.value.isascii():
            return buf.value
    except Exception:  # pragma: no cover - Windows only
        pass
    logger.warning(
        f"Path contains non-ASCII characters and may not open in OpenCV: {path}. "
        "Move the video to a folder with an English name if loading fails."
    )
    return str(path)


def load_video(video_path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(opencv_safe_path(video_path))
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")
    return cap


def imwrite_unicode(path: str | os.PathLike, image: np.ndarray) -> bool:
    """``cv2.imwrite`` that also works with non-ASCII paths on Windows."""
    ext = Path(path).suffix or ".jpg"
    ok, data = cv2.imencode(ext, image)
    if not ok:
        return False
    Path(path).write_bytes(data.tobytes())
    return True


def imread_unicode(path: str | os.PathLike) -> np.ndarray | None:
    """``cv2.imread`` that also works with non-ASCII paths on Windows."""
    try:
        data = np.frombuffer(Path(path).read_bytes(), dtype=np.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def read_frame(video_path: str, frame_no: int = 0) -> np.ndarray | None:
    """Read a single frame (used for previews / ROI selection)."""
    cap = load_video(video_path)
    try:
        if frame_no > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
        ret, frame = cap.read()
    finally:
        cap.release()
    return frame if ret else None


def get_video_info(cap: cv2.VideoCapture) -> dict:
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    return {
        "frame_count": frame_count,
        "fps": fps,
        "width": width,
        "height": height,
        "aspect_ratio": width / height,
    }


def save_video(
    frames: list,
    output_path: str,
    fps: float,
    frame_size: tuple[int, int],
    codec: str = "mp4v",
) -> None:
    fourcc = cv2.VideoWriter_fourcc(*codec)
    out = cv2.VideoWriter(output_path, fourcc, fps, frame_size)
    try:
        for frame in frames:
            if frame.shape[:2][::-1] != frame_size:
                frame = cv2.resize(frame, frame_size)
            out.write(frame)
    finally:
        out.release()


def validate_video_file(video_path: str) -> bool:
    valid_extensions = {".mp4", ".avi", ".mov", ".mkv"}
    import os

    _, ext = os.path.splitext(video_path.lower())
    if ext not in valid_extensions:
        logger.error(f"Invalid video format: {ext}")
        return False
    if not os.path.exists(video_path):
        logger.error(f"Video file not found: {video_path}")
        return False
    return True


def get_output_path(input_path: str, person_id: int, output_dir: str = "output") -> str:
    import os

    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    return os.path.join(output_dir, f"{base_name}_person_{person_id}.mp4")

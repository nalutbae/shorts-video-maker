import cv2
import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


def load_video(video_path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")
    return cap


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
    frame_size: Tuple[int, int],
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

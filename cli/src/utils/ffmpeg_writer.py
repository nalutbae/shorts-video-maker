"""Video writer that pipes raw frames to ffmpeg (H.264) and muxes audio.

Dance shorts are useless without the music, so the audio of the matching time
range is copied from the source video. Falls back to OpenCV (no audio) when
no ffmpeg executable can be found.

ffmpeg is looked up in this order:
1. the ``SHORTS_FFMPEG`` environment variable,
2. ``ffmpeg(.exe)`` next to the running executable (bundled Windows app),
3. ``ffmpeg`` on ``PATH``,
4. the binary shipped with the ``imageio-ffmpeg`` package (pip installable,
   so Windows users do not need to install ffmpeg themselves).
"""

from __future__ import annotations

import functools
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from .watermark import Watermark

logger = logging.getLogger(__name__)


@functools.lru_cache(maxsize=1)
def find_ffmpeg() -> str | None:
    """Locate an ffmpeg executable (see module docstring), or None."""
    env = os.environ.get("SHORTS_FFMPEG")
    if env and Path(env).is_file():
        return env
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    base_dirs = [Path(sys.executable).parent]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dirs.insert(0, Path(sys._MEIPASS))  # PyInstaller bundle
    for base in base_dirs:
        for cand in (base / exe_name, base / "ffmpeg" / exe_name):
            if cand.is_file():
                return str(cand)
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def ffmpeg_available() -> bool:
    return find_ffmpeg() is not None


def _no_window_flags() -> int:
    """Prevent a console window from flashing up on Windows GUI apps."""
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return 0


class VideoWriter:
    """Write BGR frames of a fixed size to an H.264 MP4.

    Args:
        output_path: Destination .mp4 path.
        fps: Frame rate.
        size: (width, height).
        audio_source: Video to take the audio track from (None = no audio).
        audio_start_sec: Offset into ``audio_source`` where this clip starts.
        crf: x264 quality (lower = better, 18 is visually lossless-ish).
        preset: x264 speed preset.
        watermark: Text drawn small and semi-transparent in the bottom-left
            corner of every frame (None = no watermark).
    """

    def __init__(
        self,
        output_path: str,
        fps: float,
        size: tuple[int, int],
        audio_source: str | None = None,
        audio_start_sec: float = 0.0,
        crf: int = 18,
        preset: str = "veryfast",
        watermark: str | None = None,
    ):
        self.output_path = output_path
        self.size = size
        self.frames_written = 0
        self._proc: subprocess.Popen | None = None
        self._cv_writer: cv2.VideoWriter | None = None
        self._watermark = Watermark(watermark, size) if watermark else None

        ffmpeg = find_ffmpeg()
        if ffmpeg is not None:
            w, h = size
            cmd = [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                f"{w}x{h}",
                "-r",
                f"{fps:.6f}",
                "-i",
                "pipe:0",
            ]
            if audio_source:
                cmd += ["-ss", f"{audio_start_sec:.6f}", "-i", audio_source]
            cmd += [
                "-map",
                "0:v:0",
                "-c:v",
                "libx264",
                "-preset",
                preset,
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
            ]
            if audio_source:
                cmd += ["-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k", "-shortest"]
            cmd.append(output_path)
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=_no_window_flags(),
            )
        else:
            logger.warning("ffmpeg not found: writing with OpenCV (mp4v, no audio)")
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
            self._cv_writer = cv2.VideoWriter(output_path, fourcc, fps, size)

    def write(self, frame: np.ndarray) -> None:
        if frame.shape[1] != self.size[0] or frame.shape[0] != self.size[1]:
            raise ValueError(
                f"Frame size {frame.shape[1]}x{frame.shape[0]} does not match "
                f"writer size {self.size[0]}x{self.size[1]}"
            )
        if self._watermark is not None:
            frame = self._watermark.apply(frame)
        if self._proc is not None:
            assert self._proc.stdin is not None
            self._proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        elif self._cv_writer is not None:
            self._cv_writer.write(frame)
        self.frames_written += 1

    def release(self) -> None:
        if self._proc is not None:
            assert self._proc.stdin is not None
            self._proc.stdin.close()
            err = self._proc.stderr.read() if self._proc.stderr else b""
            self._proc.wait()
            if self._proc.returncode != 0:
                logger.error(
                    f"ffmpeg failed for {self.output_path}: "
                    f"{err.decode(errors='ignore').strip()}"
                )
            self._proc = None
        if self._cv_writer is not None:
            self._cv_writer.release()
            self._cv_writer = None

    def __enter__(self) -> VideoWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()

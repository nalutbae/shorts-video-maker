"""Video writer that pipes raw frames to ffmpeg (H.264) and muxes audio.

Dance shorts are useless without the music, so the audio of the matching time
range is copied from the source video. Falls back to OpenCV (no audio) when
ffmpeg is not installed.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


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
    ):
        self.output_path = output_path
        self.size = size
        self.frames_written = 0
        self._proc: subprocess.Popen | None = None
        self._cv_writer: cv2.VideoWriter | None = None

        if ffmpeg_available():
            w, h = size
            cmd = [
                "ffmpeg",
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
                cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE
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

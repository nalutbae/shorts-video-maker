import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.ffmpeg_writer import VideoWriter, ffmpeg_available


@pytest.mark.skipif(
    not ffmpeg_available() or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)
class TestVideoWriter:
    def test_writes_h264(self, tmp_path):
        out = tmp_path / "out.mp4"
        with VideoWriter(str(out), 30.0, (64, 112)) as w:
            for i in range(15):
                w.write(np.full((112, 64, 3), i * 10, dtype=np.uint8))
        assert w.frames_written == 15
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-count_frames",
                "-show_entries",
                "stream=codec_name,width,height,nb_read_frames",
                "-of",
                "csv=p=0",
                str(out),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        assert probe.stdout.strip() == "h264,64,112,15"

    def test_rejects_wrong_frame_size(self, tmp_path):
        with VideoWriter(str(tmp_path / "x.mp4"), 30.0, (64, 112)) as w:
            with pytest.raises(ValueError):
                w.write(np.zeros((100, 64, 3), dtype=np.uint8))

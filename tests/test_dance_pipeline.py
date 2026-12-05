import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.camera_path import CameraConfig
from src.dance_pipeline import MultiDancerProcessor
from src.dancer_selector import DancerSelector
from src.utils.ffmpeg_writer import ffmpeg_available
from tests.test_dancer_selector import SceneBuilder

W, H, N = 640, 360, 45


@pytest.fixture
def synthetic_video(tmp_path):
    path = tmp_path / "stage.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (W, H))
    for i in range(N):
        frame = np.full((H, W, 3), 40, np.uint8)
        cv2.rectangle(frame, (150 + i, 100), (200 + i, 280), (0, 200, 255), -1)
        cv2.rectangle(frame, (420, 100), (470, 280), (255, 120, 0), -1)
        writer.write(frame)
    writer.release()
    return path


def scene(video_path) -> "SceneBuilder":
    b = SceneBuilder(N)
    b.add(1, range(N), cx=175, feet_y=280, height=180, colour=3, sway=0)
    b.add(2, range(N), cx=445, feet_y=280, height=180, colour=40, sway=0)
    a = b.build()
    a.video_path = str(video_path)
    a.width, a.height = W, H
    return a


def frame_count(path: str) -> int:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=nb_read_frames,width,height",
            "-of",
            "csv=p=0",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    w, h, n = out.split(",")
    assert (int(w), int(h)) == (216, 384)
    return int(n)


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_render_all_outputs(synthetic_video, tmp_path):
    analysis = scene(synthetic_video)
    proc = MultiDancerProcessor(
        camera=CameraConfig(output_width=216, output_height=384),
        group_shot=True,
        include_audio=False,
    )
    dancers = DancerSelector().select(analysis)
    assert len(dancers) == 2
    jobs = proc.plan_jobs(analysis, dancers, tmp_path, "stage")
    debug = str(tmp_path / "debug.mp4")
    results = proc.render(str(synthetic_video), analysis, jobs, dancers, debug)
    assert set(results) == {"dancer_0", "dancer_1", "group"}
    for path in results.values():
        assert frame_count(path) == N
    assert Path(debug).exists()


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_dancer_output_follows_the_dancer(synthetic_video, tmp_path):
    analysis = scene(synthetic_video)
    proc = MultiDancerProcessor(
        camera=CameraConfig(output_width=216, output_height=384),
        include_audio=False,
    )
    dancers = DancerSelector().select(analysis)
    jobs = proc.plan_jobs(analysis, dancers, tmp_path, "stage")
    results = proc.render(str(synthetic_video), analysis, jobs)
    cap = cv2.VideoCapture(results["dancer_0"])
    ok, frame = cap.read()
    cap.release()
    assert ok
    # the orange (BGR 0,200,255) dancer dominates the centre of its own short
    centre = frame[150:250, 80:136].reshape(-1, 3).mean(axis=0)
    assert centre[2] > 150 and centre[0] < 100

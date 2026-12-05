import shutil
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
from src.utils.ffmpeg_writer import ffmpeg_available as _ffmpeg_available
from tests.test_dancer_selector import SceneBuilder


def ffmpeg_available() -> bool:
    return _ffmpeg_available() and shutil.which("ffprobe") is not None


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


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_cancel_removes_partial_outputs(synthetic_video, tmp_path):
    from src.progress import ProcessingCancelled

    analysis = scene(synthetic_video)
    proc = MultiDancerProcessor(
        camera=CameraConfig(output_width=216, output_height=384),
        include_audio=False,
    )
    dancers = DancerSelector().select(analysis)
    jobs = proc.plan_jobs(analysis, dancers, tmp_path, "stage")
    stages = []

    def progress(stage, done, total):
        stages.append(stage)
        if done == 10:
            raise ProcessingCancelled()

    # a finished video from an earlier run must survive a cancelled re-run
    earlier = tmp_path / "stage_dancer_0.mp4"
    earlier.write_bytes(b"earlier result")
    with pytest.raises(ProcessingCancelled):
        proc.render(str(synthetic_video), analysis, jobs, progress=progress)
    assert stages and set(stages) == {"render"}
    assert earlier.read_bytes() == b"earlier result"
    assert not list(tmp_path.glob("*.partial.mp4"))
    assert not (tmp_path / "stage_dancer_1.mp4").exists()


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_prepare_then_render_selected(synthetic_video, tmp_path, monkeypatch):
    """prepare() -> select_dancers() -> render_prepared() as the GUI uses it."""
    analysis = scene(synthetic_video)
    proc = MultiDancerProcessor(
        camera=CameraConfig(output_width=216, output_height=384),
        group_shot=True,
        include_audio=False,
    )
    monkeypatch.setattr(proc, "analyze", lambda *a, **k: analysis)
    prepared = proc.prepare(str(synthetic_video), tmp_path)
    assert [d.dancer_id for d in prepared.dancers] == [0, 1]
    assert Path(prepared.preview_path).exists()
    assert Path(prepared.summary_path).exists()
    results = proc.render_prepared(prepared, dancer_ids=[1])
    assert set(results) == {"dancer_1", "group"}


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not installed")
def test_shorts_carry_the_watermark_and_debug_video_does_not(synthetic_video, tmp_path):
    analysis = scene(synthetic_video)
    dancers = DancerSelector().select(analysis)

    def first_frames(watermark, folder):
        proc = MultiDancerProcessor(
            camera=CameraConfig(output_width=216, output_height=384),
            include_audio=False,
        )
        proc.watermark = watermark
        folder.mkdir()
        jobs = proc.plan_jobs(analysis, dancers, folder, "stage")
        debug = str(folder / "debug.mp4")
        results = proc.render(str(synthetic_video), analysis, jobs, dancers, debug)
        frames = []
        for path in (results["dancer_0"], debug):
            cap = cv2.VideoCapture(path)
            ok, frame = cap.read()
            cap.release()
            assert ok
            frames.append(frame.astype(int))
        return frames

    marked, debug_marked = first_frames("nalutbae", tmp_path / "on")
    plain, debug_plain = first_frames(None, tmp_path / "off")
    diff = np.abs(marked - plain).sum(axis=2)
    # visible in the bottom-left corner, untouched elsewhere (beyond codec noise)
    assert diff[-40:, :80].max() > 60
    assert diff[:300, :].mean() < 2
    assert np.abs(debug_marked - debug_plain).mean() < 1

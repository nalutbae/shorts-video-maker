import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.camera_path import CameraConfig, CameraPlanner, interpolate_boxes, union_boxes

W, H, FPS = 3840, 2160, 30.0


def dancing_boxes(n: int = 300, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Jittery boxes of a dancer moving across the stage, stretching arms."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    cx = 1900 + 600 * np.sin(t / 60) + rng.normal(0, 15, n)
    width = 400 + 250 * (np.sin(t / 13) > 0.6) + rng.normal(0, 10, n)
    height = 950 + 120 * (np.sin(t / 29) > 0.8) + rng.normal(0, 10, n)
    feet = 1700 + rng.normal(0, 8, n)
    boxes = np.stack([cx - width / 2, feet - height, cx + width / 2, feet], axis=1)
    return t, boxes


def contains(crop: np.ndarray, box: np.ndarray, tol: float = 1.0) -> bool:
    x, y, w, h = crop
    return (
        box[0] >= x - tol
        and box[1] >= y - tol
        and box[2] <= x + w + tol
        and box[3] <= y + h + tol
    )


class TestInterpolation:
    def test_fills_gaps_linearly(self):
        frames = np.array([0, 10])
        boxes = np.array([[0, 0, 10, 10], [100, 0, 110, 10]], float)
        dense = interpolate_boxes(frames, boxes, 0, 10)
        assert dense.shape == (11, 4)
        assert dense[5, 0] == pytest.approx(50)

    def test_holds_edges(self):
        dense = interpolate_boxes(np.array([5]), np.array([[1, 2, 3, 4]], float), 0, 9)
        assert np.all(dense == [1, 2, 3, 4])

    def test_union_ignores_absent(self):
        a = np.array([[0, 0, 10, 10], [np.nan] * 4])
        b = np.array([[20, 5, 30, 15], [20, 5, 30, 15]])
        u = union_boxes([a, b])
        assert u[0].tolist() == [0, 0, 30, 15]
        assert u[1].tolist() == [20, 5, 30, 15]


@pytest.mark.parametrize("mode", ["follow", "zoom"])
class TestCameraPlanner:
    def test_aspect_ratio_matches_output(self, mode):
        t, boxes = dancing_boxes()
        _, crops = CameraPlanner(CameraConfig(mode=mode)).plan(t, boxes, W, H, FPS)
        ratio = crops[:, 2] / crops[:, 3]
        # crop is the output aspect (up to integer rounding) -> uniform scale
        assert np.all(np.abs(ratio - 1080 / 1920) < 2 / crops[:, 3])

    def test_full_body_always_visible(self, mode):
        t, boxes = dancing_boxes()
        _, crops = CameraPlanner(CameraConfig(mode=mode)).plan(t, boxes, W, H, FPS)
        for crop, box in zip(crops, boxes):
            assert contains(crop, box)

    def test_crop_stays_inside_frame_when_possible(self, mode):
        t, boxes = dancing_boxes()
        _, crops = CameraPlanner(CameraConfig(mode=mode)).plan(t, boxes, W, H, FPS)
        assert np.all(crops[:, 0] >= 0)
        assert np.all(crops[:, 1] >= 0)
        assert np.all(crops[:, 0] + crops[:, 2] <= W)
        assert np.all(crops[:, 1] + crops[:, 3] <= H)

    def test_camera_is_smoother_than_detections(self, mode):
        t, boxes = dancing_boxes()
        _, crops = CameraPlanner(CameraConfig(mode=mode)).plan(t, boxes, W, H, FPS)
        raw_jitter = np.abs(np.diff(np.diff((boxes[:, 0] + boxes[:, 2]) / 2))).mean()
        cam_jitter = np.abs(np.diff(np.diff(crops[:, 0] + crops[:, 2] / 2))).mean()
        assert cam_jitter < raw_jitter / 3


class TestCameraEdgeCases:
    def test_person_wider_than_frame_aspect_uses_padding(self):
        # arms spread wider than a full-height 9:16 crop (1215 px) allows
        n = 30
        boxes = np.tile([1000, 600, 2600, 1700], (n, 1)).astype(float)
        _, crops = CameraPlanner().plan(np.arange(n), boxes, W, H, FPS)
        for crop, box in zip(crops, boxes):
            assert contains(crop, box)
        assert np.all(crops[:, 3] > H)  # taller than source -> black bars

    def test_person_at_frame_edge(self):
        n = 30
        boxes = np.tile([0, 800, 300, 1900], (n, 1)).astype(float)
        _, crops = CameraPlanner().plan(np.arange(n), boxes, W, H, FPS)
        assert np.all(crops[:, 0] == 0)
        for crop, box in zip(crops, boxes):
            assert contains(crop, box)

    def test_range_with_gaps(self):
        frames = np.array([10, 50])
        boxes = np.array([[1000, 700, 1400, 1700], [2000, 700, 2400, 1700]], float)
        start, crops = CameraPlanner().plan(frames, boxes, W, H, FPS, start=0, end=60)
        assert start == 0
        assert len(crops) == 61

    def test_zoom_responds_to_body_size(self):
        n = 200
        boxes = np.tile([1800, 800, 2100, 1700], (n, 1)).astype(float)
        boxes[100:, 0] -= 300  # arms open wide
        boxes[100:, 2] += 300
        cfg = CameraConfig(mode="zoom", zoom_factor=2.0)
        _, crops = CameraPlanner(cfg).plan(np.arange(n), boxes, W, H, FPS)
        assert crops[150, 3] > crops[50, 3] * 1.3

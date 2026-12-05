import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.dancer_selector import DancerSelector, SelectorConfig, bhattacharyya
from src.scene_analyzer import HIST_DIM, KP_L_ANKLE, SceneAnalysis

W, H, FPS = 3840, 2160, 30.0


def colour_hist(bin_idx: int) -> np.ndarray:
    h = np.full(HIST_DIM, 0.002, np.float32)
    h[bin_idx] = 1.0
    return h / h.sum()


class SceneBuilder:
    """Builds synthetic SceneAnalysis objects."""

    def __init__(self, n_frames: int = 300):
        self.n_frames = n_frames
        self.rows: list[tuple] = []

    def add(
        self,
        track_id: int,
        frames,
        cx: float,
        feet_y: float,
        height: float,
        colour: int,
        full_body: bool = True,
        sway: float = 40.0,
    ) -> "SceneBuilder":
        for f in frames:
            x = cx + sway * np.sin(f / 7.0 + track_id)
            w = height * 0.45
            bbox = np.array([x - w / 2, feet_y - height, x + w / 2, feet_y], np.float32)
            kp = np.zeros((17, 3), np.float32)
            # keypoints spread over the body, moving with the box
            kp[:, 0] = x + np.linspace(-w / 3, w / 3, 17)
            kp[:, 1] = np.linspace(feet_y - height, feet_y, 17)
            kp[:, 2] = 0.9
            if not full_body:
                kp[KP_L_ANKLE:, 2] = 0.05
                kp[11:15, 2] = 0.05
            hist = colour if isinstance(colour, np.ndarray) else colour_hist(colour)
            self.rows.append((f, track_id, bbox, 0.85, kp, hist))
        return self

    def build(self) -> SceneAnalysis:
        rows = sorted(self.rows, key=lambda r: r[0])
        n = len(rows)
        return SceneAnalysis(
            video_path="synthetic.mp4",
            frame_count=self.n_frames,
            fps=FPS,
            width=W,
            height=H,
            analyzed_frames=np.arange(self.n_frames, dtype=np.int32),
            frame_idx=np.array([r[0] for r in rows], np.int32),
            track_id=np.array([r[1] for r in rows], np.int32),
            bbox=np.array([r[2] for r in rows], np.float32).reshape(n, 4),
            conf=np.array([r[3] for r in rows], np.float32),
            keypoints=np.array([r[4] for r in rows], np.float32).reshape(n, 17, 3),
            hist=np.array([r[5] for r in rows], np.float32).reshape(n, HIST_DIM),
        )


def stage_with_audience(n_frames: int = 300) -> SceneBuilder:
    b = SceneBuilder(n_frames)
    frames = range(n_frames)
    # three dancers on stage (feet well above the frame bottom)
    b.add(1, frames, cx=1200, feet_y=1700, height=1000, colour=3)
    b.add(2, frames, cx=1900, feet_y=1700, height=950, colour=20)
    b.add(3, frames, cx=2600, feet_y=1700, height=1000, colour=40)
    # audience: heads/shoulders cut by the bottom edge, barely moving
    for i, cx in enumerate([300, 800, 1500, 2300, 3000, 3600]):
        b.add(
            100 + i,
            frames,
            cx=cx,
            feet_y=H,
            height=450,
            colour=60 + i,
            full_body=False,
            sway=2.0,
        )
    return b


class TestHelpers:
    def test_bhattacharyya_identical_is_zero(self):
        h = colour_hist(5)
        assert bhattacharyya(h, h) == pytest.approx(0.0, abs=1e-6)

    def test_bhattacharyya_different_is_large(self):
        assert bhattacharyya(colour_hist(1), colour_hist(50)) > 0.8


class TestDancerSelection:
    def test_rejects_audience(self):
        dancers = DancerSelector().select(stage_with_audience().build())
        assert len(dancers) == 3
        for d in dancers:
            assert d.stats["truncated_ratio"] == 0.0

    def test_dancers_sorted_left_to_right(self):
        dancers = DancerSelector().select(stage_with_audience().build())
        centres = [
            float(np.median((d.bboxes[:, 0] + d.bboxes[:, 2]) / 2)) for d in dancers
        ]
        assert centres == sorted(centres)
        assert [d.dancer_id for d in dancers] == [0, 1, 2]

    def test_num_dancers_limits_output(self):
        cfg = SelectorConfig(num_dancers=2)
        dancers = DancerSelector(cfg).select(stage_with_audience().build())
        assert len(dancers) == 2

    def test_num_dancers_does_not_steal_unselected_fragments(self):
        # Under stage lighting the green dancer looks similar to the purple one
        purple = colour_hist(20)
        green = 0.75 * colour_hist(20) + 0.25 * colour_hist(40)
        b = SceneBuilder(600)
        b.add(1, range(600), cx=1200, feet_y=1700, height=1000, colour=3)
        b.add(2, range(0, 400), cx=1900, feet_y=1700, height=1000, colour=purple)
        b.add(9, range(420, 600), cx=1900, feet_y=1700, height=1000, colour=purple)
        b.add(3, range(0, 300), cx=2600, feet_y=1700, height=1000, colour=green)
        # short green fragment that falls exactly into purple's gap
        b.add(8, range(402, 419), cx=2600, feet_y=1700, height=1000, colour=green)
        cfg = SelectorConfig(num_dancers=2)
        dancers = DancerSelector(cfg).select(b.build())
        assert sorted(d.source_track_ids for d in dancers) == [[1], [2, 9]]

    def test_fragmented_track_is_stitched(self):
        b = SceneBuilder(300)
        b.add(1, range(0, 120), cx=1500, feet_y=1700, height=1000, colour=3)
        # same dancer re-appears with a new tracker id after a short gap
        b.add(7, range(135, 300), cx=1520, feet_y=1700, height=1000, colour=3)
        b.add(2, range(300), cx=2600, feet_y=1700, height=1000, colour=40)
        dancers = DancerSelector().select(b.build())
        assert len(dancers) == 2
        left = dancers[0]
        assert left.source_track_ids == [1, 7]
        assert left.start == 0 and left.end == 299

    def test_distant_fragment_attached_by_appearance(self):
        b = SceneBuilder(600)
        b.add(1, range(0, 250), cx=1200, feet_y=1700, height=1000, colour=3)
        # long gap (>3s) and a different position: only colour links them
        b.add(9, range(400, 600), cx=1700, feet_y=1700, height=1000, colour=3)
        b.add(2, range(600), cx=2600, feet_y=1700, height=1000, colour=40)
        dancers = DancerSelector().select(b.build())
        ids = sorted(tuple(d.source_track_ids) for d in dancers)
        assert (1, 9) in ids

    def test_id_swap_is_split(self):
        b = SceneBuilder(300)
        # tracker id 1 follows the red dancer, then jumps to the blue one
        b.add(1, range(0, 150), cx=1800, feet_y=1700, height=1000, colour=3, sway=0)
        b.add(1, range(150, 300), cx=1850, feet_y=1700, height=1000, colour=40, sway=0)
        # tracker id 2 does the opposite
        b.add(2, range(0, 150), cx=1850, feet_y=1700, height=1000, colour=40, sway=0)
        b.add(2, range(150, 300), cx=1800, feet_y=1700, height=1000, colour=3, sway=0)
        dancers = DancerSelector().select(b.build())
        assert len(dancers) == 2
        a = b.build()
        for d in dancers:
            # every detection of one dancer has the same clothing colour
            idx = [
                int(
                    np.flatnonzero(
                        (a.frame_idx == f) & np.all(np.isclose(a.bbox, bb), axis=1)
                    )[0]
                )
                for f, bb in zip(d.frames[::25], d.bboxes[::25])
            ]
            colours = {int(np.argmax(a.hist[i])) for i in idx}
            assert len(colours) == 1

    def test_tracker_jump_from_audience_to_dancer_is_cut(self):
        b = SceneBuilder(300)
        b.add(1, range(0, 150), cx=1200, feet_y=1700, height=1000, colour=3)
        b.add(2, range(300), cx=2600, feet_y=1700, height=1000, colour=40)
        # tracker id 5 starts on an audience member, then hijacks dancer 1
        b.add(
            5,
            range(100, 150),
            cx=3500,
            feet_y=H,
            height=450,
            colour=70,
            full_body=False,
            sway=2.0,
        )
        b.add(5, range(150, 300), cx=1220, feet_y=1700, height=1000, colour=3)
        dancers = DancerSelector().select(b.build())
        assert len(dancers) == 2
        left = dancers[0]
        assert left.source_track_ids == [1, 5]
        assert left.start == 0 and left.end == 299
        # none of the audience boxes ended up in the dancer
        assert np.all(left.bboxes[:, 3] < H * 0.95)

    def test_roi_excludes_people_outside(self):
        b = stage_with_audience()
        cfg = SelectorConfig(roi=(0.0, 0.0, 0.6, 1.0))
        dancers = DancerSelector(cfg).select(b.build())
        assert len(dancers) == 2

    def test_short_appearance_is_not_a_dancer(self):
        b = stage_with_audience()
        # staff member walking across for 1 second
        b.add(50, range(100, 130), cx=3300, feet_y=1700, height=1000, colour=80)
        dancers = DancerSelector().select(b.build())
        assert len(dancers) == 3

    def test_empty_analysis(self):
        assert DancerSelector().select(SceneBuilder(10).build()) == []

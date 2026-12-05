import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.video_processor import VideoProcessor


class TestVideoProcessor:
    def test_init(self):
        processor = VideoProcessor()
        assert processor.output_width == 1080
        assert processor.output_height == 1920
        assert processor.confidence_threshold == 0.5
        assert processor.max_persons == 5
        assert processor.frame_skip == 0

    def test_init_custom_max_persons(self):
        processor = VideoProcessor(max_persons=3)
        assert processor.max_persons == 3

    def test_init_custom_frame_skip(self):
        processor = VideoProcessor(frame_skip=2)
        assert processor.frame_skip == 2

    def test_init_with_all_params(self):
        processor = VideoProcessor(
            output_width=720,
            output_height=1280,
            confidence_threshold=0.7,
            max_persons=3,
            frame_skip=1,
            require_full_body=True,
            min_body_height_ratio=0.7,
        )
        assert processor.output_width == 720
        assert processor.output_height == 1280
        assert processor.confidence_threshold == 0.7
        assert processor.max_persons == 3
        assert processor.frame_skip == 1

    def test_init_with_full_body_params(self):
        processor = VideoProcessor(
            require_full_body=True,
            min_body_height_ratio=0.8,
        )
        assert processor.person_tracker.require_full_body == True
        assert processor.person_tracker.min_body_height_ratio == 0.8

    def test_init_with_tracking_params(self):
        processor = VideoProcessor(
            active_track_window=90,
            max_missed_frames=45,
            cost_threshold=85.0,
        )
        assert processor.person_tracker.active_track_window == 90
        assert processor.person_tracker.max_missed_frames == 45
        assert processor.person_tracker.cost_threshold == 85.0

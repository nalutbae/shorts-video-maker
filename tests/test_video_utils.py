import pytest
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.video_utils import get_video_info, get_output_path


class TestVideoUtils:
    def test_get_output_path(self):
        input_path = "test_video.mp4"
        person_id = 1
        output_dir = "output"

        result = get_output_path(input_path, person_id, output_dir)

        expected = "output/test_video_person_1.mp4"
        assert result == expected

    def test_get_output_path_custom_dir(self):
        input_path = "test_video.mp4"
        person_id = 2
        output_dir = "custom_output"

        result = get_output_path(input_path, person_id, output_dir)

        expected = "custom_output/test_video_person_2.mp4"
        assert result == expected

    def test_get_output_path_with_subdirs(self):
        input_path = "videos/test_video.mp4"
        person_id = 1
        output_dir = "output"

        result = get_output_path(input_path, person_id, output_dir)

        expected = "output/test_video_person_1.mp4"
        assert result == expected

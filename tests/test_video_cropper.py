import pytest
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.video_cropper import VideoCropper


class TestVideoCropper:
    def test_init(self):
        cropper = VideoCropper()
        assert cropper.output_width == 1080
        assert cropper.output_height == 1920

    def test_init_custom_dimensions(self):
        cropper = VideoCropper(output_width=720, output_height=1280)
        assert cropper.output_width == 720
        assert cropper.output_height == 1280

    def test_calculate_crop_region_aspect_ratio_preservation(self):
        cropper = VideoCropper()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        person_bbox = (500, 200, 700, 800)

        crop_region = cropper.calculate_crop_region(frame, person_bbox)

        crop_x, crop_y, crop_width, crop_height = crop_region

        person_width = 200
        expected_crop_width = int(person_width * 3)
        assert crop_width == expected_crop_width

        original_aspect_ratio = 1920 / 1080
        expected_crop_height = int(crop_width / original_aspect_ratio)
        assert crop_height == expected_crop_height

    def test_calculate_crop_region_full_body_visibility(self):
        cropper = VideoCropper()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        person_bbox = (500, 100, 700, 900)

        crop_region = cropper.calculate_crop_region(frame, person_bbox)
        crop_x, crop_y, crop_width, crop_height = crop_region

        person_height = 800
        assert crop_height >= person_height

    def test_verify_full_body_visibility_true(self):
        cropper = VideoCropper()
        person_bbox = (100, 100, 300, 500)
        crop_region = (50, 50, 400, 600)

        result = cropper.verify_full_body_visibility(person_bbox, crop_region)
        assert result is True

    def test_verify_full_body_visibility_false(self):
        cropper = VideoCropper()
        person_bbox = (100, 100, 300, 500)
        crop_region = (50, 50, 350, 400)

        result = cropper.verify_full_body_visibility(person_bbox, crop_region)
        assert result is False

    def test_crop_frame(self):
        cropper = VideoCropper()
        frame = np.random.randint(0, 255, (1080, 1920, 3), dtype=np.uint8)
        crop_region = (100, 100, 500, 500)

        result = cropper.crop_frame(frame, crop_region)

        assert result.shape == (1920, 1080, 3)

    def test_smooth_crop_region_no_previous(self):
        cropper = VideoCropper()
        current_crop = (100, 100, 500, 500)
        previous_crop = None

        result = cropper.smooth_crop_region(current_crop, previous_crop)

        assert result == current_crop

    def test_smooth_crop_region_with_previous(self):
        cropper = VideoCropper()
        current_crop = (110, 110, 510, 510)
        previous_crop = (100, 100, 500, 500)

        result = cropper.smooth_crop_region(current_crop, previous_crop)

        assert result[0] > previous_crop[0]
        assert result[0] < current_crop[0]

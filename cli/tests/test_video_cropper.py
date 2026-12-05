import sys
from pathlib import Path

import numpy as np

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

        crop_aspect_ratio = crop_width / crop_height
        target_aspect_ratio = 1080 / 1920  # 9:16

        assert abs(crop_aspect_ratio - target_aspect_ratio) < 0.01

        assert crop_height >= 600

    def test_calculate_crop_region_full_body_visibility(self):
        cropper = VideoCropper()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        person_bbox = (500, 100, 700, 900)

        crop_region = cropper.calculate_crop_region(frame, person_bbox)
        crop_x, crop_y, crop_width, crop_height = crop_region

        person_height = 800
        assert crop_height >= person_height - 1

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

    def test_crop_frame_geometry_preservation_16x9(self):
        cropper = VideoCropper()
        frame = np.random.randint(1, 255, (1080, 1920, 3), dtype=np.uint8)
        crop_region = (100, 100, 700, 500)

        result = cropper.crop_frame(frame, crop_region)

        assert result.shape == (1920, 1080, 3)

        crop = frame[100:500, 100:700]
        crop_width = 600
        crop_height = 400
        crop_aspect_ratio = crop_width / crop_height

        scale_x = 1080 / crop_width
        scale_y = 1920 / crop_height
        uniform_scale = min(scale_x, scale_y)

        expected_width = int(crop_width * uniform_scale)
        expected_height = int(crop_height * uniform_scale)
        expected_aspect_ratio = expected_width / expected_height

        assert abs(crop_aspect_ratio - expected_aspect_ratio) < 0.01

        is_valid = cropper.validate_geometry_preservation(crop, result)
        assert is_valid is True

    def test_crop_frame_geometry_preservation_4x3(self):
        cropper = VideoCropper()
        frame = np.random.randint(1, 255, (1080, 1920, 3), dtype=np.uint8)
        crop_region = (100, 100, 800, 700)

        result = cropper.crop_frame(frame, crop_region)

        assert result.shape == (1920, 1080, 3)

        crop = frame[100:700, 100:800]
        crop_width = 700
        crop_height = 600
        crop_aspect_ratio = crop_width / crop_height

        scale_x = 1080 / crop_width
        scale_y = 1920 / crop_height
        uniform_scale = min(scale_x, scale_y)

        expected_width = int(crop_width * uniform_scale)
        expected_height = int(crop_height * uniform_scale)
        expected_aspect_ratio = expected_width / expected_height

        assert abs(crop_aspect_ratio - expected_aspect_ratio) < 0.01

        is_valid = cropper.validate_geometry_preservation(crop, result)
        assert is_valid is True

    def test_crop_frame_geometry_preservation_1x1(self):
        cropper = VideoCropper()
        frame = np.random.randint(0, 255, (1080, 1920, 3), dtype=np.uint8)
        crop_region = (100, 100, 600, 600)

        result = cropper.crop_frame(frame, crop_region)

        assert result.shape == (1920, 1080, 3)

        crop_width = 500
        crop_height = 500
        crop_aspect_ratio = crop_width / crop_height

        non_zero_pixels = np.any(result, axis=2)
        rows = np.any(non_zero_pixels, axis=1)
        cols = np.any(non_zero_pixels, axis=0)

        output_crop_height = np.sum(rows)
        output_crop_width = np.sum(cols)
        output_aspect_ratio = output_crop_width / output_crop_height

        assert abs(crop_aspect_ratio - output_aspect_ratio) < 0.01

    def test_pad_to_output_size_uniform_scaling(self):
        cropper = VideoCropper()
        crop = np.random.randint(0, 255, (100, 200, 3), dtype=np.uint8)

        result = cropper.pad_to_output_size(crop, 200, 100)

        assert result.shape == (1920, 1080, 3)

    def test_pad_to_output_size_padding_16x9(self):
        cropper = VideoCropper()
        crop = np.random.randint(0, 255, (100, 200, 3), dtype=np.uint8)

        result = cropper.pad_to_output_size(crop, 200, 100)

        assert result.shape == (1920, 1080, 3)

        non_zero_pixels = np.any(result, axis=2)
        rows = np.any(non_zero_pixels, axis=1)
        cols = np.any(non_zero_pixels, axis=0)

        output_crop_height = np.sum(rows)
        output_crop_width = np.sum(cols)

        assert output_crop_width <= 1080
        assert output_crop_height < 1920

        crop_aspect_ratio = 200 / 100
        output_aspect_ratio = output_crop_width / output_crop_height

        assert abs(crop_aspect_ratio - output_aspect_ratio) < 0.01

    def test_pad_to_output_size_centering(self):
        cropper = VideoCropper()
        crop = np.random.randint(0, 255, (100, 200, 3), dtype=np.uint8)
        crop[0:50, 0:100] = [255, 0, 0]

        result = cropper.pad_to_output_size(crop, 200, 100)

        non_zero_pixels = np.any(result, axis=2)
        rows = np.any(non_zero_pixels, axis=1)
        cols = np.any(non_zero_pixels, axis=0)

        first_row = np.where(rows)[0][0]
        last_row = np.where(rows)[0][-1]
        first_col = np.where(cols)[0][0]
        last_col = np.where(cols)[0][-1]

        top_padding = first_row
        bottom_padding = 1920 - last_row - 1
        left_padding = first_col
        right_padding = 1080 - last_col - 1

        assert abs(top_padding - bottom_padding) <= 1
        assert abs(left_padding - right_padding) <= 1

    def test_validate_geometry_preservation(self):
        cropper = VideoCropper()
        frame = np.random.randint(1, 255, (1080, 1920, 3), dtype=np.uint8)
        crop_region = (100, 100, 300, 200)

        crop = frame[100:200, 100:300]
        result = cropper.crop_frame(frame, crop_region)

        is_valid = cropper.validate_geometry_preservation(crop, result)

        assert is_valid is True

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


class TestRegionRendering:
    def test_extract_region_inside_frame(self):
        frame = np.random.randint(0, 255, (100, 200, 3), dtype=np.uint8)
        region = VideoCropper.extract_region(frame, (10, 20, 30, 40))
        assert region.shape == (40, 30, 3)
        assert np.array_equal(region, frame[20:60, 10:40])

    def test_extract_region_outside_frame_is_black_padded(self):
        frame = np.full((100, 200, 3), 255, dtype=np.uint8)
        region = VideoCropper.extract_region(frame, (-10, -20, 50, 60))
        assert region.shape == (60, 50, 3)
        assert region[:20].max() == 0  # above the frame
        assert region[:, :10].max() == 0  # left of the frame
        assert region[20:, 10:].min() == 255

    def test_render_region_uniform_scale(self):
        cropper = VideoCropper(output_width=1080, output_height=1920)
        frame = np.full((2160, 3840, 3), 200, dtype=np.uint8)
        # region wider than 9:16 -> letterbox top/bottom, no stretching
        out = cropper.render_region(frame, (0, 0, 2000, 2000))
        assert out.shape == (1920, 1080, 3)
        assert out[0].max() == 0 and out[-1].max() == 0
        filled_rows = np.flatnonzero(out[:, 540, 0] > 0)
        assert len(filled_rows) == 1080  # 2000x2000 scaled by 0.54 -> 1080x1080

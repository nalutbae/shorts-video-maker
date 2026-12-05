import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class VideoCropper:
    def __init__(
        self,
        output_width: int = 1080,
        output_height: int = 1920,
        enable_zoom: bool = False,
        zoom_factor: float = 3.0,
        padding_ratio: float = 1.4,
    ):
        """
        Args:
            output_width: 출력 영상의 너비
            output_height: 출력 영상의 높이
            enable_zoom: True면 줌 효과 활성화, False면 고정 크기로 팔로우만
            zoom_factor: 줌 효과 사용 시 사람 크기 대비 배율 (기본 3.0, 큰 값일수록 여백 많음)
            padding_ratio: Follow 모드에서 사람 크기 대비 여백 비율 (기본 1.5, 작을수록 사람이 크게 보임)
                          1.0 = 여백 없음 (사람이 화면 가득 참)
                          1.5 = 적당한 여백 (권장)
                          2.0 = 여백 많음
        """
        self.output_width = output_width
        self.output_height = output_height
        self.enable_zoom = enable_zoom
        self.zoom_factor = zoom_factor
        self.padding_ratio = padding_ratio

    def calculate_crop_region(
        self,
        frame: np.ndarray,
        person_bbox: tuple[int, int, int, int],
        frame_idx: int = 0,
    ) -> tuple[int, int, int, int]:
        frame_height, frame_width = frame.shape[:2]

        x1, y1, x2, y2 = person_bbox
        person_width = x2 - x1
        person_height = y2 - y1

        target_aspect_ratio = self.output_width / self.output_height

        if self.enable_zoom:
            # Zoom 모드: 사람 크기에 따라 crop 크기가 변함
            crop_width = int(person_width * self.zoom_factor)
            crop_height = int(crop_width / target_aspect_ratio)

            # person_height보다 작으면 스케일 조정
            if crop_height < person_height:
                scale_factor = person_height / crop_height
                crop_height = int(crop_height * scale_factor)
                crop_width = int(crop_width * scale_factor)

            # 프레임 범위를 벗어나지 않도록 제한
            if crop_width > frame_width:
                crop_width = frame_width
                crop_height = int(crop_width / target_aspect_ratio)
            
            if crop_height > frame_height:
                crop_height = frame_height
                crop_width = int(crop_height * target_aspect_ratio)
        else:
            # Follow 모드: padding_ratio에 따라 crop 크기 결정
            # 사람 크기 기준으로 여백 계산
            desired_crop_width = int(person_width * self.padding_ratio)
            desired_crop_height = int(person_height * self.padding_ratio)
            
            # aspect ratio를 맞추기 위해 조정
            if desired_crop_width / desired_crop_height > target_aspect_ratio:
                # 너비 기준으로 높이 조정
                crop_width = desired_crop_width
                crop_height = int(crop_width / target_aspect_ratio)
            else:
                # 높이 기준으로 너비 조정
                crop_height = desired_crop_height
                crop_width = int(crop_height * target_aspect_ratio)
            
            # 프레임 범위를 벗어나지 않도록 제한
            if crop_width > frame_width:
                crop_width = frame_width
                crop_height = int(crop_width / target_aspect_ratio)
            
            if crop_height > frame_height:
                crop_height = frame_height
                crop_width = int(crop_height * target_aspect_ratio)

        # 프레임 범위를 벗어나지 않도록 최종 검증
        crop_width = min(crop_width, frame_width)
        crop_height = min(crop_height, frame_height)

        person_center_x = (x1 + x2) / 2
        person_center_y = (y1 + y2) / 2

        # crop 영역의 중심 위치 계산 (사람을 따라 움직임)
        crop_x = int(person_center_x - crop_width / 2)
        
        # 사람의 하단을 기준으로 crop 영역 배치 (발 아래 여백 최소화)
        # person_bottom에서 crop_height의 85% 지점에 위치시킴 (머리 위 여백 확보)
        person_bottom = y2
        crop_y = int(person_bottom - crop_height * 0.90)

        # 프레임 경계 내로 제한
        crop_x = max(0, min(crop_x, frame_width - crop_width))
        crop_y = max(0, min(crop_y, frame_height - crop_height))

        # 최종 검증
        if crop_x + crop_width > frame_width:
            crop_x = frame_width - crop_width
        if crop_y + crop_height > frame_height:
            crop_y = frame_height - crop_height

        return crop_x, crop_y, crop_width, crop_height

    def pad_to_output_size(
        self,
        scaled_crop: np.ndarray,
        crop_width: int,
        crop_height: int,
    ) -> np.ndarray:
        scale_x = self.output_width / crop_width
        scale_y = self.output_height / crop_height
        uniform_scale = min(scale_x, scale_y)

        scaled_width = int(crop_width * uniform_scale)
        scaled_height = int(crop_height * uniform_scale)

        scaled_width = max(1, min(scaled_width, self.output_width))
        scaled_height = max(1, min(scaled_height, self.output_height))
        resized_crop = cv2.resize(
            scaled_crop,
            (scaled_width, scaled_height),
            # INTER_AREA avoids aliasing on strong downscaling (e.g. 4K group
            # shots); for mild scaling INTER_LINEAR is sharp enough and faster
            interpolation=(
                cv2.INTER_AREA if uniform_scale < 0.6 else cv2.INTER_LINEAR
            ),
        )

        canvas = np.zeros(
            (self.output_height, self.output_width, 3), dtype=np.uint8
        )

        pad_left = (self.output_width - scaled_width) // 2
        pad_top = (self.output_height - scaled_height) // 2

        canvas[
            pad_top : pad_top + scaled_height,
            pad_left : pad_left + scaled_width,
        ] = resized_crop

        logger.debug(
            f"Uniform scale: {uniform_scale:.4f}, "
            f"Padding: top={pad_top}, left={pad_left}"
        )

        scale_x_check = scaled_width / crop_width
        scale_y_check = scaled_height / crop_height
        scale_diff = abs(scale_x_check - scale_y_check)

        if scale_diff > 0.01:
            logger.error(
                f"Non-uniform scaling detected! "
                f"scale_x: {scale_x_check:.4f}, scale_y: {scale_y_check:.4f}, "
                f"diff: {scale_diff:.4f}"
            )

        return canvas

    def crop_frame(
        self,
        frame: np.ndarray,
        crop_region: tuple[int, int, int, int],
    ) -> np.ndarray:
        crop_x, crop_y, crop_width, crop_height = crop_region
        cropped = frame[crop_y : crop_y + crop_height, crop_x : crop_x + crop_width]

        return self.pad_to_output_size(cropped, crop_width, crop_height)

    @staticmethod
    def extract_region(
        frame: np.ndarray, crop_region: tuple[int, int, int, int]
    ) -> np.ndarray:
        """Cut ``crop_region`` (x, y, w, h) out of ``frame``.

        The region may extend past the frame edges; that part is filled with
        black (padding instead of distortion). The returned array is always
        exactly ``h x w`` so a single uniform scale can be applied afterwards.
        """
        x, y, w, h = (int(v) for v in crop_region)
        fh, fw = frame.shape[:2]
        sx1, sy1 = max(0, x), max(0, y)
        sx2, sy2 = min(fw, x + w), min(fh, y + h)
        if sx1 == x and sy1 == y and sx2 == x + w and sy2 == y + h:
            return frame[y : y + h, x : x + w]
        out = np.zeros((h, w, frame.shape[2]), dtype=frame.dtype)
        if sx2 > sx1 and sy2 > sy1:
            out[sy1 - y : sy2 - y, sx1 - x : sx2 - x] = frame[sy1:sy2, sx1:sx2]
        return out

    def render_region(
        self, frame: np.ndarray, crop_region: tuple[int, int, int, int]
    ) -> np.ndarray:
        """Crop (with black padding outside the frame) and uniformly scale to
        the output canvas."""
        region = self.extract_region(frame, crop_region)
        return self.pad_to_output_size(region, region.shape[1], region.shape[0])

    def process_frame(
        self,
        frame: np.ndarray,
        person_bbox: tuple[int, int, int, int],
        frame_idx: int = 0,
    ) -> np.ndarray:
        crop_region = self.calculate_crop_region(frame, person_bbox, frame_idx)
        return self.crop_frame(frame, crop_region)

    def verify_full_body_visibility(
        self,
        person_bbox: tuple[int, int, int, int],
        crop_region: tuple[int, int, int, int],
    ) -> bool:
        crop_x, crop_y, crop_width, crop_height = crop_region
        x1, y1, x2, y2 = person_bbox

        in_crop_x = x1 >= crop_x and x2 <= crop_x + crop_width
        in_crop_y = y1 >= crop_y and y2 <= crop_y + crop_height

        return in_crop_x and in_crop_y

    def validate_geometry_preservation(
        self,
        original_crop: np.ndarray,
        output_frame: np.ndarray,
    ) -> bool:
        crop_aspect = original_crop.shape[1] / original_crop.shape[0]
        crop_width = original_crop.shape[1]
        crop_height = original_crop.shape[0]

        scale_x = self.output_width / crop_width
        scale_y = self.output_height / crop_height
        uniform_scale = min(scale_x, scale_y)

        expected_scaled_width = int(crop_width * uniform_scale)
        expected_scaled_height = int(crop_height * uniform_scale)

        if expected_scaled_width == self.output_width:
            output_crop_width = self.output_width
            output_crop_height = expected_scaled_height
        else:
            output_crop_width = expected_scaled_width
            output_crop_height = self.output_height

        output_crop_aspect = output_crop_width / output_crop_height

        aspect_ratio_diff = abs(crop_aspect - output_crop_aspect)
        is_valid = aspect_ratio_diff < 0.01

        if not is_valid:
            logger.error(
                f"Geometry violation detected! "
                f"Original aspect: {crop_aspect:.4f}, "
                f"Output crop aspect: {output_crop_aspect:.4f}, "
                f"Diff: {aspect_ratio_diff:.4f}"
            )

        return is_valid

    def smooth_crop_region(
        self,
        current_crop: tuple[int, int, int, int],
        previous_crop: tuple[int, int, int, int] | None,
        smoothing_factor: float = 0.3,
    ) -> tuple[int, int, int, int]:
        if previous_crop is None:
            return current_crop

        smooth_x = int(
            previous_crop[0] * (1 - smoothing_factor)
            + current_crop[0] * smoothing_factor
        )
        smooth_y = int(
            previous_crop[1] * (1 - smoothing_factor)
            + current_crop[1] * smoothing_factor
        )
        smooth_width = int(
            previous_crop[2] * (1 - smoothing_factor)
            + current_crop[2] * smoothing_factor
        )
        smooth_height = int(
            previous_crop[3] * (1 - smoothing_factor)
            + current_crop[3] * smoothing_factor
        )

        return (smooth_x, smooth_y, smooth_width, smooth_height)

    def visualize_crop(
        self,
        frame: np.ndarray,
        crop_region: tuple[int, int, int, int],
    ) -> np.ndarray:
        vis_frame = frame.copy()
        crop_x, crop_y, crop_width, crop_height = crop_region

        cv2.rectangle(
            vis_frame,
            (crop_x, crop_y),
            (crop_x + crop_width, crop_y + crop_height),
            (0, 255, 255),
            3,
        )

        return vis_frame
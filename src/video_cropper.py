import cv2
import numpy as np
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class VideoCropper:
    def __init__(self, output_width: int = 1080, output_height: int = 1920):
        self.output_width = output_width
        self.output_height = output_height

    def calculate_crop_region(
        self,
        frame: np.ndarray,
        person_bbox: Tuple[int, int, int, int],
        frame_idx: int = 0,
    ) -> Tuple[int, int, int, int]:
        frame_height, frame_width = frame.shape[:2]
        original_aspect_ratio = frame_width / frame_height

        x1, y1, x2, y2 = person_bbox
        person_width = x2 - x1
        person_height = y2 - y1
        person_center_x = (x1 + x2) / 2
        person_center_y = (y1 + y2) / 2

        crop_width = int(person_width * 3)
        crop_height = int(crop_width / original_aspect_ratio)

        person_full_height = person_height
        if crop_height < person_full_height:
            scale_factor = person_full_height / crop_height
            crop_height = int(crop_height * scale_factor)
            crop_width = int(crop_width * scale_factor)

        crop_x = int(person_center_x - crop_width / 2)
        crop_y = int(person_center_y - crop_height / 3)

        crop_x = max(0, min(crop_x, frame_width - crop_width))
        crop_y = max(0, min(crop_y, frame_height - crop_height))

        if crop_x < 0:
            crop_x = 0
        if crop_y < 0:
            crop_y = 0
        if crop_x + crop_width > frame_width:
            crop_x = frame_width - crop_width
        if crop_y + crop_height > frame_height:
            crop_y = frame_height - crop_height

        return crop_x, crop_y, crop_width, crop_height

    def crop_frame(
        self,
        frame: np.ndarray,
        crop_region: Tuple[int, int, int, int],
    ) -> np.ndarray:
        crop_x, crop_y, crop_width, crop_height = crop_region
        cropped = frame[crop_y : crop_y + crop_height, crop_x : crop_x + crop_width]

        resized = cv2.resize(
            cropped, (self.output_width, self.output_height), interpolation=cv2.INTER_LINEAR
        )

        return resized

    def process_frame(
        self,
        frame: np.ndarray,
        person_bbox: Tuple[int, int, int, int],
        frame_idx: int = 0,
    ) -> np.ndarray:
        crop_region = self.calculate_crop_region(frame, person_bbox, frame_idx)
        return self.crop_frame(frame, crop_region)

    def verify_full_body_visibility(
        self,
        person_bbox: Tuple[int, int, int, int],
        crop_region: Tuple[int, int, int, int],
    ) -> bool:
        crop_x, crop_y, crop_width, crop_height = crop_region
        x1, y1, x2, y2 = person_bbox

        in_crop_x = x1 >= crop_x and x2 <= crop_x + crop_width
        in_crop_y = y1 >= crop_y and y2 <= crop_y + crop_height

        return in_crop_x and in_crop_y

    def smooth_crop_region(
        self,
        current_crop: Tuple[int, int, int, int],
        previous_crop: Optional[Tuple[int, int, int, int]],
        smoothing_factor: float = 0.3,
    ) -> Tuple[int, int, int, int]:
        if previous_crop is None:
            return current_crop

        smooth_x = int(
            previous_crop[0] * (1 - smoothing_factor) + current_crop[0] * smoothing_factor
        )
        smooth_y = int(
            previous_crop[1] * (1 - smoothing_factor) + current_crop[1] * smoothing_factor
        )
        smooth_width = int(
            previous_crop[2] * (1 - smoothing_factor) + current_crop[2] * smoothing_factor
        )
        smooth_height = int(
            previous_crop[3] * (1 - smoothing_factor) + current_crop[3] * smoothing_factor
        )

        return (smooth_x, smooth_y, smooth_width, smooth_height)

    def visualize_crop(
        self,
        frame: np.ndarray,
        crop_region: Tuple[int, int, int, int],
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

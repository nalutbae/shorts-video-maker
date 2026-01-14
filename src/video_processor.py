import cv2
import logging
from typing import Dict, Optional

from .person_tracker import PersonTracker
from .video_cropper import VideoCropper
from .utils.video_utils import load_video, get_video_info, get_output_path

logger = logging.getLogger(__name__)


class VideoProcessor:
    def __init__(
        self,
        output_width: int = 1080,
        output_height: int = 1920,
        confidence_threshold: float = 0.5,
        enable_zoom: bool = False,
        zoom_factor: float = 3.0,
        padding_ratio: float = 1.4,
    ):
        self.output_width = output_width
        self.output_height = output_height
        self.confidence_threshold = confidence_threshold

        self.person_tracker = PersonTracker(
            confidence_threshold=confidence_threshold
        )
        self.video_cropper = VideoCropper(
            output_width=output_width,
            output_height=output_height,
            enable_zoom=enable_zoom,
            zoom_factor=zoom_factor,
            padding_ratio=padding_ratio,
        )

    def process_video(
        self,
        video_path: str,
        output_dir: str = "output",
        visualize: bool = False,
    ) -> Dict[int, str]:
        logger.info(f"Processing video: {video_path}")

        cap = load_video(video_path)
        video_info = get_video_info(cap)
        logger.info(f"Video info: {video_info}")

        video_writers: Dict[int, cv2.VideoWriter] = {}
        person_frame_counts: Dict[int, int] = {}
        previous_crop_regions: Dict[int, Optional[tuple]] = {}
        frame_idx = 0

        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break

                tracked_persons = self.person_tracker.track_persons(frame, frame_idx)

                for person in tracked_persons:
                    person_id = person["track_id"]
                    bbox = tuple(person["bbox"])

                    crop_region = self.video_cropper.calculate_crop_region(
                        frame, bbox, frame_idx
                    )

                    if not self.video_cropper.verify_full_body_visibility(
                        bbox, crop_region
                    ):
                        logger.warning(
                            f"Frame {frame_idx}: Person {person_id} not fully visible"
                        )

                    smoothed_crop = self.video_cropper.smooth_crop_region(
                        crop_region,
                        previous_crop_regions.get(person_id),
                    )

                    cropped_frame = self.video_cropper.crop_frame(frame, smoothed_crop)

                    if person_id not in video_writers:
                        output_path = get_output_path(
                            video_path, person_id, output_dir
                        )
                        fourcc = int(
                            cv2.VideoWriter_fourcc(*"H264")  # type: ignore
                        )
                        video_writers[person_id] = cv2.VideoWriter(
                            output_path,
                            fourcc,
                            video_info["fps"],
                            (self.output_width, self.output_height),
                        )
                        person_frame_counts[person_id] = 0
                        logger.info(
                            f"Created output for person {person_id}: {output_path}"
                        )

                    video_writers[person_id].write(cropped_frame)
                    person_frame_counts[person_id] += 1
                    previous_crop_regions[person_id] = smoothed_crop

                frame_idx += 1

                if frame_idx % 30 == 0:
                    logger.info(f"Processed {frame_idx} frames")

        finally:
            cap.release()
            for writer in video_writers.values():
                writer.release()

        output_paths = {}
        for person_id, frame_count in person_frame_counts.items():
            if frame_count < 10:
                logger.warning(
                    f"Skipping person {person_id}: too few frames ({frame_count})"
                )
                continue

            output_path = get_output_path(video_path, person_id, output_dir)
            output_paths[person_id] = output_path
            logger.info(
                f"Saved video for person {person_id}: {output_path} "
                f"({frame_count} frames)"
            )

        self.person_tracker.reset_tracker()
        return output_paths

    def process_single_person(
        self,
        video_path: str,
        person_id: int,
        output_dir: str = "output",
    ) -> Optional[str]:
        cap = load_video(video_path)
        video_info = get_video_info(cap)
        output_path = get_output_path(video_path, person_id, output_dir)

        fourcc = int(
            cv2.VideoWriter_fourcc(*"H264")  # type: ignore
        )
        writer = cv2.VideoWriter(
            output_path,
            fourcc,
            video_info["fps"],
            (self.output_width, self.output_height),
        )

        try:
            frames = 0
            previous_crop = None
            frame_idx = 0

            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break

                tracked_persons = self.person_tracker.track_persons(frame, frame_idx)
                person_bbox = self.person_tracker.get_person_bbox(
                    tracked_persons, person_id
                )

                if person_bbox is None:
                    logger.warning(
                        f"Frame {frame_idx}: Person {person_id} not detected"
                    )
                    frame_idx += 1
                    continue

                crop_region = self.video_cropper.calculate_crop_region(
                    frame, person_bbox, frame_idx
                )

                smoothed_crop = self.video_cropper.smooth_crop_region(
                    crop_region, previous_crop
                )

                cropped_frame = self.video_cropper.crop_frame(frame, smoothed_crop)
                writer.write(cropped_frame)
                frames += 1

                previous_crop = smoothed_crop
                frame_idx += 1

        finally:
            cap.release()
            writer.release()

        if frames < 10:
            logger.warning(
                f"Too few frames ({frames}) for person {person_id}"
            )
            return None

        logger.info(
            f"Saved video for person {person_id}: {output_path} ({frames} frames)"
        )
        return output_path

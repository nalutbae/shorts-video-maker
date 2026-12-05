"""Legacy single-pass processor (kept for comparison; see dance_pipeline)."""

from __future__ import annotations

import gc
import logging

from .branding import default_watermark_text
from .person_tracker import PersonTracker
from .progress import STAGE_LEGACY, ProgressCallback, report
from .utils.ffmpeg_writer import VideoWriter
from .utils.video_utils import get_output_path, get_video_info, load_video
from .video_cropper import VideoCropper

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
        max_persons: int = 5,
        iou_threshold: float = 0.6,
        frame_skip: int = 0,
        require_full_body: bool = False,
        min_body_height_ratio: float = 0.6,
        active_track_window: int = 60,
        max_missed_frames: int = 30,
        cost_threshold: float = 80.0,
        model_path: str = "yolov8n.pt",
    ):
        self.output_width = output_width
        self.output_height = output_height
        self.confidence_threshold = confidence_threshold
        self.max_persons = max_persons
        self.frame_skip = frame_skip
        self.watermark = default_watermark_text()  # build-time branding

        self.person_tracker = PersonTracker(
            model_path=model_path,
            confidence_threshold=confidence_threshold,
            max_persons=max_persons,
            iou_threshold=iou_threshold,
            require_full_body=require_full_body,
            min_body_height_ratio=min_body_height_ratio,
            active_track_window=active_track_window,
            max_missed_frames=max_missed_frames,
            cost_threshold=cost_threshold,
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
        progress: ProgressCallback | None = None,
    ) -> dict[int, str]:
        logger.info(f"Processing video: {video_path}")
        logger.info(f"Max persons limit: {self.max_persons}")
        logger.info(f"Frame skip: {self.frame_skip} (0 = process all frames)")

        cap = load_video(video_path)
        video_info = get_video_info(cap)
        logger.info(f"Video info: {video_info}")

        video_writers: dict[int, VideoWriter] = {}
        person_frame_counts: dict[int, int] = {}
        previous_crop_regions: dict[int, tuple | None] = {}
        frame_idx = 0
        processed_frame_count = 0

        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                report(progress, STAGE_LEGACY, frame_idx + 1, video_info["frame_count"])

                if self.frame_skip > 0 and frame_idx % (self.frame_skip + 1) != 0:
                    frame_idx += 1
                    continue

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
                        if len(video_writers) >= self.max_persons:
                            logger.warning(
                                f"Max persons limit ({self.max_persons}) reached, "
                                f"skipping person {person_id}"
                            )
                            continue

                        output_path = get_output_path(video_path, person_id, output_dir)
                        video_writers[person_id] = VideoWriter(
                            output_path,
                            video_info["fps"],
                            (self.output_width, self.output_height),
                            watermark=self.watermark,
                        )
                        person_frame_counts[person_id] = 0
                        logger.info(
                            f"Created output for person {person_id}: {output_path}"
                        )

                    video_writers[person_id].write(cropped_frame)
                    person_frame_counts[person_id] += 1
                    previous_crop_regions[person_id] = smoothed_crop

                frame_idx += 1
                processed_frame_count += 1

                if processed_frame_count % 30 == 0:
                    logger.info(f"Processed {processed_frame_count} frames")

                if processed_frame_count % 100 == 0:
                    gc.collect()

        finally:
            cap.release()
            for writer in video_writers.values():
                writer.release()
            gc.collect()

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
        progress: ProgressCallback | None = None,
    ) -> str | None:
        cap = load_video(video_path)
        video_info = get_video_info(cap)
        output_path = get_output_path(video_path, person_id, output_dir)

        writer = VideoWriter(
            output_path,
            video_info["fps"],
            (self.output_width, self.output_height),
            watermark=self.watermark,
        )

        try:
            frames = 0
            previous_crop = None
            frame_idx = 0

            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                report(progress, STAGE_LEGACY, frame_idx + 1, video_info["frame_count"])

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
            logger.warning(f"Too few frames ({frames}) for person {person_id}")
            return None

        logger.info(
            f"Saved video for person {person_id}: {output_path} ({frames} frames)"
        )
        return output_path

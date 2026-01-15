#!/usr/bin/env python3
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.video_processor import VideoProcessor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Process videos to create person-centric vertical clips"
    )
    parser.add_argument(
        "video_path",
        type=str,
        help="Path to input video file"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Directory to save output videos (default: output)"
    )
    parser.add_argument(
        "--person-id",
        type=int,
        default=None,
        help="Process only specific person ID (default: process all persons)"
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1080,
        help="Output video width (default: 1080)"
    )
    parser.add_argument(
        "--height",
        type=int,
        default=1920,
        help="Output video height (default: 1920)"
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.5,
        help="Person detection confidence threshold (default: 0.5)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--enable-zoom",
        action="store_true",
        help="Enable camera zoom effect (default: disabled)"
    )
    parser.add_argument(
        "--disable-zoom",
        action="store_true",
        help="Disable camera zoom effect, use fixed crop (default)"
    )
    parser.add_argument(
        "--zoom-factor",
        type=float,
        default=3.0,
        help="Zoom factor when enabled (default: 3.0)"
    )
    parser.add_argument(
        "--padding-ratio",
        type=float,
        default=1.4,
        help="Padding ratio for person (default: 1.4)"
    )
    parser.add_argument(
        "--max-persons",
        type=int,
        default=5,
        help="Maximum number of persons to track simultaneously (default: 5)"
    )
    parser.add_argument(
        "--iou-threshold",
        type=float,
        default=0.6,
        help="IoU threshold for filtering overlapping persons (default: 0.6)"
    )
    parser.add_argument(
        "--frame-skip",
        type=int,
        default=0,
        help="Skip every N frames (0 = process all frames, default: 0)"
    )
    parser.add_argument(
        "--require-full-body",
        action="store_true",
        help="Only track persons with full body visible (default: disabled)"
    )
    parser.add_argument(
        "--min-body-height-ratio",
        type=float,
        default=0.6,
        help="Minimum body height ratio for full body detection (default: 0.6)"
    )
    parser.add_argument(
        "--active-track-window",
        type=int,
        default=60,
        help="Frames to keep track active when person is not detected (default: 60)"
    )
    parser.add_argument(
        "--max-missed-frames",
        type=int,
        default=30,
        help="Max missed frames before dropping track (default: 30)"
    )
    parser.add_argument(
        "--cost-threshold",
        type=float,
        default=80.0,
        help="Cost threshold for track assignment (default: 80.0, higher = looser matching)"
    )

    args = parser.parse_args()

    # Zoom 설정 결정
    enable_zoom = args.enable_zoom
    if args.disable_zoom:
        enable_zoom = False

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if not Path(args.video_path).exists():
        logger.error(f"Video file not found: {args.video_path}")
        sys.exit(1)

    logger.info(f"Starting video processing for: {args.video_path}")

    processor = VideoProcessor(
        output_width=args.width,
        output_height=args.height,
        confidence_threshold=args.confidence,
        enable_zoom=enable_zoom,
        zoom_factor=args.zoom_factor,
        padding_ratio=args.padding_ratio,
        max_persons=args.max_persons,
        iou_threshold=args.iou_threshold,
        frame_skip=args.frame_skip,
        require_full_body=args.require_full_body,
        min_body_height_ratio=args.min_body_height_ratio,
        active_track_window=args.active_track_window,
        max_missed_frames=args.max_missed_frames,
        cost_threshold=args.cost_threshold,
    )

    if args.require_full_body:
        logger.info(
            f"Full body filtering enabled (min ratio: {args.min_body_height_ratio})"
        )
    logger.info(
        f"Tracking settings: active_window={args.active_track_window}, "
        f"max_missed={args.max_missed_frames}, cost_threshold={args.cost_threshold}"
    )

    zoom_mode = "Zoom mode" if enable_zoom else "Follow mode"
    logger.info(f"Using {zoom_mode}")

    try:
        if args.person_id is not None:
            logger.info(f"Processing single person ID: {args.person_id}")
            output_path = processor.process_single_person(
                video_path=args.video_path,
                person_id=args.person_id,
                output_dir=args.output_dir,
            )
            if output_path:
                logger.info(f"Successfully created: {output_path}")
            else:
                logger.error(f"Failed to process person {args.person_id}")
                sys.exit(1)
        else:
            logger.info("Processing all detected persons")
            output_paths = processor.process_video(
                video_path=args.video_path,
                output_dir=args.output_dir,
            )
            if output_paths:
                logger.info(f"Successfully created {len(output_paths)} video(s)")
                for person_id, path in output_paths.items():
                    logger.info(f"  Person {person_id}: {path}")
            else:
                logger.warning("No persons detected or processed")
                sys.exit(1)

    except Exception as e:
        logger.error(f"Error processing video: {e}", exc_info=True)
        sys.exit(1)

    logger.info("Processing complete!")


if __name__ == "__main__":
    main()

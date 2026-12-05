#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.camera_path import CameraConfig
from src.dance_pipeline import MultiDancerProcessor
from src.dancer_selector import SelectorConfig
from src.scene_analyzer import SceneAnalyzer
from src.video_processor import VideoProcessor

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Process videos to create person-centric vertical clips"
    )
    parser.add_argument("video_path", type=str, help="Path to input video file")
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Directory to save output videos (default: output)",
    )
    parser.add_argument(
        "--person-id",
        type=int,
        default=None,
        help="Process only a specific person/dancer ID (default: all)",
    )
    parser.add_argument(
        "--width", type=int, default=1080, help="Output video width (default: 1080)"
    )
    parser.add_argument(
        "--height", type=int, default=1920, help="Output video height (default: 1920)"
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.5,
        help="[legacy] Person detection confidence threshold (default: 0.5)",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument(
        "--enable-zoom",
        action="store_true",
        help="Enable camera zoom effect (default: disabled)",
    )
    parser.add_argument(
        "--disable-zoom",
        action="store_true",
        help="Disable camera zoom effect, use fixed crop (default)",
    )
    parser.add_argument(
        "--zoom-factor",
        type=float,
        default=3.0,
        help="Zoom factor when enabled (default: 3.0)",
    )
    parser.add_argument(
        "--padding-ratio",
        type=float,
        default=1.4,
        help="Padding ratio for person (default: 1.4)",
    )
    parser.add_argument(
        "--max-persons",
        type=int,
        default=5,
        help="Maximum number of persons to track simultaneously (default: 5)",
    )
    parser.add_argument(
        "--iou-threshold",
        type=float,
        default=0.6,
        help="IoU threshold for filtering overlapping persons (default: 0.6)",
    )
    parser.add_argument(
        "--frame-skip",
        type=int,
        default=0,
        help="Skip every N frames (0 = process all frames, default: 0)",
    )
    parser.add_argument(
        "--require-full-body",
        action="store_true",
        help="Only track persons with full body visible (default: disabled)",
    )
    parser.add_argument(
        "--min-body-height-ratio",
        type=float,
        default=0.6,
        help="Minimum body height ratio for full body detection (default: 0.6)",
    )
    parser.add_argument(
        "--active-track-window",
        type=int,
        default=60,
        help="Frames to keep track active when person is not detected (default: 60)",
    )
    parser.add_argument(
        "--max-missed-frames",
        type=int,
        default=30,
        help="Max missed frames before dropping track (default: 30)",
    )
    parser.add_argument(
        "--cost-threshold",
        type=float,
        default=80.0,
        help="Cost threshold for track assignment "
        "(default: 80.0, higher = looser matching)",
    )

    # ---- multi-dancer pipeline (default) --------------------------------
    md = parser.add_argument_group(
        "multi-dancer pipeline (default)",
        "Two-pass processing: analyse the whole video, reject the audience, "
        "then render one short per dancer.",
    )
    md.add_argument(
        "--legacy",
        action="store_true",
        help="Use the old single-pass processor instead",
    )
    md.add_argument(
        "--num-dancers",
        type=int,
        default=None,
        help="Number of dancers to output (default: auto-detect)",
    )
    md.add_argument(
        "--dancer-id",
        type=int,
        nargs="+",
        default=None,
        help="Render only these dancer ids (0 = leftmost; see *_dancers.jpg)",
    )
    md.add_argument(
        "--min-coverage",
        type=float,
        default=0.2,
        help="Min fraction of the video a dancer must appear in (default: 0.2)",
    )
    md.add_argument(
        "--roi",
        type=str,
        default=None,
        help="Stage region x1,y1,x2,y2 (0-1, normalised). Persons whose feet "
        "are outside are ignored, e.g. 0,0,1,0.85",
    )
    md.add_argument(
        "--group-shot",
        action="store_true",
        help="Also render a shot framing all dancers together",
    )
    md.add_argument(
        "--full-length",
        action="store_true",
        help="Render every output over the full video duration (synchronised)",
    )
    md.add_argument(
        "--smoothing",
        type=float,
        default=0.25,
        help="Camera pan smoothing in seconds (default: 0.25)",
    )
    md.add_argument(
        "--zoom-smoothing",
        type=float,
        default=0.5,
        help="Camera zoom smoothing in seconds (default: 0.5)",
    )
    md.add_argument(
        "--model",
        type=str,
        default="yolov8n-pose.pt",
        help="YOLO pose model (e.g. yolov8s-pose.pt for higher accuracy)",
    )
    md.add_argument(
        "--imgsz",
        type=int,
        default=1280,
        help="Detection inference size (default: 1280)",
    )
    md.add_argument(
        "--analysis-stride",
        type=int,
        default=1,
        help="Analyse every N-th frame for speed (default: 1)",
    )
    md.add_argument(
        "--reanalyze",
        action="store_true",
        help="Ignore the cached analysis and run detection again",
    )
    md.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not read/write the analysis cache",
    )
    md.add_argument(
        "--no-audio",
        action="store_true",
        help="Do not copy audio from the source video",
    )
    md.add_argument(
        "--debug-video",
        action="store_true",
        help="Write an overlay video with detections and crop windows",
    )
    md.add_argument(
        "--crf",
        type=int,
        default=18,
        help="H.264 quality, lower is better (default: 18)",
    )
    md.add_argument(
        "--preset",
        type=str,
        default="veryfast",
        help="x264 preset (default: veryfast)",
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

    if not args.legacy:
        sys.exit(run_multi_dancer(args, enable_zoom))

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


def parse_roi(value: str | None) -> tuple[float, float, float, float] | None:
    if not value:
        return None
    parts = [float(v) for v in value.split(",")]
    if len(parts) != 4 or not all(0.0 <= v <= 1.0 for v in parts):
        raise ValueError("--roi must be four numbers between 0 and 1: x1,y1,x2,y2")
    if parts[0] >= parts[2] or parts[1] >= parts[3]:
        raise ValueError("--roi must satisfy x1 < x2 and y1 < y2")
    return parts[0], parts[1], parts[2], parts[3]


def run_multi_dancer(args: argparse.Namespace, enable_zoom: bool) -> int:
    """Run the two-pass multi-dancer pipeline. Returns an exit code."""
    camera = CameraConfig(
        output_width=args.width,
        output_height=args.height,
        mode="zoom" if enable_zoom else "follow",
        padding_ratio=args.padding_ratio,
        zoom_factor=args.zoom_factor,
        position_smoothing_sec=args.smoothing,
        zoom_smoothing_sec=args.zoom_smoothing,
    )
    selector = SelectorConfig(
        num_dancers=args.num_dancers,
        min_coverage=args.min_coverage,
        roi=parse_roi(args.roi),
    )
    analyzer = SceneAnalyzer(
        model_path=args.model,
        imgsz=args.imgsz,
        stride=args.analysis_stride,
    )
    processor = MultiDancerProcessor(
        camera=camera,
        selector=selector,
        analyzer=analyzer,
        group_shot=args.group_shot,
        full_length=args.full_length,
        include_audio=not args.no_audio,
        crf=args.crf,
        preset=args.preset,
    )
    dancer_ids = args.dancer_id
    if dancer_ids is None and args.person_id is not None:
        dancer_ids = [args.person_id]
    try:
        outputs = processor.process_video(
            args.video_path,
            output_dir=args.output_dir,
            dancer_ids=dancer_ids,
            use_cache=not args.no_cache,
            reanalyze=args.reanalyze,
            debug_video=args.debug_video,
        )
    except Exception as e:
        logger.error(f"Error processing video: {e}", exc_info=True)
        return 1
    if not outputs:
        logger.warning("No dancers detected or processed")
        return 1
    logger.info(f"Successfully created {len(outputs)} video(s)")
    for name, path in outputs.items():
        logger.info(f"  {name}: {path}")
    return 0


if __name__ == "__main__":
    main()

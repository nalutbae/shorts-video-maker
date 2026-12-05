#!/usr/bin/env python3
"""Command line front-end. The GUI (../gui) exposes the same options."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.app_options import X264_PRESETS, RunOptions, parse_roi, run  # noqa: E402

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

D = RunOptions()  # defaults shared with the GUI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Process videos to create person-centric vertical clips"
    )
    parser.add_argument("video_path", type=str, help="Path to input video file")
    parser.add_argument(
        "--output-dir",
        type=str,
        default=D.output_dir,
        help=f"Directory to save output videos (default: {D.output_dir})",
    )
    parser.add_argument(
        "--person-id",
        type=int,
        default=None,
        help="Process only a specific person/dancer ID (default: all)",
    )
    parser.add_argument(
        "--width", type=int, default=D.width, help=f"Output width (default: {D.width})"
    )
    parser.add_argument(
        "--height",
        type=int,
        default=D.height,
        help=f"Output height (default: {D.height})",
    )
    parser.add_argument("--verbose", action="store_true", help="Verbose logging")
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
        default=D.zoom_factor,
        help=f"Zoom factor when enabled (default: {D.zoom_factor})",
    )
    parser.add_argument(
        "--padding-ratio",
        type=float,
        default=D.padding_ratio,
        help=f"Padding ratio for person (default: {D.padding_ratio})",
    )

    # ---- multi-dancer pipeline (default) --------------------------------
    md = parser.add_argument_group(
        "multi-dancer pipeline (default)",
        "Two-pass processing: analyse the whole video, reject the audience, "
        "then render one short per dancer.",
    )
    md.add_argument(
        "--legacy", action="store_true", help="Use the old single-pass processor"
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
        default=D.min_coverage,
        help="Min fraction of the video a dancer must appear in "
        f"(default: {D.min_coverage})",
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
        default=D.smoothing,
        help=f"Camera pan smoothing in seconds (default: {D.smoothing})",
    )
    md.add_argument(
        "--zoom-smoothing",
        type=float,
        default=D.zoom_smoothing,
        help=f"Camera zoom smoothing in seconds (default: {D.zoom_smoothing})",
    )
    md.add_argument(
        "--model",
        type=str,
        default=D.model,
        help="YOLO pose model (e.g. yolov8s-pose.pt for higher accuracy)",
    )
    md.add_argument(
        "--imgsz",
        type=int,
        default=D.imgsz,
        help=f"Detection inference size (default: {D.imgsz})",
    )
    md.add_argument(
        "--analysis-stride",
        type=int,
        default=D.analysis_stride,
        help="Analyse every N-th frame for speed (default: 1)",
    )
    md.add_argument(
        "--reanalyze",
        action="store_true",
        help="Ignore the cached analysis and run detection again",
    )
    md.add_argument(
        "--no-cache", action="store_true", help="Do not read/write the analysis cache"
    )
    md.add_argument(
        "--no-audio", action="store_true", help="Do not copy audio from the source"
    )
    md.add_argument(
        "--debug-video",
        action="store_true",
        help="Write an overlay video with detections and crop windows",
    )
    md.add_argument(
        "--crf",
        type=int,
        default=D.crf,
        help=f"H.264 quality, lower is better (default: {D.crf})",
    )
    md.add_argument(
        "--preset",
        type=str,
        default=D.preset,
        choices=X264_PRESETS,
        help=f"x264 preset (default: {D.preset})",
    )

    # ---- legacy pipeline -----------------------------------------------
    lg = parser.add_argument_group("legacy pipeline (--legacy)")
    lg.add_argument(
        "--confidence",
        type=float,
        default=D.confidence,
        help=f"Person detection confidence threshold (default: {D.confidence})",
    )
    lg.add_argument(
        "--max-persons",
        type=int,
        default=D.max_persons,
        help=f"Maximum persons tracked simultaneously (default: {D.max_persons})",
    )
    lg.add_argument(
        "--iou-threshold",
        type=float,
        default=D.iou_threshold,
        help=f"IoU threshold for overlapping persons (default: {D.iou_threshold})",
    )
    lg.add_argument(
        "--frame-skip",
        type=int,
        default=D.frame_skip,
        help="Skip every N frames (0 = process all frames, default: 0)",
    )
    lg.add_argument(
        "--require-full-body",
        action="store_true",
        help="Only track persons with full body visible (default: disabled)",
    )
    lg.add_argument(
        "--min-body-height-ratio",
        type=float,
        default=D.min_body_height_ratio,
        help="Minimum body height ratio for full body detection "
        f"(default: {D.min_body_height_ratio})",
    )
    lg.add_argument(
        "--active-track-window",
        type=int,
        default=D.active_track_window,
        help="Frames to keep track active when person is not detected "
        f"(default: {D.active_track_window})",
    )
    lg.add_argument(
        "--max-missed-frames",
        type=int,
        default=D.max_missed_frames,
        help="Max missed frames before dropping track "
        f"(default: {D.max_missed_frames})",
    )
    lg.add_argument(
        "--cost-threshold",
        type=float,
        default=D.cost_threshold,
        help="Cost threshold for track assignment "
        f"(default: {D.cost_threshold}, higher = looser matching)",
    )
    lg.add_argument(
        "--legacy-model",
        type=str,
        default=D.legacy_model,
        help="YOLO detection model for the legacy pipeline "
        f"(default: {D.legacy_model})",
    )
    return parser


def options_from_args(args: argparse.Namespace) -> RunOptions:
    return RunOptions(
        video_path=args.video_path,
        output_dir=args.output_dir,
        width=args.width,
        height=args.height,
        enable_zoom=args.enable_zoom and not args.disable_zoom,
        zoom_factor=args.zoom_factor,
        padding_ratio=args.padding_ratio,
        num_dancers=args.num_dancers,
        dancer_ids=args.dancer_id,
        min_coverage=args.min_coverage,
        roi=parse_roi(args.roi),
        group_shot=args.group_shot,
        full_length=args.full_length,
        smoothing=args.smoothing,
        zoom_smoothing=args.zoom_smoothing,
        model=args.model,
        imgsz=args.imgsz,
        analysis_stride=args.analysis_stride,
        reanalyze=args.reanalyze,
        use_cache=not args.no_cache,
        include_audio=not args.no_audio,
        debug_video=args.debug_video,
        crf=args.crf,
        preset=args.preset,
        legacy=args.legacy,
        person_id=args.person_id,
        confidence=args.confidence,
        max_persons=args.max_persons,
        iou_threshold=args.iou_threshold,
        frame_skip=args.frame_skip,
        require_full_body=args.require_full_body,
        min_body_height_ratio=args.min_body_height_ratio,
        active_track_window=args.active_track_window,
        max_missed_frames=args.max_missed_frames,
        cost_threshold=args.cost_threshold,
        legacy_model=args.legacy_model,
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    if not Path(args.video_path).exists():
        logger.error(f"Video file not found: {args.video_path}")
        return 1
    try:
        options = options_from_args(args)
        options.validate()
    except ValueError as e:
        logger.error(str(e))
        return 2

    mode = "legacy single-pass" if options.legacy else "multi-dancer"
    camera = "zoom" if options.enable_zoom else "follow"
    logger.info(f"Processing {args.video_path} ({mode} pipeline, {camera} camera)")
    try:
        outputs = run(options)
    except Exception as e:
        logger.error(f"Error processing video: {e}", exc_info=True)
        return 1
    if not outputs:
        logger.warning("No persons/dancers detected or processed")
        return 1
    logger.info(f"Successfully created {len(outputs)} video(s)")
    for name, path in outputs.items():
        logger.info(f"  {name}: {path}")
    logger.info("Processing complete!")
    return 0


if __name__ == "__main__":
    sys.exit(main())

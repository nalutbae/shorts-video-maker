"""Every user-facing option in one place, shared by the CLI and the GUI.

Both front-ends fill a :class:`RunOptions` and hand it to the builders below,
so they always expose exactly the same features with the same defaults.
"""

from __future__ import annotations

import dataclasses
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .camera_path import CameraConfig
from .dance_pipeline import MultiDancerProcessor
from .dancer_selector import SelectorConfig
from .progress import ProgressCallback
from .scene_analyzer import SceneAnalyzer

if TYPE_CHECKING:  # imported lazily: it loads ultralytics/torch at import time
    from .video_processor import VideoProcessor

logger = logging.getLogger(__name__)

X264_PRESETS = [
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "slower",
    "veryslow",
]
POSE_MODELS = ["yolov8n-pose.pt", "yolov8s-pose.pt", "yolov8m-pose.pt"]

Roi = tuple[float, float, float, float]


def parse_roi(value: str | None) -> Roi | None:
    """Parse ``"x1,y1,x2,y2"`` (normalised 0..1) into a tuple."""
    if value is None or not str(value).strip():
        return None
    parts = [float(v) for v in str(value).split(",")]
    if len(parts) != 4 or not all(0.0 <= v <= 1.0 for v in parts):
        raise ValueError("ROI must be four numbers between 0 and 1: x1,y1,x2,y2")
    if parts[0] >= parts[2] or parts[1] >= parts[3]:
        raise ValueError("ROI must satisfy x1 < x2 and y1 < y2")
    return parts[0], parts[1], parts[2], parts[3]


def format_roi(roi: Roi | None) -> str:
    return "" if roi is None else ",".join(f"{v:.3f}" for v in roi)


@dataclass
class RunOptions:
    """All options of the CLI (``scripts/process_video.py``) and the GUI."""

    video_path: str = ""
    output_dir: str = "output"

    # ---- output / camera (both pipelines)
    width: int = 1080
    height: int = 1920
    enable_zoom: bool = False
    zoom_factor: float = 3.0
    padding_ratio: float = 1.4

    # ---- multi-dancer pipeline (default)
    num_dancers: int | None = None
    dancer_ids: list[int] | None = None
    min_coverage: float = 0.2
    roi: Roi | None = None
    group_shot: bool = False
    full_length: bool = False
    smoothing: float = 0.25
    zoom_smoothing: float = 0.5
    model: str = "yolov8n-pose.pt"
    imgsz: int = 1280
    analysis_stride: int = 1
    reanalyze: bool = False
    use_cache: bool = True
    include_audio: bool = True
    debug_video: bool = False
    crf: int = 18
    preset: str = "veryfast"

    # ---- legacy single-pass pipeline
    legacy: bool = False
    person_id: int | None = None
    confidence: float = 0.5
    max_persons: int = 5
    iou_threshold: float = 0.6
    frame_skip: int = 0
    require_full_body: bool = False
    min_body_height_ratio: float = 0.6
    active_track_window: int = 60
    max_missed_frames: int = 30
    cost_threshold: float = 80.0
    legacy_model: str = "yolov8n.pt"

    extra: dict = field(default_factory=dict)

    # ------------------------------------------------------------- helpers
    def validate(self) -> None:
        """Raise ValueError with a readable message for invalid settings."""
        if not self.video_path:
            raise ValueError("No input video selected")
        if self.width < 16 or self.height < 16:
            raise ValueError("Output size is too small")
        if self.width % 2 or self.height % 2:
            raise ValueError("Output width and height must be even (H.264)")
        if self.num_dancers is not None and self.num_dancers < 1:
            raise ValueError("Number of dancers must be at least 1")
        if not 0.0 <= self.min_coverage <= 1.0:
            raise ValueError("Minimum coverage must be between 0 and 1")
        if self.analysis_stride < 1:
            raise ValueError("Analysis stride must be at least 1")
        if not 0 <= self.crf <= 51:
            raise ValueError("CRF must be between 0 and 51")
        if self.preset not in X264_PRESETS:
            raise ValueError(f"Unknown x264 preset: {self.preset}")
        if self.roi is not None:
            parse_roi(format_roi(self.roi))

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> RunOptions:
        """Build from a (possibly partial or outdated) dict, ignoring unknown
        keys - used to restore saved GUI settings."""
        names = {f.name for f in dataclasses.fields(cls)}
        clean = {k: v for k, v in data.items() if k in names}
        if clean.get("roi") is not None:
            clean["roi"] = tuple(clean["roi"])
        return cls(**clean)

    # ---------------------------------------------------------- builders
    def camera_config(self) -> CameraConfig:
        return CameraConfig(
            output_width=self.width,
            output_height=self.height,
            mode="zoom" if self.enable_zoom else "follow",
            padding_ratio=self.padding_ratio,
            zoom_factor=self.zoom_factor,
            position_smoothing_sec=self.smoothing,
            zoom_smoothing_sec=self.zoom_smoothing,
        )

    def selector_config(self) -> SelectorConfig:
        return SelectorConfig(
            num_dancers=self.num_dancers,
            min_coverage=self.min_coverage,
            roi=self.roi,
        )

    def analyzer_settings(self) -> dict:
        """Settings that require re-running detection when changed."""
        return {
            "model": self.model,
            "imgsz": self.imgsz,
            "analysis_stride": self.analysis_stride,
        }

    def build_multi_dancer_processor(self) -> MultiDancerProcessor:
        analyzer = SceneAnalyzer(
            model_path=self.model,
            imgsz=self.imgsz,
            stride=self.analysis_stride,
        )
        return MultiDancerProcessor(
            camera=self.camera_config(),
            selector=self.selector_config(),
            analyzer=analyzer,
            group_shot=self.group_shot,
            full_length=self.full_length,
            include_audio=self.include_audio,
            crf=self.crf,
            preset=self.preset,
        )

    def build_legacy_processor(self) -> VideoProcessor:
        from .video_processor import VideoProcessor

        return VideoProcessor(
            output_width=self.width,
            output_height=self.height,
            confidence_threshold=self.confidence,
            enable_zoom=self.enable_zoom,
            zoom_factor=self.zoom_factor,
            padding_ratio=self.padding_ratio,
            max_persons=self.max_persons,
            iou_threshold=self.iou_threshold,
            frame_skip=self.frame_skip,
            require_full_body=self.require_full_body,
            min_body_height_ratio=self.min_body_height_ratio,
            active_track_window=self.active_track_window,
            max_missed_frames=self.max_missed_frames,
            cost_threshold=self.cost_threshold,
            model_path=self.legacy_model,
        )


def run(options: RunOptions, progress: ProgressCallback | None = None) -> dict:
    """Run the whole job described by ``options``.

    Returns {output name: path}. Multi-dancer outputs are named
    ``dancer_<id>`` / ``group``; legacy outputs ``person_<id>``.
    """
    options.validate()
    if options.legacy:
        proc = options.build_legacy_processor()
        if options.person_id is not None:
            path = proc.process_single_person(
                options.video_path,
                options.person_id,
                options.output_dir,
                progress=progress,
            )
            return {f"person_{options.person_id}": path} if path else {}
        paths = proc.process_video(
            options.video_path, options.output_dir, progress=progress
        )
        return {f"person_{pid}": p for pid, p in paths.items()}

    dancer_ids = options.dancer_ids
    if dancer_ids is None and options.person_id is not None:
        dancer_ids = [options.person_id]
    proc = options.build_multi_dancer_processor()
    return proc.process_video(
        options.video_path,
        output_dir=options.output_dir,
        dancer_ids=dancer_ids,
        use_cache=options.use_cache,
        reanalyze=options.reanalyze,
        debug_video=options.debug_video,
        progress=progress,
    )

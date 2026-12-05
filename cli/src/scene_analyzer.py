"""Pass 1: analyse the whole video once and record every tracked person.

The analysis stores, per detection, the bounding box and pose keypoints in
SOURCE VIDEO coordinates plus a colour histogram of the person's clothes.
Nothing is decided here about who is a dancer; that happens in
``dancer_selector`` once the whole video has been seen.

Results can be cached to disk so the (slow) detection pass only runs once
while camera / selection parameters are tuned.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .progress import STAGE_ANALYZE, ProgressCallback, report
from .utils.video_utils import get_video_info, load_video

logger = logging.getLogger(__name__)

DEFAULT_TRACKER_CFG = str(Path(__file__).parent / "config" / "bytetrack_dance.yaml")

# COCO keypoint indices used by YOLO-pose
KP_NOSE = 0
KP_L_SHOULDER, KP_R_SHOULDER = 5, 6
KP_L_HIP, KP_R_HIP = 11, 12
KP_L_KNEE, KP_R_KNEE = 13, 14
KP_L_ANKLE, KP_R_ANKLE = 15, 16

HIST_H_BINS = 16
HIST_S_BINS = 4
HIST_DIM = HIST_H_BINS * HIST_S_BINS * 2  # upper body + lower body

CACHE_VERSION = 2


def select_device() -> str:
    """Pick the fastest available torch device."""
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
        if torch.backends.mps.is_available():
            return "mps"
    except Exception:  # pragma: no cover - torch import problems
        pass
    return "cpu"


def compute_appearance_histogram(hsv_frame: np.ndarray, bbox: np.ndarray) -> np.ndarray:
    """Colour descriptor of a person's clothes (upper + lower body).

    Uses an inner region of the box (to avoid background) split into torso and
    legs, with a Hue/Saturation histogram per part. Very dark pixels are
    ignored because their hue is meaningless.

    Args:
        hsv_frame: Frame converted to HSV.
        bbox: [x1, y1, x2, y2] in ``hsv_frame`` coordinates.

    Returns:
        L1-normalised float32 vector of length ``HIST_DIM``.
    """
    h, w = hsv_frame.shape[:2]
    x1, y1, x2, y2 = bbox.astype(float)
    bw, bh = x2 - x1, y2 - y1
    ix1 = int(np.clip(x1 + bw * 0.25, 0, w - 1))
    ix2 = int(np.clip(x2 - bw * 0.25, ix1 + 1, w))
    regions = [
        (y1 + bh * 0.15, y1 + bh * 0.5),  # torso
        (y1 + bh * 0.5, y1 + bh * 0.9),  # legs
    ]
    parts = []
    for ry1, ry2 in regions:
        iy1 = int(np.clip(ry1, 0, h - 1))
        iy2 = int(np.clip(ry2, iy1 + 1, h))
        roi = hsv_frame[iy1:iy2, ix1:ix2]
        if roi.size == 0:
            parts.append(np.zeros(HIST_H_BINS * HIST_S_BINS, np.float32))
            continue
        mask = cv2.inRange(roi, (0, 0, 40), (180, 255, 255))
        hist = cv2.calcHist(
            [roi], [0, 1], mask, [HIST_H_BINS, HIST_S_BINS], [0, 180, 0, 256]
        ).flatten()
        parts.append(hist.astype(np.float32))
    vec = np.concatenate(parts)
    total = vec.sum()
    if total > 0:
        vec /= total
    return vec


@dataclass
class SceneAnalysis:
    """All person detections of one video, in source coordinates.

    Arrays are aligned: entry ``i`` of every array describes one detection.
    """

    video_path: str
    frame_count: int
    fps: float
    width: int
    height: int
    analyzed_frames: np.ndarray  # (F,) frame indices that were analysed
    frame_idx: np.ndarray  # (N,)
    track_id: np.ndarray  # (N,)
    bbox: np.ndarray  # (N, 4) x1 y1 x2 y2
    conf: np.ndarray  # (N,)
    keypoints: np.ndarray  # (N, 17, 3) x, y, visibility
    hist: np.ndarray  # (N, HIST_DIM)
    meta: dict = field(default_factory=dict)

    @property
    def num_detections(self) -> int:
        return int(len(self.frame_idx))

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        header = {
            "version": CACHE_VERSION,
            "video_path": self.video_path,
            "frame_count": self.frame_count,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "meta": self.meta,
        }
        np.savez_compressed(
            path,
            header=np.array(json.dumps(header)),
            analyzed_frames=self.analyzed_frames,
            frame_idx=self.frame_idx,
            track_id=self.track_id,
            bbox=self.bbox,
            conf=self.conf,
            keypoints=self.keypoints,
            hist=self.hist,
        )

    @classmethod
    def load(cls, path: str | Path) -> SceneAnalysis:
        with np.load(path, allow_pickle=False) as data:
            header = json.loads(str(data["header"]))
            if header.get("version") != CACHE_VERSION:
                raise ValueError(f"Unsupported analysis cache version in {path}")
            return cls(
                video_path=header["video_path"],
                frame_count=header["frame_count"],
                fps=header["fps"],
                width=header["width"],
                height=header["height"],
                analyzed_frames=data["analyzed_frames"],
                frame_idx=data["frame_idx"],
                track_id=data["track_id"],
                bbox=data["bbox"],
                conf=data["conf"],
                keypoints=data["keypoints"],
                hist=data["hist"],
                meta=header.get("meta", {}),
            )


class SceneAnalyzer:
    """Runs pose detection + multi-object tracking over a whole video."""

    def __init__(
        self,
        model_path: str = "yolov8n-pose.pt",
        detection_conf: float = 0.1,
        imgsz: int = 1280,
        analysis_width: int = 1920,
        tracker_cfg: str = DEFAULT_TRACKER_CFG,
        stride: int = 1,
        device: str | None = None,
    ):
        """
        Args:
            model_path: YOLO *pose* model (keypoints are used to tell dancers
                from audience and to keep the full body in frame).
            detection_conf: Minimum detection score passed to the tracker.
                Kept low on purpose: ByteTrack uses low-score boxes to keep
                tracks alive through occlusion.
            imgsz: YOLO inference size. 1280 helps on 4K footage where
                dancers are small.
            analysis_width: Frames are downscaled to this width before
                inference (results are mapped back to source coordinates).
            tracker_cfg: Ultralytics tracker YAML.
            stride: Analyse every N-th frame (1 = all). Gaps are interpolated
                by the camera planner.
            device: torch device; auto-detected when None.
        """
        if stride < 1:
            raise ValueError("stride must be >= 1")
        self.model_path = model_path
        self.detection_conf = detection_conf
        self.imgsz = imgsz
        self.analysis_width = analysis_width
        self.tracker_cfg = tracker_cfg
        self.stride = stride
        self.device = device or select_device()
        self._model = None

    def _load_model(self):
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self.model_path)
            if getattr(self._model, "task", None) != "pose":
                logger.warning(
                    f"{self.model_path} is not a pose model; dancer/audience "
                    "separation and full-body checks will be less reliable"
                )
        return self._model

    def settings(self) -> dict:
        return {
            # file name only: the same model may live in different folders
            # (CLI vs. GUI model directory) and the cache stays valid
            "model_path": Path(self.model_path).name,
            "detection_conf": self.detection_conf,
            "imgsz": self.imgsz,
            "analysis_width": self.analysis_width,
            "tracker_cfg": Path(self.tracker_cfg).name,
            "stride": self.stride,
        }

    def analyze(
        self,
        video_path: str,
        progress: ProgressCallback | None = None,
    ) -> SceneAnalysis:
        """Detect and track all persons in ``video_path``.

        Args:
            video_path: Input video.
            progress: Optional ``progress(stage, done, total)`` callback; raise
                :class:`~src.progress.ProcessingCancelled` from it to abort.
        """
        model = self._load_model()
        cap = load_video(video_path)
        info = get_video_info(cap)
        src_w, src_h = info["width"], info["height"]
        scale = min(1.0, self.analysis_width / src_w)
        inv = 1.0 / scale

        frame_idx_l: list[int] = []
        track_l: list[int] = []
        bbox_l: list[np.ndarray] = []
        conf_l: list[float] = []
        kpt_l: list[np.ndarray] = []
        hist_l: list[np.ndarray] = []
        analyzed: list[int] = []

        t0 = time.time()
        idx = 0
        try:
            while True:
                if idx % self.stride != 0:
                    if not cap.grab():
                        break
                    idx += 1
                    continue
                ret, frame = cap.read()
                if not ret:
                    break
                if scale < 1.0:
                    small = cv2.resize(
                        frame,
                        (round(src_w * scale), round(src_h * scale)),
                        interpolation=cv2.INTER_AREA,
                    )
                else:
                    small = frame

                result = model.track(
                    small,
                    persist=True,
                    tracker=self.tracker_cfg,
                    imgsz=self.imgsz,
                    conf=self.detection_conf,
                    classes=[0],
                    device=self.device,
                    verbose=False,
                )[0]
                analyzed.append(idx)

                boxes = result.boxes
                if boxes is not None and boxes.id is not None and len(boxes) > 0:
                    xyxy = boxes.xyxy.cpu().numpy()
                    ids = boxes.id.cpu().numpy().astype(int)
                    confs = boxes.conf.cpu().numpy()
                    if result.keypoints is not None:
                        kpts = result.keypoints.data.cpu().numpy().copy()
                    else:
                        kpts = np.zeros((len(xyxy), 17, 3), np.float32)
                    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
                    for j in range(len(xyxy)):
                        hist_l.append(compute_appearance_histogram(hsv, xyxy[j]))
                        b = xyxy[j] * inv
                        b[[0, 2]] = np.clip(b[[0, 2]], 0, src_w)
                        b[[1, 3]] = np.clip(b[[1, 3]], 0, src_h)
                        k = kpts[j]
                        k[:, :2] *= inv
                        frame_idx_l.append(idx)
                        track_l.append(int(ids[j]))
                        bbox_l.append(b.astype(np.float32))
                        conf_l.append(float(confs[j]))
                        kpt_l.append(k.astype(np.float32))

                report(progress, STAGE_ANALYZE, idx + 1, info["frame_count"])
                if len(analyzed) % 150 == 0:
                    elapsed = time.time() - t0
                    logger.info(
                        f"Analysed {idx}/{info['frame_count']} frames "
                        f"({len(analyzed) / max(elapsed, 1e-6):.1f} fps)"
                    )
                idx += 1
        finally:
            cap.release()
            # Reset tracker state so the model can be reused for another video
            predictor = getattr(model, "predictor", None)
            if predictor is not None and hasattr(predictor, "trackers"):
                del predictor.trackers

        n = len(frame_idx_l)
        logger.info(
            f"Analysis done: {len(analyzed)} frames, {n} detections, "
            f"{len(set(track_l))} raw tracks in {time.time() - t0:.1f}s"
        )
        return SceneAnalysis(
            video_path=str(video_path),
            frame_count=max(info["frame_count"], idx),
            fps=info["fps"],
            width=src_w,
            height=src_h,
            analyzed_frames=np.asarray(analyzed, dtype=np.int32),
            frame_idx=np.asarray(frame_idx_l, dtype=np.int32),
            track_id=np.asarray(track_l, dtype=np.int32),
            bbox=np.asarray(bbox_l, dtype=np.float32).reshape(n, 4),
            conf=np.asarray(conf_l, dtype=np.float32),
            keypoints=np.asarray(kpt_l, dtype=np.float32).reshape(n, 17, 3),
            hist=np.asarray(hist_l, dtype=np.float32).reshape(n, HIST_DIM),
            meta=self.settings(),
        )

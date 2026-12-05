"""Plan a smooth virtual camera (pan + zoom) that follows a subject.

Because the whole trajectory is known in advance (two-pass processing) the
camera can be smoothed *without lag* (zero-phase filtering) and can start
zooming out slightly *before* the dancer stretches or jumps, so the full body
stays in frame.

All geometry is in SOURCE VIDEO coordinates. The crop rectangle always has the
output aspect ratio, so the renderer applies ONE uniform scale factor
(scaleX == scaleY) - no stretching. If the body cannot fit inside the source
frame at that aspect ratio, the crop extends past the frame edge and that part
is rendered as black padding (geometry first, never distortion).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d


@dataclass
class CameraConfig:
    """Virtual camera parameters.

    Attributes:
        output_width / output_height: Output size; defines the crop aspect.
        mode: "follow" - crop size from the person's height and width
            (padding_ratio); "zoom" - crop width from the person's width
            (zoom_factor), so the camera zooms in/out as the dancer opens or
            closes their arms.
        padding_ratio: Crop size relative to the body in follow mode.
        zoom_factor: Crop width relative to the body width in zoom mode.
        head_margin / foot_margin: Minimum free space above the head / below
            the feet, as a fraction of the crop height.
        position_smoothing_sec: Gaussian sigma (seconds) for camera pan.
        zoom_smoothing_sec: Gaussian sigma (seconds) for zoom changes.
        zoom_lookahead_sec: Half-window of the rolling maximum applied to the
            required crop size; the camera starts zooming out this early.
        body_margin: Extra fraction of the box size that must stay visible
            (keeps hands/feet a bit away from the edge).
        min_crop_height_ratio: Never zoom in further than this fraction of
            the source frame height (avoids extreme upscaling blur).
    """

    output_width: int = 1080
    output_height: int = 1920
    mode: str = "follow"
    padding_ratio: float = 1.4
    zoom_factor: float = 3.0
    head_margin: float = 0.06
    foot_margin: float = 0.08
    position_smoothing_sec: float = 0.25
    zoom_smoothing_sec: float = 0.5
    zoom_lookahead_sec: float = 0.4
    body_margin: float = 0.03
    min_crop_height_ratio: float = 0.25

    @property
    def aspect(self) -> float:
        return self.output_width / self.output_height


def interpolate_boxes(
    frames: np.ndarray, bboxes: np.ndarray, start: int, end: int
) -> np.ndarray:
    """Dense per-frame boxes for ``start..end`` (inclusive) by linear
    interpolation between observed frames (edges are held constant)."""
    if len(frames) == 0:
        raise ValueError("No observations to interpolate")
    order = np.argsort(frames, kind="stable")
    frames = np.asarray(frames)[order].astype(float)
    bboxes = np.asarray(bboxes, dtype=float)[order]
    t = np.arange(start, end + 1, dtype=float)
    return np.stack([np.interp(t, frames, bboxes[:, k]) for k in range(4)], axis=1)


class CameraPlanner:
    """Computes per-frame crop rectangles (x, y, w, h) for a subject."""

    def __init__(self, config: CameraConfig | None = None):
        self.config = config or CameraConfig()

    def _required_height(self, boxes: np.ndarray) -> np.ndarray:
        """Crop height needed per frame (before smoothing)."""
        c = self.config
        bw = boxes[:, 2] - boxes[:, 0]
        bh = boxes[:, 3] - boxes[:, 1]
        if c.mode == "zoom":
            desired = bw * c.zoom_factor / c.aspect
        else:
            desired = np.maximum(bh * c.padding_ratio, bw * c.padding_ratio / c.aspect)
        # Hard constraints: whole body plus margins must fit
        fit_h = (
            bh * (1 + 2 * c.body_margin) / max(1 - c.head_margin - c.foot_margin, 0.1)
        )
        fit_w = bw * (1 + 2 * c.body_margin) / c.aspect
        return np.maximum.reduce([desired, fit_h, fit_w])

    def plan(
        self,
        frames: np.ndarray,
        bboxes: np.ndarray,
        frame_width: int,
        frame_height: int,
        fps: float,
        start: int | None = None,
        end: int | None = None,
    ) -> tuple[int, np.ndarray]:
        """Plan the camera for frames ``start..end``.

        Args:
            frames: Frame indices where the subject was observed.
            bboxes: (n, 4) subject boxes [x1, y1, x2, y2] for those frames.
            frame_width, frame_height: Source frame size.
            fps: Video frame rate (smoothing is specified in seconds).
            start, end: Frame range to render (defaults to first/last
                observation).

        Returns:
            (start, crops) where ``crops[i]`` is the integer crop
            (x, y, w, h) for frame ``start + i``. ``w / h`` equals the output
            aspect ratio (up to rounding).
        """
        c = self.config
        start = int(frames.min()) if start is None else int(start)
        end = int(frames.max()) if end is None else int(end)
        boxes = interpolate_boxes(frames, bboxes, start, end)
        n = len(boxes)
        fps = fps or 30.0

        # ---- zoom (crop height) -------------------------------------------
        req_h = self._required_height(boxes)
        min_h = frame_height * c.min_crop_height_ratio
        req_h = np.maximum(req_h, min_h)
        look = max(1, int(round(c.zoom_lookahead_sec * fps)))
        size = maximum_filter1d(req_h, size=2 * look + 1, mode="nearest")
        size = _smooth(size, c.zoom_smoothing_sec * fps)
        # Smoothing can dip below the requirement at peaks - never allow it
        size = np.maximum(size, req_h)
        size = _smooth(size, 2.0)
        size = np.maximum(size, req_h)

        # Largest crop that still lies inside the source frame. Beyond that
        # we only grow when the body would otherwise be cut (padding).
        max_h_inside = min(frame_height, frame_width / c.aspect)
        hard_req = self._fit_height(boxes)
        crop_h = np.where(size > max_h_inside, np.maximum(max_h_inside, hard_req), size)
        crop_w = crop_h * c.aspect

        # ---- pan (crop position) -----------------------------------------
        cx = (boxes[:, 0] + boxes[:, 2]) / 2
        feet = boxes[:, 3]
        cx = _smooth(cx, c.position_smoothing_sec * fps)
        feet = _smooth(feet, c.position_smoothing_sec * fps)
        x = cx - crop_w / 2
        y = feet - crop_h * (1 - c.foot_margin)

        x, y = self._contain(boxes, x, y, crop_w, crop_h, frame_width, frame_height)
        # Light final smoothing of corrections, then enforce constraints again
        x = _smooth(x, 1.5)
        y = _smooth(y, 1.5)
        x, y = self._contain(boxes, x, y, crop_w, crop_h, frame_width, frame_height)

        crops = np.empty((n, 4), dtype=np.int64)
        crops[:, 2] = np.maximum(2, np.round(crop_w)).astype(np.int64)
        crops[:, 3] = np.maximum(2, np.round(crop_h)).astype(np.int64)
        crops[:, 0] = np.round(x).astype(np.int64)
        crops[:, 1] = np.round(y).astype(np.int64)
        return start, crops

    def _fit_height(self, boxes: np.ndarray) -> np.ndarray:
        c = self.config
        bw = boxes[:, 2] - boxes[:, 0]
        bh = boxes[:, 3] - boxes[:, 1]
        return np.maximum(
            bh * (1 + 2 * c.body_margin), bw * (1 + 2 * c.body_margin) / c.aspect
        )

    def _contain(
        self,
        boxes: np.ndarray,
        x: np.ndarray,
        y: np.ndarray,
        w: np.ndarray,
        h: np.ndarray,
        frame_w: int,
        frame_h: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Adjust crop positions with priorities (lowest first):

        1. keep a small margin around the body,
        2. stay inside the source frame (avoid black padding),
        3. ALWAYS keep the body itself inside the crop.
        """
        m = self.config.body_margin
        x = _fit_axis(x, w, boxes[:, 0], boxes[:, 2], m, frame_w)
        y = _fit_axis(y, h, boxes[:, 1], boxes[:, 3], m, frame_h)
        return x, y


def _fit_axis(
    pos: np.ndarray,
    size: np.ndarray,
    body_lo: np.ndarray,
    body_hi: np.ndarray,
    margin: float,
    frame_size: int,
) -> np.ndarray:
    """Clamp crop start positions along one axis (see ``_contain``)."""
    extent = body_hi - body_lo
    m = extent * margin
    # 1) margin around the body
    pos = _clamp(pos, body_hi + m - size, body_lo - m)
    # 2) inside the frame; centred (equal padding) if the crop is larger
    inside = size <= frame_size
    pos = np.where(
        inside,
        _clamp(pos, np.zeros_like(pos), frame_size - size),
        (frame_size - size) / 2,
    )
    # 3) body always visible
    return _clamp(pos, body_hi - size, body_lo)


def _clamp(v: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Clamp ``v`` to [lo, hi]; if lo > hi (impossible) use the midpoint."""
    out = np.minimum(np.maximum(v, lo), hi)
    return np.where(lo > hi, (lo + hi) / 2, out)


def _smooth(values: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0.5 or len(values) < 3:
        return values.astype(float)
    return gaussian_filter1d(values.astype(float), sigma=sigma, mode="nearest")


def union_boxes(per_subject: list[np.ndarray]) -> np.ndarray:
    """Per-frame union of several (n, 4) box arrays with NaN for 'absent'."""
    stack = np.stack(per_subject)  # (k, n, 4)
    return np.stack(
        [
            np.nanmin(stack[:, :, 0], axis=0),
            np.nanmin(stack[:, :, 1], axis=0),
            np.nanmax(stack[:, :, 2], axis=0),
            np.nanmax(stack[:, :, 3], axis=0),
        ],
        axis=1,
    )

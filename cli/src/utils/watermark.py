"""Small, semi-transparent text watermark in the bottom-left corner.

The watermark is an overlay on the finished output frame: it never changes
the frame size or the geometry of the picture underneath.
"""

from __future__ import annotations

import cv2
import numpy as np

_FONT = cv2.FONT_HERSHEY_DUPLEX


class Watermark:
    """Pre-renders ``text`` once for a frame size and blends it into frames.

    Args:
        text: Text to draw.
        size: (width, height) of the frames it will be applied to.
        opacity: Opacity of the text (0..1). The default keeps it subtle.
        height_ratio: Text cap height relative to the shorter frame side.
        margin_ratio: Distance from the left/bottom edges, same reference.
    """

    def __init__(
        self,
        text: str,
        size: tuple[int, int],
        opacity: float = 0.55,
        height_ratio: float = 0.024,
        margin_ratio: float = 0.035,
    ):
        self.text = text
        self.size = size
        w, h = size
        ref = min(w, h)
        px = max(8, int(round(ref * height_ratio)))
        thickness = max(1, int(round(px / 14)))
        scale = cv2.getFontScaleFromHeight(_FONT, px, thickness)
        (tw, th), baseline = cv2.getTextSize(text, _FONT, scale, thickness)
        margin = max(4, int(round(ref * margin_ratio)))
        pad = max(2, px // 4)  # room for the soft shadow

        # region of the frame touched by the watermark (clipped to the frame)
        x0 = max(0, margin - pad)
        y1 = min(h, h - margin + baseline + pad)
        x1 = min(w, margin + tw + pad)
        y0 = max(0, h - margin - th - pad)
        self.box = (x0, y0, x1, y1)

        mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
        org = (margin - x0, h - margin - y0)
        cv2.putText(mask, text, org, _FONT, scale, 255, thickness, cv2.LINE_AA)
        text_alpha = mask.astype(np.float32) / 255.0
        # dark, blurred outline keeps the text readable on bright backgrounds
        shadow = cv2.dilate(mask, np.ones((3, 3), np.uint8))
        k = max(3, (px // 6) | 1)
        shadow = cv2.GaussianBlur(shadow, (k, k), 0).astype(np.float32) / 255.0

        a_text = (text_alpha * opacity)[..., None]
        a_shadow = (shadow * opacity * 0.6)[..., None]
        # out = (frame * (1 - a_shadow)) * (1 - a_text) + 255 * a_text
        self._mul = (1.0 - a_shadow) * (1.0 - a_text)
        self._add = 255.0 * a_text

    def apply(self, frame: np.ndarray) -> np.ndarray:
        """Return a copy of ``frame`` (BGR, ``size``) with the watermark."""
        if (frame.shape[1], frame.shape[0]) != self.size:
            raise ValueError("frame size does not match the watermark size")
        out = frame.copy()
        x0, y0, x1, y1 = self.box
        roi = out[y0:y1, x0:x1].astype(np.float32)
        out[y0:y1, x0:x1] = np.clip(roi * self._mul + self._add, 0, 255).astype(
            np.uint8
        )
        return out

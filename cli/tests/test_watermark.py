"""Watermark: drawn bottom-left, subtle, no geometry change, build switch."""

import sys
import types

import numpy as np
import pytest

from src import branding
from src.dance_pipeline import MultiDancerProcessor
from src.utils.watermark import Watermark


def test_draws_only_in_the_bottom_left_corner():
    w, h = 1080, 1920
    frame = np.full((h, w, 3), 40, np.uint8)
    out = Watermark("nalutbae", (w, h)).apply(frame)
    assert out.shape == frame.shape and out.dtype == np.uint8
    changed = np.argwhere(np.any(out != frame, axis=2))
    ys, xs = changed[:, 0], changed[:, 1]
    assert len(changed) > 0
    assert xs.max() < w * 0.3  # left side, small
    assert ys.min() > h * 0.9  # bottom
    assert (ys.max() - ys.min()) < h * 0.05


def test_is_semi_transparent_and_does_not_modify_the_input():
    w, h = 720, 1280
    frame = np.zeros((h, w, 3), np.uint8)
    original = frame.copy()
    out = Watermark("nalutbae", (w, h)).apply(frame)
    assert np.array_equal(frame, original)
    # brightest text pixel stays well below pure white (not opaque)
    assert 60 < out.max() < 200


def test_readable_on_white_background():
    w, h = 1080, 1920
    frame = np.full((h, w, 3), 255, np.uint8)
    out = Watermark("nalutbae", (w, h)).apply(frame)
    assert out.min() < 220  # the dark outline shows on white


def test_rejects_wrong_frame_size():
    with pytest.raises(ValueError):
        Watermark("x", (100, 200)).apply(np.zeros((100, 100, 3), np.uint8))


def test_enabled_by_default(monkeypatch):
    monkeypatch.delitem(sys.modules, "shorts_build_flags", raising=False)
    assert branding.watermark_enabled()
    assert branding.default_watermark_text() == "nalutbae"
    assert MultiDancerProcessor().watermark == "nalutbae"


def test_build_flag_removes_it(monkeypatch):
    flags = types.ModuleType("shorts_build_flags")
    flags.WATERMARK = False
    monkeypatch.setitem(sys.modules, "shorts_build_flags", flags)
    assert not branding.watermark_enabled()
    assert branding.default_watermark_text() is None
    assert MultiDancerProcessor().watermark is None

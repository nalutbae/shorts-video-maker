import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.app_options import RunOptions, format_roi, parse_roi
from src.progress import CancelToken, ProcessingCancelled

SCRIPT = Path(__file__).parent.parent / "scripts" / "process_video.py"


def load_cli():
    spec = importlib.util.spec_from_file_location("process_video_cli", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestRoi:
    def test_parse_and_format_round_trip(self):
        roi = parse_roi("0,0.1,1,0.85")
        assert roi == (0.0, 0.1, 1.0, 0.85)
        assert parse_roi(format_roi(roi)) == roi

    @pytest.mark.parametrize("bad", ["0,0,1", "0,0,2,1", "0.5,0,0.2,1", "a,b,c,d"])
    def test_invalid(self, bad):
        with pytest.raises(ValueError):
            parse_roi(bad)

    def test_empty_is_none(self):
        assert parse_roi("") is None and parse_roi(None) is None


class TestRunOptions:
    def test_validate_requires_video(self):
        with pytest.raises(ValueError):
            RunOptions().validate()

    def test_validate_rejects_odd_size(self):
        with pytest.raises(ValueError):
            RunOptions(video_path="x.mp4", width=1081).validate()

    def test_dict_round_trip_ignores_unknown_keys(self):
        o = RunOptions(video_path="a.mp4", roi=(0, 0, 1, 0.8), num_dancers=3)
        data = o.to_dict()
        data["removed_option"] = 1
        restored = RunOptions.from_dict(data)
        assert restored == o

    def test_builders_apply_options(self):
        o = RunOptions(enable_zoom=True, zoom_factor=2.0, num_dancers=2, crf=20)
        proc = o.build_multi_dancer_processor()
        assert proc.camera.mode == "zoom"
        assert proc.camera.zoom_factor == 2.0
        assert proc.selector.config.num_dancers == 2
        assert proc.crf == 20


class TestCliParity:
    def test_cli_defaults_equal_run_options_defaults(self):
        cli = load_cli()
        args = cli.build_parser().parse_args(["video.mp4"])
        parsed = cli.options_from_args(args)
        assert parsed == RunOptions(video_path="video.mp4")

    def test_cli_flags_map_to_options(self):
        cli = load_cli()
        args = cli.build_parser().parse_args(
            [
                "v.mp4",
                "--num-dancers",
                "3",
                "--dancer-id",
                "0",
                "2",
                "--roi",
                "0,0,1,0.85",
                "--group-shot",
                "--no-audio",
                "--no-cache",
                "--enable-zoom",
                "--legacy-model",
                "m.pt",
            ]
        )
        o = cli.options_from_args(args)
        assert o.num_dancers == 3
        assert o.dancer_ids == [0, 2]
        assert o.roi == (0.0, 0.0, 1.0, 0.85)
        assert o.group_shot and not o.include_audio and not o.use_cache
        assert o.enable_zoom
        assert o.legacy_model == "m.pt"

    def test_disable_zoom_wins(self):
        cli = load_cli()
        args = cli.build_parser().parse_args(
            ["v.mp4", "--enable-zoom", "--disable-zoom"]
        )
        assert cli.options_from_args(args).enable_zoom is False


class TestCancelToken:
    def test_wrap_forwards_and_cancels(self):
        token = CancelToken()
        seen = []
        cb = token.wrap(lambda s, d, t: seen.append((s, d, t)))
        cb("render", 1, 10)
        token.cancel()
        with pytest.raises(ProcessingCancelled):
            cb("render", 2, 10)
        assert seen == [("render", 1, 10)]


ALL_FLAGS = [
    "v.mp4",
    "--output-dir",
    "out",
    "--width",
    "720",
    "--height",
    "1280",
    "--enable-zoom",
    "--zoom-factor",
    "2.5",
    "--padding-ratio",
    "1.8",
    "--num-dancers",
    "4",
    "--dancer-id",
    "1",
    "--min-coverage",
    "0.35",
    "--roi",
    "0.1,0,0.9,0.85",
    "--group-shot",
    "--full-length",
    "--smoothing",
    "0.5",
    "--zoom-smoothing",
    "1.25",
    "--model",
    "yolov8s-pose.pt",
    "--imgsz",
    "960",
    "--analysis-stride",
    "2",
    "--reanalyze",
    "--no-cache",
    "--no-audio",
    "--debug-video",
    "--crf",
    "23",
    "--preset",
    "medium",
    "--legacy",
    "--person-id",
    "3",
    "--confidence",
    "0.65",
    "--max-persons",
    "7",
    "--iou-threshold",
    "0.45",
    "--frame-skip",
    "2",
    "--require-full-body",
    "--min-body-height-ratio",
    "0.7",
    "--active-track-window",
    "90",
    "--max-missed-frames",
    "45",
    "--cost-threshold",
    "85",
    "--legacy-model",
    "yolov8s.pt",
]


def test_every_run_option_has_a_cli_flag():
    """Adding a RunOptions field without a CLI flag makes this fail."""
    import dataclasses

    cli = load_cli()
    parsed = cli.options_from_args(cli.build_parser().parse_args(ALL_FLAGS))
    default = RunOptions()
    unchanged = [
        f.name
        for f in dataclasses.fields(RunOptions)
        if f.name != "extra" and getattr(parsed, f.name) == getattr(default, f.name)
    ]
    assert unchanged == [], f"options without a CLI flag: {unchanged}"

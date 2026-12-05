# Shorts Video Maker — CLI

Automated vertical video shorts creation from input videos by tracking individuals and generating person-centric clips.

This folder holds the processing engine (`src/`) and the command-line tool.
A Windows GUI with the same features lives in [`../gui`](../gui/README.md); it
imports this `src` package, so both always behave identically. All commands
below are run from this `cli/` folder.

## Features

- **Multi-dancer support**: one vertical short per dancer, even with many
  spectators in the shot
- **Audience rejection**: people cut off by the bottom edge of the frame (the
  audience in front of a stage), background people and short walk-ins are
  ignored automatically
- **Robust identities**: fragmented tracks are re-connected and tracker ID
  jumps (dancer <-> audience, dancer <-> dancer) are cut, using position
  continuity and clothing colour
- **Smooth virtual camera**: zero-lag pan & zoom planned over the whole video;
  the camera starts zooming out *before* a jump or arm stretch so the full body
  stays in frame
- **Group shot** (optional) framing all dancers together
- **Original audio** copied into every output (H.264 + AAC via ffmpeg)
- Aspect ratio preservation: crop + one uniform scale; black padding instead of
  stretching when the body cannot fit
- Output in 9:16 vertical format (1080x1920) for social media

## Installation

### Using Poetry (Recommended)

```bash
poetry install
poetry shell
```

### Using pip

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Install pre-commit hooks

```bash
pre-commit install
```

## Usage

### Command Line

Create one short per dancer:

```bash
python scripts/process_video.py ../sample-videos/input.mp4 --output-dir output
```

This writes, in `output/`:

| File | Content |
| --- | --- |
| `input_dancer_<N>.mp4` | One vertical short per dancer (0 = leftmost on stage) |
| `input_group.mp4` | All dancers together (with `--group-shot`) |
| `input_dancers.jpg` | Preview showing which persons were selected and their ids |
| `input_dancers.json` | Per-dancer statistics (score, coverage, time range) |
| `input_debug.mp4` | Overlay of all detections and crop windows (with `--debug-video`) |
| `.cache/input.analysis.npz` | Cached detection pass; re-runs with other camera settings skip detection |

Common options:

```bash
# Exactly 3 dancers, plus a group shot
python scripts/process_video.py input.mp4 --num-dancers 3 --group-shot

# Only render dancer 1 (ids from input_dancers.jpg)
python scripts/process_video.py input.mp4 --dancer-id 1

# Restrict to the stage: ignore anyone whose feet are in the bottom 15%
python scripts/process_video.py input.mp4 --roi 0,0,1,0.85

# Dynamic zoom (camera zooms in/out with the dancer's width) and calmer camera
python scripts/process_video.py input.mp4 --enable-zoom --zoom-factor 2.5 --smoothing 0.4

# All clips over the full video length so they can be edited together in sync
python scripts/process_video.py input.mp4 --full-length

# Faster analysis on long videos / more accurate detection
python scripts/process_video.py input.mp4 --analysis-stride 2
python scripts/process_video.py input.mp4 --model yolov8s-pose.pt --reanalyze
```

The old single-pass processor is still available with `--legacy`.

Every output short carries a small, semi-transparent "nalutbae" watermark in the
bottom-left corner (debug videos and preview images do not). It is not a user
option: distribution builds of the desktop app can leave it out with the build
option `--no-watermark` (see [gui/README.md](../gui/README.md)). The switch is
the generated `shorts_build_flags` module read by `src/branding.py`.

### How the multi-dancer pipeline works

1. **Analysis** (`src/scene_analyzer.py`): YOLO-pose + ByteTrack over the whole
   video; boxes, keypoints and a clothing colour histogram per detection.
2. **Selection** (`src/dancer_selector.py`):
   - cut tracks where the tracker jumped to another person (box teleports, or
     switches between "cut off by the bottom edge" and "on stage");
   - cut tracks at ID swaps between overlapping dancers (only when the track
     afterwards looks like the *other* person did before - robust to stage
     lighting changes);
   - re-connect fragments (position continuity + colour);
   - score identities (full body visible, not cut off at the bottom, coverage,
     size) and reject the audience;
   - merge remaining fragments into the dancer they clearly belong to.
3. **Camera planning** (`src/camera_path.py`): interpolation over missed
   frames, rolling-max + Gaussian zoom smoothing, zero-phase pan smoothing, and
   a final hard constraint that keeps the whole body inside the crop.
4. **Rendering** (`src/dance_pipeline.py`): decode once, crop + uniform scale
   for every output, encode with ffmpeg including the original audio.

### Python API

```python
from src.camera_path import CameraConfig
from src.dance_pipeline import MultiDancerProcessor
from src.dancer_selector import SelectorConfig

processor = MultiDancerProcessor(
    camera=CameraConfig(mode="follow", padding_ratio=1.4),
    selector=SelectorConfig(num_dancers=None, roi=None),
    group_shot=True,
)
outputs = processor.process_video("sample-videos/input.mp4", output_dir="output")
# {"dancer_0": "output/input_dancer_0.mp4", ..., "group": "output/input_group.mp4"}
```

Legacy single-pass API:

```python
from src.video_processor import VideoProcessor

processor = VideoProcessor(
    output_width=1080,
    output_height=1920,
    confidence_threshold=0.5,
)

# Process all persons
output_paths = processor.process_video(
    video_path="sample-videos/input.mp4",
    output_dir="output",
)

# Process single person
output_path = processor.process_single_person(
    video_path="sample-videos/input.mp4",
    person_id=0,
    output_dir="output",
)
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_video_cropper.py

# Run single test
pytest tests/test_video_cropper.py::TestVideoCropper::test_aspect_ratio_preservation
```

## Code Quality

```bash
# Linting
ruff check .
ruff check --fix .

# Formatting
black .

# Type checking
mypy src/
```

## Key Features Explained

### Aspect Ratio Preservation

The system preserves the ORIGINAL input video's aspect ratio to prevent warping/distortion. This is critical for maintaining natural proportions in the output video.

### Full Body Visibility

The person's entire body is always visible in the frame. If the calculated crop height is insufficient, the system scales up proportionally to ensure complete visibility.

### Dynamic Camera Movement

The crop region is recalculated on each frame to follow the person's movements, creating smooth camera tracking.

## Project Structure

```
cli/
├── src/
│   ├── app_options.py        # RunOptions: every option, shared with the GUI
│   ├── progress.py           # Progress callbacks + cancellation
│   ├── dance_pipeline.py     # Multi-dancer two-pass pipeline (default)
│   ├── scene_analyzer.py     # Pass 1: YOLO-pose detection + tracking, cache
│   ├── dancer_selector.py    # Track repair, audience rejection, dancer ids
│   ├── camera_path.py        # Smooth pan/zoom planning (full body guaranteed)
│   ├── video_cropper.py      # Crop + uniform scale + padding
│   ├── video_processor.py    # Legacy single-pass pipeline
│   ├── person_tracker.py     # Legacy tracker
│   ├── config/
│   │   └── bytetrack_dance.yaml
│   └── utils/
│       ├── ffmpeg_writer.py  # H.264 writer with audio
│       ├── video_utils.py    # Video utilities
│       └── pose_utils.py     # Pose estimation utilities
├── tests/                    # Unit tests
├── scripts/                  # CLI scripts
├── yolov8n-pose.pt           # Default pose model (multi-dancer pipeline)
└── yolov8n.pt                # Detection model (legacy pipeline)
```

### Adding an option

Add the field to `RunOptions` in `src/app_options.py`, a flag in
`scripts/process_video.py` (`build_parser` + `options_from_args`) and a control in
`../gui/shorts_gui/options_form.py`. Tests in both projects fail until all three
agree (`tests/test_app_options.py`, `../gui/tests/test_gui.py`).

## Requirements

- Python 3.9+
- CUDA (optional, for GPU acceleration)
- FFmpeg (for H.264 output with audio). Found via `SHORTS_FFMPEG`, `PATH`, or the
  `imageio-ffmpeg` package; falls back to OpenCV without audio

## License

Free for non-commercial use; commercial use needs the developer's permission.
See [LICENSE](../LICENSE). Developer: 서도영 (Do-young Seo),
<https://github.com/nalutbae>, nalutbae@gmail.com

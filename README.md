# Shorts Video Maker

Automated vertical video shorts creation from input videos by tracking individuals and generating person-centric clips.

## Features

- Person detection and tracking using YOLOv8
- Full body visibility ensuring the person is never cut off
- Aspect ratio preservation to prevent video distortion
- Dynamic camera movement following the person
- Output in 9:16 vertical format (1080x1920) for social media
- One video per detected person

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

Process all detected persons in a video:

```bash
python scripts/process_video.py sample-videos/input.mp4 --output-dir output
```

Process a specific person ID:

```bash
python scripts/process_video.py sample-videos/input.mp4 --person-id 0 --output-dir output
```

### Python API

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
shorts-video-maker/
├── src/
│   ├── video_processor.py    # Main processing pipeline
│   ├── person_tracker.py     # Person detection and tracking
│   ├── video_cropper.py      # Video cropping and formatting
│   └── utils/
│       ├── video_utils.py    # Video utilities
│       └── pose_utils.py     # Pose estimation utilities
├── tests/                    # Unit tests
├── scripts/                  # CLI scripts
├── sample-videos/            # Test video files
└── output/                   # Generated output videos
```

## Requirements

- Python 3.9+
- CUDA (optional, for GPU acceleration)
- FFmpeg

## License

MIT

# Shorts Video Maker

Turns a horizontal dance video into vertical (9:16) shorts: one clip per dancer
(plus an optional group shot), with a virtual camera that pans and zooms to keep
each dancer's full body in frame. Works with several dancers and a crowd in
front of the stage; the audience is recognised and ignored.

| Folder | What it is |
| --- | --- |
| [`cli/`](cli/README.md) | Processing engine (`cli/src`) and the command-line tool |
| [`gui/`](gui/README.md) | Desktop app for Windows and macOS (PySide6) with the same features |
| `sample-videos/`, `output/` | Local test videos and results (not in git) |

The GUI does not duplicate any processing code. It imports `cli/src`, and every
option lives in one dataclass (`cli/src/app_options.py::RunOptions`) that both
front-ends build from. Tests in both projects fail if an option is missing from
either one.

## Quick start

Command line (macOS / Linux / Windows):

```bash
cd cli
pip install -r requirements.txt
python scripts/process_video.py ../sample-videos/input.mp4 --group-shot
```

Desktop app (see [gui/README.md](gui/README.md)):

| | Run from source | Build a standalone app |
| --- | --- | --- |
| Windows | double-click `gui\run_gui.bat` | `gui\build_windows.bat` → installer `ShortsVideoMaker-<ver>-windows-x64-setup.exe` (or GitHub Actions "Build Windows app") |
| macOS (Apple Silicon) | double-click `gui/run_gui.command` | `gui/build_macos.sh` → `Shorts Video Maker.app` + `.dmg` |

## Watermark

Every short carries a small, semi-transparent "nalutbae" in the bottom-left
corner. It is not a user option. Desktop builds made with
`build_macos.sh --no-watermark` / `build_windows.bat nowatermark` leave it out.

## License

Free for non-commercial use; commercial use needs the developer's permission
([LICENSE](LICENSE)). Developer: 서도영 (Do-young Seo) ·
<https://github.com/nalutbae> · nalutbae@gmail.com

## Tests

```bash
cd cli && pytest                              # engine + CLI
cd gui && QT_QPA_PLATFORM=offscreen pytest    # GUI (headless)
```

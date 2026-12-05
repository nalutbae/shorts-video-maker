"""Two-pass pipeline: multi-dancer videos -> one vertical short per dancer.

Pass 1 (``SceneAnalyzer``): detect + track every person, cache the result.
Selection (``DancerSelector``): fix fragmented / swapped tracks, reject the
audience, keep the dancers.
Planning (``CameraPlanner``): smooth zero-lag pan & zoom per dancer.
Pass 2 (render): decode the video once and write every output in parallel,
with the original audio.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import queue
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .camera_path import CameraConfig, CameraPlanner, interpolate_boxes, union_boxes
from .dancer_selector import Dancer, DancerSelector, SelectorConfig, _group_by_frame
from .scene_analyzer import SceneAnalysis, SceneAnalyzer
from .utils.ffmpeg_writer import VideoWriter
from .utils.video_utils import load_video
from .video_cropper import VideoCropper

logger = logging.getLogger(__name__)

PALETTE = [
    (0, 200, 255),
    (255, 120, 0),
    (80, 220, 80),
    (255, 0, 200),
    (0, 80, 255),
    (255, 255, 0),
    (180, 105, 255),
    (0, 255, 180),
]


@dataclass
class RenderJob:
    name: str
    start: int
    crops: np.ndarray  # (n, 4) x, y, w, h
    path: str
    color: tuple[int, int, int] = (255, 255, 255)
    writer: VideoWriter | None = None

    @property
    def end(self) -> int:
        return self.start + len(self.crops) - 1


class MultiDancerProcessor:
    """Create one vertical short per dancer (plus an optional group shot)."""

    def __init__(
        self,
        camera: CameraConfig | None = None,
        selector: SelectorConfig | None = None,
        analyzer: SceneAnalyzer | None = None,
        group_shot: bool = False,
        group_padding_ratio: float = 1.15,
        full_length: bool = False,
        include_audio: bool = True,
        crf: int = 18,
        preset: str = "veryfast",
    ):
        """
        Args:
            camera: Virtual camera settings (output size, follow/zoom, smoothing).
            selector: Dancer selection settings.
            analyzer: Detection/tracking pass (created lazily if None).
            group_shot: Also render a shot that frames all dancers together.
            group_padding_ratio: Padding of the group shot.
            full_length: Render every output over the whole video (all clips
                stay in sync) instead of each dancer's visible range.
            include_audio: Copy the matching audio from the source.
            crf / preset: x264 quality settings.
        """
        self.camera = camera or CameraConfig()
        self.selector = DancerSelector(selector)
        self._analyzer = analyzer
        self.group_shot = group_shot
        self.group_padding_ratio = group_padding_ratio
        self.full_length = full_length
        self.include_audio = include_audio
        self.crf = crf
        self.preset = preset
        self.cropper = VideoCropper(
            output_width=self.camera.output_width,
            output_height=self.camera.output_height,
        )

    @property
    def analyzer(self) -> SceneAnalyzer:
        if self._analyzer is None:
            self._analyzer = SceneAnalyzer()
        return self._analyzer

    # ----------------------------------------------------------------- pass 1
    def analyze(
        self,
        video_path: str,
        cache_path: str | Path | None = None,
        force: bool = False,
    ) -> SceneAnalysis:
        """Run (or load from cache) the detection/tracking pass."""
        if cache_path is not None and Path(cache_path).exists() and not force:
            try:
                cached = SceneAnalysis.load(cache_path)
                if cached.meta == self.analyzer.settings():
                    logger.info(f"Using cached analysis: {cache_path}")
                    return cached
                logger.info("Analysis settings changed; re-analysing")
            except Exception as e:  # corrupt / old cache
                logger.warning(f"Ignoring analysis cache {cache_path}: {e}")
        analysis = self.analyzer.analyze(video_path)
        if cache_path is not None:
            analysis.save(cache_path)
            logger.info(f"Saved analysis cache: {cache_path}")
        return analysis

    # --------------------------------------------------------------- planning
    def plan_jobs(
        self,
        analysis: SceneAnalysis,
        dancers: list[Dancer],
        output_dir: str | Path,
        stem: str,
    ) -> list[RenderJob]:
        planner = CameraPlanner(self.camera)
        last = analysis.frame_count - 1
        jobs = []
        for d in dancers:
            s, e = (0, last) if self.full_length else (d.start, d.end)
            start, crops = planner.plan(
                d.frames, d.bboxes, analysis.width, analysis.height, analysis.fps, s, e
            )
            jobs.append(
                RenderJob(
                    name=f"dancer_{d.dancer_id}",
                    start=start,
                    crops=crops,
                    path=str(Path(output_dir) / f"{stem}_dancer_{d.dancer_id}.mp4"),
                    color=PALETTE[d.dancer_id % len(PALETTE)],
                )
            )

        if self.group_shot and len(dancers) > 1:
            s = 0 if self.full_length else min(d.start for d in dancers)
            e = last if self.full_length else max(d.end for d in dancers)
            per = []
            for d in dancers:
                dense = np.full((e - s + 1, 4), np.nan)
                ds, de = max(s, d.start), min(e, d.end)
                dense[ds - s : de - s + 1] = interpolate_boxes(
                    d.frames, d.bboxes, ds, de
                )
                per.append(dense)
            union = union_boxes(per)
            valid = ~np.isnan(union[:, 0])
            group_cfg = dataclasses.replace(
                self.camera, mode="follow", padding_ratio=self.group_padding_ratio
            )
            start, crops = CameraPlanner(group_cfg).plan(
                np.arange(s, e + 1)[valid],
                union[valid],
                analysis.width,
                analysis.height,
                analysis.fps,
                s,
                e,
            )
            jobs.append(
                RenderJob(
                    name="group",
                    start=start,
                    crops=crops,
                    path=str(Path(output_dir) / f"{stem}_group.mp4"),
                )
            )
        return jobs

    # ----------------------------------------------------------------- pass 2
    def render(
        self,
        video_path: str,
        analysis: SceneAnalysis,
        jobs: list[RenderJob],
        dancers: list[Dancer] | None = None,
        debug_video_path: str | None = None,
    ) -> dict[str, str]:
        """Decode the source once and write all jobs."""
        if not jobs:
            return {}
        out_size = (self.camera.output_width, self.camera.output_height)
        fps = analysis.fps or 30.0
        first = min(j.start for j in jobs)
        last = max(j.end for j in jobs)

        debug_writer = None
        debug_scale = 1.0
        if debug_video_path:
            debug_scale = min(1.0, 1280 / analysis.width)
            dsize = (
                int(round(analysis.width * debug_scale)) // 2 * 2,
                int(round(analysis.height * debug_scale)) // 2 * 2,
            )
            debug_writer = VideoWriter(debug_video_path, fps, dsize, crf=23)
        det_by_frame = _group_by_frame(analysis) if debug_writer else {}
        dancer_frames = (
            {d.dancer_id: dict(zip(d.frames.tolist(), d.bboxes)) for d in dancers}
            if (debug_writer and dancers)
            else {}
        )

        def open_writer(job: RenderJob) -> VideoWriter:
            return VideoWriter(
                job.path,
                fps,
                out_size,
                audio_source=video_path if self.include_audio else None,
                audio_start_sec=job.start / fps,
                crf=self.crf,
                preset=self.preset,
            )

        def render_job(job: RenderJob, frame: np.ndarray, idx: int) -> None:
            if job.writer is None:
                job.writer = open_writer(job)
            region = tuple(int(v) for v in job.crops[idx - job.start])
            job.writer.write(self.cropper.render_region(frame, region))

        def render_debug(frame: np.ndarray, idx: int) -> None:
            assert debug_writer is not None
            debug_writer.write(
                self._debug_frame(
                    frame,
                    idx,
                    jobs,
                    det_by_frame,
                    dancer_frames,
                    analysis,
                    debug_scale,
                    debug_writer.size,
                )
            )

        # Decoding runs in a background thread; per frame, every output is
        # cropped/scaled/encoded in parallel (OpenCV and pipe writes release
        # the GIL). Frames are still written strictly in order per output.
        reader = _FrameReader(video_path, first, last)
        pool = ThreadPoolExecutor(max_workers=len(jobs) + 1)
        t0 = time.time()
        try:
            for idx, frame in reader:
                futures = []
                for job in jobs:
                    if job.start <= idx <= job.end:
                        futures.append(pool.submit(render_job, job, frame, idx))
                    elif idx > job.end and job.writer is not None:
                        job.writer.release()
                if debug_writer is not None:
                    futures.append(pool.submit(render_debug, frame, idx))
                for fut in futures:
                    fut.result()
                done = idx - first + 1
                if done % 300 == 0:
                    rate = done / max(time.time() - t0, 1e-6)
                    logger.info(
                        f"Rendered {done}/{last - first + 1} frames ({rate:.1f} fps)"
                    )
        finally:
            reader.close()
            pool.shutdown(wait=True)
            for job in jobs:
                if job.writer is not None:
                    job.writer.release()
            if debug_writer is not None:
                debug_writer.release()

        results = {}
        for job in jobs:
            if job.writer is not None and job.writer.frames_written > 0:
                results[job.name] = job.path
                n_written = job.writer.frames_written
                logger.info(
                    f"Saved {job.name}: {job.path} "
                    f"({n_written} frames, {n_written / fps:.1f}s)"
                )
        return results

    def _debug_frame(
        self,
        frame: np.ndarray,
        idx: int,
        jobs: list[RenderJob],
        det_by_frame: dict[int, np.ndarray],
        dancer_frames: dict[int, dict],
        analysis: SceneAnalysis,
        scale: float,
        size: tuple[int, int],
    ) -> np.ndarray:
        vis = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
        s = scale
        for d in det_by_frame.get(idx, ()):
            x1, y1, x2, y2 = (analysis.bbox[d] * s).astype(int)
            cv2.rectangle(vis, (x1, y1), (x2, y2), (128, 128, 128), 1)
            cv2.putText(
                vis,
                str(int(analysis.track_id[d])),
                (x1, y1 - 3),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (160, 160, 160),
                1,
            )
        for did, fr in dancer_frames.items():
            if idx in fr:
                x1, y1, x2, y2 = (fr[idx] * s).astype(int)
                col = PALETTE[did % len(PALETTE)]
                cv2.rectangle(vis, (x1, y1), (x2, y2), col, 2)
                cv2.putText(
                    vis, f"D{did}", (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2
                )
        for job in jobs:
            if job.start <= idx <= job.end:
                x, y, w, h = (job.crops[idx - job.start] * s).astype(int)
                cv2.rectangle(vis, (x, y), (x + w, y + h), job.color, 1)
        cv2.putText(
            vis,
            f"frame {idx}",
            (10, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )
        return vis

    # ---------------------------------------------------------------- preview
    def save_preview(
        self,
        video_path: str,
        analysis: SceneAnalysis,
        dancers: list[Dancer],
        path: str,
    ) -> str | None:
        """Save a still showing which persons were selected as dancers."""
        if not dancers:
            return None
        counts: dict[int, int] = {}
        for d in dancers:
            for f in d.frames.tolist():
                counts[f] = counts.get(f, 0) + 1
        best = max(counts.values())
        candidates = sorted(f for f, c in counts.items() if c == best)
        frame_no = candidates[len(candidates) // 2]
        cap = load_video(video_path)
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
            ret, frame = cap.read()
        finally:
            cap.release()
        if not ret:
            return None
        lw = max(2, analysis.width // 640)
        fs = analysis.width / 1280
        for d in det_iter(analysis, frame_no):
            x1, y1, x2, y2 = analysis.bbox[d].astype(int)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (110, 110, 110), lw)
        for d in dancers:
            hit = np.flatnonzero(d.frames == frame_no)
            if not len(hit):
                continue
            x1, y1, x2, y2 = d.bboxes[hit[0]].astype(int)
            col = PALETTE[d.dancer_id % len(PALETTE)]
            cv2.rectangle(frame, (x1, y1), (x2, y2), col, lw * 2)
            cv2.putText(
                frame,
                f"Dancer {d.dancer_id}",
                (x1, max(30, y1 - 15)),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.2 * fs,
                col,
                lw * 2,
            )
        scale = min(1.0, 1920 / analysis.width)
        frame = cv2.resize(
            frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
        )
        cv2.imwrite(path, frame)
        return path

    # ------------------------------------------------------------------- main
    def process_video(
        self,
        video_path: str,
        output_dir: str = "output",
        dancer_ids: list[int] | None = None,
        use_cache: bool = True,
        reanalyze: bool = False,
        debug_video: bool = False,
    ) -> dict[str, str]:
        """Full pipeline. Returns {output name: path}.

        Args:
            video_path: Input video.
            output_dir: Where outputs (and the analysis cache) go.
            dancer_ids: Render only these dancers (ids are left-to-right on
                stage, see the ``*_dancers.jpg`` preview). None = all.
            use_cache: Reuse/save the detection pass in ``output_dir/.cache``.
            reanalyze: Ignore an existing cache.
            debug_video: Also write an overlay video showing all detections,
                the selected dancers and their crop windows.
        """
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        stem = Path(video_path).stem
        cache = out / ".cache" / f"{stem}.analysis.npz" if use_cache else None

        analysis = self.analyze(video_path, cache, force=reanalyze)
        dancers = self.selector.select(analysis)
        if not dancers:
            logger.warning("No dancers found")
            return {}

        preview = self.save_preview(
            video_path, analysis, dancers, str(out / f"{stem}_dancers.jpg")
        )
        if preview:
            logger.info(f"Dancer preview: {preview}")
        summary = [
            {
                "dancer_id": d.dancer_id,
                "score": round(d.score, 3),
                "start_sec": round(d.start / analysis.fps, 2),
                "end_sec": round(d.end / analysis.fps, 2),
                "source_track_ids": d.source_track_ids,
                **{
                    k: round(v, 3) if isinstance(v, float) else v
                    for k, v in d.stats.items()
                },
            }
            for d in dancers
        ]
        (out / f"{stem}_dancers.json").write_text(json.dumps(summary, indent=2))

        if dancer_ids is not None:
            unknown = set(dancer_ids) - {d.dancer_id for d in dancers}
            if unknown:
                logger.warning(f"Unknown dancer id(s) {sorted(unknown)}; see {preview}")
            selected = [d for d in dancers if d.dancer_id in dancer_ids]
        else:
            selected = dancers

        jobs = self.plan_jobs(analysis, selected, out, stem)
        if dancer_ids is not None:
            # the group shot always frames everybody
            jobs = [j for j in jobs if j.name != "group"]
            if self.group_shot:
                jobs += [
                    j
                    for j in self.plan_jobs(analysis, dancers, out, stem)
                    if j.name == "group"
                ]
        debug_path = str(out / f"{stem}_debug.mp4") if debug_video else None
        return self.render(video_path, analysis, jobs, dancers, debug_path)


def det_iter(analysis: SceneAnalysis, frame_no: int) -> np.ndarray:
    return np.flatnonzero(analysis.frame_idx == frame_no)


class _FrameReader:
    """Decode frames ``first..last`` in a background thread."""

    _END = object()

    def __init__(self, video_path: str, first: int, last: int, buffer: int = 8):
        self._cap = load_video(video_path)
        self._first, self._last = first, last
        self._queue: queue.Queue = queue.Queue(maxsize=buffer)
        self._stop = threading.Event()
        self._error: BaseException | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _put(self, item: object) -> bool:
        while not self._stop.is_set():
            try:
                self._queue.put(item, timeout=0.1)
                return True
            except queue.Full:
                continue
        return False

    def _run(self) -> None:
        try:
            idx = 0
            while idx <= self._last and not self._stop.is_set():
                if idx < self._first:
                    if not self._cap.grab():
                        break
                else:
                    ret, frame = self._cap.read()
                    if not ret or not self._put((idx, frame)):
                        break
                idx += 1
        except BaseException as e:  # surfaced in the consumer thread
            self._error = e
        finally:
            self._put(self._END)

    def __iter__(self) -> Iterator[tuple[int, np.ndarray]]:
        while True:
            item = self._queue.get()
            if item is self._END:
                if self._error is not None:
                    raise self._error
                return
            yield item

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
        self._cap.release()

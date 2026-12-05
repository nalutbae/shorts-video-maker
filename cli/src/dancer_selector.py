"""Turn raw tracker output into a clean set of dancers.

Raw multi-object tracking on stage footage has three typical failures:

1. **Audience is detected too.** Spectators in front of the stage are
   detected as persons, often with high confidence.
2. **Tracks fragment.** When dancers overlap, turn around or are hit by
   strong stage lights the tracker loses them and starts a new ID.
3. **IDs swap.** When two dancers cross, the tracker can continue a track on
   the wrong person.

This module fixes those with information only available after seeing the
whole video:

* tracks are split where their clothing colour changes abruptly while they
  overlap another person (ID swap),
* fragments are re-connected using position continuity and clothing colour,
* every identity gets a "dancer score" (full body visible, not cut off by the
  bottom edge, present for a large part of the video, large, moving) and the
  audience is rejected.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from .scene_analyzer import (
    KP_L_ANKLE,
    KP_L_KNEE,
    KP_R_ANKLE,
    KP_R_KNEE,
    SceneAnalysis,
)

logger = logging.getLogger(__name__)


def bhattacharyya(h1: np.ndarray, h2: np.ndarray) -> float:
    """Bhattacharyya distance between two L1-normalised histograms (0..1)."""
    s1, s2 = h1.sum(), h2.sum()
    if s1 <= 0 or s2 <= 0:
        return 1.0
    bc = float(np.sum(np.sqrt((h1 / s1) * (h2 / s2))))
    return float(np.sqrt(max(0.0, 1.0 - bc)))


def box_iou(a: np.ndarray, b: np.ndarray) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return float(inter / max(area_a + area_b - inter, 1e-6))


@dataclass
class Track:
    """A sequence of detections believed to be the same person."""

    det_indices: np.ndarray  # indices into SceneAnalysis arrays, time ordered
    frames: np.ndarray
    bboxes: np.ndarray
    hists: np.ndarray
    source_ids: list[int] = field(default_factory=list)

    @property
    def start(self) -> int:
        return int(self.frames[0])

    @property
    def end(self) -> int:
        return int(self.frames[-1])

    def __len__(self) -> int:
        return len(self.frames)

    def head_hist(self, n: int = 15) -> np.ndarray:
        return self.hists[:n].mean(axis=0)

    def tail_hist(self, n: int = 15) -> np.ndarray:
        return self.hists[-n:].mean(axis=0)

    def mean_hist(self) -> np.ndarray:
        return self.hists.mean(axis=0)

    @staticmethod
    def concat(tracks: list[Track]) -> Track:
        tracks = sorted(tracks, key=lambda t: t.start)
        return Track(
            det_indices=np.concatenate([t.det_indices for t in tracks]),
            frames=np.concatenate([t.frames for t in tracks]),
            bboxes=np.concatenate([t.bboxes for t in tracks]),
            hists=np.concatenate([t.hists for t in tracks]),
            source_ids=[i for t in tracks for i in t.source_ids],
        )


@dataclass
class Dancer:
    """A selected performer, ready for camera planning."""

    dancer_id: int
    frames: np.ndarray  # analysed frame indices where the dancer was seen
    bboxes: np.ndarray  # (n, 4) source coordinates
    score: float
    stats: dict
    source_track_ids: list[int]

    @property
    def start(self) -> int:
        return int(self.frames[0])

    @property
    def end(self) -> int:
        return int(self.frames[-1])


@dataclass
class SelectorConfig:
    """Tuning knobs for dancer selection.

    Attributes:
        num_dancers: Keep exactly this many top-scoring identities
            (None = decide automatically).
        min_coverage: Minimum fraction of the video an identity must be
            visible to be considered a dancer (automatic mode).
        relative_score: In automatic mode, keep identities scoring at least
            this fraction of the best score.
        min_track_len: Tracklets shorter than this many detections are
            dropped as noise.
        bottom_edge_ratio: A box whose bottom is within this fraction of the
            frame bottom is "cut off by the frame" - typical of audience heads.
        max_truncated_ratio: Identities cut off by the bottom edge more often
            than this are rejected as audience.
        min_height_ratio: Ignore persons whose median box height is below this
            fraction of the frame height (far background people).
        roi: Optional stage region (x1, y1, x2, y2) normalised to 0..1. A
            person's feet (box bottom centre) must be inside it.
        stitch_max_gap_sec: Max gap between fragments to re-connect locally.
        stitch_max_appearance: Max colour distance for re-connection.
        split_appearance: Colour distance that marks an ID swap.
    """

    num_dancers: int | None = None
    min_coverage: float = 0.2
    relative_score: float = 0.45
    min_track_len: int = 5
    bottom_edge_ratio: float = 0.02
    max_truncated_ratio: float = 0.4
    min_height_ratio: float = 0.12
    roi: tuple[float, float, float, float] | None = None
    stitch_max_gap_sec: float = 3.0
    stitch_max_appearance: float = 0.45
    attach_max_appearance: float = 0.40
    split_appearance: float = 0.5


class DancerSelector:
    """Selects the dancers from a :class:`SceneAnalysis`."""

    def __init__(self, config: SelectorConfig | None = None):
        self.config = config or SelectorConfig()

    # ------------------------------------------------------------------ utils
    def _build_tracks(self, analysis: SceneAnalysis) -> list[Track]:
        tracks = []
        for tid in np.unique(analysis.track_id):
            idx = np.flatnonzero(analysis.track_id == tid)
            idx = idx[np.argsort(analysis.frame_idx[idx], kind="stable")]
            tracks.append(
                Track(
                    det_indices=idx,
                    frames=analysis.frame_idx[idx],
                    bboxes=analysis.bbox[idx],
                    hists=analysis.hist[idx],
                    source_ids=[int(tid)],
                )
            )
        return tracks

    def _detection_flags(self, analysis: SceneAnalysis) -> dict[str, np.ndarray]:
        """Per-detection booleans used for scoring."""
        h, w = analysis.height, analysis.width
        bbox = analysis.bbox
        kp = analysis.keypoints
        truncated = bbox[:, 3] >= h * (1.0 - self.config.bottom_edge_ratio)
        ankle_conf = np.maximum(kp[:, KP_L_ANKLE, 2], kp[:, KP_R_ANKLE, 2])
        knee_conf = np.maximum(kp[:, KP_L_KNEE, 2], kp[:, KP_R_KNEE, 2])
        lower_body = (ankle_conf >= 0.4) | ((knee_conf >= 0.5) & ~truncated)
        in_roi = np.ones(len(bbox), dtype=bool)
        if self.config.roi is not None:
            rx1, ry1, rx2, ry2 = self.config.roi
            fx = (bbox[:, 0] + bbox[:, 2]) / 2 / w
            fy = bbox[:, 3] / h
            in_roi = (fx >= rx1) & (fx <= rx2) & (fy >= ry1) & (fy <= ry2)
        return {"truncated": truncated, "lower_body": lower_body, "in_roi": in_roi}

    # -------------------------------------------------------- discontinuity
    def _split_discontinuities(
        self, tracks: list[Track], flags: dict[str, np.ndarray], fps: float
    ) -> list[Track]:
        """Cut tracks where the tracker jumped to a different person.

        Two signs of such a jump: the box teleports (position or size changes
        far more than a body can move between frames), or it changes between
        "cut off by the bottom edge" (audience) and "on stage". Legitimate
        cuts are re-joined later by ``_stitch``.
        """
        out: list[Track] = []
        n_cuts = 0
        for t in tracks:
            if len(t) < 2:
                out.append(t)
                continue
            b = t.bboxes
            h = np.maximum(b[:, 3] - b[:, 1], 1.0)
            feet_x = (b[:, 0] + b[:, 2]) / 2
            dt = np.maximum(np.diff(t.frames), 1) / fps
            move = np.hypot(np.diff(feet_x), np.diff(b[:, 3])) / np.minimum(
                h[1:], h[:-1]
            )
            size = np.maximum(h[1:], h[:-1]) / np.minimum(h[1:], h[:-1])
            jump = (move > 0.35 + 2.0 * dt) | (size > 1.4 + 1.0 * dt)
            trunc = flags["truncated"][t.det_indices]
            changed = trunc[1:] != trunc[:-1]
            cut_after = np.flatnonzero(jump | changed) + 1
            if not len(cut_after):
                out.append(t)
                continue
            n_cuts += len(cut_after)
            for sl in np.split(np.arange(len(t)), cut_after):
                out.append(
                    Track(
                        det_indices=t.det_indices[sl],
                        frames=t.frames[sl],
                        bboxes=t.bboxes[sl],
                        hists=t.hists[sl],
                        source_ids=list(t.source_ids),
                    )
                )
        logger.debug(f"Discontinuity split: {n_cuts} cut(s)")
        return out

    # ------------------------------------------------------------ id swaps
    def _split_swaps(self, tracks: list[Track], analysis: SceneAnalysis) -> list[Track]:
        """Split tracks where an ID swap with an overlapping person happened.

        Stage lighting changes everybody's colours all the time, so a colour
        change alone is not evidence of a swap. A cut is made only where the
        track overlaps another person AND, after the cut, it looks more like
        that other person did *before* the cut than like itself.
        """
        win = 10
        frame_to_dets = _group_by_frame(analysis)
        by_raw_id = {
            int(tid): np.flatnonzero(analysis.track_id == tid)
            for tid in np.unique(analysis.track_id)
        }

        out: list[Track] = []
        n_splits = 0
        for t in tracks:
            n = len(t)
            if n < 2 * win + 1:
                out.append(t)
                continue
            cs = np.cumsum(np.vstack([np.zeros(t.hists.shape[1]), t.hists]), axis=0)
            pos = np.arange(win, n - win + 1)
            before = (cs[pos] - cs[pos - win]) / win
            after = (cs[pos + win] - cs[pos]) / win
            bc = np.sqrt(np.clip(before, 0, None) * np.clip(after, 0, None)).sum(axis=1)
            change = np.sqrt(np.clip(1 - bc, 0, None))
            # local maxima above the threshold are cut candidates
            cand = [
                k
                for k in range(len(pos))
                if change[k] >= self.config.split_appearance
                and change[k] == change[max(0, k - win) : k + win + 1].max()
            ]
            cuts: list[int] = []
            for k in cand:
                i = int(pos[k])
                if cuts and i - cuts[-1] < win:
                    continue
                if self._is_swap(
                    t, i, win, frame_to_dets, by_raw_id, analysis, after[k], before[k]
                ):
                    cuts.append(i)
            if not cuts:
                out.append(t)
                continue
            n_splits += len(cuts)
            prev = 0
            for c in [*cuts, n]:
                sl = slice(prev, c)
                out.append(
                    Track(
                        det_indices=t.det_indices[sl],
                        frames=t.frames[sl],
                        bboxes=t.bboxes[sl],
                        hists=t.hists[sl],
                        source_ids=list(t.source_ids),
                    )
                )
                prev = c
        logger.debug(f"ID swap detection: {n_splits} split(s)")
        return out

    @staticmethod
    def _is_swap(
        t: Track,
        i: int,
        win: int,
        frame_to_dets: dict[int, np.ndarray],
        by_raw_id: dict[int, np.ndarray],
        analysis: SceneAnalysis,
        after_self: np.ndarray,
        before_self: np.ndarray,
        span: int = 8,
    ) -> bool:
        own_ids = set(t.source_ids)
        partners: set[int] = set()
        for k in range(max(0, i - span), min(len(t), i + span)):
            for d in frame_to_dets.get(int(t.frames[k]), ()):
                tid = int(analysis.track_id[d])
                if tid not in own_ids and box_iou(t.bboxes[k], analysis.bbox[d]) > 0.3:
                    partners.add(tid)
        if not partners:
            return False
        cut_frame = int(t.frames[i])
        self_dist = bhattacharyya(after_self, before_self)
        for tid in partners:
            idx = by_raw_id[tid]
            prior = idx[analysis.frame_idx[idx] < cut_frame]
            if len(prior) < 3:
                continue
            prior = prior[np.argsort(analysis.frame_idx[prior])][-win:]
            partner_before = analysis.hist[prior].mean(axis=0)
            if bhattacharyya(after_self, partner_before) + 0.15 < self_dist:
                return True
        return False

    # ------------------------------------------------------------- stitching
    def _stitch(self, tracks: list[Track], fps: float) -> list[Track]:
        """Greedily join fragments end-to-start (short gaps, close, similar)."""
        max_gap = self.config.stitch_max_gap_sec * fps
        n = len(tracks)
        candidates = []
        for a in range(n):
            ta = tracks[a]
            a_box = ta.bboxes[-1]
            a_h = max(a_box[3] - a_box[1], 1.0)
            a_hist = ta.tail_hist()
            for b in range(n):
                if a == b:
                    continue
                tb = tracks[b]
                gap = tb.start - ta.end
                if gap <= 0 or gap > max_gap:
                    continue
                b_box = tb.bboxes[0]
                b_h = max(b_box[3] - b_box[1], 1.0)
                size_ratio = max(a_h, b_h) / min(a_h, b_h)
                if size_ratio > 1.8:
                    continue
                # Feet position is more stable than the box centre
                da = np.array([(a_box[0] + a_box[2]) / 2, a_box[3]])
                db = np.array([(b_box[0] + b_box[2]) / 2, b_box[3]])
                dist = float(np.linalg.norm(da - db)) / a_h
                allowed = 0.6 + 1.2 * (gap / fps)
                if dist > allowed:
                    continue
                app = bhattacharyya(a_hist, tb.head_hist())
                if app > self.config.stitch_max_appearance:
                    continue
                cost = app + 0.3 * dist / allowed + 0.1 * gap / max_gap
                candidates.append((cost, a, b))

        candidates.sort()
        succ: dict[int, int] = {}
        pred: dict[int, int] = {}
        for _, a, b in candidates:
            if a in succ or b in pred:
                continue
            # Avoid creating cycles (cannot happen with gap>0, but be safe)
            succ[a] = b
            pred[b] = a

        merged = []
        for start in range(n):
            if start in pred:
                continue
            chain = [start]
            while chain[-1] in succ:
                chain.append(succ[chain[-1]])
            merged.append(Track.concat([tracks[i] for i in chain]))
        return merged

    # --------------------------------------------------------------- scoring
    def _track_stats(
        self, t: Track, analysis: SceneAnalysis, flags: dict[str, np.ndarray]
    ) -> dict:
        idx = t.det_indices
        heights = t.bboxes[:, 3] - t.bboxes[:, 1]
        n_analyzed = max(len(analysis.analyzed_frames), 1)
        kp = analysis.keypoints[idx]
        # Motion: mean per-step displacement of confident keypoints,
        # normalised by body height (scale invariant).
        motion = 0.0
        if len(t) > 1:
            conf = (kp[1:, :, 2] > 0.5) & (kp[:-1, :, 2] > 0.5)
            disp = np.linalg.norm(kp[1:, :, :2] - kp[:-1, :, :2], axis=2)
            step = np.maximum(np.diff(t.frames), 1)[:, None]
            disp = disp / step / np.maximum(heights[1:, None], 1.0)
            if conf.any():
                motion = float(np.median(disp[conf]))
        return {
            "detections": int(len(t)),
            "coverage": float(len(t) / n_analyzed),
            "truncated_ratio": float(flags["truncated"][idx].mean()),
            "full_body_ratio": float(
                (flags["lower_body"][idx] & ~flags["truncated"][idx]).mean()
            ),
            "roi_ratio": float(flags["in_roi"][idx].mean()),
            "height_ratio": float(np.median(heights) / analysis.height),
            "motion": motion,
            "mean_conf": float(analysis.conf[idx].mean()),
        }

    def _is_candidate(self, s: dict) -> bool:
        c = self.config
        return (
            s["truncated_ratio"] <= c.max_truncated_ratio
            and s["height_ratio"] >= c.min_height_ratio
            and s["roi_ratio"] >= 0.5
        )

    @staticmethod
    def _score(stats: list[dict]) -> list[float]:
        if not stats:
            return []
        max_h = max(s["height_ratio"] for s in stats) or 1.0
        scores = []
        for s in stats:
            score = (
                0.35 * s["full_body_ratio"]
                + 0.30 * min(1.0, s["coverage"] / 0.6)
                + 0.25 * (s["height_ratio"] / max_h)
                + 0.10 * s["mean_conf"]
            )
            scores.append(float(score))
        return scores

    # ------------------------------------------------------------- attaching
    def _find_owner(self, cores: list[Track], frag: Track, fps: float) -> int | None:
        """Index of the identity ``frag`` most likely belongs to, or None.

        A fragment belongs to an identity only if it does not overlap it in
        time, the identity could plausibly have moved there in the time gap,
        and its clothing colour matches that identity clearly better than any
        other (so dancers in identical outfits are never mixed up).
        """
        if not cores:
            return None
        frag_hist = frag.mean_hist()
        frag_h = float(np.median(frag.bboxes[:, 3] - frag.bboxes[:, 1]))
        options = []
        for ci, d in enumerate(cores):
            lo = int(np.searchsorted(d.frames, frag.start))
            hi = int(np.searchsorted(d.frames, frag.end, side="right"))
            if hi - lo > 2:  # both visible at the same time -> different people
                options.append((1.0, ci))
                continue
            # Body size must be consistent (rejects audience heads etc.)
            core_h = float(np.median(d.bboxes[:, 3] - d.bboxes[:, 1]))
            if not 0.65 <= frag_h / max(core_h, 1.0) <= 1.5:
                options.append((1.0, ci))
                continue
            near = slice(max(0, lo - 60), min(len(d), hi + 60))
            app = bhattacharyya(frag_hist, d.hists[near].mean(axis=0))
            ok = True
            for k, fk in ((lo - 1, 0), (hi, -1)):
                if 0 <= k < len(d):
                    gap = abs(int(frag.frames[fk]) - int(d.frames[k]))
                    db, fb = d.bboxes[k], frag.bboxes[fk]
                    hgt = max(db[3] - db[1], 1.0)
                    dist = np.hypot((db[0] + db[2] - fb[0] - fb[2]) / 2, db[3] - fb[3])
                    if dist / hgt > 0.8 + 1.5 * (gap / fps):
                        ok = False
            options.append((app if ok else 1.0, ci))
        options.sort()
        best_app, best = options[0]
        second = options[1][0] if len(options) > 1 else 1.0
        if best_app <= self.config.attach_max_appearance and best_app < 0.85 * second:
            return best
        return None

    @staticmethod
    def _merge(core: Track, frag: Track) -> Track:
        merged = Track.concat([core, frag])
        # Drop duplicated frames (keep the core's own detection)
        _, keep = np.unique(merged.frames, return_index=True)
        return Track(
            det_indices=merged.det_indices[keep],
            frames=merged.frames[keep],
            bboxes=merged.bboxes[keep],
            hists=merged.hists[keep],
            source_ids=merged.source_ids,
        )

    # ------------------------------------------------------------------ main
    def select(self, analysis: SceneAnalysis) -> list[Dancer]:
        """Return dancers sorted left-to-right on stage (dancer_id 0 = left)."""
        if analysis.num_detections == 0:
            logger.warning("No persons detected in video")
            return []
        cfg = self.config
        fps = analysis.fps or 30.0
        flags = self._detection_flags(analysis)

        tracks = self._build_tracks(analysis)
        raw = len(tracks)
        tracks = self._split_discontinuities(tracks, flags, fps)
        tracks = self._split_swaps(tracks, analysis)
        split = len(tracks)
        tracks = [t for t in tracks if len(t) >= cfg.min_track_len]
        tracks = self._stitch(tracks, fps)
        logger.info(
            f"Tracks: {raw} raw -> {split} after jump/swap split -> "
            f"{len(tracks)} after stitching"
        )

        stats = [self._track_stats(t, analysis, flags) for t in tracks]
        cand_idx = [i for i, s in enumerate(stats) if self._is_candidate(s)]
        if not cand_idx:
            logger.warning(
                "No track passed the audience filter; falling back to all tracks"
            )
            cand_idx = list(range(len(tracks)))
        cand_scores = self._score([stats[i] for i in cand_idx])
        ranked = sorted(zip(cand_scores, cand_idx), reverse=True)

        if cfg.num_dancers is not None:
            # Build identities for every substantial track, not only the top
            # N: fragments must be able to find their real owner even if that
            # person is not exported. The top N are picked afterwards.
            eligible = [i for _, i in ranked if stats[i]["coverage"] >= 0.05]
            for _, i in ranked[: cfg.num_dancers]:
                if i not in eligible:
                    eligible.append(i)
            limit = len(eligible)
        else:
            best = ranked[0][0]
            eligible = [
                i
                for sc, i in ranked
                if sc >= best * cfg.relative_score
                and stats[i]["coverage"] >= cfg.min_coverage
            ] or [ranked[0][1]]
            limit = len(eligible)

        # Build identities in rank order: a strong track either continues an
        # existing dancer (same person, other time) or becomes a new dancer.
        cores: list[Track] = []
        members: list[list[int]] = []  # track indices forming each identity
        for i in eligible:
            owner = self._find_owner(cores, tracks[i], fps)
            if owner is not None:
                cores[owner] = self._merge(cores[owner], tracks[i])
                members[owner].append(i)
            elif len(cores) < limit:
                cores.append(tracks[i])
                members.append([i])
        # Remaining candidate fragments, longest first. They must show the
        # full body about as reliably as the dancers do.
        used = {i for m in members for i in m}
        core_fb = min(
            (self._track_stats(c, analysis, flags)["full_body_ratio"] for c in cores),
            default=0.0,
        )
        for i in sorted(cand_idx, key=lambda k: len(tracks[k]), reverse=True):
            if i in used or stats[i]["full_body_ratio"] < 0.5 * core_fb:
                continue
            owner = self._find_owner(cores, tracks[i], fps)
            if owner is not None:
                cores[owner] = self._merge(cores[owner], tracks[i])
                members[owner].append(i)
                used.add(i)

        # Final stats/scores after attaching fragments
        final_stats = [self._track_stats(t, analysis, flags) for t in cores]
        final_scores = self._score(final_stats)
        if cfg.num_dancers is not None and len(cores) > cfg.num_dancers:
            keep = sorted(
                range(len(cores)), key=lambda k: final_scores[k], reverse=True
            )[: cfg.num_dancers]
            logger.info(
                f"Keeping the top {cfg.num_dancers} of {len(cores)} identities "
                "(num_dancers)"
            )
            cores = [cores[k] for k in keep]
            members = [members[k] for k in keep]
            final_stats = [final_stats[k] for k in keep]
            final_scores = [final_scores[k] for k in keep]
        dancer_tracks = cores
        n_rejected = len(tracks) - sum(len(m) for m in members)

        order = np.argsort(
            [
                float(np.median((t.bboxes[:, 0] + t.bboxes[:, 2]) / 2))
                for t in dancer_tracks
            ]
        )
        dancers = []
        for new_id, k in enumerate(order):
            t = dancer_tracks[k]
            dancers.append(
                Dancer(
                    dancer_id=new_id,
                    frames=t.frames.copy(),
                    bboxes=t.bboxes.copy(),
                    score=final_scores[k],
                    stats=final_stats[k],
                    source_track_ids=sorted(set(t.source_ids)),
                )
            )
        for d in dancers:
            s = d.stats
            logger.info(
                f"Dancer {d.dancer_id}: score={d.score:.2f} "
                f"coverage={s['coverage']:.0%} full_body={s['full_body_ratio']:.0%} "
                f"frames={d.start}-{d.end} tracks={d.source_track_ids}"
            )
        logger.info(
            f"Selected {len(dancers)} dancer(s); rejected {n_rejected} track(s)"
        )
        return dancers

    def all_tracks_summary(self, analysis: SceneAnalysis) -> list[dict]:
        """Debug helper: stats for every raw tracker ID."""
        flags = self._detection_flags(analysis)
        out = []
        for t in self._build_tracks(analysis):
            s = self._track_stats(t, analysis, flags)
            s["track_id"] = t.source_ids[0]
            s["candidate"] = self._is_candidate(s)
            out.append(s)
        return out


def _group_by_frame(analysis: SceneAnalysis) -> dict[int, np.ndarray]:
    """Map frame index -> indices of the detections in that frame."""
    order = np.argsort(analysis.frame_idx, kind="stable")
    fidx = analysis.frame_idx[order]
    bounds = np.flatnonzero(np.diff(fidx)) + 1
    return {int(analysis.frame_idx[c[0]]): c for c in np.split(order, bounds) if len(c)}

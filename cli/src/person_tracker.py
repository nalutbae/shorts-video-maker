import logging

import cv2
import numpy as np
from ultralytics import YOLO
from scipy.optimize import linear_sum_assignment
import gc

logger = logging.getLogger(__name__)


class PersonTracker:
    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        max_persons: int = 5,
        iou_threshold: float = 0.6,
        require_full_body: bool = False,
        min_body_height_ratio: float = 0.6,
        active_track_window: int = 60,
        max_missed_frames: int = 30,
        cost_threshold: float = 80.0,
        iou_weight: float = 0.6,
        distance_weight: float = 0.4,
    ):
        self.model = YOLO(model_path)
        self.confidence_threshold = confidence_threshold
        self.max_persons = max_persons
        self.iou_threshold = iou_threshold
        self.require_full_body = require_full_body
        self.min_body_height_ratio = min_body_height_ratio
        self.active_track_window = active_track_window
        self.max_missed_frames = max_missed_frames
        self.cost_threshold = cost_threshold
        self.iou_weight = iou_weight
        self.distance_weight = distance_weight
        self.tracker_history = {}
        self.next_track_id = 0

    def detect_persons(self, frame: np.ndarray) -> list[dict]:
        results = self.model(frame, verbose=False)
        persons = []
        frame_height = frame.shape[0]

        for result in results:
            for box in result.boxes:
                if box.conf >= self.confidence_threshold:
                    class_id = int(box.cls)
                    if class_id == 0:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        bbox = [int(x1), int(y1), int(x2), int(y2)]
                        person_height = y2 - y1
                        body_height_ratio = person_height / frame_height

                        if self.require_full_body:
                            if body_height_ratio < self.min_body_height_ratio:
                                continue

                        persons.append({
                            "bbox": bbox,
                            "confidence": float(box.conf),
                            "body_height_ratio": float(body_height_ratio),
                        })

        gc.collect()
        return self._filter_overlapping_persons(persons)

    def calculate_iou(
        self, bbox1: list, bbox2: list
    ) -> float:
        x1 = max(bbox1[0], bbox2[0])
        y1 = max(bbox1[1], bbox2[1])
        x2 = min(bbox1[2], bbox2[2])
        y2 = min(bbox1[3], bbox2[3])

        if x2 <= x1 or y2 <= y1:
            return 0.0

        intersection_area = (x2 - x1) * (y2 - y1)
        bbox1_area = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
        bbox2_area = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
        union_area = bbox1_area + bbox2_area - intersection_area

        return intersection_area / union_area if union_area > 0 else 0.0

    def calculate_distance(
        self, bbox1: list, bbox2: list
    ) -> float:
        center1_x = (bbox1[0] + bbox1[2]) / 2
        center1_y = (bbox1[1] + bbox1[3]) / 2
        center2_x = (bbox2[0] + bbox2[2]) / 2
        center2_y = (bbox2[1] + bbox2[3]) / 2

        return np.sqrt(
            (center1_x - center2_x) ** 2
            + (center1_y - center2_y) ** 2
        )

    def _filter_overlapping_persons(
        self, persons: list[dict]
    ) -> list[dict]:
        if len(persons) <= 1:
            return persons

        filtered = []
        persons_sorted = sorted(
            persons, key=lambda x: x["confidence"], reverse=True
        )

        for person in persons_sorted:
            is_overlap = False
            for filtered_person in filtered:
                iou = self.calculate_iou(
                    person["bbox"], filtered_person["bbox"]
                )
                if iou > self.iou_threshold:
                    is_overlap = True
                    break

            if not is_overlap:
                filtered.append(person)

        return filtered[: self.max_persons]

    def track_persons(
        self, frame: np.ndarray, frame_idx: int
    ) -> list[dict]:
        persons = self.detect_persons(frame)

        if not self.tracker_history:
            return self._initialize_new_tracks(persons, frame_idx)

        tracked_persons = self._assign_track_ids(persons, frame_idx)

        active_tracks = [
            t for t in tracked_persons
            if t["track_id"] in self.tracker_history
        ]
        if len(active_tracks) >= self.max_persons:
            tracked_persons = active_tracks[: self.max_persons]

        return tracked_persons[: self.max_persons]

    def _initialize_new_tracks(
        self, persons: list[dict], frame_idx: int
    ) -> list[dict]:
        tracked_persons = []
        for person in persons:
            track_id = self.next_track_id
            tracked_persons.append({
                "bbox": person["bbox"],
                "confidence": person["confidence"],
                "track_id": track_id,
            })
            self.tracker_history[track_id] = {
                "center": (
                    (person["bbox"][0] + person["bbox"][2]) / 2,
                    (person["bbox"][1] + person["bbox"][3]) / 2,
                ),
                "last_frame": frame_idx,
                "bbox": person["bbox"],
                "confidence": person["confidence"],
                "missed_frames": 0,
            }
            self.next_track_id += 1
        return tracked_persons

    def _assign_track_ids(
        self, persons: list[dict], frame_idx: int
    ) -> list[dict]:
        tracked_persons = []
        active_track_ids = [
            track_id
            for track_id, history in self.tracker_history.items()
            if frame_idx - history["last_frame"] <= self.active_track_window
        ]

        cost_matrix = np.full((len(persons), len(active_track_ids)), 100.0)

        for i, person in enumerate(persons):
            for j, track_id in enumerate(active_track_ids):
                history = self.tracker_history[track_id]

                iou = self.calculate_iou(person["bbox"], history["bbox"])
                distance = self.calculate_distance(person["bbox"], history["bbox"])

                cost = (1 - iou) * self.iou_weight + (distance / 500.0) * self.distance_weight

                if iou > 0.3:
                    cost = cost * 0.5

                cost_matrix[i, j] = cost

        unmatched_person_indices = set(range(len(persons)))
        unmatched_track_indices = set(range(len(active_track_ids)))

        if len(persons) > 0 and len(active_track_ids) > 0:
            row_ind, col_ind = linear_sum_assignment(cost_matrix)

            for person_idx, track_idx in zip(row_ind, col_ind):
                if cost_matrix[person_idx, track_idx] < self.cost_threshold:
                    person = persons[person_idx]
                    track_id = active_track_ids[track_idx]
                    tracked_persons.append({
                        "bbox": person["bbox"],
                        "confidence": person["confidence"],
                        "track_id": track_id,
                    })
                    self.tracker_history[track_id].update({
                        "center": (
                            (person["bbox"][0] + person["bbox"][2]) / 2,
                            (person["bbox"][1] + person["bbox"][3]) / 2,
                        ),
                        "last_frame": frame_idx,
                        "bbox": person["bbox"],
                        "confidence": person["confidence"],
                        "missed_frames": 0,
                    })
                    unmatched_person_indices.discard(person_idx)
                    unmatched_track_indices.discard(track_idx)

        for person_idx in unmatched_person_indices:
            person = persons[person_idx]
            track_id = self.next_track_id
            tracked_persons.append({
                "bbox": person["bbox"],
                "confidence": person["confidence"],
                "track_id": track_id,
            })
            self.tracker_history[track_id] = {
                "center": (
                    (person["bbox"][0] + person["bbox"][2]) / 2,
                    (person["bbox"][1] + person["bbox"][3]) / 2,
                ),
                "last_frame": frame_idx,
                "bbox": person["bbox"],
                "confidence": person["confidence"],
                "missed_frames": 0,
            }
            self.next_track_id += 1

        for track_id in list(active_track_ids):
            if track_id in unmatched_track_indices:
                self.tracker_history[track_id]["missed_frames"] += 1
                if self.tracker_history[track_id]["missed_frames"] > self.max_missed_frames:
                    del self.tracker_history[track_id]

        return tracked_persons

    def get_person_bbox(
        self, tracked_persons: list[dict], person_id: int
    ) -> tuple[int, int, int, int] | None:
        for person in tracked_persons:
            if person["track_id"] == person_id:
                return tuple(person["bbox"])
        return None

    def get_all_track_ids(self) -> list[int]:
        return list(self.tracker_history.keys())

    def reset_tracker(self):
        self.tracker_history = {}
        self.next_track_id = 0

    def visualize_tracks(
        self, frame: np.ndarray, tracked_persons: list[dict]
    ) -> np.ndarray:
        vis_frame = frame.copy()
        for person in tracked_persons:
            bbox = person["bbox"]
            track_id = person["track_id"]

            cv2.rectangle(
                vis_frame,
                (bbox[0], bbox[1]),
                (bbox[2], bbox[3]),
                (0, 255, 0),
                2,
            )
            cv2.putText(
                vis_frame,
                f"ID: {track_id}",
                (bbox[0], bbox[1] - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 255, 0),
                2,
            )
        return vis_frame

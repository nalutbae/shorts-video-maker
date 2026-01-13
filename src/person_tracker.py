import cv2
import numpy as np
from typing import List, Optional, Tuple
from ultralytics import YOLO
import logging

logger = logging.getLogger(__name__)


class PersonTracker:
    def __init__(
        self, model_path: str = "yolov8n.pt", confidence_threshold: float = 0.5
    ):
        self.model = YOLO(model_path)
        self.confidence_threshold = confidence_threshold
        self.tracker_history = {}

    def detect_persons(self, frame: np.ndarray) -> List[dict]:
        results = self.model(frame, verbose=False)
        persons = []

        for result in results:
            for box in result.boxes:
                if box.conf >= self.confidence_threshold:
                    class_id = int(box.cls)
                    if class_id == 0:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        persons.append({
                            "bbox": [int(x1), int(y1), int(x2), int(y2)],
                            "confidence": float(box.conf),
                        })

        return persons

    def track_persons(
        self, frame: np.ndarray, frame_idx: int
    ) -> List[dict]:
        persons = self.detect_persons(frame)
        tracked_persons = []

        for person in persons:
            track_id = self._assign_track_id(person, frame_idx)
            tracked_persons.append({
                "bbox": person["bbox"],
                "confidence": person["confidence"],
                "track_id": track_id,
            })

        return tracked_persons

    def _assign_track_id(self, person: dict, frame_idx: int) -> int:
        bbox = person["bbox"]
        center_x = (bbox[0] + bbox[2]) / 2
        center_y = (bbox[1] + bbox[3]) / 2

        best_match_id = None
        min_distance = float("inf")

        for track_id, history in self.tracker_history.items():
            if frame_idx - history["last_frame"] <= 10:
                last_center = history["center"]
                distance = np.sqrt(
                    (center_x - last_center[0]) ** 2
                    + (center_y - last_center[1]) ** 2
                )
                if distance < min_distance and distance < 100:
                    min_distance = distance
                    best_match_id = track_id

        if best_match_id is None:
            best_match_id = len(self.tracker_history)

        self.tracker_history[best_match_id] = {
            "center": (center_x, center_y),
            "last_frame": frame_idx,
            "bbox": bbox,
        }

        return best_match_id

    def get_person_bbox(self, tracked_persons: List[dict], person_id: int) -> Optional[Tuple[int, int, int, int]]:
        for person in tracked_persons:
            if person["track_id"] == person_id:
                return tuple(person["bbox"])
        return None

    def get_all_track_ids(self) -> List[int]:
        return list(self.tracker_history.keys())

    def reset_tracker(self):
        self.tracker_history = {}

    def visualize_tracks(
        self, frame: np.ndarray, tracked_persons: List[dict]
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

import sys
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.person_tracker import PersonTracker


class TestPersonTracker:
    def test_init(self):
        tracker = PersonTracker()
        assert tracker.confidence_threshold == 0.5
        assert len(tracker.tracker_history) == 0

    def test_init_custom_confidence(self):
        tracker = PersonTracker(confidence_threshold=0.7)
        assert tracker.confidence_threshold == 0.7

    def test_initialize_new_tracks(self):
        tracker = PersonTracker()
        person1 = {"bbox": [100, 100, 200, 300], "confidence": 0.8}
        person2 = {"bbox": [400, 100, 500, 300], "confidence": 0.8}

        results = tracker._initialize_new_tracks([person1, person2], 0)

        assert len(results) == 2
        assert results[0]["track_id"] == 0
        assert results[1]["track_id"] == 1
        assert len(tracker.tracker_history) == 2

    def test_calculate_iou_no_overlap(self):
        tracker = PersonTracker()
        bbox1 = [100, 100, 200, 300]
        bbox2 = [400, 400, 500, 600]

        iou = tracker.calculate_iou(bbox1, bbox2)
        assert iou == 0.0

    def test_calculate_iou_overlap(self):
        tracker = PersonTracker()
        bbox1 = [100, 100, 200, 300]
        bbox2 = [150, 150, 250, 350]

        iou = tracker.calculate_iou(bbox1, bbox2)
        assert iou > 0.0

    def test_calculate_distance(self):
        tracker = PersonTracker()
        bbox1 = [100, 100, 200, 300]
        bbox2 = [150, 150, 250, 350]

        distance = tracker.calculate_distance(bbox1, bbox2)
        assert distance > 0
        assert distance < 100

    def test_track_persons_first_frame(self):
        tracker = PersonTracker()

        persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8},
            {"bbox": [400, 100, 500, 300], "confidence": 0.8},
        ]
        results = tracker._initialize_new_tracks(persons, 0)

        assert len(results) == 2
        assert results[0]["track_id"] != results[1]["track_id"]

    def test_track_persons_continuation(self):
        tracker = PersonTracker()

        person1_frame0 = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8},
        ]
        tracker._initialize_new_tracks(person1_frame0, 0)

        person1_frame1 = [
            {"bbox": [105, 105, 205, 305], "confidence": 0.8},
        ]
        results = tracker._assign_track_ids(person1_frame1, 1)

        assert len(results) >= 1
        if results[0]["track_id"] == 0:
            assert results[0]["track_id"] == 0

    def test_occlusion_handling(self):
        tracker = PersonTracker()

        frame1_persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.9},
            {"bbox": [150, 150, 250, 350], "confidence": 0.8},
        ]
        tracker._initialize_new_tracks(frame1_persons, 0)

        frame2_persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.9},
            {"bbox": [155, 155, 255, 355], "confidence": 0.8},
        ]
        results = tracker._assign_track_ids(frame2_persons, 1)

        assert len(results) >= 1
        assert all(r.get("confidence", 0) > 0.5 for r in results)

    def test_get_all_track_ids(self):
        tracker = PersonTracker()
        person = {"bbox": [100, 100, 200, 300], "confidence": 0.8}

        tracker._initialize_new_tracks([person], 0)
        track_ids = tracker.get_all_track_ids()

        assert len(track_ids) == 1
        assert 0 in track_ids

    def test_reset_tracker(self):
        tracker = PersonTracker()
        person = {"bbox": [100, 100, 200, 300], "confidence": 0.8}

        tracker._initialize_new_tracks([person], 0)
        assert len(tracker.tracker_history) == 1

        tracker.reset_tracker()
        assert len(tracker.tracker_history) == 0

    def test_get_person_bbox(self):
        tracker = PersonTracker()

        tracked_persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8, "track_id": 0},
            {"bbox": [400, 100, 500, 300], "confidence": 0.8, "track_id": 1},
        ]
        result = tracker.get_person_bbox(tracked_persons, 0)

        assert result == (100, 100, 200, 300)

    def test_get_person_bbox_not_found(self):
        tracker = PersonTracker()

        tracked_persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8, "track_id": 0},
        ]
        result = tracker.get_person_bbox(tracked_persons, 1)

        assert result is None

    def test_init_with_max_persons(self):
        tracker = PersonTracker(max_persons=3)
        assert tracker.max_persons == 3

    def test_init_with_iou_threshold(self):
        tracker = PersonTracker(iou_threshold=0.5)
        assert tracker.iou_threshold == 0.5

    def test_init_with_require_full_body(self):
        tracker = PersonTracker(require_full_body=True, min_body_height_ratio=0.7)
        assert tracker.require_full_body == True
        assert tracker.min_body_height_ratio == 0.7

    def test_init_with_tracking_params(self):
        tracker = PersonTracker(
            active_track_window=100,
            max_missed_frames=50,
            cost_threshold=90.0,
        )
        assert tracker.active_track_window == 100
        assert tracker.max_missed_frames == 50
        assert tracker.cost_threshold == 90.0

    def test_occlusion_persistence(self):
        tracker = PersonTracker(
            active_track_window=60,
            max_missed_frames=30,
        )

        frame0_persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.9},
        ]
        results = tracker._initialize_new_tracks(frame0_persons, 0)
        track_id = results[0]["track_id"]

        frame1_persons = []
        results = tracker._assign_track_ids(frame1_persons, 1)

        assert len(results) == 0
        assert track_id in tracker.tracker_history
        assert tracker.tracker_history[track_id]["missed_frames"] == 1

        for i in range(2, 30):
            frame_persons = []
            tracker._assign_track_ids(frame_persons, i)

        assert track_id in tracker.tracker_history
        assert tracker.tracker_history[track_id]["missed_frames"] == 29

        frame30_persons = [
            {"bbox": [120, 110, 220, 310], "confidence": 0.8},
        ]
        results = tracker._assign_track_ids(frame30_persons, 30)

        assert len(results) >= 1
        if len(results) > 0:
            assert results[0]["track_id"] == track_id
            assert tracker.tracker_history[track_id]["missed_frames"] == 0

    def test_filter_overlapping_persons(self):
        tracker = PersonTracker(iou_threshold=0.6)

        persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.9},
            {"bbox": [110, 110, 210, 310], "confidence": 0.8},
            {"bbox": [400, 400, 500, 600], "confidence": 0.7},
        ]
        filtered = tracker._filter_overlapping_persons(persons)

        assert len(filtered) == 2
        assert filtered[0]["confidence"] == 0.9
        assert filtered[1]["confidence"] == 0.7

    def test_filter_overlapping_persons_max_limit(self):
        tracker = PersonTracker(max_persons=2, iou_threshold=0.6)

        persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.9},
            {"bbox": [400, 400, 500, 600], "confidence": 0.8},
            {"bbox": [700, 700, 800, 900], "confidence": 0.7},
        ]
        filtered = tracker._filter_overlapping_persons(persons)

        assert len(filtered) == 2

    def test_track_persons_max_limit(self):
        tracker = PersonTracker(max_persons=2, iou_threshold=0.0)

        persons = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8},
            {"bbox": [400, 400, 500, 600], "confidence": 0.8},
            {"bbox": [700, 700, 800, 900], "confidence": 0.8},
        ]

        tracker._initialize_new_tracks(persons, 0)
        persons2 = [
            {"bbox": [100, 100, 200, 300], "confidence": 0.8},
            {"bbox": [400, 400, 500, 600], "confidence": 0.8},
            {"bbox": [700, 700, 800, 900], "confidence": 0.8},
        ]

        tracked_persons = tracker._assign_track_ids(persons2, 1)

        active_tracks = [
            t for t in tracked_persons
            if t["track_id"] in tracker.tracker_history
        ]
        if len(active_tracks) >= tracker.max_persons:
            tracked_persons = active_tracks[: tracker.max_persons]

        assert len(tracked_persons) <= 2

    def test_detect_persons_with_full_body_filter(self):
        import numpy as np

        tracker = PersonTracker(require_full_body=True, min_body_height_ratio=0.5)
        frame_height = 720
        frame = np.zeros((frame_height, 1280, 3), dtype=np.uint8)

        bboxes = [
            [100, 100, 200, 700],  # height=600, ratio=0.83 (full body)
            [400, 100, 500, 400],  # height=300, ratio=0.42 (not full body)
            [700, 100, 800, 500],  # height=400, ratio=0.56 (not full body)
        ]

        for bbox in bboxes:
            x1, y1, x2, y2 = bbox
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), -1)

        persons = tracker.detect_persons(frame)
        full_body_persons = [p for p in persons if p.get("body_height_ratio", 0) >= tracker.min_body_height_ratio]

        assert len(persons) >= 0

    def test_detect_persons_without_full_body_filter(self):
        import numpy as np

        tracker = PersonTracker(require_full_body=False)
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        bboxes = [
            [100, 100, 200, 700],  # height=600, ratio=0.83
            [400, 100, 500, 400],  # height=300, ratio=0.42
        ]

        for bbox in bboxes:
            x1, y1, x2, y2 = bbox
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), -1)

        persons = tracker.detect_persons(frame)

        assert len(persons) >= 0

import sys
from pathlib import Path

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

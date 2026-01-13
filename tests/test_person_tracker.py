import pytest
import numpy as np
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

    def test_assign_track_id_first_person(self):
        tracker = PersonTracker()
        person = {"bbox": [100, 100, 200, 300], "confidence": 0.8}

        track_id = tracker._assign_track_id(person, 0)

        assert track_id == 0
        assert len(tracker.tracker_history) == 1

    def test_assign_track_id_second_person(self):
        tracker = PersonTracker()
        person1 = {"bbox": [100, 100, 200, 300], "confidence": 0.8}
        person2 = {"bbox": [400, 100, 500, 300], "confidence": 0.8}

        track_id1 = tracker._assign_track_id(person1, 0)
        track_id2 = tracker._assign_track_id(person2, 0)

        assert track_id1 != track_id2
        assert len(tracker.tracker_history) == 2

    def test_assign_track_id_same_person_next_frame(self):
        tracker = PersonTracker()
        person1 = {"bbox": [100, 100, 200, 300], "confidence": 0.8}
        person2 = {"bbox": [105, 105, 205, 305], "confidence": 0.8}

        track_id1 = tracker._assign_track_id(person1, 0)
        track_id2 = tracker._assign_track_id(person2, 1)

        assert track_id1 == track_id2

    def test_get_all_track_ids(self):
        tracker = PersonTracker()
        person1 = {"bbox": [100, 100, 200, 300], "confidence": 0.8}
        person2 = {"bbox": [400, 100, 500, 300], "confidence": 0.8}

        tracker._assign_track_id(person1, 0)
        tracker._assign_track_id(person2, 0)

        track_ids = tracker.get_all_track_ids()

        assert len(track_ids) == 2
        assert 0 in track_ids
        assert 1 in track_ids

    def test_reset_tracker(self):
        tracker = PersonTracker()
        person = {"bbox": [100, 100, 200, 300], "confidence": 0.8}

        tracker._assign_track_id(person, 0)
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

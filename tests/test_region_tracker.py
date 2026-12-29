from core.region_tracker import RegionTracker


def box(x, y=20, w=30, h=30):
    return {"x": x, "y": y, "w": w, "h": h, "area": w * h}


def test_tracker_keeps_ids_when_regions_move_a_little():
    tracker = RegionTracker()
    first = tracker.update([box(10), box(100)], 1)
    ids = [region["track_id"] for region in first]
    moved = tracker.update([box(14), box(104)], 2)
    assert [region["track_id"] for region in moved] == ids
    assert all(region["tracking_status"] == "visible" for region in moved)


def test_tracker_records_two_ids_when_regions_merge():
    tracker = RegionTracker()
    first = tracker.update([box(10), box(100)], 1)
    ids = sorted(region["track_id"] for region in first)
    merged = tracker.update([box(5, y=15, w=130, h=45)], 2)
    assert len(merged) == 1
    assert merged[0]["tracking_status"] == "merged"
    assert merged[0]["track_ids"] == ids
    assert merged[0]["track_id"] is None
    assert [track["status"] for track in tracker.debug_tracks()] == ["merged", "merged"]


def test_tracker_attempts_to_restore_ids_after_split():
    tracker = RegionTracker()
    first = tracker.update([box(10), box(100)], 1)
    ids = [region["track_id"] for region in first]
    tracker.update([box(5, y=15, w=130, h=45)], 2)
    split = tracker.update([box(12), box(102)], 3)
    assert [region["track_id"] for region in split] == ids
    assert all(region["tracking_status"] == "visible" for region in split)


def test_merged_tracks_produce_expanding_search_predictions():
    tracker = RegionTracker()
    tracker.update([box(10), box(100)], 1)
    tracker.update([box(14), box(104)], 2)
    tracker.update([box(18), box(108)], 3)
    merged = tracker.update([box(10, y=15, w=140, h=45)], 4)
    assert merged[0]["tracking_status"] == "merged"
    predictions = tracker.get_predictions(4)
    assert len(predictions) == 2
    assert all(p["status"] == "merged_region" for p in predictions)
    assert all(p["velocity_px_per_frame"]["x"] > 0 for p in predictions)
    assert predictions[0]["search_bbox"]["w"] > predictions[0]["predicted_bbox"]["w"]


def test_temporarily_missing_track_prediction_expands_over_time():
    tracker = RegionTracker()
    tracker.update([box(10)], 1)
    tracker.update([box(20)], 2)
    tracker.update([], 3)
    first = tracker.get_predictions(3)[0]
    tracker.update([], 4)
    second = tracker.get_predictions(4)[0]
    assert second["uncertainty_px"] > first["uncertainty_px"]
    assert second["confidence"] < first["confidence"]

import asyncio
import numpy as np

from recognition.target_recognition import recognize_target_in_regions


class FakeBrickognize:
    async def identify_part_crop(self, image_bytes, **kwargs):
        assert image_bytes
        return {
            "bounding_box": {
                "left": 2, "upper": 3, "right": 18, "lower": 19,
                "image_width": 30, "image_height": 30, "score": 0.99,
            },
            "items": [
                {"id": "3039", "name": "Slope 45 2 x 2", "score": 0.91}
            ],
        }


def test_target_recognition_returns_matching_track_and_mapped_bbox():
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    regions = [{
        "x": 10, "y": 20, "w": 30, "h": 30, "area": 900,
        "track_id": 7, "tracking_status": "visible",
    }]
    result = asyncio.run(recognize_target_in_regions(
        frame, regions, "3039", FakeBrickognize(), min_similarity=0.55
    ))
    assert result["found"] is True
    assert result["track_id"] == 7
    assert result["bbox"] == {"x": 12, "y": 23, "w": 16, "h": 16}


def test_target_recognition_skips_merged_regions():
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    regions = [{
        "x": 10, "y": 20, "w": 30, "h": 30, "area": 900,
        "track_id": None, "track_ids": [1, 2], "tracking_status": "merged",
    }]
    result = asyncio.run(recognize_target_in_regions(
        frame, regions, "3039", FakeBrickognize()
    ))
    assert result["found"] is False
    assert result["attempted_regions"] == 0

"""Select a target LEGO part by testing segmented region crops with Brickognize."""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from recognition.brickognize import BrickognizeClient


def _map_api_bbox(api_box: dict[str, Any] | None, crop_x: int, crop_y: int,
                  fallback: dict[str, int]) -> dict[str, int]:
    if not isinstance(api_box, dict):
        return {key: int(fallback[key]) for key in ("x", "y", "w", "h")}
    try:
        left = int(api_box["left"]) + crop_x
        upper = int(api_box["upper"]) + crop_y
        right = int(api_box["right"]) + crop_x
        lower = int(api_box["lower"]) + crop_y
        if right <= left or lower <= upper:
            raise ValueError("invalid API bounding box")
        return {"x": left, "y": upper, "w": right-left, "h": lower-upper}
    except (KeyError, TypeError, ValueError):
        return {key: int(fallback[key]) for key in ("x", "y", "w", "h")}


async def recognize_target_in_regions(
    frame: np.ndarray,
    regions: list[dict[str, Any]],
    target_part_id: str,
    client: BrickognizeClient,
    min_similarity: float = 0.55,
    max_regions: int = 8,
) -> dict[str, Any]:
    """Try the largest individually tracked regions; return the first confident target match.

    Brickognize receives one region crop per request, never the full multi-part scene.
    """
    height, width = frame.shape[:2]
    candidates = [r for r in regions if r.get("track_id") is not None
                  and r.get("tracking_status") != "merged"]
    candidates.sort(key=lambda r: int(r.get("area", r["w"] * r["h"])), reverse=True)
    attempted: list[dict[str, Any]] = []
    errors: list[str] = []
    regions_attempted = 0

    for region in candidates[:max_regions]:
        x, y, w, h = (int(region[k]) for k in ("x", "y", "w", "h"))
        x1, y1 = max(0, x), max(0, y)
        x2, y2 = min(width, x + w), min(height, y + h)
        if x2 <= x1 or y2 <= y1:
            continue
        crop = frame[y1:y2, x1:x2]
        ok, encoded = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            continue
        regions_attempted += 1
        try:
            response = await client.identify_part_crop(
                encoded.tobytes(), filename="lego_region.jpg", top_k_items=5,
                min_similarity_items=min_similarity,
            )
        except Exception as exc:  # API/network errors should not terminate the camera stream.
            errors.append(str(exc))
            continue

        items = response.get("items", []) if isinstance(response, dict) else []
        for item in items:
            attempted.append({
                "part_id": str(item.get("id", "")),
                "name": str(item.get("name", "")),
                "score": float(item.get("score", 0.0) or 0.0),
                "track_id": int(region["track_id"]),
            })
            if str(item.get("id", "")) == str(target_part_id) and float(item.get("score", 0.0) or 0.0) >= min_similarity:
                bbox = _map_api_bbox(response.get("bounding_box"), x1, y1, region)
                return {
                    "found": True,
                    "target_part_id": str(target_part_id),
                    "target_name": str(item.get("name", "")),
                    "score": float(item.get("score", 0.0) or 0.0),
                    "track_id": int(region["track_id"]),
                    "bbox": bbox,
                    "attempted_regions": regions_attempted,
                    "candidates": attempted[-10:],
                }

    attempted.sort(key=lambda item: item["score"], reverse=True)
    return {
        "found": False,
        "target_part_id": str(target_part_id),
        "attempted_regions": regions_attempted,
        "candidates": attempted[:10],
        "errors": errors[:3],
    }

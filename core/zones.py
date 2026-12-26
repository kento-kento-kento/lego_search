"""Rank final pile candidates against predicted target-location distributions."""
from __future__ import annotations

import math
from typing import Iterable


def _distance_to_rect(x: float, y: float, rect: dict[str, float]) -> float:
    left = float(rect["x"])
    top = float(rect["y"])
    right = left + float(rect["w"])
    bottom = top + float(rect["h"])
    dx = max(left - x, 0.0, x - right)
    dy = max(top - y, 0.0, y - bottom)
    return math.hypot(dx, dy)


def rank_pile_candidates(
    predictions: Iterable[dict[str, float]],
    pile_regions: Iterable[dict[str, float]],
    sigma_floor_mm: float = 10.0,
) -> list[dict[str, float | int]]:
    """Rank pile rectangles by their distance from one or more predicted targets.

    Each prediction requires x, y, confidence and sigma_mm. Each pile requires
    x, y, w, h in the same tabletop coordinate system (millimetres).
    """
    results: list[dict[str, float | int]] = []
    for index, pile in enumerate(pile_regions):
        score = 0.0
        for prediction in predictions:
            distance = _distance_to_rect(
                float(prediction["x"]), float(prediction["y"]), pile
            )
            sigma = max(sigma_floor_mm, float(prediction.get("sigma_mm", sigma_floor_mm)))
            confidence = min(1.0, max(0.0, float(prediction.get("confidence", 0.0))))
            score += confidence * math.exp(-0.5 * (distance / sigma) ** 2)
        results.append({"pile_index": index, "score": score})
    return sorted(results, key=lambda row: float(row["score"]), reverse=True)

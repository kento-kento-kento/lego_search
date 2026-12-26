"""Evaluation metrics for target-containing pile search."""
from __future__ import annotations


def target_pile_recall_at_k(ranked_pile_indices: list[int], target_pile_indices: set[int], k: int) -> float:
    """Fraction of target-containing piles included in the first k results."""
    if not target_pile_indices:
        raise ValueError("target_pile_indices must not be empty")
    if k < 1:
        raise ValueError("k must be at least 1")
    found = len(set(ranked_pile_indices[:k]) & target_pile_indices)
    return found / len(target_pile_indices)


def reciprocal_rank(ranked_pile_indices: list[int], target_pile_indices: set[int]) -> float:
    """Reciprocal rank of the first target-containing pile; 0 if not found."""
    if not target_pile_indices:
        raise ValueError("target_pile_indices must not be empty")
    for rank, pile_index in enumerate(ranked_pile_indices, start=1):
        if pile_index in target_pile_indices:
            return 1.0 / rank
    return 0.0


def area_reduction_ratio(predicted_area_mm2: float, total_area_mm2: float) -> float:
    """Fraction of the full work area excluded from the returned search region."""
    if total_area_mm2 <= 0:
        raise ValueError("total_area_mm2 must be positive")
    if predicted_area_mm2 < 0:
        raise ValueError("predicted_area_mm2 cannot be negative")
    return max(0.0, min(1.0, 1.0 - predicted_area_mm2 / total_area_mm2))

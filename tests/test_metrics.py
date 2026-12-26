import pytest

from evaluation.metrics import (
    area_reduction_ratio,
    reciprocal_rank,
    target_pile_recall_at_k,
)


def test_recall_at_k():
    assert target_pile_recall_at_k([4, 2, 0], {2, 4}, 2) == 1.0
    assert target_pile_recall_at_k([4, 1, 0], {2, 4}, 2) == 0.5


def test_reciprocal_rank():
    assert reciprocal_rank([4, 2, 0], {2}) == 0.5
    assert reciprocal_rank([4, 1], {2}) == 0.0


def test_area_reduction_ratio():
    assert area_reduction_ratio(2500, 10000) == 0.75
    with pytest.raises(ValueError):
        area_reduction_ratio(10, 0)

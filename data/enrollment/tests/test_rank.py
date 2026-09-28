from __future__ import annotations

from data.enrollment.rank import score_to_rank

BM = [
    {"score": 700, "cumulative_count": 17},
    {"score": 690, "cumulative_count": 80},
    {"score": 600, "cumulative_count": 6580},
    {"score": 500, "cumulative_count": 29332},
]


def test_exact_point():
    assert score_to_rank(690, BM) == 80
    assert score_to_rank(600, BM) == 6580


def test_interpolation_between_points():
    value = score_to_rank(645, BM)
    assert value is not None
    assert 80 < value < 6580


def test_out_of_range_returns_none():
    assert score_to_rank(750, BM) is None  # above max
    assert score_to_rank(400, BM) is None  # below min
    assert score_to_rank(None, BM) is None


def test_too_few_points_returns_none():
    assert score_to_rank(600, []) is None
    assert score_to_rank(600, [{"score": 600, "cumulative_count": 100}]) is None

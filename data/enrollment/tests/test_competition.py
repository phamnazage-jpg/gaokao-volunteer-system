from __future__ import annotations

from data.enrollment.competition import (
    aggregate_by_school,
    competition_index,
    rank_percentile,
    score_lift,
)
from data.enrollment.models import EnrollmentRecord


def _record(school: str, *, score: int | None, rank: int | None, subject: str = "物理") -> EnrollmentRecord:
    return EnrollmentRecord(
        province="贵州",
        year=2026,
        batch="本科批",
        subject=subject,
        school=school,
        min_score=score,
        min_rank=rank,
    )


def test_rank_percentile_bounds():
    assert rank_percentile(10000, 200000) == 0.05
    assert rank_percentile(300000, 200000) == 1.0  # capped
    assert rank_percentile(None, 200000) is None
    assert rank_percentile(100, None) is None
    assert rank_percentile(100, 0) is None


def test_score_lift():
    assert score_lift(580, 500) == 80
    assert score_lift(None, 500) is None
    assert score_lift(580, None) is None


def test_competition_index_uses_rank_and_lift():
    record = _record("贵州大学", score=580, rank=20000)
    index = competition_index(record, batch_line=500, total_candidates=200000)

    assert index["rank_percentile"] == 0.1
    assert index["score_lift"] == 80
    assert index["competitiveness"] == 0.9


def test_competition_index_graceful_without_inputs():
    record = _record("贵州大学", score=None, rank=None)
    index = competition_index(record)
    assert index["rank_percentile"] is None
    assert index["score_lift"] is None
    assert index["competitiveness"] is None


def test_aggregate_by_school_sorts_by_competitiveness():
    records = [
        _record("贵州大学", score=520, rank=30000),
        _record("贵州大学", score=510, rank=35000),
        _record("贵州师范大学", score=500, rank=50000),
    ]
    metrics = aggregate_by_school(records, total_candidates=200000)

    assert [m.school for m in metrics] == ["贵州大学", "贵州师范大学"]
    top = metrics[0]
    assert top.records == 2
    assert top.best_rank == 30000
    assert top.min_score == 510
    assert top.rank_percentile == 0.15

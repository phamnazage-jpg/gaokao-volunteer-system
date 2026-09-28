from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _loader() -> EnrollmentLoader:
    return EnrollmentLoader.from_root(ROOT)


def test_guizhou_dataset_is_loaded():
    loader = _loader()
    assert "贵州" in loader.list_provinces()

    loaded = loader.load_province("贵州")
    assert loaded is not None
    assert loaded.year == 2026
    assert loaded.provenance["publisher"] == "贵州省招生考试院"
    assert loaded.provenance["url"].startswith("http")
    # 本科批物理+历史总量级
    assert len(loaded.records) > 10000


def test_guizhou_records_have_rank_and_score():
    records = list(_loader().iter_records(province="贵州", year=2026))
    assert {r.subject for r in records} == {"物理", "历史"}
    for r in records:
        assert r.school
        assert r.min_score is not None and 0 < r.min_score <= 750
        assert r.min_rank is not None and r.min_rank > 0


def test_guizhou_competition_aggregation_sane():
    records = [r for r in _loader().iter_records(province="贵州") if r.subject == "历史"]
    metrics = aggregate_by_school(records, total_candidates=51000)

    top_schools = {m.school for m in metrics[:10]}
    # 官方投档位次最靠前的应包含顶尖院校
    assert "清华大学" in top_schools
    # 位次百分位应严格递增排序
    percentiles = [m.rank_percentile for m in metrics[:50] if m.rank_percentile is not None]
    assert percentiles == sorted(percentiles)

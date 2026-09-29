from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="上海", year=2026))


def test_shanghai_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "上海" in loader.list_provinces()
    loaded = loader.load_province("上海")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "上海市教育考试院"
    assert len(loaded.records) > 1400


def test_shanghai_records_structure():
    records = _records()
    assert {r.subject for r in records} == {"综合"}
    assert all(r.batch == "本科普通批" for r in records)
    assert all(r.min_rank is None for r in records)
    scores = [r.min_score for r in records if r.min_score is not None]
    assert all(s >= 403 for s in scores)
    hidden = [r for r in records if r.min_score is None]
    assert len(hidden) > 0


def test_shanghai_competition_top_schools():
    metrics = aggregate_by_school(_records())
    schools = {m.school for m in metrics[:30]}
    assert "华东理工" in schools or "上海财大" in schools

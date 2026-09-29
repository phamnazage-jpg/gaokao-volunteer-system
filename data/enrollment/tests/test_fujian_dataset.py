from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="福建", year=2026))


def test_fujian_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "福建" in loader.list_provinces()
    loaded = loader.load_province("福建")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "福建省教育考试院"
    assert len(loaded.records) > 3000


def test_fujian_records_structure():
    records = _records()
    assert {r.subject for r in records} == {"物理", "历史"}
    assert all(r.batch == "本科批常规志愿" for r in records)
    assert all(r.min_score is not None and r.min_score > 0 for r in records)


def test_fujian_competition_top_schools():
    metrics = aggregate_by_school(_records())
    top = {m.school for m in metrics[:20]}
    assert "北京大学" in top or "清华大学" in top

from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="海南", year=2026))


def test_hainan_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "海南" in loader.list_provinces()
    loaded = loader.load_province("海南")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "海南省考试局"
    assert len(loaded.records) > 2000


def test_hainan_records_structure():
    records = _records()
    assert all(r.batch == "本科普通批" for r in records)
    assert all(r.min_score is not None and 400 < r.min_score < 950 for r in records)
    assert all(r.min_rank is None for r in records)


def test_hainan_competition_top_schools():
    metrics = aggregate_by_school(_records())
    top = {m.school for m in metrics[:20]}
    assert "北京大学" in top

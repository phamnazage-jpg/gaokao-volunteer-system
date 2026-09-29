from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="重庆", year=2026))


def test_chongqing_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "重庆" in loader.list_provinces()
    loaded = loader.load_province("重庆")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "重庆市教育考试院"
    assert len(loaded.records) > 10000


def test_chongqing_records_structure():
    records = _records()
    assert {r.subject for r in records} == {"物理", "历史"}
    assert all(r.batch == "本科批平行志愿" for r in records)
    assert all(r.min_score is not None and r.min_score > 0 for r in records)
    assert all(r.min_rank is None for r in records)


def test_chongqing_competition_top_schools():
    metrics = aggregate_by_school(_records())
    top = {m.school for m in metrics[:20]}
    assert {"北京大学", "清华大学"} <= top

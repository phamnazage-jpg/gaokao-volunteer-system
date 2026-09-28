from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="广东", year=2026))


def test_guangdong_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "广东" in loader.list_provinces()
    loaded = loader.load_province("广东")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "广东省教育考试院"
    assert len(loaded.records) > 4000


def test_guangdong_records_have_score_and_rank():
    records = _records()
    assert {r.subject for r in records} == {"物理", "历史"}
    assert all(r.batch == "本科普通类" for r in records)
    for r in records:
        assert r.min_score is not None and r.min_rank is not None
        assert r.school_code and r.major_group


def test_guangdong_competition_top_schools():
    metrics = aggregate_by_school(_records(), total_candidates=450000)
    top = {m.school for m in metrics[:20]}
    assert {"北京大学", "清华大学"} <= top

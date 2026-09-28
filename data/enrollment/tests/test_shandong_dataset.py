from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="山东", year=2026))


def test_shandong_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "山东" in loader.list_provinces()

    loaded = loader.load_province("山东")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "山东省教育招生考试院"
    assert len(loaded.records) > 20000


def test_shandong_records_only_have_rank():
    records = _records()
    assert {r.subject for r in records} == {"综合"}
    assert all(r.batch == "普通类常规批第1次志愿" for r in records)
    # 山东官方只公布最低位次，不含分数
    assert all(r.min_rank is not None and r.min_rank > 0 for r in records)
    assert all(r.min_score is None for r in records)


def test_shandong_competition_top_schools():
    metrics = aggregate_by_school(_records(), total_candidates=600000)
    top = {m.school for m in metrics[:20]}
    assert {"北京大学", "清华大学"} <= top

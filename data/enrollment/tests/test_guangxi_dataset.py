from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="广西", year=2026))


def test_guangxi_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "广西" in loader.list_provinces()
    loaded = loader.load_province("广西")
    assert loaded is not None
    assert "广西" in loaded.provenance["publisher"]
    assert len(loaded.records) > 3000


def test_guangxi_records_have_score_no_rank():
    records = _records()
    assert {r.subject for r in records} == {"物理", "历史"}
    assert all(r.batch == "本科普通批" for r in records)
    # 广西官方表只给投档最低分，无位次
    assert all(r.min_score is not None and r.min_score >= 368 for r in records)
    assert all(r.min_rank is None for r in records)


def test_guangxi_competition_top_schools():
    metrics = aggregate_by_school(_records())
    top = {m.school for m in metrics[:20]}
    assert {"北京大学", "清华大学"} <= top

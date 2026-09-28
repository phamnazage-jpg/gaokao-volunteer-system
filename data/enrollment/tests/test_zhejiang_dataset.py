from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="浙江", year=2026))


def test_zhejiang_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "浙江" in loader.list_provinces()

    loaded = loader.load_province("浙江")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "浙江省教育考试院"
    assert len(loaded.records) > 10000


def test_zhejiang_records_structure():
    records = _records()
    assert {r.subject for r in records} == {"综合"}
    assert all(r.batch == "普通类第一段" for r in records)
    # 多数记录含位次，494 分段少数为空
    with_rank = [r for r in records if r.min_rank is not None]
    assert len(with_rank) / len(records) > 0.9
    for r in records[:500]:
        assert r.school and r.major
        assert 494 <= r.min_score <= 750


def test_zhejiang_competition_top_schools():
    metrics = aggregate_by_school(_records(), total_candidates=180000)
    top = {m.school for m in metrics[:20]}
    assert {"北京大学", "清华大学"} <= top

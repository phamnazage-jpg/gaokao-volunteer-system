from __future__ import annotations

from pathlib import Path

from data.enrollment import EnrollmentLoader, aggregate_by_school

ROOT = Path(__file__).resolve().parents[1]


def _records():
    return list(EnrollmentLoader.from_root(ROOT).iter_records(province="安徽", year=2026))


def test_anhui_dataset_is_loaded():
    loader = EnrollmentLoader.from_root(ROOT)
    assert "安徽" in loader.list_provinces()
    loaded = loader.load_province("安徽")
    assert loaded is not None
    assert loaded.provenance["publisher"] == "安徽省教育招生考试院"
    assert len(loaded.records) > 5000


def test_anhui_records_structure():
    records = _records()
    assert {r.subject for r in records} == {"物理", "历史"}
    assert all(r.batch == "本科批平行志愿" for r in records)
    assert all(r.min_score is not None and r.min_score > 0 for r in records)
    with_rank = [r for r in records if r.min_rank is not None and r.min_rank > 0]
    assert len(with_rank) / len(records) >= 0.95  # OCR 允许少量漏读


def test_anhui_competition_top_schools():
    metrics = aggregate_by_school(_records())
    top = {m.school for m in metrics[:20]}
    assert {"清华大学", "北京大学"} <= top

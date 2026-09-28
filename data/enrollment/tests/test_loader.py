from __future__ import annotations

import json
from pathlib import Path

import pytest

from data.enrollment.loader import EnrollmentLoader
from data.enrollment.models import EnrollmentDataError, EnrollmentRecord


def _write_province(root: Path, slug: str, payload: dict) -> None:
    (root / f"{slug}.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def test_loader_returns_empty_when_no_data(tmp_path: Path):
    loader = EnrollmentLoader.from_root(tmp_path)
    assert loader.list_provinces() == []
    assert loader.load_province("贵州") is None
    assert list(loader.iter_records()) == []


def test_loader_reads_province_and_records(tmp_path: Path):
    _write_province(
        tmp_path,
        "guizhou",
        {
            "province": "贵州",
            "year": 2026,
            "provenance": {"publisher": "贵州省招生考试院", "url": "https://example"},
            "records": [
                {"school": "贵州大学", "batch": "本科批", "subject": "物理", "min_score": 520, "min_rank": 31234},
                {"school": "贵州师范大学", "batch": "本科批", "subject": "物理", "min_score": 500, "min_rank": 41234},
            ],
        },
    )

    loader = EnrollmentLoader.from_root(tmp_path)
    assert loader.list_provinces() == ["贵州"]

    loaded = loader.load_province("贵州")
    assert loaded is not None
    assert loaded.year == 2026
    assert len(loaded.records) == 2
    assert loaded.provenance["publisher"] == "贵州省招生考试院"

    records = list(loader.iter_records(province="贵州", year=2026))
    assert [r.school for r in records] == ["贵州大学", "贵州师范大学"]


class TestRecordValidation:
    def test_round_trip(self):
        record = EnrollmentRecord.from_dict(
            {
                "province": "贵州",
                "year": 2026,
                "batch": "本科批",
                "subject": "物理",
                "school": "贵州大学",
                "min_score": 520,
                "min_rank": 31234,
            }
        )
        assert record.to_dict()["school"] == "贵州大学"
        assert record.min_rank == 31234

    @pytest.mark.parametrize(
        "override",
        [
            {"province": ""},
            {"school": ""},
            {"year": 0},
            {"min_score": -1},
            {"min_rank": -5},
        ],
    )
    def test_invalid_fields_raise(self, override):
        base = {
            "province": "贵州",
            "year": 2026,
            "batch": "本科批",
            "subject": "物理",
            "school": "贵州大学",
        }
        base.update(override)
        with pytest.raises(EnrollmentDataError):
            EnrollmentRecord.from_dict(base)

from __future__ import annotations

import json
from pathlib import Path

from data.enrollment.bridge import build_school_lookup, enrich_recommendations
from data.enrollment.loader import EnrollmentLoader
from data.enrollment.models import EnrollmentRecord


def _rec(school, **kw):
    base = dict(province="贵州", year=2026, batch="本科批", subject="物理", school=school)
    base.update(kw)
    return EnrollmentRecord(**base)


def test_build_school_lookup_picks_best_and_source():
    records = [
        _rec("甲大学", min_rank=30000, min_score=520),
        _rec("甲大学", min_rank=25000, min_score=530),
        _rec("乙大学", min_score=500, estimated_rank=48000),
        _rec("丙大学", min_score=600),
    ]
    lookup = build_school_lookup(records, total_candidates=200000)

    assert lookup["甲大学"].min_rank == 25000
    assert lookup["甲大学"].min_score == 530
    assert lookup["甲大学"].source == "official_rank"
    assert lookup["甲大学"].competitiveness == round(1 - 25000 / 200000, 6)

    assert lookup["乙大学"].source == "estimated_rank"
    assert lookup["乙大学"].estimated_rank == 48000

    assert lookup["丙大学"].source == "score"
    assert lookup["丙大学"].competitiveness is None


def test_enrich_recommendations_attaches_competition(tmp_path: Path):
    (tmp_path / "guizhou.json").write_text(
        json.dumps(
            {
                "province": "贵州",
                "year": 2026,
                "records": [
                    {"school": "甲大学", "subject": "物理", "batch": "本科批", "min_rank": 25000, "min_score": 530},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    loader = EnrollmentLoader.from_root(tmp_path)
    recommendations = [{"name": "甲大学", "frequency": 3}, {"name": "未知大学", "frequency": 1}]

    enriched = enrich_recommendations(
        "贵州", recommendations, loader=loader, total_candidates=200000
    )

    assert enriched[0]["official_competition"]["min_rank"] == 25000
    assert enriched[0]["official_competition"]["source"] == "official_rank"
    assert enriched[1]["official_competition"] is None
    # 入参不被修改
    assert "official_competition" not in recommendations[0]

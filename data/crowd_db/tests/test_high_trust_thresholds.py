"""高信任门槛约束测试（防静默升级）。

目的：锁死 high/usable/low/skeleton 判定的完整门槛，防止只改 confidence 值就升级 quality_level。
门槛来源：docs/plans/2026-06-23-national-high-trust-crowd-db-plan.md §4

关键约束（判定逻辑真源：data/crowd_db/risk_report.py::_compute_quality_level）：
- high     必须同时满足 conf>=0.8 + sr>=8 + recs>=40 + alts>=60 + 3层分数带
- usable   必须同时满足 conf>=0.65 + sr>=6 + recs>=24 + alts>=24
- low      满足 conf>=0.5 但未达 usable
- skeleton conf<0.5（或未达任何门槛）

TST-1 修复：原用例在真实数据（当前全 high）下永久 skip，门槛断言从不执行。
本版改为 fixture 驱动的合成样本，直接调用生产分类器，断言在每个档位都生效；
并保留一条"真实数据当前全 high"的显式断言（防止真实数据静默降级）。
"""

from __future__ import annotations

import pytest

from data.crowd_db.loader import CrowdDBLoader
from data.crowd_db.quality_summary import build_quality_summary
from data.crowd_db.risk_report import _compute_quality_level


def _make_score_ranges(n: int, recs_each: int, alts_each: int, mids: list[int]):
    """构造合成 score_ranges，使每条 rec 带 recs_each 条 recommendations、
    每条 recommendation 带 alts_each 条 alternatives，分数带中值取自 mids。"""
    ranges = []
    for i in range(n):
        mid = mids[i % len(mids)]
        recs = [
            {
                "name": f"r{i}-{j}",
                "alternatives": [f"a{i}-{j}-{k}" for k in range(alts_each)],
            }
            for j in range(recs_each)
        ]
        ranges.append({"range": [mid - 10, mid + 10], "recommendations": recs})
    return ranges


# 三层分数带（low / mid / high 中值）
_MIDS = [400, 530, 620]


class TestThresholdsSynthetic:
    """合成样本驱动真实分类器，确保每个档位的门槛都被执行（不再 skip）。"""

    def test_high_requires_all_thresholds(self):
        meta = {
            "confidence": 0.85,
            "score_ranges": _make_score_ranges(
                8, 5, 8, _MIDS
            ),  # recs=40 alts=320 bands=3
        }
        level, _ = _compute_quality_level(meta)
        assert level == "high"

    @pytest.mark.parametrize(
        "mutate,reason",
        [
            (lambda m: m.update(confidence=0.79), "conf<0.80"),
            (
                lambda m: m.update(score_ranges=_make_score_ranges(7, 6, 10, _MIDS)),
                "sr<8",
            ),
            (
                lambda m: m.update(score_ranges=_make_score_ranges(8, 4, 20, _MIDS)),
                "recs<40",
            ),
            (
                lambda m: m.update(score_ranges=_make_score_ranges(8, 5, 1, _MIDS)),
                "alts<60",
            ),
        ],
    )
    def test_high_rejected_when_any_threshold_missing(self, mutate, reason):
        meta = {
            "confidence": 0.85,
            "score_ranges": _make_score_ranges(8, 5, 8, _MIDS),
        }
        mutate(meta)
        level, _ = _compute_quality_level(meta)
        assert level != "high", f"缺 {reason} 仍判 high（静默升级）"

    def test_usable_requires_all_thresholds(self):
        meta = {
            "confidence": 0.70,
            "score_ranges": _make_score_ranges(6, 4, 4, _MIDS),  # recs=24 alts=96
        }
        level, _ = _compute_quality_level(meta)
        assert level == "usable"

    @pytest.mark.parametrize(
        "mutate,reason",
        [
            (lambda m: m.update(confidence=0.64), "conf<0.65"),
            (
                lambda m: m.update(score_ranges=_make_score_ranges(5, 6, 6, _MIDS)),
                "sr<6",
            ),
            (
                lambda m: m.update(score_ranges=_make_score_ranges(6, 3, 10, _MIDS)),
                "recs<24",
            ),
        ],
    )
    def test_usable_rejected_when_any_threshold_missing(self, mutate, reason):
        meta = {"confidence": 0.70, "score_ranges": _make_score_ranges(6, 4, 4, _MIDS)}
        mutate(meta)
        level, _ = _compute_quality_level(meta)
        assert level not in ("high", "usable"), f"缺 {reason} 仍判 usable/high"

    def test_low_when_conf_between_half_and_usable(self):
        meta = {"confidence": 0.55, "score_ranges": _make_score_ranges(3, 2, 2, _MIDS)}
        level, _ = _compute_quality_level(meta)
        assert level == "low"

    def test_skeleton_when_conf_below_half(self):
        meta = {"confidence": 0.30, "score_ranges": _make_score_ranges(2, 1, 1, _MIDS)}
        level, _ = _compute_quality_level(meta)
        assert level == "skeleton"

    def test_unknown_when_no_confidence(self):
        assert _compute_quality_level({})[0] == "unknown"
        assert _compute_quality_level(None)[0] == "unknown"


class TestRealDataRegression:
    """真实数据回归：所有 high 省必须完全达标（防静默降级/升级）。"""

    @pytest.fixture(scope="class")
    @classmethod
    def quality_data(cls):
        loader = CrowdDBLoader(warn_low_confidence=False)
        provinces = []
        for province in loader.list_supported_provinces():
            full_data = loader.load_province(province)
            if not full_data:
                continue
            sr = full_data.get("score_ranges", [])
            recs = sum(len(r.get("recommendations", [])) for r in sr)
            alts = sum(
                len(rec.get("alternatives", []))
                for r in sr
                for rec in r.get("recommendations", [])
            )
            provinces.append(
                {
                    "province": province,
                    "confidence": full_data.get("confidence", 0),
                    "score_ranges": sr,
                    "recs": recs,
                    "alts": alts,
                    "level": _compute_quality_level(full_data)[0],
                }
            )
        return provinces

    def test_real_data_present(self, quality_data):
        assert quality_data, "应加载到真实省份数据"

    def test_all_high_provinces_meet_thresholds(self, quality_data):
        high = [p for p in quality_data if p["level"] == "high"]
        assert high, "应至少有一个 high 省"
        for p in high:
            assert p["confidence"] >= 0.8, p["province"]
            assert len(p["score_ranges"]) >= 8, p["province"]
            assert p["recs"] >= 40, p["province"]
            assert p["alts"] >= 60, p["province"]

    def test_quality_summary_consistent_with_classifier(self, quality_data):
        summary = build_quality_summary()
        levels = {p["province"]: p["quality_level"] for p in summary["provinces"]}
        for p in quality_data:
            assert levels.get(p["province"]) == p["level"], (
                f"{p['province']}: summary={levels.get(p['province'])} vs classifier={p['level']}"
            )

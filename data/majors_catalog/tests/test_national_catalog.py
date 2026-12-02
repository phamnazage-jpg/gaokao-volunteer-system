"""国家级专业目录质量门禁（教育部官方 PDF 真相源）。

背景：2026-11 将目录从 2024 版（692）更新到 2026 版（883）。本测试防止：
- latest 回退到旧版本或与年度快照不一致；
- 专业代码重复 / 名称或学位为空 / 学科门类越界；
- 2025、2026 新增专业标注丢失；
- 交叉学科迁入专业的原代码注记丢失；
- 2024 历史快照被改动（衍生数据覆盖测试基准）。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NATIONAL = ROOT / "national"
LATEST = NATIONAL / "latest.json"
SNAPSHOT_2024 = NATIONAL / "2024.json"
SNAPSHOT_2026 = NATIONAL / "2026.json"

EXPECTED_2026_COUNT = 883
EXPECTED_2024_COUNT = 692
VALID_DISCIPLINES = {
    "哲学", "经济学", "法学", "教育学", "文学", "历史学", "理学", "工学",
    "农学", "医学", "管理学", "艺术学", "交叉学科",
}
CROSS_DISCIPLINE_CODES = {
    "140001TK", "140002TK", "140003TK", "140004TK", "140005T", "140006T",
    "140007T", "140008T", "140009T", "140010TK", "140011TK",
}
NEW_2026_SAMPLE = {"140012TK", "140013TK", "020110TK", "080723TK", "130216T"}
NEW_2025_SAMPLE = {"0502104TK", "081309T", "101016TK", "040117TK"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def latest() -> dict:
    return _load(LATEST)


def test_latest_is_2026_official_catalog(latest):
    assert latest["year"] == 2026
    assert latest["version"] == "2026.1"
    assert latest["coverage_mode"] == "official_full"
    assert "moe.gov.cn" in latest["source_url"]
    assert len(latest["majors"]) == EXPECTED_2026_COUNT


def test_latest_matches_2026_snapshot(latest):
    assert _load(SNAPSHOT_2026) == latest


def test_historical_2024_snapshot_is_preserved():
    doc = _load(SNAPSHOT_2024)
    assert doc["year"] == 2024
    assert len(doc["majors"]) == EXPECTED_2024_COUNT


def test_major_codes_are_unique_and_complete(latest):
    codes = [m["code"] for m in latest["majors"]]
    assert len(codes) == len(set(codes)), "专业代码重复"


def test_major_required_fields_not_empty(latest):
    empty = [m for m in latest["majors"]
             if not all(m.get(k) for k in ("code", "name", "discipline", "category", "degree"))]
    assert not empty, f"存在空字段的专业: {empty[:5]}"


def test_disciplines_are_valid(latest):
    invalid = {m["discipline"] for m in latest["majors"]} - VALID_DISCIPLINES
    assert not invalid, f"未知学科门类: {invalid}"


def test_cross_discipline_migrations_keep_original_code(latest):
    by_code = {m["code"]: m for m in latest["majors"]}
    for code in CROSS_DISCIPLINE_CODES:
        assert code in by_code, f"缺失交叉学科迁入专业 {code}"
        assert "原专业代码" in (by_code[code].get("notes") or ""), f"{code} 丢失原代码注记"


def test_new_majors_are_marked(latest):
    by_code = {m["code"]: m for m in latest["majors"]}
    for code in NEW_2026_SAMPLE:
        assert by_code[code]["year_added"] == 2026, f"{code} 未标注为 2026 新增"
    for code in NEW_2025_SAMPLE:
        assert by_code[code]["year_added"] == 2025, f"{code} 未标注为 2025 新增"


def test_new_majors_have_no_fabricated_enhancement(latest):
    """新专业无官方增强信息时应留空，不得编造培养方向或核心课程。"""
    for m in latest["majors"]:
        if m["year_added"] in (2025, 2026):
            assert m.get("training", "") == "", f"{m['code']} 新增专业不应有编造的培养方向"
            assert m.get("core_courses", []) == [], f"{m['code']} 新增专业不应有编造的核心课程"


def test_legacy_enhancements_are_inherited(latest):
    enhanced = [m for m in latest["majors"] if m.get("training")]
    assert len(enhanced) >= 692, f"旧版增强字段继承不足: {len(enhanced)}"

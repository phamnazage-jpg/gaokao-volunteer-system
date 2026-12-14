"""专业代码变更映射（旧码 → 当前码）与 loader 别名解析门禁。

背景：教育部 2026 版目录给 6 个专业改了代码（如 101101 → 101101K），
另有 11 个专业迁入交叉学科门类（如 101011T → 140007T）。
衍生数据按年归档，旧年份沿用旧码，新年份用新码。若 loader 不做别名解析，
外部用旧码查询 2026 目录会 MISS，用新码查旧年份数据会 404。

本测试锁定：
- 映射表与 2026 目录、changes 台账三者一致；
- loader 能双向解析（旧码→新专业、新码→旧年份候选）；
- 映射表缺失时 loader 不崩溃（保留原码可用性）。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data.majors_catalog.loader import MajorsCatalogLoader

ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "mappings" / "legacy_major_codes.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def loader() -> MajorsCatalogLoader:
    return MajorsCatalogLoader.from_catalog_root(ROOT)


@pytest.fixture(scope="module")
def aliases() -> dict[str, str]:
    doc = _load(MAPPING)
    return {m["old_code"]: m["new_code"] for m in doc["mappings"]}


def test_mapping_file_exists_and_is_well_formed():
    doc = _load(MAPPING)
    assert doc["mappings"], "映射表为空"
    for item in doc["mappings"]:
        assert item["old_code"] != item["new_code"], f"旧码与新码相同: {item}"
        assert item["major_name"], f"缺少专业名: {item}"
        assert item["change_type"] in {
            "code_annotation",
            "cross_discipline_migration",
        }, f"未知 change_type: {item}"


def test_every_old_code_is_absent_from_2026_catalog(aliases):
    """旧码必须已不在 2026 目录中，否则是误登记。"""
    catalog = {m["code"] for m in _load(ROOT / "national" / "2026.json")["majors"]}
    still_present = [old for old in aliases if old in catalog]
    assert not still_present, (
        f"这些旧码仍在 2026 目录中，不应登记为变更: {still_present}"
    )


def test_every_new_code_exists_in_2026_catalog(aliases):
    """新码必须存在于 2026 目录，且专业名一致。"""
    by_code = {m["code"]: m for m in _load(ROOT / "national" / "2026.json")["majors"]}
    doc = _load(MAPPING)
    for item in doc["mappings"]:
        new = item["new_code"]
        assert new in by_code, f"新码 {new} 不在 2026 目录"
        assert by_code[new]["name"] == item["major_name"], (
            f"{new} 专业名不一致: 目录={by_code[new]['name']} 映射={item['major_name']}"
        )


def test_migrated_majors_keep_original_code_note():
    """迁入交叉学科门类的专业，2026 目录 notes 必须保留「原专业代码」。

    注意：纯 K/T 标注变更（如 101101 → 101101K）不产生原代码注记，
    只有跨门类迁移才会，因此仅对 cross_discipline_migration 断言。
    """
    doc = _load(MAPPING)
    catalog = {m["code"]: m for m in _load(ROOT / "national" / "2026.json")["majors"]}
    missing = [
        item["new_code"]
        for item in doc["mappings"]
        if item["change_type"] == "cross_discipline_migration"
        and item["new_code"] in catalog
        and "原专业代码" not in (catalog[item["new_code"]].get("notes") or "")
    ]
    assert not missing, f"这些迁入交叉学科的专业丢失原代码注记: {missing}"


def test_loader_resolves_old_code_to_current_major(loader, aliases):
    for old, new in aliases.items():
        major = loader.lookup(old)
        assert major is not None, f"loader 无法解析旧码 {old}"
        assert major.code == new, f"{old} 应解析为 {new}，实际 {major.code}"


def test_loader_code_candidates_contain_both_directions(loader, aliases):
    for old, new in aliases.items():
        forward = loader.code_candidates(old)
        assert forward[0] == old and new in forward, f"{old} 候选集缺新码: {forward}"
        backward = loader.code_candidates(new)
        assert backward[0] == new and old in backward, f"{new} 候选集缺旧码: {backward}"


def test_loader_unknown_code_returns_none(loader):
    assert loader.lookup("999999") is None
    assert loader.resolve_code_alias("999999") is None


def test_loader_without_mapping_file_still_works(tmp_path: Path):
    """映射表缺失时不得崩溃：只降级为「不做别名解析」。"""
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    (catalog / "national").mkdir()
    (catalog / "national" / "latest.json").write_text(
        (ROOT / "national" / "latest.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    loader = MajorsCatalogLoader.from_catalog_root(catalog)
    assert loader.code_aliases() == {}
    assert loader.lookup("081403") is None  # 旧码无映射 → 查不到（预期降级行为）
    assert loader.lookup("081403K") is not None

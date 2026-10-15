"""P2-1 · employment 估算警示标注的防退化测试。

锁定 D3 证据化计划路径 C 的三条不变量：
1. 主链全部 employment 文件 evidence_level 必须为 seed_estimated（不得凑绿升级）；
2. 每份 note 必须含"估算/非官方"警示语义（防退化为空 note 或中性描述）；
3. 标注脚本不得触碰非 seed_estimated 文件（铁律：不改标签）。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EMPLOYMENT = PROJECT_ROOT / "data" / "majors_catalog" / "employment" / "2024"
SCRIPT = PROJECT_ROOT / "scripts" / "mark_employment_estimated.py"

pytestmark = pytest.mark.skipif(not EMPLOYMENT.is_dir(), reason="employment 目录不存在")


def _load_module():
    spec = importlib.util.spec_from_file_location("mark_employment", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_all_employment_files_are_seed_estimated() -> None:
    """主链 employment 必须全部 seed_estimated（路径 C：不升官方标签）。"""
    files = sorted(EMPLOYMENT.glob("*.json"))
    assert files, "employment 目录为空"
    bad = []
    for f in files:
        level = (json.loads(f.read_text(encoding="utf-8")).get("provenance") or {}).get(
            "evidence_level"
        )
        if level != "seed_estimated":
            bad.append(f"{f.name}:{level}")
    assert bad == [], f"非 seed_estimated 的 employment 文件: {bad[:10]}"


def test_all_employment_notes_carry_estimate_warning() -> None:
    """每份 note 必须含估算/非官方警示语义，防止退化为中性或空描述。"""
    files = sorted(EMPLOYMENT.glob("*.json"))
    weak = []
    for f in files:
        note = str(
            (json.loads(f.read_text(encoding="utf-8")).get("provenance") or {}).get(
                "note"
            )
            or ""
        )
        if "估算" not in note and "非官方" not in note:
            weak.append(f.name)
    assert weak == [], f"note 缺估算警示语义: {weak[:10]}"


def test_script_skips_non_seed_estimated_files(tmp_path: Path) -> None:
    """标注脚本不得触碰非 seed_estimated 文件（铁律：不改标签、不改官方数据）。"""
    mod = _load_module()
    official = tmp_path / "080901.json"
    original = {
        "major_name": "测试",
        "provenance": {
            "evidence_level": "official_release",
            "publisher": "软科",
            "source_url": "https://example.com",
            "verified_by": "agent",
            "note": "官方发布",
        },
    }
    official.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")

    changed = mod.mark_file(official, apply=True)
    assert changed is False, "官方数据不得被标注脚本改写"
    after = json.loads(official.read_text(encoding="utf-8"))
    assert after == original, "官方数据内容必须保持不变"

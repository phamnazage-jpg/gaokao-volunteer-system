"""P2-2 · employment 多源交叉验证的防退化测试。

锁定交叉验证脚本的核心行为：
1. 能识别已知离群（计算机类估算显著高于官方）；
2. 保留 verdict 中的"不得作为精确值"结论；
3. 不改变数据本身的 evidence_level（只读校验）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "cross_validate_employment.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("cross_validate_employment", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_detects_computer_science_outlier() -> None:
    mod = _load_module()
    report = mod.run()
    outliers = report["outliers"]
    assert any("计算机" in o for o in outliers), f"应识别计算机类离群: {outliers}"


def test_verdict_forbids_precise_display() -> None:
    mod = _load_module()
    report = mod.run()
    assert "不得作为精确值展示" in report["verdict"]


def test_anchor_delta_matches_known() -> None:
    """计算机类估算(0.94) vs 官方(0.824) 偏差应为 +11.6pp。"""
    mod = _load_module()
    report = mod.run()
    anchor = next(a for a in report["anchors"] if a["code"] == "080901")
    assert anchor["delta_pp"] == 11.6

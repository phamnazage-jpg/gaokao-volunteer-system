"""代码漂移清洗脚本的防退化测试（D3-P1 / C1-3）。

锁定四条清洗规则，防止未来重构把清洗退化成 no-op 或误删官方数据：
1. K/T 归一后目标已是 official_release 的 rankings 漂移文件必须删除；
2. 归一后仍不在 national 目录的文件必须进 quarantine，不得留在主链；
3. 第五轮 _moe 文件不得被清洗触碰（用户决策：保留并强警示）；
4. dry-run 不得改动任何文件。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "clean_catalog_drift.py"
NATIONAL = PROJECT_ROOT / "data" / "majors_catalog" / "national" / "2024.json"

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists(), reason="clean_catalog_drift.py 不存在"
)


def _catalog_codes() -> set[str]:
    national = json.loads(NATIONAL.read_text(encoding="utf-8"))
    return {m["code"] for m in national["majors"]}


def _make_tree(root: Path) -> tuple[Path, Path, Path]:
    r = root / "rankings" / "2024"
    e = root / "employment" / "2024"
    q = root / "quarantine" / "2024"
    r.mkdir(parents=True)
    e.mkdir(parents=True)
    q.mkdir(parents=True)
    return r, e, q


def _write(path: Path, level: str, note: str = "x") -> None:
    path.write_text(
        json.dumps(
            {
                "major_name": path.stem,
                "provenance": {"evidence_level": level, "note": note},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _load_module(monkeypatch, root: Path):
    spec = importlib.util.spec_from_file_location("clean_drift", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "RANKINGS", root / "rankings" / "2024")
    monkeypatch.setattr(mod, "EMPLOYMENT", root / "employment" / "2024")
    monkeypatch.setattr(mod, "QUARANTINE", root / "quarantine" / "2024")
    return mod


def test_real_repo_main_chain_has_no_drift() -> None:
    """真实仓库主链文件必须全部在 national 目录内（清洗已生效）。"""
    codes = _catalog_codes()
    r = PROJECT_ROOT / "data" / "majors_catalog" / "rankings" / "2024"
    outside = [
        f.name
        for f in r.glob("*.json")
        if not f.stem.endswith("_moe") and f.stem not in codes
    ]
    assert outside == [], f"rankings 主链仍有目录外代码: {outside}"


def test_real_repo_moe_files_are_82() -> None:
    """真实仓库第五轮 _moe 文件必须恰为 82 份（用户决策数量）。"""
    r = PROJECT_ROOT / "data" / "majors_catalog" / "rankings" / "2024"
    moe = list(r.glob("*_moe.json"))
    assert len(moe) == 82, f"第五轮 _moe 文件数漂移: {len(moe)}"


def test_moe_files_survive_cleaning(tmp_path: Path, monkeypatch) -> None:
    """第五轮 _moe 文件不得被清洗脚本删除或移动。"""
    root = tmp_path / "root"
    r, _, _ = _make_tree(root)
    mod = _load_module(monkeypatch, root)

    codes = {"080901"}
    normed = {"080901": "080901"}
    moe = r / "080901_moe.json"
    _write(moe, "seed_estimated", note="未对外公开发布")
    official = r / "080901.json"
    _write(official, "official_release")
    drift = r / "080901K.json"
    _write(drift, "seed_estimated")

    mod.clean_rankings(codes, normed, apply=True)
    assert moe.exists(), "第五轮 _moe 文件必须保留"
    assert official.exists(), "official_release 文件必须保留"
    assert not drift.exists(), "漂移文件应被删除"


def test_drift_file_with_official_target_is_deleted(
    tmp_path: Path, monkeypatch
) -> None:
    """漂移文件（K/T 归一命中官方版）必须删除。"""
    root = tmp_path / "root"
    r, _, _ = _make_tree(root)
    mod = _load_module(monkeypatch, root)

    official = r / "080901.json"
    _write(official, "official_release")
    drift = r / "080901K.json"
    _write(drift, "seed_estimated")

    stats = mod.clean_rankings({"080901"}, {"080901": "080901"}, apply=True)
    assert not drift.exists(), "漂移文件应被删除"
    assert official.exists(), "官方文件必须保留"
    assert stats["deleted"] == 1


def test_outside_catalog_file_is_quarantined(tmp_path: Path, monkeypatch) -> None:
    """归一后仍不在目录的文件必须进 quarantine。"""
    root = tmp_path / "root"
    r, _, q = _make_tree(root)
    mod = _load_module(monkeypatch, root)

    outside = r / "999999.json"
    _write(outside, "seed_estimated")

    stats = mod.clean_rankings({"080901"}, {"080901": "080901"}, apply=True)
    assert not outside.exists(), "目录外文件必须移出主链"
    assert (q / "999999.json").exists(), "目录外文件必须进入 quarantine"
    assert stats["quarantined"] == 1


def test_employment_renames_to_catalog_code(tmp_path: Path, monkeypatch) -> None:
    """employment 漂移文件重命名到目录代码。"""
    root = tmp_path / "root"
    _, e, _ = _make_tree(root)
    mod = _load_module(monkeypatch, root)

    drift = e / "080901K.json"
    _write(drift, "seed_estimated")

    stats = mod.clean_employment({"080901"}, {"080901": "080901"}, apply=True)
    assert not drift.exists()
    assert (e / "080901.json").exists(), "employment 漂移文件应重命名到目录代码"
    assert stats["renamed"] == 1


def test_dry_run_makes_no_changes(tmp_path: Path, monkeypatch) -> None:
    """dry-run 不得改动任何文件。"""
    root = tmp_path / "root"
    r, e, q = _make_tree(root)
    mod = _load_module(monkeypatch, root)

    drift = r / "080901K.json"
    _write(drift, "seed_estimated")

    mod.clean_rankings({"080901"}, {"080901": "080901"}, apply=False)
    mod.clean_employment({"080901"}, {"080901": "080901"}, apply=False)
    assert drift.exists(), "dry-run 不得删除文件"
    assert list(q.glob("*.json")) == [], "dry-run 不得移动文件"

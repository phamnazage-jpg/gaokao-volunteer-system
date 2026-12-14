"""按学科口径补齐 rankings 的防退化测试。

背景（2026-12-14）：`rankings/2026/` 从 692 补到 783 份。补的方式是复用同学科
既有官方文件（软科 BCSR 按一级学科排名，同专业类下多个本科专业共用同一榜单），
不是新抓数据、也不是编造。本测试锁定补齐脚本的三条红线：

1. 绝不补 2025/2026 新增专业（官方榜单尚未发布，补了就是数据造假）；
2. 绝不覆盖已存在文件（幂等，重跑不产生差异）；
3. 补出的文件必须保留原官方 provenance（evidence_level / publisher / source_url）
   并带 backfilled_from + mapping_confidence 可追溯字段。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "backfill_rankings_by_discipline.py"

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists(), reason="backfill_rankings_by_discipline.py 不存在"
)


def _load_module():
    spec = importlib.util.spec_from_file_location("backfill", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def sandbox(tmp_path: Path) -> dict:
    """构造最小 catalog：一个学科 0201 已有文件、三个待补专业（含一个新增）。"""
    catalog_root = tmp_path / "majors_catalog"
    (catalog_root / "national").mkdir(parents=True)
    (catalog_root / "mappings").mkdir(parents=True)
    year_dir = catalog_root / "rankings" / "2026"
    year_dir.mkdir(parents=True)

    _write(
        catalog_root / "national" / "latest.json",
        {
            "year": 2026,
            "majors": [
                {
                    "code": "020101",
                    "name": "经济学",
                    "category": "经济学类",
                    "year_added": 1998,
                },
                {
                    "code": "020203TK",
                    "name": "国际税收",
                    "category": "财政学类",
                    "year_added": 2023,
                },
                {
                    "code": "020999TK",
                    "name": "虚构新专业",
                    "category": "财政学类",
                    "year_added": 2026,
                },
                {
                    "code": "030601K",
                    "name": "治安学",
                    "category": "公安学类",
                    "year_added": 1998,
                },
            ],
        },
    )
    _write(
        catalog_root / "mappings" / "undergrad_to_bcsr.json",
        {
            "mappings": [
                {
                    "undergrad_category": "经济学类",
                    "bcsr_code": "0201",
                    "confidence": "exact",
                },
                {
                    "undergrad_category": "财政学类",
                    "bcsr_code": "0201",
                    "confidence": "partial",
                },
                {
                    "undergrad_category": "公安学类",
                    "bcsr_code": None,
                    "confidence": "none",
                },
            ]
        },
    )
    _write(
        year_dir / "020101.json",
        {
            "major_code": "020101",
            "major_name": "经济学",
            "year": 2026,
            "ranking_system": "软科中国最好学科排名（BCSR）",
            "discipline_code": "0201",
            "rankings": [{"rank": 1, "school": "中国人民大学", "score": 1200.0}],
            "provenance": {
                "evidence_level": "official_release",
                "publisher": "上海软科教育信息咨询有限公司",
                "source_url": "https://www.shanghairanking.cn/rankings/bcsr/2026/0201",
                "verified_by": "agent:fetch_bcsr_rankings.py",
                "note": "官方榜单数据",
            },
        },
    )
    return {"root": catalog_root, "year_dir": year_dir}


def _patch_paths(monkeypatch, mod, sandbox):
    root = sandbox["root"]
    monkeypatch.setattr(mod, "CATALOG_ROOT", root)
    monkeypatch.setattr(mod, "NATIONAL_DIR", root / "national")
    monkeypatch.setattr(
        mod, "MAPPING_FILE", root / "mappings" / "undergrad_to_bcsr.json"
    )
    monkeypatch.setattr(mod, "RANKINGS_ROOT", root / "rankings")


def test_refuses_to_backfill_new_majors(monkeypatch, sandbox):
    """2026 新增专业绝不能被补齐（官方无榜，补了即造假）。"""
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    assert mod.main(["--year", "2026", "--national", "latest.json", "--apply"]) == 0
    assert not (sandbox["year_dir"] / "020999TK.json").exists()


def test_skips_categories_without_bcsr_mapping(monkeypatch, sandbox):
    """映射表 bcsr_code 为 None 的专业类（公安类）不得被补齐。"""
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    assert mod.main(["--year", "2026", "--national", "latest.json", "--apply"]) == 0
    assert not (sandbox["year_dir"] / "030601K.json").exists()


def test_backfilled_record_keeps_official_provenance(monkeypatch, sandbox):
    """补齐文件必须继承官方 provenance，并带可追溯字段。"""
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    assert mod.main(["--year", "2026", "--national", "latest.json", "--apply"]) == 0
    doc = json.loads(
        (sandbox["year_dir"] / "020203TK.json").read_text(encoding="utf-8")
    )
    assert doc["major_code"] == "020203TK"
    assert doc["major_name"] == "国际税收"
    assert doc["discipline_code"] == "0201"
    assert doc["backfilled_from"] == "020101"
    assert doc["mapping_confidence"] == "partial"
    assert doc["provenance"]["evidence_level"] == "official_release"
    assert doc["provenance"]["publisher"]
    assert "shanghairanking.cn" in doc["provenance"]["source_url"]
    assert "复用" in doc["provenance"]["note"]
    assert "partial" in doc["provenance"]["note"]
    # 榜单内容必须与模板一致，不得改动
    tmpl = json.loads((sandbox["year_dir"] / "020101.json").read_text(encoding="utf-8"))
    assert doc["rankings"] == tmpl["rankings"]


def test_does_not_overwrite_existing_files(monkeypatch, sandbox):
    """幂等：已存在文件不得被覆盖（原始抓取数据优先）。"""
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    target = sandbox["year_dir"] / "020101.json"
    before = target.read_text(encoding="utf-8")
    assert mod.main(["--year", "2026", "--national", "latest.json", "--apply"]) == 0
    assert target.read_text(encoding="utf-8") == before


def test_dry_run_writes_nothing(monkeypatch, sandbox):
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    before = {p.name for p in sandbox["year_dir"].glob("*.json")}
    assert mod.main(["--year", "2026", "--national", "latest.json"]) == 0
    after = {p.name for p in sandbox["year_dir"].glob("*.json")}
    assert before == after


def test_missing_year_dir_returns_error(monkeypatch, sandbox):
    mod = _load_module()
    _patch_paths(monkeypatch, mod, sandbox)
    assert mod.main(["--year", "2099", "--national", "latest.json"]) == 2

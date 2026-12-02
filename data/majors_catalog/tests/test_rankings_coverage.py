"""专业排名数据覆盖度与年份真实性门禁。

背景：2026-11 补齐 2025/2026 软科 BCSR 官方榜单，并用校友会公开专业排名
补齐软科无对应学科的 5 个公安类本科专业。本测试防止：
- 新增年份出现专业缺口；
- 复制旧年份数据冒充新榜单；
- 校友会条目编造分数或丢失研究型/应用型分榜标记。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2024, 2025, 2026)
ALUMNI_CODES = {"030601K", "030602K", "030603K", "083101K", "083102K"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _catalog_codes() -> list[str]:
    national = _load(ROOT / "national" / "2024.json")
    return [m["code"] for m in national["majors"]]


@pytest.mark.parametrize("year", YEARS)
def test_every_major_has_ranking_file(year: int):
    missing = [c for c in _catalog_codes() if not (ROOT / "rankings" / str(year) / f"{c}.json").exists()]
    assert not missing, f"{year} 年缺失 {len(missing)} 个专业排名文件: {missing[:10]}"


@pytest.mark.parametrize("year", YEARS)
def test_ranking_files_match_year_and_have_rows(year: int):
    bad: list[str] = []
    for f in sorted((ROOT / "rankings" / str(year)).glob("*.json")):
        if f.stem.endswith("_moe"):
            continue  # 第五轮学科评估存档，年份口径独立
        data = _load(f)
        if data.get("year") != year:
            bad.append(f"{f.name}: year={data.get('year')}")
        if not data.get("rankings"):
            bad.append(f"{f.name}: empty rankings")
    assert not bad, bad[:10]


@pytest.mark.parametrize("year", YEARS)
def test_official_source_url_matches_year(year: int):
    bad: list[str] = []
    for f in sorted((ROOT / "rankings" / str(year)).glob("*.json")):
        data = _load(f)
        prov = data.get("provenance") or {}
        if prov.get("evidence_level") != "official_release":
            continue
        url = str(prov.get("source_url") or "")
        if f"/{year}/" not in url and "cuaa.net" not in url and "chinaxy.com" not in url:
            bad.append(f"{f.name}: {url}")
    assert not bad, bad[:10]


@pytest.mark.parametrize("year", (2025, 2026))
def test_new_year_data_is_not_copied_from_2024(year: int):
    """抽样校验新年份榜单确实与 2024 不同（防止整目录复制伪造年份）。"""
    samples = ("080901", "100601K", "020101")
    for code in samples:
        old = _load(ROOT / "rankings" / "2024" / f"{code}.json")
        new = _load(ROOT / "rankings" / str(year) / f"{code}.json")
        assert old["rankings"] != new["rankings"], f"{code}: {year} 年榜单与 2024 完全相同"


def test_alumni_entries_never_fabricate_score():
    """校友会只公布档次/星级，不公布分数；条目必须带 track 且 score=null。"""
    bad: list[str] = []
    for year in YEARS:
        for code in ALUMNI_CODES:
            data = _load(ROOT / "rankings" / str(year) / f"{code}.json")
            if not str(data.get("ranking_system", "")).startswith("校友会"):
                continue
            for item in data["rankings"]:
                if item.get("score") is not None:
                    bad.append(f"{year}/{code}: score={item['score']}")
                if item.get("track") not in ("研究型", "应用型"):
                    bad.append(f"{year}/{code}: track={item.get('track')!r}")
    assert not bad, bad[:10]

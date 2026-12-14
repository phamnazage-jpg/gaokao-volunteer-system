"""专业排名数据覆盖度与年份真实性门禁。

背景：2026-11 补齐 2025/2026 软科 BCSR 官方榜单，并用校友会公开专业排名
补齐软科无对应学科的 5 个公安类本科专业。本测试防止：
- 新增年份出现专业缺口；
- 复制旧年份数据冒充新榜单；
- 校友会条目编造分数或丢失研究型/应用型分榜标记；
- 衍生数据挂到当期目录已不存在的专业代码（2026 版目录改码后曾出现 6 个孤儿）。

关于年份与代码口径（2026-12-14 起）：
- 衍生数据按年归档，文件名用**当年**目录代码。
- 2024/2025 沿用 2024 版目录代码（旧码）；2026 起使用 2026 版目录代码（新码）。
- 旧码→新码的变更登记在 `mappings/legacy_major_codes.json`。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2024, 2025, 2026)
ALUMNI_CODES = {"030601K", "030602K", "030603K", "083101K", "083102K"}
# 2025 版目录未单独归档，沿用 2024 版代码口径
CATALOG_YEAR_BY_DATA_YEAR = {2024: "2024", 2025: "2024", 2026: "2026"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _legacy_aliases() -> dict[str, str]:
    path = ROOT / "mappings" / "legacy_major_codes.json"
    if not path.exists():
        return {}
    doc = _load(path)
    return {
        str(m["old_code"]): str(m["new_code"])
        for m in doc.get("mappings", [])
        if m.get("old_code") and m.get("new_code")
    }


def _catalog_codes(year: int) -> set[str]:
    """该数据年度对应的目录代码集合。"""
    name = CATALOG_YEAR_BY_DATA_YEAR[year]
    national = _load(ROOT / "national" / f"{name}.json")
    return {m["code"] for m in national["majors"]}


def _baseline_codes_for_year(year: int) -> list[str]:
    """基准覆盖集（2024 版 692 专业），折算成该年度的代码写法。

    2026 起目录把 6 个专业改了代码，因此基准集里的旧码需换成新码，
    否则会把"已改码"误判成"缺文件"。
    """
    national = _load(ROOT / "national" / "2024.json")
    codes = [m["code"] for m in national["majors"]]
    if CATALOG_YEAR_BY_DATA_YEAR[year] == "2024":
        return codes
    aliases = _legacy_aliases()
    return [aliases.get(c, c) for c in codes]


@pytest.mark.parametrize("year", YEARS)
def test_every_baseline_major_has_ranking_file(year: int):
    missing = [
        c
        for c in _baseline_codes_for_year(year)
        if not (ROOT / "rankings" / str(year) / f"{c}.json").exists()
    ]
    assert not missing, f"{year} 年缺失 {len(missing)} 个专业排名文件: {missing[:10]}"


@pytest.mark.parametrize("year", YEARS)
def test_ranking_files_are_within_catalog(year: int):
    """衍生数据不得挂在当期目录已不存在的代码上（防改码后残留孤儿）。"""
    catalog = _catalog_codes(year)
    orphans = sorted(
        f.stem
        for f in (ROOT / "rankings" / str(year)).glob("*.json")
        if not f.stem.endswith("_moe") and f.stem not in catalog
    )
    assert not orphans, f"{year} 年 rankings 存在目录外代码: {orphans}"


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
        if (
            f"/{year}/" not in url
            and "cuaa.net" not in url
            and "chinaxy.com" not in url
        ):
            bad.append(f"{f.name}: {url}")
    assert not bad, bad[:10]


@pytest.mark.parametrize("year", (2025, 2026))
def test_new_year_data_is_not_copied_from_2024(year: int):
    """抽样校验新年份榜单确实与 2024 不同（防止整目录复制伪造年份）。"""
    samples = ("080901", "100601K", "020101")
    for code in samples:
        old = _load(ROOT / "rankings" / "2024" / f"{code}.json")
        new = _load(ROOT / "rankings" / str(year) / f"{code}.json")
        assert old["rankings"] != new["rankings"], (
            f"{code}: {year} 年榜单与 2024 完全相同"
        )


def test_renamed_majors_keep_legacy_code_marker():
    """2026 年改码的专业，文件必须带 legacy_major_code，便于追溯与回退查询。"""
    aliases = _legacy_aliases()
    bad: list[str] = []
    for old, new in aliases.items():
        fpath = ROOT / "rankings" / "2026" / f"{new}.json"
        if not fpath.exists():
            continue  # 该专业本就没有 2026 榜单（衍生数据缺口，不算错）
        data = _load(fpath)
        if data.get("legacy_major_code") != old:
            bad.append(
                f"{new}.json: legacy_major_code={data.get('legacy_major_code')!r} 期望 {old!r}"
            )
    assert not bad, bad


def test_backfilled_files_carry_traceability_fields():
    """同学科补齐的文件必须带 backfilled_from 与 mapping_confidence，可追溯。"""
    bad: list[str] = []
    for f in sorted((ROOT / "rankings" / "2026").glob("*.json")):
        if f.stem.endswith("_moe"):
            continue
        data = _load(f)
        if "backfilled_from" not in data:
            continue
        if not data.get("backfilled_from"):
            bad.append(f"{f.name}: backfilled_from 为空")
        if data.get("mapping_confidence") not in {"exact", "partial"}:
            bad.append(
                f"{f.name}: mapping_confidence={data.get('mapping_confidence')!r}"
            )
        prov = data.get("provenance") or {}
        if prov.get("evidence_level") != "official_release":
            bad.append(f"{f.name}: 补齐后证据等级必须仍为 official_release")
        if "复用" not in str(prov.get("note") or ""):
            bad.append(f"{f.name}: 补齐说明缺失")
    assert not bad, bad[:10]


def test_new_majors_never_have_rankings():
    """2025/2026 新增专业不得有排名文件 —— 官方榜单未发布，有则说明造假。"""
    catalog = _load(ROOT / "national" / "2026.json")
    new_codes = {
        m["code"] for m in catalog["majors"] if m.get("year_added") in (2025, 2026)
    }
    existing = {
        f.stem
        for f in (ROOT / "rankings" / "2026").glob("*.json")
        if not f.stem.endswith("_moe")
    }
    offenders = sorted(new_codes & existing)
    assert not offenders, f"这些 2025/2026 新增专业不该有排名文件: {offenders}"


def test_nseac_files_are_within_catalog():
    """金平果文件不得挂在目录外代码上。"""
    catalog = {m["code"] for m in _load(ROOT / "national" / "2026.json")["majors"]}
    orphans = sorted(
        f.stem
        for f in (ROOT / "rankings_nseac" / "2026").glob("*.json")
        if f.stem not in catalog
    )
    assert not orphans, f"金平果存在目录外代码: {orphans}"


def test_nseac_only_majors_are_exposed_by_api():
    """仅金平果有榜的专业（软科无）必须能被 API 查到 —— 这是金平果的存在价值。

    若哪天有人"清理"rankings_nseac 或改 API 只读主榜，这 5 个专业会静默失数据。
    """
    bcsr = {
        f.stem
        for f in (ROOT / "rankings" / "2026").glob("*.json")
        if not f.stem.endswith("_moe")
    }
    nseac = {f.stem for f in (ROOT / "rankings_nseac" / "2026").glob("*.json")}
    only_nseac = sorted(nseac - bcsr)
    assert only_nseac, "预期存在仅金平果有榜的专业；若为空说明数据或路径变了"
    for code in only_nseac:
        doc = _load(ROOT / "rankings_nseac" / "2026" / f"{code}.json")
        assert doc.get("rankings"), f"{code} 金平果榜单为空"
        assert (doc.get("provenance") or {}).get("evidence_level") == "official_release"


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

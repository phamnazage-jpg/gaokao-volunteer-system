"""校友会 5 个公安类本科专业排名的数据门禁。

背景（2026-12-14）：这 5 个专业（治安学/侦查学/边防管理/刑事科学技术/消防工程）
在软科 BCSR 无对应一级学科，用校友会本科专业口径补充。数据由
`scripts/fill_unmapped_rankings.py` 的**人工录入 DATA 字典**生成，标注
`evidence_level=official_release` 并挂 cuaa.net 发布页 URL。

这批数据长期存在"无人复核"的敞口。本测试提供随 CI 常跑的**离线一致性检查**，
锁定录入错误（重复学校、非法档位、伪造分数、跨年异常），
把网络溯源交给 `scripts/verify_alumni_rankings.py --online`（需源站可达）。

注意：本测试**不校验 tier 与 star 的组合关系** —— 校友会同一 tier 会配多种
star（如 A 既配 4★ 也配 5★），本仓库现有数据即如此，组合正确性只能靠
在线核对逐条比对发布页。
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT
RANKINGS = CATALOG / "rankings"

YEARS = (2024, 2025, 2026)
ALUMNI_CODES = ("030601K", "030602K", "030603K", "083101K", "083102K")
VALID_TIERS = {"A++", "A+", "A", "B++", "B+", "B"}
VALID_STARS = {"7★", "6★", "5★", "4★", "3★", "2★", "1★"}
TIER_ORDER = ["A++", "A+", "A", "B++", "B+", "B"]


def _load(year: int, code: str) -> dict:
    return json.loads(
        (RANKINGS / str(year) / f"{code}.json").read_text(encoding="utf-8")
    )


def _alumni_docs() -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    for year in YEARS:
        for code in ALUMNI_CODES:
            path = RANKINGS / str(year) / f"{code}.json"
            if not path.exists():
                continue
            doc = json.loads(path.read_text(encoding="utf-8"))
            if str(doc.get("ranking_system", "")).startswith("校友会"):
                out.append((f"{year}/{code}", doc))
    return out


def test_all_fifteen_alumni_files_exist() -> None:
    """5 专业 × 3 年 = 15 份，缺一不可（缺了说明被误删）。"""
    missing = [
        f"{y}/{c}"
        for y in YEARS
        for c in ALUMNI_CODES
        if not (RANKINGS / str(y) / f"{c}.json").exists()
    ]
    assert not missing, f"校友会排名文件缺失: {missing}"


def test_alumni_rankings_not_empty() -> None:
    empty = [tag for tag, d in _alumni_docs() if not d.get("rankings")]
    assert not empty, f"空榜单: {empty}"


def test_no_duplicate_school_within_same_track() -> None:
    """同一 track 内学校不得重复 —— 重复即录入时复制粘贴出错。"""
    bad: list[str] = []
    for tag, doc in _alumni_docs():
        by_track: dict[str, list[str]] = defaultdict(list)
        for r in doc.get("rankings", []):
            by_track[str(r.get("track"))].append(str(r.get("school")))
        for track, schools in by_track.items():
            dupes = {s for s in schools if schools.count(s) > 1}
            if dupes:
                bad.append(f"{tag}/{track}: 重复学校 {sorted(dupes)}")
    assert not bad, bad[:10]


def test_tier_and_star_are_legal_values() -> None:
    bad: list[str] = []
    for tag, doc in _alumni_docs():
        for r in doc.get("rankings", []):
            if r.get("tier") not in VALID_TIERS:
                bad.append(f"{tag}: 非法 tier={r.get('tier')!r}")
            if r.get("star") is not None and r.get("star") not in VALID_STARS:
                bad.append(f"{tag}: 非法 star={r.get('star')!r}")
    assert not bad, bad[:10]


def test_alumni_never_fabricate_score() -> None:
    """校友会只公布档次/星级，不公布分数：score 必须为 null。"""
    bad = [
        f"{tag}:{r.get('school')}={r.get('score')}"
        for tag, doc in _alumni_docs()
        for r in doc.get("rankings", [])
        if r.get("score") is not None
    ]
    assert not bad, f"校友会数据不得有分数: {bad[:10]}"


def test_track_is_declared() -> None:
    """每条必须标明研究型/应用型（校友会分两榜发布）。"""
    bad = [
        f"{tag}:{r.get('school')} track={r.get('track')!r}"
        for tag, doc in _alumni_docs()
        for r in doc.get("rankings", [])
        if r.get("track") not in ("研究型", "应用型")
    ]
    assert not bad, bad[:10]


def test_tier_order_matches_rank_order() -> None:
    """同一 track 内，更强的档位不应排在更弱档位之后。"""
    bad: list[str] = []
    for tag, doc in _alumni_docs():
        by_track: dict[str, list[dict]] = defaultdict(list)
        for r in doc.get("rankings", []):
            if isinstance(r.get("rank"), int) and r.get("tier") in TIER_ORDER:
                by_track[str(r.get("track"))].append(r)
        for track, items in by_track.items():
            ordered = sorted(items, key=lambda r: r["rank"])
            max_idx = -1
            for r in ordered:
                idx = TIER_ORDER.index(r["tier"])
                if idx < max_idx:
                    bad.append(
                        f"{tag}/{track}: rank={r['rank']} {r.get('school')} "
                        f"tier={r['tier']} 出现在更弱档位之后"
                    )
                max_idx = max(max_idx, idx)
    assert not bad, bad[:10]


def test_provenance_declares_alumni_source() -> None:
    """provenance 必须标 official_release 且指向 cuaa/chinaxy 域名。"""
    bad: list[str] = []
    for tag, doc in _alumni_docs():
        prov = doc.get("provenance") or {}
        if prov.get("evidence_level") != "official_release":
            bad.append(f"{tag}: evidence_level={prov.get('evidence_level')!r}")
        url = str(prov.get("source_url") or "")
        if not any(d in url for d in ("cuaa.net", "chinaxy.com")):
            bad.append(f"{tag}: source_url 非校友会域 {url!r}")
        for k in ("publisher", "verified_by", "fetched_at"):
            if not prov.get(k):
                bad.append(f"{tag}: provenance 缺 {k}")
    assert not bad, bad[:10]


def test_rank_skips_match_tied_school_count() -> None:
    """名次并列时跳号：rank N 有 k 所学校并列，下一个名次应为 N+k。"""
    bad: list[str] = []
    for tag, doc in _alumni_docs():
        by_track: dict[str, list[dict]] = defaultdict(list)
        for r in doc.get("rankings", []):
            if isinstance(r.get("rank"), int):
                by_track[str(r.get("track"))].append(r)
        for track, items in by_track.items():
            ordered = sorted(items, key=lambda r: r["rank"])
            for i, r in enumerate(ordered):
                if i > 0 and ordered[i - 1]["rank"] == r["rank"]:
                    continue  # 并列组内跳过
                same = [x for x in ordered if x["rank"] == r["rank"]]
                nxt = next((x for x in ordered if x["rank"] > r["rank"]), None)
                if nxt is None:
                    continue
                expected = r["rank"] + len(same)
                if nxt["rank"] != expected:
                    bad.append(
                        f"{tag}/{track}: rank={r['rank']}（并列{len(same)}校）"
                        f"下一个应为 {expected}，实际 {nxt['rank']}"
                    )
    assert not bad, bad[:10]


@pytest.mark.parametrize("code", ALUMNI_CODES)
def test_same_major_has_consistent_track_set(code: str) -> None:
    """同一专业的 track 集合应跨年稳定 —— 突然多/少一个 track 需人工确认。"""
    tracks_by_year: dict[int, set[str]] = {}
    for year in YEARS:
        path = RANKINGS / str(year) / f"{code}.json"
        if not path.exists():
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not str(doc.get("ranking_system", "")).startswith("校友会"):
            continue
        tracks_by_year[year] = {str(r.get("track")) for r in doc.get("rankings", [])}
    if len(tracks_by_year) < 2:
        pytest.skip(f"{code} 可用年份不足")
    distinct = {frozenset(v) for v in tracks_by_year.values()}
    assert len(distinct) == 1, f"{code} 各年 track 集合不一致: {tracks_by_year}"

#!/usr/bin/env python3
"""抓取软科中国最好学科排名（BCSR）2024 榜单，生成 majors rankings 证据化数据（D3-P1）。

数据流：
  软科 BCSR 2024/<学科代码> 榜单页
    → 解析表格（2024排名/2023排名/层次/学校名称/总分）
    → 按 mappings/undergrad_to_bcsr.json 映射到本科专业
    → 输出 data/majors_catalog/rankings/2024/<major_code>.json（provenance=official_release）

用法：
  python scripts/fetch_bcsr_rankings.py --discipline 0805      # 单学科
  python scripts/fetch_bcsr_rankings.py --all                  # 映射表覆盖的全部学科
  python scripts/fetch_bcsr_rankings.py --all --apply          # 写盘（默认 dry-run）

注意：
- 软科按研究生一级学科口径排名，本科专业经映射表关联（多对一）；
- 不覆盖映射表 confidence=none 的专业类；
- 逐份抓取并逐份写 provenance，禁止批量伪造标签。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPPING_FILE = ROOT / "data" / "majors_catalog" / "mappings" / "undergrad_to_bcsr.json"
NATIONAL_FILE = ROOT / "data" / "majors_catalog" / "national" / "2024.json"
OUTPUT_DIR = ROOT / "data" / "majors_catalog" / "rankings" / "2024"

BCSR_URL = "https://www.shanghairanking.cn/rankings/bcsr/2024/{code}"
PUBLISHER = "上海软科教育信息咨询有限公司（软科中国最好学科排名）"

# 输出条目字段与官方榜单列的对应关系
_ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(cell: str) -> str:
    return _TAG_RE.sub("", cell).replace("&nbsp;", " ").strip()


def fetch_discipline_page(code: str) -> str:
    req = urllib.request.Request(
        BCSR_URL.format(code=code),
        headers={"User-Agent": "Mozilla/5.0 (compatible; gaokao-evidence-bot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", "ignore")


def parse_ranking_table(html: str) -> list[dict]:
    """解析软科榜单表格 → [{rank, prev_rank, tier, school, score}]。"""
    entries: list[dict] = []
    rows = _ROW_RE.findall(html)
    for row in rows[1:]:  # 跳过表头
        cells = [_clean(c) for c in _CELL_RE.findall(row)]
        if len(cells) < 5:
            continue
        rank, prev_rank, tier, school, score = cells[:5]
        if not (rank.isdigit() and school):
            continue
        entries.append(
            {
                "rank": int(rank),
                "prev_rank": int(prev_rank) if prev_rank.isdigit() else None,
                "tier": tier,
                "school": school,
                "score": float(score) if re.fullmatch(r"\d+(\.\d+)?", score) else None,
            }
        )
    return entries


def load_mapping() -> tuple[list[dict], dict[str, list[dict]]]:
    """返回 (全部映射条目, 专业代码→映射条目列表)。"""
    mapping = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
    national = json.loads(NATIONAL_FILE.read_text(encoding="utf-8"))
    cat_to_code: dict[str, list[dict]] = {}
    for m in national["majors"]:
        cat_to_code.setdefault(m["category"], []).append(m)

    major_links: dict[str, list[dict]] = {}
    for entry in mapping["mappings"]:
        if entry["bcsr_code"] is None:
            continue
        for major in cat_to_code.get(entry["undergrad_category"], []):
            major_links.setdefault(major["code"], []).append(entry)
    return mapping["mappings"], major_links


def build_record(
    major_code: str,
    major_name: str,
    discipline_code: str,
    entries: list[dict],
) -> dict:
    """构造一份 rankings 证据化记录（official_release）。"""
    return {
        "major_code": major_code,
        "major_name": major_name,
        "year": 2024,
        "ranking_system": "软科中国最好学科排名（BCSR）",
        "discipline_code": discipline_code,
        "rankings": entries,
        "provenance": {
            "evidence_level": "official_release",
            "publisher": PUBLISHER,
            "source_url": BCSR_URL.format(code=discipline_code),
            "fetched_at": date.today().isoformat(),
            "verified_by": f"agent:{Path(__file__).name}",
            "note": (
                "官方榜单数据；本科专业按 mappings/undergrad_to_bcsr.json "
                "映射至软科一级学科口径（多对一），榜单学校为该学科研究生培养单位排名"
            ),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discipline", help="单个软科学科代码，如 0805")
    parser.add_argument("--all", action="store_true", help="映射表覆盖的全部学科")
    parser.add_argument("--apply", action="store_true", help="写盘（默认 dry-run）")
    args = parser.parse_args(argv)

    all_maps, major_links = load_mapping()
    if args.discipline:
        disciplines: list[str] = [args.discipline]
    elif args.all:
        disciplines = sorted({m["bcsr_code"] for m in all_maps if m["bcsr_code"]})
    else:
        parser.error("必须指定 --discipline <code> 或 --all")
        return 2

    print(f"[fetch_bcsr] disciplines={len(disciplines)} majors={len(major_links)}")
    written = 0
    failed: list[str] = []
    for code in disciplines:
        try:
            html = fetch_discipline_page(code)
            entries = parse_ranking_table(html)
        except Exception as exc:  # noqa: BLE001 — 单学科失败不中断其余
            failed.append(f"{code}: {exc}")
            print(f"  [FAIL] {code}: {exc}")
            continue
        if not entries:
            failed.append(f"{code}: no table rows parsed")
            print(f"  [FAIL] {code}: no table rows parsed")
            continue
        print(f"  [ok] {code}: {len(entries)} schools")
        if not args.apply:
            continue
        for major_code, links in major_links.items():
            if not any(m["bcsr_code"] == code for m in links):
                continue
            major_name = major_links_name(major_code, links)
            record = build_record(major_code, major_name, code, entries)
            out = OUTPUT_DIR / f"{major_code}.json"
            out.write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            written += 1

    if args.apply:
        print(f"[fetch_bcsr] written={written} failed={len(failed)}")
        if failed:
            print(f"[fetch_bcsr] FAILED disciplines: {failed}")
            return 1
    return 0


def major_links_name(major_code: str, links: list[dict]) -> str:
    """从 national 目录回查专业名（links 本身不含名称）。"""
    national = json.loads(NATIONAL_FILE.read_text(encoding="utf-8"))
    for m in national["majors"]:
        if m["code"] == major_code:
            return m["name"]
    return major_code


if __name__ == "__main__":
    sys.exit(main())

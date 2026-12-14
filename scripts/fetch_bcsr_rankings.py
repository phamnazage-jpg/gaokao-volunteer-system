#!/usr/bin/env python3
"""抓取软科中国最好学科排名（BCSR）指定年份榜单，生成 majors rankings 证据化数据（D3-P1）。

数据流：
  软科 BCSR <year>/<学科代码> 榜单页
    → 解析表格（当年排名/上年排名/层次/学校名称/总分）
    → 按 mappings/undergrad_to_bcsr.json 映射到本科专业
    → 输出 data/majors_catalog/rankings/<year>/<major_code>.json（provenance=official_release）

用法：
  python scripts/fetch_bcsr_rankings.py --discipline 0805 --year 2026   # 单学科
  python scripts/fetch_bcsr_rankings.py --all --year 2025 --apply        # 整年写盘
  python scripts/fetch_bcsr_rankings.py --all --year 2026 --apply
  python scripts/fetch_bcsr_rankings.py --all                            # 默认 2024 dry-run
  python scripts/fetch_bcsr_rankings.py --all --year 2027 --national 2026.json --apply

注意：
- 软科按研究生一级学科口径排名，本科专业经映射表关联（多对一）；
  同一学科下的多个本科专业会写入**内容相同**的 rankings 数组，这是设计而非重复数据。
- 不覆盖映射表 confidence=none 的专业类（公安学类 / 公安技术类，由
  fill_unmapped_rankings.py 用校友会口径补齐）。
- 逐份抓取并逐份写 provenance，禁止批量伪造标签；
- 每年写独立目录，不覆盖历史年份。
- 目录版本：`--national` 默认指向 `national/latest.json`（当前真相源）。
  想看历史口径可显式传 `--national 2024.json`。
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
NATIONAL_DIR = ROOT / "data" / "majors_catalog" / "national"
DEFAULT_NATIONAL = "latest.json"
RANKINGS_ROOT = ROOT / "data" / "majors_catalog" / "rankings"
DEFAULT_YEAR = 2024

BCSR_URL = "https://www.shanghairanking.cn/rankings/bcsr/{year}/{code}"
PUBLISHER = "上海软科教育信息咨询有限公司（软科中国最好学科排名）"

# 输出条目字段与官方榜单列的对应关系
_ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(cell: str) -> str:
    return _TAG_RE.sub("", cell).replace("&nbsp;", " ").strip()


def fetch_discipline_page(code: str, year: int = DEFAULT_YEAR) -> str:
    req = urllib.request.Request(
        BCSR_URL.format(year=year, code=code),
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


def load_mapping(
    national_path: Path,
) -> tuple[list[dict], dict[str, list[dict]], dict[str, str]]:
    """返回 (全部映射条目, 专业代码→映射条目列表, 专业代码→专业名)。"""
    mapping = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
    national = json.loads(national_path.read_text(encoding="utf-8"))
    cat_to_code: dict[str, list[dict]] = {}
    names: dict[str, str] = {}
    for m in national["majors"]:
        cat_to_code.setdefault(m["category"], []).append(m)
        names[m["code"]] = m["name"]

    major_links: dict[str, list[dict]] = {}
    for entry in mapping["mappings"]:
        if entry["bcsr_code"] is None:
            continue
        for major in cat_to_code.get(entry["undergrad_category"], []):
            major_links.setdefault(major["code"], []).append(entry)
    return mapping["mappings"], major_links, names


def build_record(
    major_code: str,
    major_name: str,
    discipline_code: str,
    entries: list[dict],
    year: int = DEFAULT_YEAR,
) -> dict:
    """构造一份 rankings 证据化记录（official_release）。"""
    return {
        "major_code": major_code,
        "major_name": major_name,
        "year": year,
        "ranking_system": "软科中国最好学科排名（BCSR）",
        "discipline_code": discipline_code,
        "rankings": entries,
        "provenance": {
            "evidence_level": "official_release",
            "publisher": PUBLISHER,
            "source_url": BCSR_URL.format(year=year, code=discipline_code),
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
    parser.add_argument(
        "--year",
        type=int,
        default=DEFAULT_YEAR,
        help=f"榜单年份（默认 {DEFAULT_YEAR}，写入 rankings/<year>/）",
    )
    parser.add_argument("--apply", action="store_true", help="写盘（默认 dry-run）")
    parser.add_argument(
        "--national",
        default=DEFAULT_NATIONAL,
        help=(
            "使用哪份 national 目录快照做专业映射（默认 latest.json，即当前真相源）。"
            "传 2024.json 可复现历史 692 口径。"
        ),
    )
    args = parser.parse_args(argv)
    if args.year < 2017:
        parser.error("--year 必须 >= 2017（软科 BCSR 首发年份）")
        return 2
    national_path = NATIONAL_DIR / args.national
    if not national_path.exists():
        parser.error(f"--national 指向的文件不存在: {national_path}")
        return 2
    output_dir = RANKINGS_ROOT / str(args.year)

    all_maps, major_links, names = load_mapping(national_path)
    if args.discipline:
        disciplines: list[str] = [args.discipline]
    elif args.all:
        disciplines = sorted({m["bcsr_code"] for m in all_maps if m["bcsr_code"]})
    else:
        parser.error("必须指定 --discipline <code> 或 --all")
        return 2

    print(
        f"[fetch_bcsr] year={args.year} national={args.national} "
        f"disciplines={len(disciplines)} majors={len(major_links)} output={output_dir}"
    )
    written = 0
    failed: list[str] = []
    for code in disciplines:
        try:
            html = fetch_discipline_page(code, args.year)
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
        output_dir.mkdir(parents=True, exist_ok=True)
        for major_code, links in major_links.items():
            if not any(m["bcsr_code"] == code for m in links):
                continue
            major_name = names.get(major_code, major_code)
            record = build_record(major_code, major_name, code, entries, args.year)
            out = output_dir / f"{major_code}.json"
            out.write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            written += 1

    if args.apply:
        print(f"[fetch_bcsr] written={written} failed={len(failed)}")
        if failed:
            print(f"[fetch_bcsr] FAILED disciplines: {failed}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

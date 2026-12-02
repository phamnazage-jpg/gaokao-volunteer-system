#!/usr/bin/env python3
"""从教育部官方 PDF 更新 national 专业目录快照与 latest.json。

数据流：
  教育部《普通高等学校本科专业目录》2024/2025/2026 PDF
    → pdftotext -layout 提取表格
    → 解析专业代码/名称/门类/专业类/学位/增设年度
    → 以最新年度为真相源重建 national/<year>.json 与 national/latest.json
    → 从旧 latest.json 按 code / original_code 继承 training/core_courses/employment

用法：
  python scripts/update_national_catalog.py                 # dry-run
  python scripts/update_national_catalog.py --apply         # 写盘
  python scripts/update_national_catalog.py --year 2026 --apply

约定：
- 历史年度快照（如 2024.json）保留不动，作为 rankings 覆盖测试基准；
- 新专业不编造 training/core_courses/employment，留空并在 notes 标注；
- 交叉学科门类迁入的专业保留 original_code 注记，便于回溯；
- year_added 优先取官方 PDF 的“增设年度”，否则按首次进入目录的年份推断。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "majors_catalog"
NATIONAL = CATALOG / "national"
LATEST = NATIONAL / "latest.json"

# 教育部官方目录 PDF（附件 2）
PDF_URLS = {
    2024: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202403/W020240319305498791768.pdf",
    2025: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/W020250422312780837078.pdf",
    2026: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s3882/202604/W020260427440749576927.pdf",
}
SOURCE_URL_2024 = PDF_URLS[2024]
SOURCE_URL_2026 = PDF_URLS[2026]

DEGREE_BY_DISCIPLINE = {
    "哲学": "哲学学士", "经济学": "经济学学士", "法学": "法学学士",
    "教育学": "教育学学士", "文学": "文学学士", "历史学": "历史学学士",
    "理学": "理学学士", "工学": "工学学士", "农学": "农学学士",
    "医学": "医学学士", "管理学": "管理学学士", "艺术学": "艺术学学士",
    "交叉学科": "工学学士",
}


def download_pdf(year: int, dest: Path) -> None:
    req = urllib.request.Request(
        PDF_URLS[year],
        headers={"User-Agent": "Mozilla/5.0 (compatible; gaokao-catalog-bot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())


def pdf_to_text(pdf: Path) -> str:
    out = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        check=True, capture_output=True, text=True,
    )
    return out.stdout


def parse_simple_catalog(text: str) -> list[dict]:
    """解析 2025/2026 版目录（按门类/专业类分组，无表格序号）。"""
    records: list[dict] = []
    discipline = ""
    category = ""
    pending: tuple[str, str, str, str] | None = None

    def flush() -> None:
        nonlocal pending
        if pending is None:
            return
        code, name, disc, cat = pending
        note = ""
        m = re.search(r"（注：(.+?)）\s*$", name)
        if m:
            note = m.group(1)
            name = name[:m.start()].strip()
        degree = DEGREE_BY_DISCIPLINE.get(disc, "")
        dm = re.search(r"授予([^或，。]+?学士)学位", note)
        if not dm:
            dm = re.search(r"可授([^或，。]+?学士)学位", note)
        if dm:
            degree = dm.group(1)
        old_code = ""
        om = re.search(r"原专业代码为(\d{6,7}[A-Z]{0,2})", note)
        if om:
            old_code = om.group(1)
        # 2026 版交叉学科门类不设专业类行，统一归入「交叉学科类」
        if disc == "交叉学科" and not cat:
            cat = "交叉学科类"
        records.append({
            "code": code, "name": name, "discipline": disc, "category": cat,
            "degree": degree, "note": note, "original_code": old_code,
        })
        pending = None

    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^\d{2}\s+学科门类：(\S+)", line)
        if m:
            flush()
            discipline, category = m.group(1), ""
            continue
        m = re.match(r"^(\d{4})\s+(\S+类)$", line)
        if m:
            flush()
            category = m.group(2)
            continue
        m = re.match(r"^(\d{6,7}[A-Z]{0,2})\s+(.+)$", line)
        if m:
            flush()
            code, name = m.group(1), m.group(2).strip()
            pending = (code, name, discipline, category)
            if "（注：" not in name or "）" in name.split("（注：", 1)[1]:
                flush()
            continue
        if pending is not None and line and not line.startswith("—"):
            code, name, disc, cat = pending
            pending = (code, name + line, disc, cat)
            if "）" in line:
                flush()
    flush()
    return records


def norm_code(code: str) -> str:
    """规范化专业代码：忽略 T/K 后缀，用于识别代码标注变更（如 101101 -> 101101K）。"""
    m = re.match(r"^(\d{6,7})", code)
    return m.group(1) if m else code


def parse_2024_table(text: str) -> tuple[set[str], dict[str, int]]:
    """解析 2024 版表格，返回 (全部专业代码, 代码->增设年度)。

    表格行的学位授予门类可能换行显示（如“经济学,管理学”拆成两行），
    因此只锚定行首序号 + 专业类 + 代码，年度从行尾提取。
    """
    codes: set[str] = set()
    years: dict[str, int] = {}
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"^(\d{1,3})\s+(\S+类)\s+(\d{6,7}[A-Z]{0,2})\s+", s)
        if not m:
            continue
        code = m.group(3)
        codes.add(code)
        ym = re.search(r"\s((?:19|20)\d{2})\s*$", s)
        if ym:
            years[code] = int(ym.group(1))
    return codes, years


def notes_for(code: str, raw: dict, added_year: int, is_new: bool = True) -> str | None:
    parts: list[str] = []
    if raw.get("original_code"):
        parts.append(f"原专业代码 {raw['original_code']}")
    if is_new and added_year in (2025, 2026):
        parts.append(f"{added_year}年新增专业")
    if "K" in code:
        parts.append("国家控制布点")
    if "T" in code:
        parts.append("特设专业")
    return "；".join(parts) if parts else None


def build_major(raw: dict, added_year: int, source_url: str, is_new: bool) -> dict:
    code = raw["code"]
    return {
        "code": code,
        "name": raw["name"],
        "discipline": raw["discipline"],
        "category": raw["category"],
        "degree": raw["degree"],
        "is_directional": "K" in code,
        "status": "active",
        "year_added": added_year,
        "year_removed": None,
        "notes": notes_for(code, raw, added_year, is_new),
        "source_url": source_url,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2026, help="目标年度（默认 2026）")
    parser.add_argument("--apply", action="store_true", help="写盘（默认 dry-run）")
    args = parser.parse_args(argv)
    target = args.year
    if target not in PDF_URLS:
        parser.error(f"不支持年度 {target}，可选：{sorted(PDF_URLS)}")

    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        texts: dict[int, str] = {}
        for year in (2024, 2025, target):
            if year in texts:
                continue
            pdf = tmpdir / f"{year}.pdf"
            download_pdf(year, pdf)
            texts[year] = pdf_to_text(pdf)
            print(f"[catalog] fetched {year} PDF: {len(texts[year])} chars")

        catalogs = {2025: parse_simple_catalog(texts[2025])}
        if target != 2025:
            catalogs[target] = parse_simple_catalog(texts[target])
        codes_2024, year_added_2024 = parse_2024_table(texts[2024])
        print(f"[catalog] {2024}={len(codes_2024)} {2025}={len(catalogs[2025])} "
              f"{target}={len(catalogs.get(target, []))} year_added_2024={len(year_added_2024)}")

    majors_raw = catalogs[target]
    codes = [m["code"] for m in majors_raw]
    dups = [c for c, n in Counter(codes).items() if n > 1]
    if dups:
        print(f"[ERROR] duplicate codes: {dups}", file=sys.stderr)
        return 1
    empty_names = [m["code"] for m in majors_raw if not m["name"]]
    if empty_names:
        print(f"[ERROR] empty names: {empty_names}", file=sys.stderr)
        return 1

    code_set_2025 = {m["code"] for m in catalogs[2025]}
    code_set_target = set(codes)
    norm_2024 = {norm_code(c) for c in codes_2024}
    norm_2025 = {norm_code(c) for c in code_set_2025}
    added_in_target = {c for c in code_set_target if norm_code(c) not in norm_2025}
    added_in_2025 = {c for c in code_set_2025 if norm_code(c) not in norm_2024}
    year_by_norm = {norm_code(c): y for c, y in year_added_2024.items()}
    year_added_map: dict[str, int] = {}
    for m in majors_raw:
        code = m["code"]
        orig = m["original_code"]
        ncode, norig = norm_code(code), norm_code(orig) if orig else ""
        # 优先级：官方增设年度 > 迁入原代码的增设年度 > 新增年份 > 基础专业默认 1998
        if ncode in year_by_norm:
            year_added_map[code] = year_by_norm[ncode]
        elif norig and norig in year_by_norm:
            year_added_map[code] = year_by_norm[norig]
        elif ncode in {norm_code(c) for c in added_in_2025} or (
            norig and norig in {norm_code(c) for c in added_in_2025}
        ):
            year_added_map[code] = 2025
        elif code in added_in_target:
            year_added_map[code] = target
        elif ncode in norm_2024 or (norig and norig in norm_2024):
            year_added_map[code] = 1998  # 2012 版基础专业，目录未标注增设年度
        else:
            year_added_map[code] = target
    print(f"[catalog] added_in_2025={len(added_in_2025)} added_in_{target}={len(added_in_target)}")

    # 继承旧 latest.json 的增强字段
    old_latest = json.loads(LATEST.read_text(encoding="utf-8")) if LATEST.exists() else {}
    old_majors = old_latest.get("majors", [])
    old_by_code = {m["code"]: m for m in old_majors}
    old_by_name = {m["name"]: m for m in old_majors if m.get("name")}
    enhanced = 0
    majors: list[dict] = []
    for raw in majors_raw:
        is_new = raw["code"] in added_in_target or (
            raw["original_code"] and raw["original_code"] in added_in_2025
        )
        major = build_major(raw, year_added_map[raw["code"]], SOURCE_URL_2026, is_new)
        source_old = old_by_code.get(raw["code"])
        if source_old is None and raw["original_code"]:
            source_old = old_by_code.get(raw["original_code"])
        if source_old is None:
            source_old = old_by_name.get(raw["name"])
        if source_old and source_old.get("training"):
            major["training"] = source_old["training"]
            major["core_courses"] = source_old.get("core_courses", [])
            major["employment"] = source_old.get("employment", [])
            enhanced += 1
        else:
            major["training"] = ""
            major["core_courses"] = []
            major["employment"] = []
        majors.append(major)

    doc = {
        "year": target,
        "version": f"{target}.1",
        "coverage_mode": "official_full",
        "source": f"教育部普通高等学校本科专业目录（{target}年）",
        "source_url": SOURCE_URL_2026,
        "last_verified_at": date.today().isoformat(),
        "majors": majors,
    }

    counts = Counter(m["year_added"] for m in majors)
    print(f"[catalog] built {len(majors)} majors, enhanced={enhanced}, "
          f"added_in_{target}={len(added_in_target)}, year_added={dict(sorted(counts.items()))}")
    print(f"[catalog] disciplines={Counter(m['discipline'] for m in majors)}")

    if not args.apply:
        print("[dry-run] no files written.")
        return 0

    snapshot = NATIONAL / f"{target}.json"
    snapshot.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    LATEST.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[apply] wrote {snapshot} and {LATEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

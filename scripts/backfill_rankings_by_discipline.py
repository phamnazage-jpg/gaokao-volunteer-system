#!/usr/bin/env python3
"""按学科口径补齐缺失的 rankings 文件（纯本地，无网络）。

背景（2026-12-14 实测）：
  `rankings/2026/` 只有 692 份文件，2026 目录有 883 专业，缺 191：
  - 67 个是 2025/2026 新增专业 → 官方榜单尚未发布，**不得补**；
  - 124 个是 2024 及更早的老专业 → 早该有数据，其中
      · 91 个所在专业类有软科 BCSR 学科映射（可本地补）
      · 33 个无映射（公安学类 20 + 公安技术类 10 + 交叉学科类 3，需校友会口径或确无榜单）

原理：
  软科 BCSR 按研究生一级学科排名，同一学科下的多个本科专业共用同一份榜单
  （mappings/undergrad_to_bcsr.json 多对一）。因此缺失专业可直接复用同
  discipline_code 的已有官方文件，只替换 major_code / major_name。

  这不是伪造数据：榜单内容与 provenance（publisher / source_url / evidence_level）
  全部来自原官方文件，语义与既有 692 份完全一致，note 亦保留"本科专业经映射表
  关联至软科一级学科口径（多对一）"的原话。

约束：
- 只补 discipline_code 在目标年份已有文件的专业，绝不凭空生成榜单；
- 只补 year_added <= 2024 的专业，2025/2026 新增一律拒绝；
- 不覆盖已存在的文件（幂等）；
- 补出的文件带 backfilled_from 字段，记录复用来源，可追溯。

用法：
  python scripts/backfill_rankings_by_discipline.py --year 2026           # dry-run
  python scripts/backfill_rankings_by_discipline.py --year 2026 --apply   # 写盘
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_ROOT = ROOT / "data" / "majors_catalog"
NATIONAL_DIR = CATALOG_ROOT / "national"
MAPPING_FILE = CATALOG_ROOT / "mappings" / "undergrad_to_bcsr.json"
RANKINGS_ROOT = CATALOG_ROOT / "rankings"

BACKFILL_NOTE_SUFFIX = (
    "本条为同学科口径补齐：榜单与 provenance 复用该学科既有官方文件，"
    "未新增或改动任何排名数据。"
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_catalog(national_file: str) -> dict[str, dict]:
    doc = _load(NATIONAL_DIR / national_file)
    return {m["code"]: m for m in doc["majors"]}


def load_category_to_bcsr() -> dict[str, tuple[str, str]]:
    """专业类 → (软科学科代码, 映射置信度)。"""
    doc = _load(MAPPING_FILE)
    return {
        r["undergrad_category"]: (r["bcsr_code"], r.get("confidence", "unknown"))
        for r in doc["mappings"]
        if r.get("bcsr_code")
    }


def build_discipline_template(year_dir: Path) -> dict[str, Path]:
    """discipline_code → 该学科第一份已有文件（作为模板）。"""
    templates: dict[str, Path] = {}
    for f in sorted(year_dir.glob("*.json")):
        if f.stem.endswith("_moe"):
            continue
        doc = _load(f)
        disc = doc.get("discipline_code")
        if disc and disc not in templates:
            templates[disc] = f
    return templates


def build_record(
    template: dict, major_code: str, major_name: str, confidence: str
) -> dict:
    record = {
        "major_code": major_code,
        "major_name": major_name,
        "year": template["year"],
        "ranking_system": template["ranking_system"],
        "discipline_code": template["discipline_code"],
        "rankings": template["rankings"],
        "provenance": dict(template["provenance"]),
        "backfilled_from": template["major_code"],
        "mapping_confidence": confidence,
    }
    prov = record["provenance"]
    base_note = str(prov.get("note") or "").rstrip("。；; ")
    suffix = BACKFILL_NOTE_SUFFIX
    if confidence != "exact":
        suffix += f"专业类→学科映射置信度为 {confidence}，口径对应需人工复核。"
    prov["note"] = f"{base_note}。{suffix}" if base_note else suffix
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument(
        "--national",
        default="latest.json",
        help="目录快照（默认 latest.json）；--year 2026 时建议显式传 2026.json",
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    year_dir = RANKINGS_ROOT / str(args.year)
    if not year_dir.is_dir():
        print(
            f"[backfill] {year_dir} 不存在，请先跑 fetch_bcsr_rankings.py",
            file=sys.stderr,
        )
        return 2

    catalog = load_catalog(args.national)
    cat_to_bcsr = load_category_to_bcsr()
    templates = build_discipline_template(year_dir)
    existing = {f.stem for f in year_dir.glob("*.json") if not f.stem.endswith("_moe")}

    plan: list[
        tuple[str, str, str, str, str]
    ] = []  # (code, name, bcsr, conf, template_code)
    skipped_new: list[str] = []
    skipped_no_map: list[str] = []
    skipped_no_template: list[str] = []

    for code, major in sorted(catalog.items()):
        if code in existing:
            continue
        if major.get("year_added") in (2025, 2026):
            skipped_new.append(code)
            continue
        mapping = cat_to_bcsr.get(major["category"])
        if not mapping:
            skipped_no_map.append(code)
            continue
        bcsr, confidence = mapping
        tmpl_path = templates.get(bcsr)
        if tmpl_path is None:
            skipped_no_template.append(code)
            continue
        plan.append((code, major["name"], bcsr, confidence, tmpl_path.stem))

    print(
        f"[backfill] year={args.year} national={args.national} "
        f"catalog={len(catalog)} existing={len(existing)} "
        f"to_backfill={len(plan)}"
    )
    print(
        f"[backfill] 跳过：2025/2026新增={len(skipped_new)} "
        f"无学科映射={len(skipped_no_map)} 无模板={len(skipped_no_template)}"
    )
    if skipped_no_map:
        cats = sorted({catalog[c]["category"] for c in skipped_no_map})
        print(f"[backfill] 无映射专业类：{cats}")

    written = 0
    partial_count = 0
    for code, name, bcsr, confidence, tmpl_code in plan:
        tmpl = _load(year_dir / f"{tmpl_code}.json")
        record = build_record(tmpl, code, name, confidence)
        if confidence != "exact":
            partial_count += 1
        if args.apply:
            (year_dir / f"{code}.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            written += 1
        print(
            f"  [{'ok' if args.apply else 'dry'}] {code} {name} "
            f"← 学科{bcsr}({confidence}) 模板{tmpl_code}"
        )

    if args.apply:
        print(f"[backfill] written={written} (其中 partial 置信度 {partial_count})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

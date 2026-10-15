#!/usr/bin/env python3
"""将 rankings 中「教育部第五轮学科评估」来源数据迁移为独立 _moe.json 文件（D3-P1）。

背景：
- 用户决策（2026-10-15）：第五轮 82 份数据保留并强警示，不计入 official_release；
- 软科 BCSR 官方榜单（可溯源）与第五轮数据是两套独立来源，
  同专业并存时主文件（<code>.json）放官方榜单，第五轮数据落
  <code>_moe.json 并带警示 note，避免互相覆盖丢失。

用法：
  python scripts/migrate_moe_rankings.py --dry-run   # 仅报告
  python scripts/migrate_moe_rankings.py --apply     # 执行迁移
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANKINGS_DIR = ROOT / "data" / "majors_catalog" / "rankings" / "2024"
MOE_MARKER = "第五轮"

MOE_NOTE = (
    "教育部第五轮学科评估结果未对外公开发布（官方仅向参评高校定向反馈），"
    "本数据为网络整理版本，仅供参考，不作为录取依据；"
    "官方可溯源榜单见同专业 <code>.json（软科中国最好学科排名）"
)


def migrate(dry_run: bool) -> int:
    if not RANKINGS_DIR.is_dir():
        print(f"[migrate_moe] {RANKINGS_DIR} 不存在")
        return 1

    moved = 0
    skipped = 0
    for f in sorted(RANKINGS_DIR.glob("*.json")):
        if f.stem.endswith("_moe"):
            skipped += 1
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"  [FAIL] {f.name}: invalid JSON")
            continue
        if MOE_MARKER not in str(d.get("source") or ""):
            continue
        moe_path = f.with_name(f.stem + "_moe.json")
        if moe_path.exists():
            skipped += 1
            continue
        prov = d.get("provenance") or {}
        prov.update(
            {
                "evidence_level": "seed_estimated",
                "note": MOE_NOTE,
                "declared_source": d.get("source"),
            }
        )
        prov.pop("source_url", None)
        prov.pop("publisher", None)
        d["provenance"] = prov
        if dry_run:
            print(f"  [plan] {f.name} -> {moe_path.name}")
        else:
            moe_path.write_text(
                json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            f.unlink()
            print(f"  [moved] {f.name} -> {moe_path.name}")
        moved += 1

    verb = "planned" if dry_run else "moved"
    print(f"[migrate_moe] {verb}={moved} skipped={skipped}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    return migrate(dry_run=not args.apply)


if __name__ == "__main__":
    sys.exit(main())

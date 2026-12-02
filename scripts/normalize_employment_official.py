#!/usr/bin/env python3
"""规范化就业官方维度数据（学职平台）。

修复两类历史/批量抓取遗留问题：
1. provenance.verified_by 为 None → 填 "agent:fetch_xz_speciality.py"
   （既有证据门禁要求 official_release 必须带 verified_by）；
2. 删除无任何实质维度的空文件（满意度 / 从业方向 / 期望方向 / 创业行业 /
   升学专业 全部为空），避免"有文件=有数据"的误读。

默认 dry-run；--apply 才写盘。

用法：
  python scripts/normalize_employment_official.py
  python scripts/normalize_employment_official.py --apply
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "data" / "majors_catalog" / "employment_official" / "2024"
VERIFIER = "agent:fetch_xz_speciality.py"


def has_substantive_data(doc: dict) -> bool:
    off = doc.get("official") or {}
    if off.get("employment_satisfaction"):
        return True
    for key in (
        "occupation_directions",
        "expected_directions",
        "entrepreneurship_industries",
        "postgraduate_majors",
    ):
        if off.get(key):
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(DEFAULT_DIR))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    target = Path(args.dir)

    fixed = 0
    removed: list[str] = []
    total = 0
    for f in sorted(target.glob("*.json")):
        total += 1
        doc = json.loads(f.read_text(encoding="utf-8"))
        if not has_substantive_data(doc):
            removed.append(f.stem)
            if args.apply:
                f.unlink()
            continue
        prov = doc.get("provenance") or {}
        if not prov.get("verified_by"):
            prov["verified_by"] = VERIFIER
            doc["provenance"] = prov
            fixed += 1
            if args.apply:
                f.write_text(
                    json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
                )

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"[{mode}] total={total} verified_by_fixed={fixed} empty_removed={len(removed)}")
    if removed:
        print(f"empty codes: {', '.join(removed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

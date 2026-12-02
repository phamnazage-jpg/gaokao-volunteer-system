#!/usr/bin/env python3
"""Majors 数据证据门禁（D3-P1 证据化）。

规则：
- 所有 rankings/employment/scores JSON 必须有 provenance 字段；
- provenance.evidence_level 必须是 official_release / official_derived / seed_estimated 之一；
- 声明 official_release 的必须有 publisher + source_url + verified_by；
- seed_estimated 必须有 note 说明。
输出各 evidence_level 分布，供 dev-verify 消费。

用法：
  python scripts/check_majors_evidence.py [catalog_root]
  catalog_root 缺省为 <repo>/data/majors_catalog；测试可用临时目录覆盖。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "data" / "majors_catalog"
LEVELS = {"official_release", "official_derived", "seed_estimated"}


def run_gate(base: Path, root: Path | None = None) -> int:
    """对给定 catalog root 执行门禁；返回 0=PASS / 1=FAIL。"""
    root = root or ROOT
    counts: dict[str, int] = {}
    failures: list[str] = []

    for kind in ("rankings", "employment", "employment_official", "scores"):
        base_dir = base / kind
        if not base_dir.is_dir():
            continue
        for f in sorted(base_dir.rglob("*.json")):
            rel = f.relative_to(root)
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                failures.append(f"{rel}: invalid JSON: {exc}")
                continue
            prov = d.get("provenance")
            if not isinstance(prov, dict):
                failures.append(f"{rel}: missing provenance")
                continue
            level = str(prov.get("evidence_level") or "")
            if level not in LEVELS:
                failures.append(f"{rel}: bad evidence_level={level!r}")
                continue
            counts[level] = counts.get(level, 0) + 1
            if level == "official_release":
                missing = [
                    k
                    for k in ("publisher", "source_url", "verified_by")
                    if not prov.get(k)
                ]
                if missing:
                    failures.append(f"{rel}: official_release missing {missing}")
            elif level == "seed_estimated":
                if not str(prov.get("note") or "").strip():
                    failures.append(f"{rel}: seed_estimated missing note")

    print("majors evidence distribution:")
    for level, n in sorted(counts.items()):
        print(f"  {level}: {n}")

    if failures:
        print(f"FAIL ({len(failures)} issues):")
        for msg in failures[:20]:
            print(f"  - {msg}")
        return 1
    print("majors evidence gate: PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    base = Path(argv[0]).resolve() if argv else DEFAULT_BASE
    return run_gate(base)


if __name__ == "__main__":
    sys.exit(main())

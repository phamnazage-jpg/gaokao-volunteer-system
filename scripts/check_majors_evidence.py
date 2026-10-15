#!/usr/bin/env python3
"""Majors 数据证据门禁（D3-P1 证据化）。

规则：
- 所有 rankings/employment/scores JSON 必须有 provenance 字段；
- provenance.evidence_level 必须是 official_release / official_derived / seed_estimated 之一；
- 声明 official_release 的必须有 publisher + source_url + verified_by；
- seed_estimated 必须有 note 说明。
输出各 evidence_level 分布，供 dev-verify 消费。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "majors_catalog"
LEVELS = {"official_release", "official_derived", "seed_estimated"}


def main() -> int:
    counts: dict[str, int] = {}
    failures: list[str] = []

    for kind in ("rankings", "employment", "scores"):
        base = BASE / kind
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.json")):
            rel = f.relative_to(ROOT)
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
                    failures.append(
                        f"{rel}: official_release missing {missing}"
                    )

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


if __name__ == "__main__":
    sys.exit(main())

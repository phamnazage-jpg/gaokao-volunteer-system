#!/usr/bin/env python3
"""P2-1 · employment 估算警示标注（D3 证据化计划路径 C）。

背景（docs/plans/2026-10-15-majors-evidence-upgrade-plan.md §2 P2）：
麦可思数据在付费蓝皮书，无公开结构化接口，短期无法升 official_release。用户选定
路径 C：保持 seed_estimated，但前台**强标识**"估算数据"，note 写明数据性质，
避免被误读为官方发布。

铁律：不得改 evidence_level 凑绿；只强化 note，数据本体不动。

用法：
    python scripts/mark_employment_estimated.py            # dry-run
    python scripts/mark_employment_estimated.py --apply    # 写盘
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EMPLOYMENT = PROJECT_ROOT / "data" / "majors_catalog" / "employment" / "2024"

ESTIMATE_NOTE = (
    "估算数据：基于公开报道与行业信息整理，非官方发布；仅供参考，"
    "不作为录取或就业决策依据。"
)


def mark_file(path: Path, apply: bool) -> bool:
    """返回该文件 note 是否被更新。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    prov = data.get("provenance") or {}
    if prov.get("evidence_level") != "seed_estimated":
        # 非估算数据不得触碰（铁律：不改标签）
        return False
    if prov.get("note") == ESTIMATE_NOTE:
        return False
    prov["note"] = ESTIMATE_NOTE
    data["provenance"] = prov
    if apply:
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="写盘（默认 dry-run）")
    args = parser.parse_args(argv)

    files = sorted(EMPLOYMENT.glob("*.json"))
    if not files:
        print(f"[error] 未找到 employment 文件：{EMPLOYMENT}", file=sys.stderr)
        return 1

    changed = 0
    skipped = 0
    for f in files:
        if mark_file(f, args.apply):
            changed += 1
        else:
            skipped += 1

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"[{mode}] employment 文件={len(files)} 更新={changed} 跳过={skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

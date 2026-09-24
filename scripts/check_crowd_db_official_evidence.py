#!/usr/bin/env python3
"""crowd_db 官方核验证据一致性门禁（D0）。

规则：
- 省份 JSON 顶层 `source_type == official_release` 时，必须有完整的 `official_evidence`。
- 任何提供了 `official_evidence` 的省份，其结构必须完整（见 risk_report 定义）。
- 输出 `verification_level` 分布（official / cross_checked / manual / unknown）。

注：`cross_checked` 可由既有治理字段（score_distribution 官方 release、
trusted_sources 中的 province_official）推导，不强制要求结构化证据；
但一旦声明 `official_release`，就必须有可核验证据，防止"静默升级"。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.crowd_db.risk_report import (  # noqa: E402
    _compute_verification_level,
    evidence_covers_recommendations,
    official_evidence_problems,
)

DEFAULT_ROOT = REPO_ROOT / "data" / "crowd_db"


def _province_files(root: Path) -> list[Path]:
    return sorted(p for p in root.glob("*.json") if not p.name.startswith("special"))


def check(root: Path) -> tuple[dict[str, int], list[str]]:
    counts: dict[str, int] = {}
    problems: list[str] = []
    for path in _province_files(root):
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        level, _ = _compute_verification_level(data)
        counts[level] = counts.get(level, 0) + 1

        evidence = data.get("official_evidence")
        claims_official = str(data.get("source_type") or "").strip() == "official_release"
        if claims_official and not isinstance(evidence, dict):
            problems.append(
                f"{path.name}: source_type=official_release 但缺少 official_evidence"
            )
        elif claims_official and not evidence_covers_recommendations(evidence):
            problems.append(
                f"{path.name}: source_type=official_release 但证据未覆盖推荐项"
                "（推荐项无法官方化，不能标 official）"
            )
        if evidence is not None:
            evidence_issues = official_evidence_problems(evidence)
            if evidence_issues:
                problems.append(
                    f"{path.name}: official_evidence 不完整 -> {'; '.join(evidence_issues)}"
                )
    return counts, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="crowd_db official evidence gate")
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    counts, problems = check(Path(args.root))
    if args.json:
        print(
            json.dumps(
                {"verification_counts": counts, "problems": problems},
                ensure_ascii=False,
            )
        )
    else:
        print(f"verification_counts: {counts}")
        for problem in problems:
            print(f"  FAIL: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

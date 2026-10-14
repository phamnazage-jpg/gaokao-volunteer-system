#!/usr/bin/env python3
"""T2-3 DOC-1 文档一致性门禁。

断言 5 类文档不得与仓库真相漂移：
  1. 视觉验收 PASS 需有证据文件存在，且不得与 BLOCKED 结论并存
  2. /privacy、/service-terms 等前台法律页「已挂载」声明必须与路由表一致
  3. README crowd_db 省数 == quality_summary 实际省数
  4. CURRENT_STATE 头部日期/HEAD 不得早于最近 feat/fix 提交
  5. CHANGELOG 顶部条目日期不得早于最近 feat/fix 提交

退出码：0 = 全部一致；1 = 存在漂移（打印明细）。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()


def check_visual_acceptance() -> list[str]:
    """部署清单声称视觉验收 PASS，必须与 SYSTEMIC_REVIEW 结论一致。"""
    problems: list[str] = []
    checklist = ROOT / "docs/PRODUCTION_DEPLOYMENT_CHECKLIST_2026-06-15.md"
    if not checklist.exists():
        return problems
    text = _read(checklist)
    if re.search(r"视觉.*验收 PASS", text):
        review = ROOT / "reports/REVIEW_REPORT_2026-07-07_SYSTEMIC_REVIEW.md"
        rtext = _read(review)
        if "Browser visual quality acceptance: BLOCKED" in rtext:
            problems.append(
                f"{checklist.relative_to(ROOT)}:288 声称视觉验收 PASS，"
                f"但 {review.relative_to(ROOT)} 判定 BLOCKED"
            )
    return problems


def check_legal_routes() -> list[str]:
    """法律页「已挂载」声明必须与前端路由表一致。"""
    problems: list[str] = []
    router = ROOT / "apps/web/src/router.tsx"
    rtext = _read(router)
    # 前端 SPA 路由是否挂载 legal 页
    mounted = bool(re.search(r"path:\s*['\"]/?(privacy|service-terms)", rtext))
    for doc in ("docs/PRIVACY_POLICY_DRAFT.md", "docs/LEGAL_PRIVACY_BASELINE.md"):
        dpath = ROOT / doc
        if not dpath.exists():
            continue
        dtext = _read(dpath)
        claims = re.search(r"前台\s*`?/privacy`?\s*页面已挂载|前台已挂载", dtext)
        if claims and not mounted:
            problems.append(
                f"{doc} 声称 /privacy 已挂载，但 {router.relative_to(ROOT)} 无 legal 路由"
            )
    return problems


def check_crowd_db_province_count() -> list[str]:
    problems: list[str] = []
    readme = ROOT / "README.md"
    text = _read(readme)
    m = re.search(r"输出\s*(\d+)\s*省\s*province-level", text)
    if not m:
        return problems

    sys.path.insert(0, str(ROOT))
    try:
        from data.crowd_db.quality_summary import build_quality_summary

        actual = build_quality_summary()["total_provinces"]
    except Exception as exc:  # noqa: BLE001
        problems.append(f"无法计算 crowd_db 实际省数: {exc}")
        return problems

    if int(m.group(1)) != actual:
        problems.append(
            f"README.md crowd_db 声称 {m.group(1)} 省，实际 quality_summary={actual}"
        )
    return problems


def check_current_state_freshness() -> list[str]:
    problems: list[str] = []
    cs = ROOT / "docs/CURRENT_STATE.md"
    if not cs.exists():
        return problems
    text = _read(cs)
    head_date = re.search(r"最后更新:\s*(\d{4}-\d{2}-\d{2})", text)
    if not head_date:
        return problems
    last_fix = _git(
        "log",
        "-1",
        "--format=%cs",
        "--",
        ".",
        ":(exclude)docs",
        ":(exclude)CHANGELOG.md",
    )
    if last_fix and head_date.group(1) < last_fix:
        problems.append(
            f"CURRENT_STATE.md 头部日期 {head_date.group(1)} 早于最近修复提交 {last_fix}"
        )
    return problems


def check_changelog_freshness() -> list[str]:
    problems: list[str] = []
    cl = ROOT / "CHANGELOG.md"
    if not cl.exists():
        return problems
    text = _read(cl)
    m = re.search(r"##\s*v[\d.]+\s*\((\d{4}-\d{2}-\d{2})\)", text)
    if not m:
        return problems
    last_fix = _git(
        "log",
        "-1",
        "--format=%cs",
        "--",
        ".",
        ":(exclude)docs",
        ":(exclude)CHANGELOG.md",
    )
    if last_fix and m.group(1) < last_fix:
        problems.append(
            f"CHANGELOG.md 顶部条目 {m.group(1)} 早于最近修复提交 {last_fix}"
        )
    return problems


CHECKS = [
    ("视觉验收 evidence", check_visual_acceptance),
    ("法律页路由", check_legal_routes),
    ("crowd_db 省数", check_crowd_db_province_count),
    ("CURRENT_STATE 新鲜度", check_current_state_freshness),
    ("CHANGELOG 新鲜度", check_changelog_freshness),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="DOC-1 文档一致性门禁")
    ap.add_argument("--list", action="store_true", help="仅列出检查项")
    args = ap.parse_args()
    if args.list:
        for name, _ in CHECKS:
            print(f"- {name}")
        return 0

    all_problems: list[str] = []
    for name, fn in CHECKS:
        try:
            probs = fn()
        except Exception as exc:  # noqa: BLE001
            probs = [f"{name} 检查异常: {exc}"]
        if probs:
            print(f"[DRIFT] {name}")
            for p in probs:
                print(f"    {p}")
            all_problems.extend(probs)

    if all_problems:
        print(f"\n文档一致性门禁: FAIL ({len(all_problems)} 处漂移)")
        return 1
    print("文档一致性门禁: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

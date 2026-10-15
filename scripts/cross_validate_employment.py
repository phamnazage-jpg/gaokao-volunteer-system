#!/usr/bin/env python3
"""P2-2 · employment 估算数据多源交叉验证（D3 证据化计划 §2 P2）。

用**公开官方锚点**（麦可思《2025 中国本科生就业报告》2024 届口径）对照主链
seed_estimated 数据，量化估算偏差，判定"估算数据"是否可被当作近似可信值使用。

证据级别说明：锚点为公开报道转述的官方数字，非官方结构化接口；本脚本只做
"合理性对照"，不改变 employment 的 evidence_level（路径 C：保持估算+强警示）。

用法：
    python scripts/cross_validate_employment.py            # 打印报告
    python scripts/cross_validate_employment.py --json     # 输出机器可读
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import cast

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EMPLOYMENT = PROJECT_ROOT / "data" / "majors_catalog" / "employment" / "2024"

# 公开官方锚点（2024 届口径，来源见 source）。key 为主链专业代码。
OFFICIAL_ANCHORS: dict[str, dict[str, object]] = {
    "080901": {
        "label": "计算机科学与技术（计算机类）",
        "employment_rate": 0.824,
        "source": "麦可思《2025中国本科生就业报告》2024届计算机类去向落实率82.4%",
    },
}

# 全国/学科基线（用于整体偏差方向判断）
NATIONAL_BASELINE = {
    "employment_rate": 0.867,  # 2024届全国本科去向落实率
    "engineering_salary": 6841,  # 2024届工学起薪
    "overall_salary": 6199,  # 2024届全国本科平均月收入
}

OUTLIER_TOLERANCE_PP = 5.0  # 就业率偏差 >5 个百分点判定为离群


def _load(code: str) -> dict[str, object] | None:
    p = EMPLOYMENT / f"{code}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def run() -> dict[str, object]:
    anchors_out: list[dict[str, object]] = []
    outliers: list[str] = []

    for code, anchor in OFFICIAL_ANCHORS.items():
        data = _load(code)
        if data is None:
            anchors_out.append(
                {"code": code, "label": anchor["label"], "present": False}
            )
            continue
        metrics = data.get("metrics") or {}
        raw_est = metrics.get("employment_rate") if isinstance(metrics, dict) else None
        est = float(raw_est) if raw_est is not None else None
        off = cast(float, anchor["employment_rate"])
        off_f = float(off)
        delta_pp = (
            round((est - off_f) * 100, 1)
            if est is not None and off_f is not None
            else None
        )
        anchors_out.append(
            {
                "code": code,
                "label": anchor["label"],
                "present": True,
                "estimated_rate": est,
                "official_rate": off,
                "delta_pp": delta_pp,
                "source": anchor["source"],
            }
        )
        if delta_pp is not None and abs(delta_pp) > OUTLIER_TOLERANCE_PP:
            outliers.append(f"{anchor['label']} 估算偏乐观 {delta_pp:+.1f}pp")

    files = sorted(EMPLOYMENT.glob("*.json"))
    ers: list[float] = []
    sals: list[int] = []
    for f in files:
        m = json.loads(f.read_text(encoding="utf-8")).get("metrics", {})
        if m.get("employment_rate") is not None:
            ers.append(m["employment_rate"])
        if m.get("avg_salary") is not None:
            sals.append(m["avg_salary"])

    aggregate: dict[str, object] = {"files": len(files)}
    if ers:
        mean_er = statistics.mean(ers)
        aggregate.update(
            {
                "mean_employment_rate": round(mean_er, 3),
                "national_rate": NATIONAL_BASELINE["employment_rate"],
                "rate_bias_pp": round(
                    (mean_er - NATIONAL_BASELINE["employment_rate"]) * 100, 1
                ),
                "mean_salary": round(statistics.mean(sals)) if sals else None,
                "engineering_salary": NATIONAL_BASELINE["engineering_salary"],
                "salary_bias": (
                    round(
                        statistics.mean(sals) - NATIONAL_BASELINE["engineering_salary"]
                    )
                    if sals
                    else None
                ),
            }
        )

    return {
        "anchors": anchors_out,
        "aggregate": aggregate,
        "outliers": outliers,
        "verdict": (
            "估算数据整体偏乐观，不得作为精确值展示；已按路径 C 以 seed_estimated+警示标注，"
            "前台必须显式区分于 official 数据。"
        ),
    }


def print_human(report: dict[str, object]) -> None:
    from typing import cast

    print("=== employment 多源交叉验证（P2-2）===\n")
    print("[逐专业对照]")
    anchors = cast(list[dict[str, object]], report["anchors"])
    for a in anchors:
        if not a.get("present"):
            print(f"  {a['label']}（{a['code']}）: 主链缺失")
            continue
        print(
            f"  {a['label']}（{a['code']}）: 估算={a['estimated_rate']:.3f} "
            f"官方={a['official_rate']:.3f} 偏差={a['delta_pp']:+.1f}pp"
        )
        print(f"      来源: {a['source']}")
    agg = cast(dict[str, object], report["aggregate"])
    print("\n[整体偏差]")
    print(f"  文件数={agg.get('files')}")
    print(
        f"  就业率均值={agg.get('mean_employment_rate')} vs 全国={agg.get('national_rate')} "
        f"→ 偏差 {agg.get('rate_bias_pp'):+}pp"
    )
    print(
        f"  起薪均值={agg.get('mean_salary')} vs 工学={agg.get('engineering_salary')} "
        f"→ 偏差 {agg.get('salary_bias'):+}"
    )
    print(f"\n[结论] {report['verdict']}")
    outliers = cast(list[str], report["outliers"])
    if outliers:
        print("\n[离群]")
        for o in outliers:
            print(f"  - {o}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)
    if not EMPLOYMENT.is_dir():
        print(f"[error] 目录不存在: {EMPLOYMENT}", file=sys.stderr)
        return 1
    report = run()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

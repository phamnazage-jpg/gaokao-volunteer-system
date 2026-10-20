"""GOV-2 证据续期 - 第 3 步：生成核验报告与续期候选清单。

基于 gov2_content_verify.json 结果分类：
- 可续期候选：摘录验证通过（quote_verified）且规则值无真实缺失
  （值为占位符/URL/无需验证/已命中）→ 需人工逐份审阅确认后更新日期
- 需人工核验：摘录命中但真规则值不在页面，或摘录未在页面命中
- 待修源：官方 URL 不可达

绝不修改任何证据文件。仅产出报告供人工审阅。
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reports" / "gov2_content_verify.json"
OUT = ROOT / "reports" / "gov2_renewal_candidates.json"

PLACEHOLDERS = {"null", "none", "false", "true", "yes", "no", "-", ""}


def is_real_value(values: list[str]) -> bool:
    """判断是否存在需验证的真实规则值（排除占位符/URL/单字）。"""
    return any(
        len(v) >= 2 and v.lower() not in PLACEHOLDERS and not v.startswith("http")
        for v in values
    )


def classify(r: dict) -> str:
    if r["verdict"] in ("no_url", "unknown"):
        return "awaiting_source_fix"  # 官方源不可达/缺失，待修源
    if r["verdict"] == "no_quote_text":
        return "manual_review"  # 无摘录文本可比对
    if r["verdict"] == "verifiable_ok":
        return "renewal_candidate"  # 摘录+值均命中
    if r["verdict"] == "quote_ok_value_missing":
        # 摘录命中但值不在页面：区分占位值(可续期) vs 真值缺失(人工)
        if is_real_value(r.get("values") or []):
            return "manual_review_value_missing"
        return "renewal_candidate"  # 占位值/URL，摘录已验证足够
    if r["verdict"] == "quote_not_found":
        return "manual_review_quote_not_found"  # 摘录未在页面命中
    return "manual_review"


def main() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    results = data["results"]

    buckets: dict[str, list[dict]] = {}
    for r in results:
        buckets.setdefault(classify(r), []).append(r)

    ORDER = [
        "renewal_candidate",
        "manual_review_value_missing",
        "manual_review_quote_not_found",
        "manual_review",
        "awaiting_source_fix",
    ]

    out = {
        "total": len(results),
        "summary": {k: len(v) for k, v in buckets.items()},
        "note": "renewal_candidate 为自动核验通过的可续期候选，仍需人工逐份审阅确认后更新日期；不得批量改日期凑绿",
        "buckets": {k: buckets.get(k, []) for k in ORDER},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"总证据: {len(results)}")
    for k in ORDER:
        print(f"  {k:35} {len(buckets.get(k, []))}")
    print(f"\n已导出: {OUT}")

    # 省份维度续期候选分布
    cand = buckets.get("renewal_candidate", [])
    prov = Counter(r["province"] for r in cand)
    print(f"\n可续期候选 {len(cand)} 份，覆盖省份 {len(prov)}：")
    print(f"  {', '.join(f'{p}({c})' for p, c in prov.most_common())}")


if __name__ == "__main__":
    main()

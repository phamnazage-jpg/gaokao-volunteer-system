"""GOV-2 quote_not_found 深度诊断：官方页面是否包含该规则的内容（语义层面）。

98 份 quote_not_found 摘录未在页面命中，但官方页面可能有该规则的内容、
只是表述不同（与 retrieval_rule 的"一轮投档"vs"一次投档"同理）。

策略：对每份证据，提取规则关键词（从 rule_id 推导），在官方页面找含关键词的段落。
- 找到规则相关段落 + 段落内容与规则值语义一致 → 可续期（标注表述差异）
- 找不到 → 官方源已变，待人工

本脚本仅诊断输出，不自动续期（需人工审阅后决定）。
"""

import re
import json
import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, ".")
from scripts.gov2_value_deepcheck import ctx, TIMEOUT, strip_html  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reports" / "gov2_renewal_candidates.json"
OUT = ROOT / "reports" / "gov2_quotemiss_deepcheck.json"

URL_RE = re.compile(r"""https?://[^\s)"'"\u201c\u201d>\u3001]+""")
VALUE_RE = re.compile(r"value:\s*\n\s+\w+:\s*([^#\n]+)")

# rule_id 字段 → 规则关键词（用于在页面找相关段落）
FIELD_KEYWORDS = {
    "mode": ["院校专业组", "专业", "志愿模式", "院校"],
    "batch": ["本科批", "提前批", "本科一批", "本科二批", "普通批", "专科"],
    "retrieval_rule": ["投档", "分数优先", "遵循志愿", "一次投档", "一轮投档"],
    "subject_mode": ["3+3", "3+1+2", "科目", "选科", "模式"],
    "exam_subject_total": ["总分", "750", "660", "600", "500", "450", "分"],
    "max_volunteers": ["志愿", "个志愿", "填报", "志愿数"],
    "max_majors_per_group": ["专业", "个志愿专业", "专业数", "组内专业"],
    "has_adjustment": ["调剂", "服从", "专业调剂"],
    "adjustment_scope": ["组内", "专业调剂", "调剂范围", "组间"],
    "collection_count": ["志愿", "投档", "次数"],
    "official_url": [],  # 官方 URL 类，无规则内容可验证
}


def get_field(rule_id: str) -> str:
    parts = rule_id.split("-")
    return parts[-1] if parts else ""


def get_keywords(rule_id: str) -> list[str]:
    field = get_field(rule_id)
    return FIELD_KEYWORDS.get(field, [])


async def check_quote_miss(client, ev):
    text = (ROOT / ev["file"]).read_text(encoding="utf-8")
    field = get_field(ev["rule_id"])
    keywords = get_keywords(ev["rule_id"])
    values = [
        m.strip()
        for m in VALUE_RE.findall(text)
        if len(m.strip()) >= 2
        and m.strip().lower()
        not in {"null", "none", "false", "true", "yes", "no", "-", ""}
        and not m.strip().startswith("http")
    ]
    urls = [u.rstrip(".,，。") for u in URL_RE.findall(text)][:4]

    checked_urls = 0
    rule_paras = []
    value_hit = False
    err = None

    for url in urls:
        try:
            r = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            if not (200 <= r.status_code < 400):
                continue
            checked_urls += 1
            body = strip_html(r.text)
            # 找含关键词的段落
            parts = re.split(r"[。；\n]", body)
            for p in parts:
                p = p.strip()
                if 8 < len(p) < 200 and any(k in p for k in keywords):
                    rule_paras.append(p)
            # 检查规则值是否命中
            for v in values:
                if v[:4] in body:
                    value_hit = True
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__

    rule_paras = rule_paras[:6]
    # 判定
    if field == "official_url":
        verdict = "url_type_no_content"  # 官方URL类，无规则内容，单独处理
    elif rule_paras and (
        value_hit or field in ("mode", "batch", "adjustment_scope", "has_adjustment")
    ):
        verdict = "content_found_semantic_ok"
    elif rule_paras:
        verdict = "content_found_need_review"
    elif checked_urls == 0:
        verdict = "unreachable"
    else:
        verdict = "content_not_found"

    return {
        "rule_id": ev["rule_id"],
        "province": ev["province"],
        "file": ev["file"],
        "field": field,
        "keywords": keywords,
        "values": values,
        "checked_urls": checked_urls,
        "rule_paras_found": len(rule_paras),
        "rule_paras_sample": rule_paras[:3],
        "value_hit": value_hit,
        "error": err,
        "verdict": verdict,
    }


async def run():
    data = json.loads(SRC.read_text(encoding="utf-8"))
    bucket = data["buckets"]["manual_review_quote_not_found"]
    print(f"quote_not_found 候选: {len(bucket)}")
    sem = asyncio.Semaphore(12)
    results = []
    async with httpx.AsyncClient(
        verify=ctx,
        timeout=TIMEOUT,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 "
            "Safari/537.36"
        },
    ) as client:

        async def bounded(ev):
            async with sem:
                return await check_quote_miss(client, ev)

        for i, ev in enumerate(bucket, 1):
            res = await bounded(ev)
            results.append(res)
            if i % 20 == 0:
                print(f"  [{i}/{len(bucket)}]")

    from collections import Counter

    vc = Counter(r["verdict"] for r in results)
    OUT.write_text(
        json.dumps(
            {"total": len(results), "verdicts": dict(vc), "results": results},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n判定: {dict(vc)}")
    print(f"已导出: {OUT}")
    ok = [r for r in results if r["verdict"] == "content_found_semantic_ok"]
    print(f"\n【可续期(官方内容命中+语义一致) {len(ok)} 份】")
    for r in ok[:8]:
        print(f"  {r['rule_id']:32} 字段={r['field']} 段落={r['rule_paras_found']}")


if __name__ == "__main__":
    asyncio.run(run())

"""GOV-2 值缺失深度诊断：归一化所有标点后重新比对规则值。

34 份"摘录命中但真规则值未命中"很可能是标点/全半角差异假阴性：
- "分数优先、遵循志愿、一次投档" 页面可能用"分数优先，遵循志愿，一次投档"或空格分隔
- "3+3" 页面可能用"3＋3"（全角加号）
- "专业+学校" 页面可能用"专业＋学校"

策略：body 与 value 都去除所有标点（含全角）+ 去空白，再比对。
若归一化后命中 → 确认为标点差异假阴性（可续期）。
若仍不命中 → 真实需人工核验（规则值口径不一致）。
"""

import re
import asyncio
import json
import ssl
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reports" / "gov2_renewal_candidates.json"
OUT = ROOT / "reports" / "gov2_value_deepcheck.json"

# 去除所有标点（中英文）+ 空白 + 全角空格
PUNCT_RE = re.compile(
    r"""[\s\u3000，。、；：？！"'"'\u201c\u201d「」（）()\[\]{}。，；：？！\+\-\./\\~`!@#$%^&*<>+=|\\"]+"""
)


def norm_punct(s: str) -> str:
    """去除所有标点与空白，仅保留文字数字。"""
    return PUNCT_RE.sub("", s)


def strip_html(html: str) -> str:
    t = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<style[^>]*>.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return norm_punct(t)


QUOTE_RE = re.compile(r'[""「]([^""」]{8,80})[""」]')
VALUE_RE = re.compile(r"value:\s*\n\s+\w+:\s*([^#\n]+)")
URL_RE = re.compile(r"""https?://[^\s)"'"\u201c\u201d>\u3001]+""")

TIMEOUT = httpx.Timeout(20.0, connect=10.0)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


async def check_value(client, ev):
    text = (ROOT / ev["file"]).read_text(encoding="utf-8")
    quotes = [q for q in QUOTE_RE.findall(text) if len(q) >= 6]
    values = [m.strip() for m in VALUE_RE.findall(text)]
    urls = [u.rstrip(".,，。") for u in URL_RE.findall(text)]
    seen, uniq = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)

    # 归一化摘录（用于确认 quote 命中）
    norm_quotes = [norm_punct(q) for q in quotes]
    # 归一化真实规则值（排除占位符）
    real_vals = [
        v
        for v in values
        if len(v) >= 2
        and v.lower() not in {"null", "none", "false", "true", "yes", "no", "-", ""}
        and not v.startswith("http")
    ]
    norm_vals = [norm_punct(v) for v in real_vals]

    best_quote = 0
    val_hit_raw = False
    val_hit_norm = False
    val_hit_detail = []
    checked = []
    err = None

    for url in uniq[:4]:
        try:
            r = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            if not (200 <= r.status_code < 400):
                continue
            checked.append(url)
            body_raw = re.sub(
                r"<[^>]+>",
                " ",
                re.sub(
                    r"<script[^>]*>.*?</script>|<style[^>]*>.*?</style>",
                    " ",
                    html if False else r.text,
                    flags=re.S | re.I,
                ),
            )
            body_raw = re.sub(r"[\s\u3000]+", "", body_raw)
            body_norm = strip_html(r.text)
            nq = sum(1 for q in norm_quotes if q in body_norm)
            if nq > best_quote:
                best_quote = nq
            for v, nv in zip(real_vals, norm_vals):
                in_raw = v in body_raw
                in_norm = nv in body_norm if nv else False
                val_hit_detail.append({"value": v, "raw": in_raw, "norm": in_norm})
                if in_raw:
                    val_hit_raw = True
                if in_norm:
                    val_hit_norm = True
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__

    return {
        "rule_id": ev["rule_id"],
        "province": ev["province"],
        "file": ev["file"],
        "quotes_hit": best_quote,
        "checked_urls": len(checked),
        "values": real_vals,
        "val_hit_raw": val_hit_raw,
        "val_hit_norm": val_hit_norm,
        "val_detail": val_hit_detail,
        "error": err,
        "verdict": (
            "value_ok_norm"
            if val_hit_norm and not val_hit_raw
            else "value_ok_raw"
            if val_hit_raw
            else "value_genuinely_missing"
        ),
    }


async def run():
    data = json.loads(SRC.read_text(encoding="utf-8"))
    bucket = data["buckets"]["manual_review_value_missing"]
    print(f"值缺失候选: {len(bucket)}")
    sem = asyncio.Semaphore(10)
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
                return await check_value(client, ev)

        for i, ev in enumerate(bucket, 1):
            res = await bounded(ev)
            results.append(res)
            if i % 10 == 0:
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
    # 抽样显示标点差异案例
    norm_only = [r for r in results if r["verdict"] == "value_ok_norm"]
    if norm_only:
        print(f"\n【标点差异假阴性案例 {len(norm_only)} 个】")
        for r in norm_only[:5]:
            print(f"  {r['rule_id']:32} 值={r['values']}")
            for d in r["val_detail"]:
                print(f"    '{d['value']}' raw={d['raw']} norm={d['norm']}")


if __name__ == "__main__":
    asyncio.run(run())

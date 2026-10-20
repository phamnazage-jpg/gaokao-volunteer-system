"""GOV-2 证据续期 - 第 2 步：官方内容真实验证。

对每条证据文件：
1. 读取官方 URL + 官方原文摘录（引号内的中文句子）+ 机读规则值
2. 抓取官方页面 HTML，去标签后归一化
3. 判定：官方原文摘录是否仍在页面（摘录验证）；规则值关键词是否出现
4. 输出验证结果，供人工审阅后决定是否续期（不自动改日期）

绝不修改任何证据文件。仅产出 reports/gov2_content_verify.json。
"""

from __future__ import annotations

import asyncio
import json
import re
import ssl
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "rules" / "_evidence"
OUT = ROOT / "reports" / "gov2_content_verify.json"

# 引号内官方原文摘录：中文双引号 "..." 或 「...」
QUOTE_RE = re.compile(r'[""「]([^""」]{8,80})[""」]')
# 机读规则值：value: \n  <field>: <值>  → 提取所有标量字段值（覆盖 exam_subject_total/batch/mode 等）
VALUE_RE = re.compile(r"value:\s*\n\s+\w+:\s*([^#\n]+)")
# 复核日期
REVIEW_RE = re.compile(r"下次复核时间\s*[:：]\s*(\S+)")
URL_RE = re.compile(r"""https?://[^\s)"'"\u201c\u201d>\u3001]+""")

TIMEOUT = httpx.Timeout(20.0, connect=10.0)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def strip_html(html: str) -> str:
    """去标签 + 归一化空白，保留中文正文。"""
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return norm_text(text)


def norm_text(s: str) -> str:
    """归一化空白（含全角空格），用于摘录与正文统一比对。"""
    return re.sub(r"[\s\u3000]+", "", s)


def parse_evidence(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    urls = [u.rstrip(".,，。") for u in URL_RE.findall(text)]
    seen, uniq = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    quotes = QUOTE_RE.findall(text)
    values = [m.group(1).strip() for m in VALUE_RE.finditer(text)]
    review = REVIEW_RE.search(text)
    return {
        "file": str(path.relative_to(ROOT)),
        "rule_id": path.stem,
        "province": path.parent.name,
        "urls": uniq,
        "quotes": quotes[:3],
        "values": values[:5],
        "review_date": review.group(1) if review else None,
    }


async def fetch_verify(client: httpx.AsyncClient, ev: dict) -> dict:
    """遍历可达官方页面，验证摘录与规则值是否仍在。"""
    result: dict[str, object] = {
        "rule_id": ev["rule_id"],
        "province": ev["province"],
        "file": ev["file"],
        "review_date": ev["review_date"],
        "values": ev["values"],
        "quotes_count": len(ev["quotes"]),
        "checked_urls": [],
        "reachable": False,
        "quote_verified": False,
        "value_verified": False,
        "n_ok_quotes": 0,
        "n_ok_values": 0,
        "error": None,
        "verdict": "unknown",
    }
    if not ev["urls"]:
        result["verdict"] = "no_url"
        return result
    if not ev["quotes"]:
        result["verdict"] = "no_quote_text"
        return result

    values: list[str] = ev["values"]
    norm_quotes = [norm_text(q) for q in ev["quotes"]]
    best_n_ok_quotes = 0
    best_n_ok_values = 0
    best_quote_verified = False
    best_value_verified = False
    checked_urls: list[str] = []
    err: str | None = None

    for url in ev["urls"][:4]:
        try:
            r = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            if not (200 <= r.status_code < 400):
                continue
            result["reachable"] = True
            checked_urls.append(url)
            body = strip_html(r.text)
            n_ok_quotes = sum(1 for q in norm_quotes if q in body)
            # 仅验证长度>=2的规则值，避免"无/是/否"等单字值假命中
            vals = [v for v in values if len(v) >= 2]
            n_ok_values = sum(1 for v in vals if v in body) if vals else 0
            # 取命中最多的页面作为代表
            if n_ok_quotes > best_n_ok_quotes:
                best_n_ok_quotes = n_ok_quotes
                best_n_ok_values = n_ok_values
                best_quote_verified = n_ok_quotes >= 1
                best_value_verified = (not vals) or (n_ok_values >= 1)
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__
            continue

    result["checked_urls"] = checked_urls
    result["n_ok_quotes"] = best_n_ok_quotes
    result["n_ok_values"] = best_n_ok_values
    result["quote_verified"] = best_quote_verified
    result["value_verified"] = best_value_verified
    if err:
        result["error"] = err

    if best_quote_verified and best_value_verified:
        result["verdict"] = "verifiable_ok"
    elif best_quote_verified:
        result["verdict"] = "quote_ok_value_missing"
    elif checked_urls:
        result["verdict"] = "quote_not_found"
    else:
        result["verdict"] = "unknown"
    return result


async def run() -> None:
    files = sorted(EVID.rglob("*.md"))
    evs = [parse_evidence(f) for f in files if f.name != "INDEX.md"]
    print(f"证据文件: {len(evs)}")

    sem = asyncio.Semaphore(15)
    results: list[dict] = []

    async with httpx.AsyncClient(
        verify=ctx,
        timeout=TIMEOUT,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        },
    ) as client:

        async def bounded(ev: dict) -> dict:
            async with sem:
                return await fetch_verify(client, ev)

        for i, coro in enumerate(asyncio.as_completed([bounded(ev) for ev in evs]), 1):
            res = await coro
            results.append(res)
            if i % 50 == 0:
                ok = sum(1 for x in results if x["verdict"] == "verifiable_ok")
                print(f"  [{i}/{len(evs)}] verifiable_ok={ok}")

    verdicts: dict[str, int] = {}
    for r in results:
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    OUT.write_text(
        json.dumps(
            {"total": len(results), "verdicts": verdicts, "results": results},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n判定分布: {verdicts}")
    print(f"已导出: {OUT}")


if __name__ == "__main__":
    asyncio.run(run())

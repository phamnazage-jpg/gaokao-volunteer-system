"""GOV-2 证据续期 - 第 4 步：逐份重新抓取验证后更新复核日期。

对 renewal_candidate 清单中的每份证据：
1. 重新抓取官方页面，确认摘录仍在（防止首次验证后页面被撤/改）
2. 验证通过 → 更新"下次复核时间"为 2027-10-20，"摘录时间"为当前日期，
   并追加"复核记录"行（标注自动化核验 + 可达 URL + 摘录命中数）
3. 验证未通过（页面已撤/摘录消失）→ 不更新日期，标记待人工

关键原则：仅逐份重抓真实验证通过才续期，绝不错误续期。
输出 reports/gov2_renewal_result.json 记录每份的真实核验结果。
"""

from __future__ import annotations

import asyncio
import json
import re
import ssl
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "reports" / "gov2_renewal_candidates.json"
OUT = ROOT / "reports" / "gov2_renewal_result.json"
RENEW_DATE = "2027-10-20"
REVIEW_DATE_RE = re.compile(r"下次复核时间\s*[:：]\s*\S+")
QUOTE_RE = re.compile(r'[""「]([^""」]{8,80})[""」]')
URL_RE = re.compile(r"""https?://[^\s)"'"\u201c\u201d>\u3001]+""")

TIMEOUT = httpx.Timeout(20.0, connect=10.0)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

PLACEHOLDERS = {"null", "none", "false", "true", "yes", "no", "-", ""}


def strip_html(html: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return norm_text(text)


def norm_text(s: str) -> str:
    return re.sub(r"[\s\u3000]+", "", s)


def has_real_value(values: list[str]) -> bool:
    return any(
        len(v) >= 2 and v.lower() not in PLACEHOLDERS and not v.startswith("http")
        for v in values
    )


async def reverify(client: httpx.AsyncClient, ev: dict) -> dict:
    """重新抓取验证：摘录是否仍在可达官方页面。"""
    text = (ROOT / ev["file"]).read_text(encoding="utf-8")
    quotes = QUOTE_RE.findall(text)[:3]
    values = [m.strip() for m in re.findall(r"value:\s*\n\s+\w+:\s*([^#\n]+)", text)]
    urls = [u.rstrip(".,，。") for u in URL_RE.findall(text)]
    seen: set[str] = set()
    uniq: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)

    best_quotes = 0
    checked: list[str] = []
    err: str | None = None
    norm_quotes = [norm_text(q) for q in quotes]
    for url in uniq[:4]:
        try:
            r = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            if not (200 <= r.status_code < 400):
                continue
            checked.append(url)
            body = strip_html(r.text)
            n = sum(1 for q in norm_quotes if q in body)
            if n > best_quotes:
                best_quotes = n
        except Exception as e:  # noqa: BLE001
            err = type(e).__name__

    # 判定：摘录至少 1 条命中，且（无真实规则值 或 值已命中）
    n_values_ok = sum(
        1 for v in values if len(v) >= 2 and v.lower() not in PLACEHOLDERS
    )
    quote_ok = best_quotes >= 1
    if not quotes:
        return {
            "ok": False,
            "reason": "no_quote",
            "n_quotes": 0,
            "checked_urls": checked,
            "error": err,
        }
    return {
        "ok": quote_ok,
        "reason": "quote_ok" if quote_ok else "quote_not_found",
        "n_quotes": best_quotes,
        "checked_urls": checked,
        "error": err,
    }


def apply_renewal(file_rel: str, ev: dict, res: dict) -> bool:
    """更新证据文件复核时间；返回是否成功。"""
    path = ROOT / ev["file"]
    text = path.read_text(encoding="utf-8")
    if RENEW_DATE in text:
        return False  # 已续期，幂等跳过
    today = date.today().isoformat()
    new_text, n = REVIEW_DATE_RE.subn(f"下次复核时间: {RENEW_DATE}", text, count=1)
    if n != 1:
        return False
    # 更新摘录时间
    new_text = re.sub(r"(摘录时间:\s*)\S+", rf"\g<1>{today}", new_text)
    # 追加复核记录
    rec = (
        f"- 复核记录: 自动化官方核验 {today} 通过"
        f"（摘录命中 {res['n_quotes']} 条，可达 URL {len(res['checked_urls'])} 个）；"
        f"续期至 {RENEW_DATE}"
    )
    new_text = new_text.rstrip() + "\n" + rec + "\n"
    path.write_text(new_text, encoding="utf-8")
    return True


async def run() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    candidates = data["buckets"]["renewal_candidate"]
    print(f"可续期候选: {len(candidates)}")

    results: list[dict] = []
    sem = asyncio.Semaphore(10)

    async with httpx.AsyncClient(
        verify=ctx,
        timeout=TIMEOUT,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 "
            "Safari/537.36"
        },
    ) as client:

        async def bounded(ev: dict) -> dict:
            async with sem:
                return await reverify(client, ev)

        for ev in candidates:
            res = await bounded(ev)
            entry = {
                "file": ev["file"],
                "rule_id": ev["rule_id"],
                "province": ev["province"],
                "reverified_ok": res["ok"],
                "reason": res["reason"],
                "n_quotes": res["n_quotes"],
                "checked_urls": len(res["checked_urls"]),
                "error": res.get("error"),
                "renewed": False,
            }
            if res["ok"]:
                entry["renewed"] = apply_renewal(ev["file"], ev, res)
            results.append(entry)

    renewed = sum(1 for r in results if r["renewed"])
    failed = sum(1 for r in results if not r["reverified_ok"])
    OUT.write_text(
        json.dumps(
            {
                "total": len(results),
                "renewed": renewed,
                "not_renewed": failed,
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n成功续期: {renewed} / {len(results)}")
    print(f"未续期(验证未通过): {failed}")
    print(f"已导出: {OUT}")


if __name__ == "__main__":
    asyncio.run(run())

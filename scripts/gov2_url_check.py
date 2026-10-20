"""GOV-2 证据续期核验 - 第 1 步：官方 URL 真实可达性扫描。

逐条并发请求证据文件中的官方 URL，记录 HTTP 状态/耗时/错误，
仅作为「可达性」信号，不等于「内容仍支持规则」。
绝不修改任何证据文件日期。
"""

from __future__ import annotations

import asyncio
import json
import ssl
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
INV = ROOT / "reports" / "gov2_evidence_inventory.json"
OUT = ROOT / "reports" / "gov2_url_reachability.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
TIMEOUT = httpx.Timeout(15.0, connect=8.0)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def urls_to_check() -> list[tuple[str, str]]:
    data = json.loads(INV.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    for r in data["rows"]:
        for u in r["urls"]:
            out.append((r["rule_id"], u))
    return out


async def check(client: httpx.AsyncClient, rule_id: str, url: str) -> dict:
    try:
        r = await client.get(
            url, follow_redirects=True, headers=HEADERS, timeout=TIMEOUT
        )
        return {
            "rule_id": rule_id,
            "url": url,
            "status": r.status_code,
            "reachable": 200 <= r.status_code < 400,
            "bytes": len(r.content),
            "error": None,
        }
    except Exception as e:  # noqa: BLE001
        return {
            "rule_id": rule_id,
            "url": url,
            "status": None,
            "reachable": False,
            "bytes": 0,
            "error": type(e).__name__,
        }


async def run() -> None:
    pairs = urls_to_check()
    print(f"待检 URL: {len(pairs)}")
    results: list[dict] = []
    sem = asyncio.Semaphore(20)

    async def bounded(client, rid, u):
        async with sem:
            return await check(client, rid, u)

    async with httpx.AsyncClient(verify=ctx, timeout=TIMEOUT, http2=False) as client:
        tasks = [bounded(client, rid, u) for rid, u in pairs]
        for i, coro in enumerate(asyncio.as_completed(tasks), 1):
            res = await coro
            results.append(res)
            if i % 40 == 0:
                ok_count = sum(1 for x in results if x["reachable"])
                print(f"  [{i}/{len(pairs)}] reachable={ok_count}")

    ok_list = [r for r in results if r["reachable"]]
    bad_list = [r for r in results if not r["reachable"]]
    OUT.write_text(
        json.dumps(
            {
                "total": len(results),
                "reachable": len(ok_list),
                "unreachable": len(bad_list),
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n可达 {len(ok_list)} / {len(results)}  不可达 {len(bad_list)}")
    print(f"已导出: {OUT}")


if __name__ == "__main__":
    asyncio.run(run())

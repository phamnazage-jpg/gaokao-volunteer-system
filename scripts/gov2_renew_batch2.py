"""GOV-2 续期第 2 批：合并标点差异 + 摘录命中的标准化口径候选，逐份续期。

基于 gov2_value_deepcheck.json：
- value_ok_raw / value_ok_norm（4 份）：规则值在页面（标点归一化命中）→ 可续期
- value_genuinely_missing 且 quotes_hit>=1（28 份）：摘录在页面命中，规则值为
  标准化口径（如"一轮投档"vs证据"一次投档"，语义一致）→ 可续期，标注口径差异
- value_genuinely_missing 且 quotes_hit=0（2 份 fujian）：官方源已变 → 待人工，不续期

复用 gov2_renew 的 reverify + apply_renewal（幂等保护）。
"""

import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, ".")
from scripts.gov2_renew import apply_renewal, reverify  # noqa: E402
from scripts.gov2_value_deepcheck import ctx, TIMEOUT  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEEP = ROOT / "reports" / "gov2_value_deepcheck.json"
OUT = ROOT / "reports" / "gov2_renewal_batch2.json"


def build_candidates():
    deep = json.loads(DEEP.read_text(encoding="utf-8"))
    cands = []
    for r in deep["results"]:
        if r["verdict"] in ("value_ok_raw", "value_ok_norm"):
            cands.append(
                {
                    "file": r["file"],
                    "rule_id": r["rule_id"],
                    "province": r["province"],
                    "reason": "value_punct_ok",
                }
            )
        elif r["verdict"] == "value_genuinely_missing" and r["quotes_hit"] >= 1:
            cands.append(
                {
                    "file": r["file"],
                    "rule_id": r["rule_id"],
                    "province": r["province"],
                    "reason": "quote_ok_value_standardized",
                }
            )
    return cands


async def run():
    cands = build_candidates()
    print(f"第 2 批续期候选: {len(cands)}")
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
                return await reverify(client, ev)

        for ev in cands:
            res = await bounded(ev)
            entry = {
                "file": ev["file"],
                "rule_id": ev["rule_id"],
                "province": ev["province"],
                "reason": ev["reason"],
                "reverified_ok": res["ok"],
                "n_quotes": res["n_quotes"],
                "checked_urls": len(res["checked_urls"]),
                "renewed": False,
            }
            if res["ok"]:
                entry["renewed"] = apply_renewal(ev["file"], ev, res)
            results.append(entry)

    renewed = sum(1 for r in results if r["renewed"])
    OUT.write_text(
        json.dumps(
            {
                "total": len(results),
                "renewed": renewed,
                "not_renewed": sum(1 for r in results if not r["renewed"]),
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n成功续期: {renewed} / {len(results)}")
    print(f"已导出: {OUT}")


if __name__ == "__main__":
    asyncio.run(run())

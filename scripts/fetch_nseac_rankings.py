#!/usr/bin/env python3
"""抓取金平果（中评榜）中国大学分专业竞争力排行榜，生成证据化专业排名旁路数据。

数据源：中国科教评价网（www.nseac.com）公开发布的年度分专业竞争力榜单，
由杭州电子科技大学中国科教评价研究院 / 武汉大学中国科学评价研究中心联合推出。

口径说明（重要）：
- 本榜单是**本科专业口径**（直接按专业名称），与现有 rankings/<year>/ 下
  软科 BCSR「专业类→一级学科」映射口径不同，故写入独立目录
  `rankings_nseac/<year>/<major_code>.json`，不覆盖 BCSR 主目录；
- 榜单只发布开设高校数达阈值的专业，且只列等级（5★+/5★/5★-/4★/3★），
  不公布数值分数，故 `score=null`，等级保留在 `tier`；
- 名次存在并列跳号（如 2/4/6），按页面公布的 `rank` 原样保留，不重排。

用法：
  python scripts/fetch_nseac_rankings.py --year 2026 --limit 5          # dry-run
  python scripts/fetch_nseac_rankings.py --year 2026 --apply            # 写盘
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import html
import json
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
INDEX = "http://www.nseac.com/html/261/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0"
PUBLISHER = "中国科教评价网（金平果/中评榜）"
SYSTEM = "金平果中国大学分专业竞争力排行榜"


def _get(url: str, retries: int = 3) -> str:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as exc:
            last = exc
            time.sleep(1.2 * (attempt + 1))
    raise last  # type: ignore[misc]


def collect_index(year: int, max_pages: int = 0) -> list[dict]:
    """遍历索引页，筛出指定年份的榜单链接。

    参数 `max_pages=0` 表示自动探测到索引末页（连续 3 页无链接即视为结束）。
    背景（2026-12-14）：本函数原先默认只扫 30 页，而索引实际有 120+ 页
    （5000+ 条链接），导致 2026 榜单只抓到 423 个就停了 —— 不是金平果只有
    这么多专业有榜，是采集范围被默认值卡住了。现改为自动探测末页。
    """
    found: dict[str, dict] = {}
    pages_with_data = 0
    empty_streak = 0
    page = 1
    while True:
        if max_pages and page > max_pages:
            break
        url = INDEX if page == 1 else f"{INDEX}list_261_{page}.html"
        try:
            text = _get(url)
        except Exception as exc:
            print(f"[index] page {page} failed: {exc}", file=sys.stderr)
            empty_streak += 1
            if empty_streak >= 3:
                print(
                    f"[index] 连续 {empty_streak} 页失败，停止于 page={page}",
                    file=sys.stderr,
                )
                break
            page += 1
            continue
        hits = re.findall(
            r"href=['\"](http://www\.nseac\.com/html/261/\d+\.html)['\"][^>]*>([^<]{2,60}?)专业排名",
            text,
        )
        if not hits:
            empty_streak += 1
            if empty_streak >= 3:
                break
            page += 1
            continue
        empty_streak = 0
        pages_with_data += 1
        for u, name in hits:
            found.setdefault(u, {"url": u, "name": name.replace("——", "").strip()})
        page += 1
    print(
        f"[index] 扫描 {pages_with_data} 个有效索引页，累计 {len(found)} 条唯一链接",
        file=sys.stderr,
    )
    # 逐页标题确认年份（索引标题混有历年）
    out: list[dict] = []

    def _check(item: dict) -> dict | None:
        try:
            t = _get(item["url"])
            title = (re.findall(r"<title>(.*?)</title>", t, re.S) or [""])[0]
            hit = re.search(r"(20\d\d)年中国大学分专业竞争力", title)
            if hit and int(hit.group(1)) == year:
                return {**item, "title": title}
        except Exception:
            pass
        return None

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for item in ex.map(_check, found.values()):
            if item:
                out.append(item)
    out.sort(key=lambda x: x["url"])
    return out


def _clean(cell: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", cell)).replace("\xa0", " ").strip()


def parse_table(text: str) -> list[dict]:
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        cells = [_clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 4 or not cells[0].isdigit():
            continue
        rows.append(
            {
                "rank": int(cells[0]),
                "school": cells[1],
                "tier": cells[2],
                "score": None,
            }
        )
    return rows


def build_record(item: dict, year: int, major_code: str) -> dict:
    return {
        "major_code": major_code,
        "major_name": item["name"],
        "year": year,
        "ranking_system": SYSTEM,
        "rankings": parse_table(_get(item["url"])),
        "provenance": {
            "evidence_level": "official_release",
            "publisher": PUBLISHER,
            "source_url": item["url"],
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "verified_by": "agent:fetch_nseac_rankings.py",
            "note": (
                "金平果（中评榜）年度分专业竞争力榜单，本科专业口径；"
                "榜单仅公布等级（5★+/5★/5★-/4★/3★），不公布数值分数，故 score=null；"
                "名次并列跳号按发布页原样保留，未重排。"
            ),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument(
        "--pages",
        type=int,
        default=0,
        help="索引页扫描上限；0=自动探测到末页（推荐）。旧默认 30 会漏掉大量榜单。",
    )
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument(
        "--items-file",
        default="",
        help="可选：预筛榜单清单 JSON（[{url,name,title},...]），跳过索引/年份探测",
    )
    args = ap.parse_args()

    catalog = json.loads(
        (ROOT / "data/majors_catalog/national/2026.json").read_text(encoding="utf-8")
    )
    by_name: dict[str, str] = {}
    for m in catalog.get("majors", []):
        if m.get("name"):
            by_name.setdefault(m["name"], m["code"])

    if args.items_file:
        items = json.loads(pathlib.Path(args.items_file).read_text(encoding="utf-8"))
    else:
        items = collect_index(args.year, args.pages)
    print(f"[nseac] {args.year} 榜单 {len(items)} 个", file=sys.stderr)
    matched = [i for i in items if i["name"] in by_name]
    unmatched = [i["name"] for i in items if i["name"] not in by_name]
    print(
        f"[nseac] 匹配 2026 国家目录 {len(matched)} / 未匹配 {len(unmatched)}",
        file=sys.stderr,
    )
    if unmatched:
        print(f"[nseac] 未匹配样例: {unmatched[:15]}", file=sys.stderr)
    if args.limit:
        matched = matched[: args.limit]

    out_dir = ROOT / "data/majors_catalog/rankings_nseac" / str(args.year)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0

    def _work(item: dict) -> tuple[str, dict | None]:
        try:
            return item["name"], build_record(item, args.year, by_name[item["name"]])
        except Exception as exc:
            print(f"[warn] {item['name']} 失败: {exc}", file=sys.stderr)
            return item["name"], None

    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for name, rec in ex.map(_work, matched):
            if rec is None:
                continue
            written += 1
            if args.apply:
                (out_dir / f"{rec['major_code']}.json").write_text(
                    json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            if written <= 5 or written % 50 == 0:
                print(
                    f"[{written}/{len(matched)}] {name} rows={len(rec['rankings'])}",
                    file=sys.stderr,
                )

    print(
        json.dumps(
            {
                "year": args.year,
                "boards_found": len(items),
                "matched": len(matched),
                "written": written,
                "applied": args.apply,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

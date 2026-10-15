#!/usr/bin/env python3
"""Spike: 从学职平台（教育部/学信网 xz.chsi.com.cn）抓取专业级官方就业维度。

目标：验证 A 路径可行性 —— 在 194 份本地 major code 上，能取到哪些官方结构化维度。
数据源（实测 2026-10-15）：
  - list.action   : 专业目录分页 JSON（zydm 官方代码口径，可取 specId 映射）
  - ksyx.action   : 某专业各开设院校满意度（综合/办学条件/教学质量/就业满意度，count+rank）

用法：python scripts/fetch_xz_speciality_spike.py [--codes 080901,020101] [--out PATH]
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.request
import urllib.parse

BASE = "https://xz.chsi.com.cn"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def _get(url: str, referer: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Referer": referer,
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_catalog(page_size: int = 15) -> dict[str, str]:
    """返回 {zydm: specId} 映射（全部专业目录）。"""
    ref = f"{BASE}/speciality/index.action"
    mapping: dict[str, str] = {}
    start = 0
    total = None
    while True:
        url = (
            f"{BASE}/speciality/list.action?start={start}&phbType=1"
            f"&cc=&ml=&xk=&zymc=&_t={int(time.time() * 1000)}"
        )
        raw = _get(url, ref)
        # 清洗响应前缀（偶发 BOM/换行）
        raw = raw.strip().lstrip("\ufeff")
        data = json.loads(raw)["data"]
        total = data["totalCount"]
        for item in data.get("pageArray", []):
            zydm = item.get("zydm")
            spec_id = item.get("specId")
            if zydm and spec_id:
                mapping[zydm] = spec_id
        start += page_size
        if start >= total:
            break
        time.sleep(0.3)
    return mapping


def fetch_school_satisfaction(spec_id: str) -> list[dict]:
    """某专业的开设院校满意度（含就业满意度）。"""
    ref = f"{BASE}/speciality/detail.action?specId={spec_id}"
    url = (
        f"{BASE}/speciality/ksyx.action?specId={spec_id}"
        f"&ssdm=&schoolType=&_t={int(time.time() * 1000)}"
    )
    raw = _get(url, ref).strip().lstrip("\ufeff")
    return json.loads(raw).get("data", [])


def aggregate_employment_satisfaction(schools: list[dict]) -> dict | None:
    """对全专业各校「就业满意度」做样本量加权平均。"""
    num = 0.0
    den = 0
    samples = []
    for s in schools:
        for m in s.get("mydList", []):
            if m.get("typeDesc") == "就业满意度":
                c = m.get("count", 0)
                r = m.get("rank")
                if r is not None and c:
                    num += float(r) * c
                    den += c
                    samples.append({"school": s.get("yxmc"), "rank": r, "count": c})
    if not den:
        return None
    return {
        "weighted_avg": round(num / den, 3),
        "sample_count": den,
        "school_count": len(samples),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", default="080901", help="逗号分隔的专业代码")
    ap.add_argument("--out", default="", help="输出 JSON 路径（可选）")
    ap.add_argument("--catalog-only", action="store_true")
    args = ap.parse_args()

    mapping = fetch_catalog()
    print(f"[catalog] 取到 {len(mapping)} 个专业代码→specId 映射", file=sys.stderr)

    codes = [c.strip() for c in args.codes.split(",") if c.strip()]
    result = {
        "source": "学职平台（教育部学生服务与素质发展中心/学信网）",
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "majors": [],
    }
    for code in codes:
        spec_id = mapping.get(code)
        if not spec_id:
            result["majors"].append({"code": code, "matched": False})
            continue
        schools = fetch_school_satisfaction(spec_id)
        agg = aggregate_employment_satisfaction(schools)
        result["majors"].append(
            {
                "code": code,
                "matched": True,
                "spec_id": spec_id,
                "school_count": len(schools),
                "employment_satisfaction": agg,
            }
        )
        time.sleep(0.3)

    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

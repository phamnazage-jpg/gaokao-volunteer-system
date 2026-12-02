#!/usr/bin/env python3
"""从学职平台（教育部学生服务与素质发展中心/学信网）抓取专业级官方就业维度。

数据源实测（2026-10-15）：
  - list.action : 专业目录分页 JSON（zydm 官方代码口径 → specId 映射）
  - ksyx.action : 某专业各开设院校满意度（综合/办学条件/教学质量/就业满意度，count+rank）
  - detail 页    : 「毕业发展」从业方向（文本）

可结构化维度（official_release）：
  - employment_satisfaction : 全专业各校「就业满意度」按样本量加权平均
  - career_directions       : 已毕业人员从业方向（文本列表）
  - school_count            : 开设院校数

不可结构化（仅服务端预渲染 PNG，故不采集）：
  - 薪酬指数（省市分布）、升学指数、就业省份分布

用法：
  python scripts/fetch_xz_speciality.py --catalog-cache data/cache/xz_catalog.json \
      --out-dir data/majors_catalog/employment_official/2024 [--codes 080901,...] [--limit N]
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import pathlib
import sys
import time
import urllib.request

BASE = "https://xz.chsi.com.cn"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
PUBLISHER = "教育部学生服务与素质发展中心（学信网·学职平台）"
SOURCE_URL = "https://xz.chsi.com.cn/speciality/index.action"


def _get(url: str, referer: str, retries: int = 4) -> str:
    last: Exception | None = None
    for attempt in range(retries):
        try:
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
        except Exception as exc:  # SSL EOF / 限流等瞬时错误
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise last  # type: ignore[misc]


def _fetch_catalog_page(start: int) -> list[dict]:
    url = (
        f"{BASE}/speciality/list.action?start={start}&phbType=1"
        f"&cc=&ml=&xk=&zymc=&_t={int(time.time() * 1000)}"
    )
    raw = _get(url, f"{BASE}/speciality/index.action").strip().lstrip("\ufeff")
    return json.loads(raw)["data"].get("pageArray", [])


def fetch_catalog_cache(
    cache_path: pathlib.Path, page_size: int = 15, workers: int = 5
) -> dict[str, dict]:
    """并发抓取全量专业目录，返回 {zydm: {specId, zymc, xk, mlmc}} 并缓存。"""
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    first = _fetch_catalog_page(0)
    del first  # 仅为触发 total
    url = (
        f"{BASE}/speciality/list.action?start=0&phbType=1&cc=&ml=&xk=&zymc="
        f"&_t={int(time.time() * 1000)}"
    )
    total = json.loads(
        _get(url, f"{BASE}/speciality/index.action").strip().lstrip("\ufeff")
    )["data"]["totalCount"]
    starts = list(range(0, total, page_size))
    mapping: dict[str, dict] = {}
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for items in ex.map(_fetch_catalog_page, starts):
            for it in items:
                if it.get("zydm") and it.get("specId"):
                    mapping[it["zydm"]] = {
                        "specId": it["specId"],
                        "zymc": it.get("zymc"),
                        "xk": it.get("xk"),
                        "mlmc": it.get("mlmc"),
                        "cc": it.get("cc"),
                    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(mapping, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return mapping


def fetch_school_satisfaction(spec_id: str) -> list[dict]:
    url = (
        f"{BASE}/speciality/ksyx.action?specId={spec_id}"
        f"&ssdm=&schoolType=&_t={int(time.time() * 1000)}"
    )
    raw = (
        _get(url, f"{BASE}/speciality/detail.action?specId={spec_id}")
        .strip()
        .lstrip("\ufeff")
    )
    return json.loads(raw).get("data", [])


def aggregate_employment_satisfaction(schools: list[dict]) -> dict | None:
    num = 0.0
    den = 0
    with_emp = 0
    for s in schools:
        for m in s.get("mydList", []):
            if m.get("typeDesc") == "就业满意度":
                c, r = m.get("count", 0), m.get("rank")
                if r is not None and c:
                    num += float(r) * c
                    den += c
                    with_emp += 1
    if not den:
        return None
    return {
        "weighted_avg": round(num / den, 3),
        "sample_count": den,
        "school_with_data": with_emp,
    }


def _extract_brace_json(html: str, key: str) -> dict | None:
    """从 HTML 内嵌脚本中提取 "key":{...} 的 JSON 对象（括号配平）。"""
    i = html.find(f'"{key}"')
    if i < 0:
        return None
    k = html.find("{", i)
    if k < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    for p in range(k, len(html)):
        c = html[p]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[k : p + 1])
                    except json.JSONDecodeError:
                        return None
    return None


def fetch_graduation_development(spec_id: str) -> dict:
    """从详情页内嵌 byfzVo 提取「毕业发展」结构化维度。

    可得（official_release）：
      - occupation_directions : 已毕业人员从业方向 + 占比(%)
      - expected_directions   : 在校生期望从业方向 + 占比(%)
      - entrepreneurship_industries : 已毕业学生创业方向（行业）
      - postgraduate_majors   : 考研方向（专业代码/名称）
    不可得（页面仅提供图片 imgId，无结构化数值）：
      - 薪酬指数、升学指数、就业省份分布
    """
    html = _get(
        f"{BASE}/speciality/detail.action?specId={spec_id}",
        f"{BASE}/speciality/index.action",
    )
    byfz = _extract_brace_json(html, "byfzVo") or {}

    def _occ(d: dict) -> list[dict]:
        items = []
        for name, v in (d or {}).items():
            if not isinstance(v, dict):
                continue
            items.append(
                {
                    "name": v.get("specOccName") or name,
                    "ratio": v.get("specOccProportion"),
                }
            )
        # 按占比降序
        items.sort(key=lambda x: float(x["ratio"] or 0), reverse=True)
        return items

    advances = [
        {"code": a.get("yjsZydm"), "name": a.get("yjsZymc")}
        for a in byfz.get("advances", [])
        if isinstance(a, dict)
    ]
    return {
        "occupation_directions": _occ(byfz.get("occList", {})),
        "expected_directions": _occ(byfz.get("expOccList", {})),
        "entrepreneurship_industries": byfz.get("byfzCyfxList", []),
        "postgraduate_majors": advances,
        "direction_scope": byfz.get("occXkmc", ""),  # 空=本专业；非空=专业类兜底
        "chart_only_metrics": [
            "salary_index",
            "further_study_index",
            "employment_provinces",
        ],
    }


def build_record(code: str, spec: dict) -> dict:
    spec_id = spec["specId"]
    schools = fetch_school_satisfaction(spec_id)
    emp = aggregate_employment_satisfaction(schools)
    dev = fetch_graduation_development(spec_id)
    return {
        "major_code": code,
        "major_name": spec.get("zymc"),
        "year": 2024,
        "matched_via_code": spec.get("_matched_via", code),
        "source": "学职平台（教育部学生服务与素质发展中心/学信网）毕业生跟踪调查与职业调查",
        "official": {
            "employment_satisfaction": emp,
            "occupation_directions": dev["occupation_directions"],
            "expected_directions": dev["expected_directions"],
            "entrepreneurship_industries": dev["entrepreneurship_industries"],
            "postgraduate_majors": dev["postgraduate_majors"],
            "direction_scope": dev["direction_scope"],
            "school_count": len(schools),
        },
        "provenance": {
            "evidence_level": "official_release",
            "publisher": PUBLISHER,
            "source_url": f"{BASE}/speciality/detail.action?specId={spec_id}",
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "verified_by": "agent:fetch_xz_speciality.py",
            "note": (
                "来源：教育部学生服务与素质发展中心（学信网·学职平台）毕业生跟踪调查与职业调查。"
                "就业满意度为开设院校按样本量加权的平均评分（1-5 分制）；从业/期望方向为占比(%)，"
                "按人数占比降序；direction_scope 为空表示本专业数据，非空表示因样本量少回退到该专业类。"
                "注：薪酬指数/升学指数/就业省份在该平台仅为图表图片（imgId 无结构化数值），故未采集；"
                "官方不公布专业级直接就业率与薪资绝对值，因此本科目不含这两项。"
            ),
            "declared_source": "学职平台职业调查",
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog-cache", default="data/cache/xz_catalog.json")
    ap.add_argument("--out-dir", default="data/majors_catalog/employment_official/2024")
    ap.add_argument(
        "--codes", default="", help="逗号分隔；空=抓本地 employment/2024 全部代码"
    )
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument(
        "--names-from",
        default="",
        help="可选：国家级专业目录 JSON（national/*.json）。提供后，专业名称优先从该目录读取，"
        "使没有 employment 估算文件的专业也能批量扩展 official 覆盖。",
    )
    args = ap.parse_args()

    cache_path = pathlib.Path(args.catalog_cache)
    mapping = fetch_catalog_cache(cache_path)
    print(
        f"[catalog] {len(mapping)} 专业代码→specId（缓存 {cache_path}）",
        file=sys.stderr,
    )

    if args.codes:
        codes = [c.strip() for c in args.codes.split(",") if c.strip()]
    else:
        local = sorted(
            pathlib.Path("data/majors_catalog/employment/2024").glob("*.json")
        )
        codes = [p.stem for p in local]
    if args.limit:
        codes = codes[: args.limit]

    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 断点续抓：已有产物跳过（便于分批/加速）
    pending = [c for c in codes if not (out_dir / f"{c}.json").exists()]

    by_name = {v.get("zymc"): k for k, v in mapping.items()}

    national_names: dict[str, str] = {}
    if args.names_from:
        national_path = pathlib.Path(args.names_from)
        national_data = json.loads(national_path.read_text(encoding="utf-8"))
        national_names = {
            m["code"]: m["name"]
            for m in national_data.get("majors", [])
            if m.get("code") and m.get("name")
        }
        print(
            f"[names] {len(national_names)} 条专业名称来自 {national_path}",
            file=sys.stderr,
        )

    def _local_name(code: str) -> str | None:
        if code in national_names:
            return national_names[code]
        p = pathlib.Path("data/majors_catalog/employment/2024") / f"{code}.json"
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("major_name")
        except Exception:
            return None

    def _lookup(code: str, name: str | None = None) -> dict | None:
        """解析本地专业代码 → 学职源 specId。按身份（专业名称）优先匹配，代码仅作回退：
        1) 代码直查；
        2) K/T 后缀回退（学职目录不含国家控制布点/特设后缀）；
        3) 若代码结果缺失或名称不一致（年际代码漂移，如本地 081801=飞行器设计与工程
           而学职 081801=交通运输），改用专业名称精确匹配。"""
        spec = mapping.get(code)
        if spec is None and code and code[-1] in "KT":
            cand = mapping.get(code[:-1])
            if cand is not None:
                spec = {**cand, "_matched_via": code[:-1]}
        if name and (spec is None or spec.get("zymc") != name):
            alt = by_name.get(name)
            if alt is not None:
                spec = {**mapping[alt], "_matched_via": f"name:{alt}"}
        return spec

    todo = [(c, _lookup(c, _local_name(c))) for c in pending]
    todo = [(c, s) for c, s in todo if s is not None]
    unmatched = [c for c in pending if _lookup(c, _local_name(c)) is None]

    matched = len(codes) - len(pending)  # 已存在的计入

    def _work(item: tuple[str, dict]) -> tuple[str, dict | None]:
        code, spec = item
        try:
            return code, build_record(code, spec)
        except Exception as exc:  # 单专业失败不阻断整体
            print(f"[warn] {code} 失败: {exc}", file=sys.stderr)
            return code, None

    done = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for code, rec in ex.map(_work, todo):
            done += 1
            if rec is None:
                continue
            (out_dir / f"{code}.json").write_text(
                json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            matched += 1
            print(
                f"[{done}/{len(todo)}] {code} {rec.get('major_name')} "
                f"emp_sat={rec['official']['employment_satisfaction']} "
                f"dirs={len(rec['official']['occupation_directions'])}",
                file=sys.stderr,
            )

    summary = {
        "total_requested": len(codes),
        "matched": matched,
        "unmatched": unmatched,
        "out_dir": str(out_dir),
    }
    print(json.dumps(summary, ensure_ascii=False))
    print(json.dumps(summary, ensure_ascii=False), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

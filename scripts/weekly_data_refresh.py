#!/usr/bin/env python3
"""专业数据体系周度巡检（probe → gates → report，可选 apply）。

## 为什么是「周度探测」而不是「周度全量重抓」

本项目的数据源全部是**年度发布**节奏（真相源见 docs/MAJOR_DATA_SOURCE_OF_TRUTH.md）：
  - 教育部本科专业目录：每年 4 月
  - 软科 BCSR 学科排名：每年 10 月
  - 艾瑞深校友会专业排名：每年 4 月
  - 金平果专业竞争力榜：年度
  - 学职平台就业维度：每校每年一次，5 月前完成

因此「每周全量重抓」的现实后果是：52 周里有 50 周数据零变化，白白消耗
带宽（软科 80 学科 × 3 年份、金平果 400+ 榜单、学职平台 770 份），
且反复覆盖既有数据会引入「源站改版 → 解析失败 → 数据被写坏」的风险。

真正有周度价值的是三件事：
  1. **探测新版本是否已发布**（很便宜：几次 HTTP 探测）
  2. **跑离线门禁抓漂移**（evidence / docs / coverage / 测试）
  3. **产出覆盖率与变更报告**（788/883 这类口径是否悄悄变了）

所以本脚本默认只做这三件事；只有 `--apply` 且探测到**确有新版本**时，
才会调用对应的抓取脚本落盘。

## 用法

  python scripts/weekly_data_refresh.py                    # probe + gates + report
  python scripts/weekly_data_refresh.py --no-gates         # 只探测与报告（快）
  python scripts/weekly_data_refresh.py --apply            # 有新版时真的抓取写盘
  python scripts/weekly_data_refresh.py --json             # 输出机器可读结果

## 退出码

  0 = 巡检完成，无异常
  1 = 巡检发现异常（门禁失败 / 数据漂移 / 源站不可达）
  2 = 无法完成巡检（关键源站全部不可达）

## 定时

  cronjob:  每周一 09:00  `0 9 * * 1`
  或系统 cron:
    0 9 * * 1 cd /path/to/gaokao-volunteer-system && .venv/bin/python \
        scripts/weekly_data_refresh.py >> /tmp/gaokao_weekly.log 2>&1
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "majors_catalog"
PY = sys.executable

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# 各源已知的最近版本（脚本探测到更新时会提示，但不自动改这些常量）
SOURCES = {
    "bcsr": {
        "name": "软科 BCSR 学科排名",
        "cadence": "每年 10 月",
        "url_tpl": "https://www.shanghairanking.cn/rankings/bcsr/{year}/0101",
        "fetcher": "scripts/fetch_bcsr_rankings.py --all --year {year} --apply",
    },
    "nseac": {
        "name": "金平果专业竞争力榜",
        "cadence": "年度",
        "url_tpl": "http://www.nseac.com/html/261/",
        "fetcher": "scripts/fetch_nseac_rankings.py --year {year} --apply",
    },
    "xz": {
        "name": "学职平台就业维度",
        "cadence": "每校每年一次（5 月前）",
        "url_tpl": "https://xz.chsi.com.cn/speciality/index.action",
        "fetcher": "scripts/fetch_xz_speciality.py --out-dir {out} --apply",
    },
    "moe": {
        "name": "教育部本科专业目录",
        "cadence": "每年 4 月",
        "url_tpl": "https://www.moe.gov.cn/",
        "fetcher": "scripts/update_national_catalog.py --year {year} --apply",
    },
}


def http_status(url: str, timeout: int = 20) -> int:
    """返回 HTTP 状态码；网络异常返回 0。"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode()
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:  # noqa: BLE001
        return 0


def fetch_text(url: str, timeout: int = 20) -> str:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        m = re.search(rb'charset=["\']?([\w-]+)', raw[:2000], re.I)
        charset = m.group(1).decode("ascii", "ignore") if m else "utf-8"
        try:
            return raw.decode(charset, errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------- 探测


def probe_bcsr(local_latest: int, lookahead: int = 2) -> dict:
    """探测软科是否已发布比本地更新的年份。

    软科 URL 里的年份不存在时返回 404，存在返回 200 —— 这是最可靠的探测方式。
    """
    result = {
        "source": "bcsr",
        "local_latest": local_latest,
        "remote_latest": None,
        "reachable": False,
        "new_available": False,
        "detail": "",
    }
    candidates = list(range(local_latest, local_latest + lookahead + 1))
    # 从最新往回找第一个可达年份
    for year in reversed(candidates):
        code = http_status(SOURCES["bcsr"]["url_tpl"].format(year=year))
        if code == 200:
            result["remote_latest"] = year
            result["new_available"] = year > local_latest
            result["detail"] = f"{year} 年榜单已发布（本地最新 {local_latest}）"
            break
        if code == 0:
            result["detail"] = f"{year} 年请求失败（网络异常）"
            continue
        result["reachable"] = result["reachable"] or (code not in (0,))
    if result["remote_latest"] is None:
        result["detail"] = result["detail"] or "未能确认软科任何年份榜单"
    else:
        result["reachable"] = True
    return result


def probe_nseac(local_latest: int) -> dict:
    """探测金平果索引页，抓取最新的「20XX年中国大学分专业竞争力」年份。"""
    result = {
        "source": "nseac",
        "local_latest": local_latest,
        "remote_latest": None,
        "reachable": False,
        "new_available": False,
        "detail": "",
    }
    html = fetch_text(SOURCES["nseac"]["url_tpl"])
    if not html:
        result["detail"] = "索引页不可达"
        return result
    result["reachable"] = True
    years = [int(y) for y in re.findall(r"(20\d\d)年中国大学分专业竞争力", html)]
    if not years:
        result["detail"] = "索引页未找到年份标记（可能改版）"
        return result
    remote = max(years)
    result["remote_latest"] = remote
    result["new_available"] = remote > local_latest
    result["detail"] = f"索引最新年份 {remote}（本地最新 {local_latest}）"
    return result


def probe_xz() -> dict:
    """探测学职平台首页可达性（该源无「年版」概念，只验证可达 + 记录状态）。"""
    code = http_status(SOURCES["xz"]["url_tpl"])
    return {
        "source": "xz",
        "reachable": code == 200,
        "new_available": False,
        "detail": (
            f"学职平台可达（HTTP {code}）"
            if code == 200
            else f"学职平台不可达/异常（HTTP {code}）"
        ),
    }


def probe_moe(local_latest: int) -> dict:
    """探测教育部站点可达性。

    教育部新目录 PDF 的 URL 含随机文件名，无法靠 URL 模式探测年份，
    因此这里只验证站点可达，并提示「4 月后需人工确认是否发新版」。
    """
    code = http_status(SOURCES["moe"]["url_tpl"])
    month = datetime.now().month
    hint = ""
    if month in (3, 4, 5, 6):
        hint = "（当前在 4 月发布窗口内，请人工确认是否有新版目录）"
    return {
        "source": "moe",
        "reachable": code == 200,
        "new_available": False,
        "detail": (
            f"教育部站点可达（HTTP {code}），本地目录年 {local_latest}{hint}"
            if code == 200
            else f"教育部站点不可达（HTTP {code}）"
        ),
    }


def detect_local_years() -> dict:
    """从本地数据推断各源当前最新年份。"""
    out: dict[str, int] = {}

    ranking_years = [
        int(p.name) for p in (CATALOG / "rankings").glob("[0-9]*") if p.is_dir()
    ]
    if ranking_years:
        out["bcsr"] = max(ranking_years)

    nseac_years = [
        int(p.name) for p in (CATALOG / "rankings_nseac").glob("[0-9]*") if p.is_dir()
    ]
    if nseac_years:
        out["nseac"] = max(nseac_years)

    national = CATALOG / "national" / "latest.json"
    if national.exists():
        try:
            out["moe"] = int(json.loads(national.read_text(encoding="utf-8"))["year"])
        except Exception:  # noqa: BLE001
            pass

    return out


# ---------------------------------------------------------------- 覆盖统计


def coverage_stats() -> dict:
    """统计 rankings 双源覆盖（软科 ∪ 金平果）。"""
    latest_national = CATALOG / "national" / "latest.json"
    if not latest_national.exists():
        return {"error": "national/latest.json 缺失"}
    doc = json.loads(latest_national.read_text(encoding="utf-8"))
    all_codes = {m["code"] for m in doc["majors"]}

    def codes_in(path: Path) -> set[str]:
        if not path.is_dir():
            return set()
        return {f.stem for f in path.glob("*.json") if not f.stem.endswith("_moe")}

    years = sorted(
        int(p.name) for p in (CATALOG / "rankings").glob("[0-9]*") if p.is_dir()
    )
    if not years:
        return {"error": "无 rankings 年份目录"}
    year = years[-1]

    bcsr = codes_in(CATALOG / "rankings" / str(year))
    nseac = codes_in(CATALOG / "rankings_nseac" / str(year))
    union = bcsr | nseac

    return {
        "catalog_total": len(all_codes),
        "year": year,
        "bcsr": len(bcsr & all_codes),
        "nseac": len(nseac & all_codes),
        "overlap": len(bcsr & nseac & all_codes),
        "union": len(union & all_codes),
        "missing": len(all_codes - union),
        "orphans_bcsr": sorted(bcsr - all_codes)[:10],
        "orphans_nseac": sorted(nseac - all_codes)[:10],
    }


# ---------------------------------------------------------------- 门禁


def run_gate(cmd: list[str], label: str) -> dict:
    """跑一个门禁/抓取脚本，返回结果。"""
    try:
        proc = subprocess.run(
            cmd, cwd=ROOT, capture_output=True, text=True, timeout=600
        )
        tail = (proc.stdout or "").strip().splitlines()
        return {
            "gate": label,
            "ok": proc.returncode == 0,
            "exit": proc.returncode,
            "tail": tail[-3:] if tail else [],
        }
    except subprocess.TimeoutExpired:
        return {"gate": label, "ok": False, "exit": -1, "tail": ["超时"]}


def _build_argv(cmd_str: str) -> list[str]:
    """把 SOURCES 里的命令模板字符串拆成可执行 argv。

    模板形如 `scripts/fetch_bcsr_rankings.py --all --year 2026 --apply`。
    必须按空格拆成独立参数 —— 早期实现把 `--year 2026` 当成一个整体参数，
    传给子进程会直接报错。脚本路径解析为绝对路径，解释器用当前 PY。
    """
    parts = cmd_str.split()
    script = (ROOT / parts[0]).resolve()
    return [PY, str(script), *parts[1:]]


def run_gates() -> list[dict]:
    return [
        run_gate([PY, "scripts/check_majors_evidence.py"], "majors evidence"),
        run_gate([PY, "scripts/check_docs_consistency.py"], "docs consistency"),
        run_gate(
            [PY, "-m", "pytest", "data/majors_catalog/tests/", "-q", "--no-header"],
            "majors_catalog tests",
        ),
    ]


# ---------------------------------------------------------------- 主流程


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="探测到新版时真的抓取写盘")
    parser.add_argument("--no-gates", action="store_true", help="跳过门禁（快跑）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    stamp = datetime.now(timezone.utc).astimezone()
    report: dict = {
        "generated_at": stamp.isoformat(timespec="seconds"),
        "local_years": detect_local_years(),
        "probes": [],
        "gates": [],
        "coverage": {},
        "actions": [],
        "anomalies": [],
    }

    print(f"[weekly] {stamp:%Y-%m-%d %H:%M:%S %Z} 专业数据周度巡检")
    print(f"[weekly] 本地版本: {report['local_years']}")

    # --- 1. 探测
    print("\n== 1. 源站版本探测 ==")
    local = report["local_years"]
    probes = [
        probe_bcsr(local.get("bcsr", 2026)),
        probe_nseac(local.get("nseac", 2026)),
        probe_xz(),
        probe_moe(local.get("moe", 2026)),
    ]
    report["probes"] = probes
    for p in probes:
        flag = "NEW" if p["new_available"] else ("OK " if p["reachable"] else "ERR")
        print(f"  [{flag}] {SOURCES[p['source']]['name']}: {p['detail']}")
        if not p["reachable"]:
            report["anomalies"].append(f"{p['source']} 不可达")

    # --- 2. 覆盖统计
    print("\n== 2. 双源覆盖统计 ==")
    cov = coverage_stats()
    report["coverage"] = cov
    if "error" in cov:
        print(f"  [ERR] {cov['error']}")
        report["anomalies"].append(cov["error"])
    else:
        print(
            f"  目录 {cov['catalog_total']} | 软科 {cov['bcsr']} ∪ 金平果 {cov['nseac']}"
            f"（重叠 {cov['overlap']}）= 并集 {cov['union']}，缺 {cov['missing']}"
        )
        if cov["orphans_bcsr"]:
            print(f"  [WARN] 软科存在目录外代码: {cov['orphans_bcsr']}")
            report["anomalies"].append("软科存在目录外代码")
        if cov["orphans_nseac"]:
            print(f"  [WARN] 金平果存在目录外代码: {cov['orphans_nseac']}")
            report["anomalies"].append("金平果存在目录外代码")
        if cov["bcsr"] > cov["catalog_total"]:
            report["anomalies"].append("软科文件数超过目录专业数（可能重复/错挂）")

    # --- 3. 门禁
    if not args.no_gates:
        print("\n== 3. 门禁 ==")
        gates = run_gates()
        report["gates"] = gates
        for g in gates:
            mark = "PASS" if g["ok"] else "FAIL"
            print(f"  [{mark}] {g['gate']} (exit {g['exit']})")
            if not g["ok"]:
                for line in g["tail"]:
                    print(f"         {line}")
                report["anomalies"].append(f"门禁失败: {g['gate']}")

    # --- 4. apply（只在新版确认可用时）
    new_sources = [p for p in report["probes"] if p["new_available"]]
    if args.apply and new_sources:
        print("\n== 4. 抓取新版 ==")
        for p in new_sources:
            spec = SOURCES[p["source"]]
            year = p.get("remote_latest") or local.get(p["source"], 2026)
            cmd_str = spec["fetcher"].format(
                year=year, out=CATALOG / "employment_official" / str(year)
            )
            argv = _build_argv(cmd_str)
            print(f"  -> {spec['name']}: {' '.join(argv[1:])}")
            res = run_gate(argv, f"fetch {p['source']}")
            report["actions"].append(res)
            print(f"     {'OK' if res['ok'] else 'FAIL'}")
            if not res["ok"]:
                report["anomalies"].append(f"抓取失败: {p['source']}")
    elif new_sources and not args.apply:
        print("\n== 4. 发现新版本（未加 --apply，只提示不抓取）==")
        for p in new_sources:
            print(f"  {SOURCES[p['source']]['name']}: {p['detail']}")
            print(
                f"    执行: python {SOURCES[p['source']]['fetcher'].format(year=p.get('remote_latest'), out='<out>')}"
            )
    else:
        print("\n== 4. 无新版本，跳过抓取 ==")

    # --- 汇总
    print("\n== 汇总 ==")
    if report["anomalies"]:
        print(f"  异常 {len(report['anomalies'])} 项:")
        for a in report["anomalies"]:
            print(f"    - {a}")
    else:
        print("  无异常")

    if args.json:
        print("\n" + json.dumps(report, ensure_ascii=False, indent=2))

    unreachable = [p for p in report["probes"] if not p["reachable"]]
    if len(unreachable) == len(report["probes"]):
        return 2
    return 1 if report["anomalies"] else 0


if __name__ == "__main__":
    sys.exit(main())

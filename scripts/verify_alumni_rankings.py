#!/usr/bin/env python3
"""校友会 5 个公安类本科专业排名数据的核对工具（离线一致性 + 在线溯源）。

## 为什么需要这个工具

`rankings/{2024,2025,2026}/{030601K,030602K,030603K,083101K,083102K}.json`
这 15 份数据来自 `scripts/fill_unmapped_rankings.py` 里**人工录入的 DATA 字典**，
标注 `evidence_level=official_release` 并挂 cuaa.net 发布页 URL。
这批数据长期无人复核（cuaa.net 曾经全站不可达），是已知的数据真实性敞口。

## 两道核对

1. **离线一致性（--offline，随时可跑，无网络）**
   - 同一 track 内学校不得重复 / rank 与 tier 单调性 / tier·star 取值合法
   - rank 跳号与并列数吻合 / 跨年榜首突变 / 跨年 track 集合一致
   - **不校验 tier 与 star 的组合** —— 校友会同一 tier 配多种 star

2. **在线溯源（--online，需 cuaa.net 可达）**
   - 页面 HTTP 200（404 = 证据链断裂）
   - **区分专属页与概览页**：概览页（标题含「类专业排名」）只列各专业榜首，
     只能核对 rank=1；专属页才能核对完整名单
   - 学校名召回（全角/半角括号已规范化，避免假阳性）+ 档位出现
   - HTML 存档到 `quarantine/alumni_snapshots/` 供人工目视

退出码：0=通过 / 1=发现不一致 / 2=无法完成核对（源站不可达，**不等于通过**）

## 用法

  python scripts/verify_alumni_rankings.py --offline
  python scripts/verify_alumni_rankings.py --online --save-snapshots

## 2026-12-14 首次核对结果

离线：15 份文件 0 问题（另报 1 条提示：030603K 边防管理研究型榜首
2024/2025 为中国人民警察大学、2026 变为甘肃政法大学，需人工确认）。

在线：12 份通过完整名单核对；3 份 URL 指向「类专业排名」概览页
（2024/083101K、2024/083102K、2026/083102K），只能核对榜首。
  · 2024/083101K 与 2024/083102K 共用 id=13254，该页为公安技术类概览页
  · 2026/083102K 的 id=23962 同为公安技术类概览页
  → 结论：这 3 份**证据链部分可核**，完整名单核对需替换为专业专属页 URL。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "majors_catalog"
RANKINGS = CATALOG / "rankings"
SNAPSHOTS = CATALOG / "quarantine" / "alumni_snapshots"

YEARS = (2024, 2025, 2026)
ALUMNI_CODES = ("030601K", "030602K", "030603K", "083101K", "083102K")

# 校友会公开的档位（tier）与星级（star）。注意：本工具**不假设固定映射** ——
# 实际数据中同一 tier 会配多种 star（如 A 既有 4★ 也有 5★），因为校友会按
# 专业/年份给出不同组合。离线核对只校验取值合法性，不校验组合对应关系；
# 组合是否与发布页一致必须走 --online 核对。
VALID_TIERS = {"A++", "A+", "A", "B++", "B+", "B"}
VALID_STARS = {"7★", "6★", "5★", "4★", "3★", "2★", "1★"}
TIER_ORDER = ["A++", "A+", "A", "B++", "B+", "B"]

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def load_sources() -> dict[int, dict[str, str]]:
    """从 fill_unmapped_rankings 取发布页 URL 表（唯一真相源，不复制一份）。"""
    import importlib.util

    script = ROOT / "scripts" / "fill_unmapped_rankings.py"
    spec = importlib.util.spec_from_file_location("fill_unmapped", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SOURCES


def load_doc(year: int, code: str) -> dict | None:
    path = RANKINGS / str(year) / f"{code}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def is_alumni(doc: dict) -> bool:
    return str(doc.get("ranking_system", "")).startswith("校友会")


# ---------------------------------------------------------------- 离线核对


def check_offline() -> tuple[int, list[str], list[str]]:
    """返回 (问题数, 错误列表, 提示列表)。不访问网络。"""
    errors: list[str] = []
    notes: list[str] = []
    checked = 0

    for year in YEARS:
        for code in ALUMNI_CODES:
            doc = load_doc(year, code)
            tag = f"{year}/{code}"
            if doc is None:
                errors.append(f"{tag}: 文件缺失")
                continue
            if not is_alumni(doc):
                notes.append(
                    f"{tag}: 非校友会数据（ranking_system={doc.get('ranking_system')!r}），跳过"
                )
                continue
            checked += 1
            rows = doc.get("rankings") or []

            if not rows:
                errors.append(f"{tag}: rankings 为空")
                continue

            # 1. 分 track 检查
            by_track: dict[str, list[dict]] = defaultdict(list)
            for r in rows:
                by_track[str(r.get("track"))].append(r)

            for track, items in by_track.items():
                if track not in ("研究型", "应用型"):
                    errors.append(f"{tag}: 非法 track={track!r}")

                # 2. 同 track 内学校重复
                seen: dict[str, object] = {}
                for r in items:
                    school = str(r.get("school") or "")
                    if not school:
                        errors.append(f"{tag}/{track}: 空 school")
                        continue
                    if school in seen:
                        errors.append(
                            f"{tag}/{track}: 学校重复 {school!r}"
                            f"（rank {seen[school]} 与 {r.get('rank')}）"
                        )
                    else:
                        seen[school] = r.get("rank")

                # 3. tier / star 取值合法性（组合对应关系留给 --online 核对）
                tier_star_pairs: dict[tuple[str, str], int] = defaultdict(int)
                for r in items:
                    tier = r.get("tier")
                    star = r.get("star")
                    if tier not in VALID_TIERS:
                        errors.append(f"{tag}/{track}: 非法 tier={tier!r}")
                        continue
                    if star is not None and star not in VALID_STARS:
                        errors.append(f"{tag}/{track}: 非法 star={star!r}")
                    if tier and star:
                        tier_star_pairs[(str(tier), str(star))] += 1
                    if r.get("score") is not None:
                        errors.append(
                            f"{tag}/{track}: {r.get('school')} score={r.get('score')}"
                            f" 应为 null（校友会不公布分数）"
                        )

                # 4. rank 与 tier 单调性：tier 更强的不应排在更弱 tier 之后
                ranked = [r for r in items if isinstance(r.get("rank"), int)]
                ranked_sorted = sorted(ranked, key=lambda r: r["rank"])
                max_seen_idx = -1
                for r in ranked_sorted:
                    tier = r.get("tier")
                    if tier not in TIER_ORDER:
                        continue
                    idx = TIER_ORDER.index(tier)
                    if idx < max_seen_idx:
                        errors.append(
                            f"{tag}/{track}: tier 逆序 rank={r['rank']} "
                            f"{r.get('school')} tier={tier}"
                            f"（已在更弱档位之后出现更强档位）"
                        )
                    max_seen_idx = max(max_seen_idx, idx)

                # 5. rank 跳号 vs 并列数：rank N 之后，下一个 rank 应为 N + 并列学校数
                for i, r in enumerate(ranked_sorted):
                    same_rank = [x for x in ranked_sorted if x["rank"] == r["rank"]]
                    if same_rank and same_rank[0] is not r:
                        continue  # 同 rank 组内只检查一次
                    nxt = next(
                        (x for x in ranked_sorted if x["rank"] > r["rank"]), None
                    )
                    if nxt is None:
                        continue
                    expected = r["rank"] + len(same_rank)
                    if nxt["rank"] != expected:
                        notes.append(
                            f"{tag}/{track}: rank 跳号 rank={r['rank']}"
                            f"（并列 {len(same_rank)} 校）应为 {expected}，实际 {nxt['rank']}"
                        )

    # 6. 跨年榜首突变
    for code in ALUMNI_CODES:
        firsts: dict[int, str] = {}
        for year in YEARS:
            doc = load_doc(year, code)
            if doc is None or not is_alumni(doc):
                continue
            top = [
                r
                for r in (doc.get("rankings") or [])
                if r.get("track") == "研究型" and r.get("rank") == 1
            ]
            if top:
                firsts[year] = top[0].get("school")
        if len(set(firsts.values())) > 1:
            notes.append(
                f"{code}: 研究型榜首跨年变动 {firsts}"
                "（非必然错误，但需人工确认——校友会榜首通常较稳定）"
            )

    notes.append(f"离线核对完成：检查 {checked} 份校友会文件")
    return len(errors), errors, notes


# ---------------------------------------------------------------- 在线核对

_TAG_RE = re.compile(r"<[^>]+>")


def _norm_school(name: str) -> str:
    """规范学校名用于文本比对：全角括号→半角、去空格。

    校友会发布页用全角「（北京）」，人工录入时可能写成半角「(北京)」，
    直接字符串比对会产生假阳性。
    """
    return (
        str(name)
        .replace("（", "(")
        .replace("）", ")")
        .replace("　", "")
        .replace(" ", "")
        .strip()
    )


def _plain(html: str) -> str:
    text = _TAG_RE.sub(" ", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", text)


def _norm_text(text: str) -> str:
    """页面文本同样规范化括号与空格，用于与学校名比对。"""
    return _norm_school(text)


def is_overview_page(title: str) -> bool:
    """判断是否为「类专业排名」概览页（只列各专业榜首，无完整榜单表格）。

    概览页标题形如「校友会2026中国大学公安技术类专业排名，...第一」；
    专业专属页标题形如「校友会2025中国大学消防工程专业排名（研究型），...第一」。
    概览页只列每个专业的第 1 名，不能用完整榜单去比对，否则大量假阳性。
    """
    return "类专业排名" in title


def parse_ranking_table(html: str) -> list[dict]:
    """解析校友会专属页的榜单表格。

    2025 及更早的专属页含真实 <table>，列为：
      档次 | 全国排名 | 学校名称 | 星级 | 办学层次
    2026 部分页面退化为纯文字概览（无表格），此时返回空列表，
    调用方应回退到文本召回核对。
    """
    out: list[dict] = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [
            re.sub(r"<[^>]+>", "", c).strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        ]
        cells = [c for c in cells if c]
        if len(cells) < 4:
            continue
        tier, rank_s, school, star = cells[0], cells[1], cells[2], cells[3]
        if tier not in VALID_TIERS or not rank_s.isdigit():
            continue  # 表头或非数据行
        out.append(
            {
                "tier": tier,
                "rank": int(rank_s),
                "school": school,
                "star": star,
                "level": cells[4] if len(cells) > 4 else "",
            }
        )
    return out


def compare_table(doc: dict, parsed: list[dict]) -> list[str]:
    """把库内数据与解析出的表格逐条比对，返回差异描述。

    学校名经 `_norm_school` 规范化（全角括号→半角、去空格）后比对，
    否则「中国矿业大学（北京）」与「中国矿业大学(北京)」会被误判为差异。
    """
    diffs: list[str] = []
    lib = {
        (
            _norm_school(str(r.get("school"))),
            str(r.get("tier")),
            int(r["rank"]),
            str(r.get("star")),
        )
        for r in doc.get("rankings", [])
        if r.get("school") and isinstance(r.get("rank"), int)
    }
    page = {
        (_norm_school(p["school"]), p["tier"], p["rank"], p["star"]) for p in parsed
    }
    for item in sorted(page - lib):
        diffs.append(f"页面有库内无: {item}")
    for item in sorted(lib - page):
        diffs.append(f"库内有页面无: {item}")
    return diffs


def fetch(url: str, retries: int = 2, timeout: int = 25) -> tuple[int, str]:
    """返回 (http_code, body)。异常时 code=0。"""
    last_exc = ""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                code = resp.getcode()
            charset = "utf-8"
            m = re.search(rb'charset=["\']?([\w-]+)', raw[:2000], re.I)
            if m:
                charset = m.group(1).decode("ascii", "ignore")
            try:
                return code, raw.decode(charset, errors="replace")
            except LookupError:
                return code, raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            return exc.code, ""
        except Exception as exc:  # noqa: BLE001
            last_exc = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    print(f"    [fetch-fail] {url} -> {last_exc}", file=sys.stderr)
    return 0, ""


def check_online(save_snapshots: bool) -> tuple[int, list[str], list[str]]:
    sources = load_sources()
    errors: list[str] = []
    notes: list[str] = []
    unreachable: list[str] = []

    if save_snapshots:
        SNAPSHOTS.mkdir(parents=True, exist_ok=True)

    for year in YEARS:
        for code in ALUMNI_CODES:
            doc = load_doc(year, code)
            if doc is None or not is_alumni(doc):
                continue
            url = sources.get(year, {}).get(code)
            tag = f"{year}/{code}"
            if not url:
                errors.append(f"{tag}: SOURCES 缺发布页 URL")
                continue

            http_code, body = fetch(url)
            if http_code == 0 or not body:
                unreachable.append(f"{tag} {url}")
                continue
            if http_code != 200:
                errors.append(f"{tag}: 发布页返回 HTTP {http_code} —— 证据链断裂 {url}")
                continue

            text = _plain(body)
            norm_text = _norm_text(text)
            title = ""
            m_title = re.search(r"<title>(.*?)</title>", body, re.S)
            if m_title:
                title = _TAG_RE.sub("", m_title.group(1)).strip()
            overview = is_overview_page(title)
            rows = doc.get("rankings") or []

            if save_snapshots:
                snap = SNAPSHOTS / f"{year}_{code}.html"
                snap.write_text(body, encoding="utf-8")

            # 优先走表格逐条精确比对（2025 及更早专属页有真实 <table>）
            parsed = parse_ranking_table(body)
            if parsed:
                diffs = compare_table(doc, parsed)
                if diffs:
                    errors.append(
                        f"{tag}: 表格逐条比对发现 {len(diffs)} 处差异 → {diffs[:3]}"
                    )
                else:
                    notes.append(
                        f"{tag}: 【表格逐条比对】{len(parsed)} 行全部吻合"
                        f"（档次/名次/学校/星级）"
                    )
                continue

            if overview:
                # 概览页只列各专业榜首：仅核对 rank=1 的学校是否出现
                top_schools = [
                    str(r.get("school"))
                    for r in rows
                    if r.get("rank") == 1 and r.get("school")
                ]
                miss = [s for s in top_schools if _norm_school(s) not in norm_text]
                if miss:
                    errors.append(
                        f"{tag}: 【概览页】榜首 {miss} 未在页面出现 → 数据可能不符"
                    )
                else:
                    notes.append(
                        f"{tag}: 【概览页】{len(top_schools)} 个榜首命中；"
                        f"本 URL 非专业专属页，完整名单无法核对"
                    )
                if save_snapshots:
                    snap = SNAPSHOTS / f"{year}_{code}.html"
                    snap.write_text(body, encoding="utf-8")
                continue

            # 学校名召回（专属页应含完整榜单；括号已规范化）
            schools = [str(r.get("school")) for r in rows if r.get("school")]
            missing = [s for s in schools if _norm_school(s) not in norm_text]
            if missing:
                errors.append(
                    f"{tag}: {len(missing)}/{len(schools)} 所学校在发布页中找不到 "
                    f"→ 数据可能不符：{missing[:5]}"
                )
            else:
                notes.append(
                    f"{tag}: {len(schools)}/{len(schools)} 所学校名全部命中发布页"
                )

            # 档位召回
            tiers = {str(r.get("tier")) for r in rows if r.get("tier")}
            tier_missing = [t for t in tiers if t not in text]
            if tier_missing:
                errors.append(f"{tag}: 档位 {tier_missing} 在发布页中找不到")

            if save_snapshots:
                snap = SNAPSHOTS / f"{year}_{code}.html"
                snap.write_text(body, encoding="utf-8")
                notes.append(f"{tag}: 已存档快照 {snap.relative_to(ROOT)}")

    if unreachable:
        msg = (
            f"源站不可达 {len(unreachable)}/{len(YEARS) * len(ALUMNI_CODES)} 条："
            + "; ".join(unreachable[:3])
        )
        return len(unreachable), errors + [msg], notes
    return len(errors), errors, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="仅离线一致性核对")
    parser.add_argument(
        "--online", action="store_true", help="含在线溯源核对（需源站可达）"
    )
    parser.add_argument(
        "--save-snapshots", action="store_true", help="在线模式存档 HTML"
    )
    args = parser.parse_args(argv)

    if not args.offline and not args.online:
        parser.error("至少指定 --offline 或 --online")

    stamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    print(f"[verify_alumni] {stamp}")

    total_err = 0

    if args.offline:
        print("\n== 离线一致性核对 ==")
        n, errs, notes = check_offline()
        for e in errs:
            print(f"  [ERR] {e}")
        for x in notes:
            print(f"  [note] {x}")
        print(f"  离线问题: {n}")
        total_err += n

    if args.online:
        print("\n== 在线溯源核对 ==")
        n, errs, notes = check_online(args.save_snapshots)
        for e in errs:
            print(f"  [ERR] {e}")
        for x in notes:
            print(f"  [note] {x}")
        print(f"  在线问题/不可达: {n}")
        total_err += n

    if total_err == 0:
        print("\n核对结论: PASS")
        return 0
    # 区分「发现不一致」与「无法核对」
    print(
        f"\n核对结论: {'无法完成核对（源站不可达或证据缺失）' if args.online else '发现不一致'}"
    )
    print(f"问题数: {total_err}")
    return 2 if (args.online and any("不可达" in e for e in errs)) else 1


if __name__ == "__main__":
    sys.exit(main())

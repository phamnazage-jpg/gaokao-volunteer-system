#!/usr/bin/env python3
"""为学职平台官方就业文件补充 basicVo 学生评价维度（可核验、非就业率/薪资）。

字段来源：详情页内嵌 `basicVo`（实测 080901 / 2026-12-01 复核）：
  - employment       : 就业情况评价（avgRank 1-5, total 评价人数）
  - overAll          : 综合评价
  - teachingQuality  : 教学质量评价
  - schCondition     : 办学条件评价
  - year             : 调查年份（2025）

这些是平台发布的结构化学生评价，不等同于就业率或薪资，故只写入 `official.rating`，
并在 note 中显式区分；total=0 的项不写入，避免"有评分无样本"的误读。

薪酬指数（`byfzVo.salaryImgVo`）实测仅含 imgId / statsByXk，无结构化数值，
本脚本只记录口径标记 `salary_index_scope`，不写入任何伪造薪酬数值。

默认 dry-run；--apply 才写盘。单专业失败不影响整体，且只在成功后原子替换文件。

用法：
  python scripts/enrich_employment_ratings.py --limit 5
  python scripts/enrich_employment_ratings.py --apply --workers 8
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import pathlib
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from fetch_xz_speciality import BASE, _extract_brace_json, _get  # type: ignore[import-not-found]  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "data" / "majors_catalog" / "employment_official" / "2024"
RATING_KEYS = {
    "employment": "employment",
    "overAll": "overall",
    "teachingQuality": "teaching_quality",
    "schCondition": "school_condition",
}


def _spec_id_from_provenance(doc: dict) -> str | None:
    url = (doc.get("provenance") or {}).get("source_url") or ""
    if not url:
        return None
    qs = parse_qs(urlparse(url).query)
    spec_ids = qs.get("specId")
    return spec_ids[0] if spec_ids else None


def _rating_item(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    total = raw.get("total")
    score = raw.get("avgRank")
    if not isinstance(total, int) or total <= 0:
        return None
    if not isinstance(score, (int, float)) or score <= 0:
        return None
    return {"score": round(float(score), 2), "sample_count": total}


def fetch_ratings(spec_id: str) -> dict:
    html = _get(
        f"{BASE}/speciality/detail.action?specId={spec_id}",
        f"{BASE}/speciality/index.action",
    )
    basic = _extract_brace_json(html, "basicVo") or {}
    ratings: dict[str, object] = {}
    for src_key, out_key in RATING_KEYS.items():
        item = _rating_item(basic.get(src_key))
        if item is not None:
            ratings[out_key] = item
    survey_year = basic.get("year")
    if isinstance(survey_year, str) and survey_year.isdigit():
        ratings["survey_year"] = int(survey_year)

    # 薪酬指数口径标记：有 imgId 才说明平台发布了该维度；statsByXk=True 表示专业类兜底
    byfz = _extract_brace_json(html, "byfzVo") or {}
    salary = byfz.get("salaryImgVo")
    if isinstance(salary, dict) and salary.get("imgId"):
        ratings["salary_index_scope"] = (
            "专业类" if salary.get("statsByXk") else "本专业"
        )
    return ratings


def _atomic_write(path: pathlib.Path, doc: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".rating-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pathlib.Path(tmp).unlink(missing_ok=True)
        raise


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(DEFAULT_DIR))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true", help="覆盖已有 rating 字段")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    target = pathlib.Path(args.dir)
    files = sorted(target.glob("*.json"))
    if args.limit:
        files = files[: args.limit]
    pending = []
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        if not args.force and (doc.get("official") or {}).get("rating"):
            continue
        spec_id = _spec_id_from_provenance(doc)
        if spec_id:
            pending.append((f, doc, spec_id))

    def work(item: tuple[pathlib.Path, dict, str]) -> tuple[pathlib.Path, dict | None, str]:
        path, doc, spec_id = item
        try:
            ratings = fetch_ratings(spec_id)
            if not ratings:
                return path, None, "empty"
            doc.setdefault("official", {})["rating"] = ratings
            note = (doc.get("provenance") or {}).get("note") or ""
            marker = "学生评价维度（employment/overall/teaching_quality/school_condition）为平台发布的用户评价分与评价人数，非就业率或薪资。"
            if marker not in note:
                doc.setdefault("provenance", {})["note"] = (note + marker).strip()
            return path, doc, "ok"
        except Exception as exc:  # 单个失败不中断
            return path, None, f"error:{exc}"

    updated = 0
    errors: list[str] = []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for path, doc, status in ex.map(work, pending):
            if status != "ok" or doc is None:
                if status.startswith("error"):
                    errors.append(f"{path.stem}:{status}")
                continue
            updated += 1
            if args.apply:
                _atomic_write(path, doc)

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(
        json.dumps(
            {
                "mode": mode,
                "files": len(files),
                "pending": len(pending),
                "updated": updated,
                "errors": errors[:10],
                "error_count": len(errors),
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

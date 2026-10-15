#!/usr/bin/env python3
"""rankings/employment 代码漂移清洗（D3-P1 / C1-3）。

漂移现状（2026-10-15 实测）：
- rankings 主文件 770 个：687 个 official_release（软科官方）+ 83 个 seed_estimated 残留
  · 73 个是 K/T 后缀漂移（如 081402T vs 目录 081402），其归一目标已是软科 official_release
  · 8 个归一后仍不在 national/2024.json（目录自身缺口：080911TK 网络空间安全等）
  · 2 个无后缀漂移（080911K/080911T 指向同一专业）
- employment 247 个：117 个 K/T 归一命中、9 个归一后仍不在目录

处理策略：
- 归一命中且目标已是 official_release 的 rankings 漂移文件 → 删除（数据已被官方版取代）
- 归一命中目标的 employment 文件 → 重命名到目录代码
- 归一后仍不在目录的 → 移入 quarantine/ 区并标 catalog_outside，不参与证据化主链

用法：
  python scripts/clean_catalog_drift.py --dry-run
  python scripts/clean_catalog_drift.py --apply
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIONAL = ROOT / "data" / "majors_catalog" / "national" / "2024.json"
RANKINGS = ROOT / "data" / "majors_catalog" / "rankings" / "2024"
EMPLOYMENT = ROOT / "data" / "majors_catalog" / "employment" / "2024"
QUARANTINE = ROOT / "data" / "majors_catalog" / "quarantine" / "2024"


def _norm(code: str) -> str:
    """去掉 K/T 方向后缀，得到 6 位主干。"""
    return code.replace("K", "").replace("T", "")


def _load_catalog_codes() -> tuple[set[str], dict[str, str]]:
    national = json.loads(NATIONAL.read_text(encoding="utf-8"))
    codes = {m["code"] for m in national["majors"]}
    normed: dict[str, str] = {}
    for c in sorted(codes):
        normed.setdefault(_norm(c), c)
    return codes, normed


def _level(path: Path) -> str:
    try:
        return json.loads(path.read_text(encoding="utf-8"))["provenance"][
            "evidence_level"
        ]
    except Exception:  # noqa: BLE001
        return "unknown"


def clean_rankings(codes: set[str], normed: dict[str, str], apply: bool) -> dict:
    stats = {"deleted": 0, "quarantined": 0, "kept": 0}
    for f in sorted(RANKINGS.glob("*.json")):
        if f.stem.endswith("_moe"):
            stats["kept"] += 1
            continue
        code = f.stem
        if code in codes:
            stats["kept"] += 1
            continue
        target = normed.get(_norm(code))
        if target and target != code and (RANKINGS / f"{target}.json").exists():
            if _level(RANKINGS / f"{target}.json") == "official_release":
                # 漂移文件的归一目标已是官方数据 → 删除漂移副本
                if apply:
                    f.unlink()
                stats["deleted"] += 1
                print(
                    f"  [del] rankings {code}.json → 归一目标 {target} 已是 official_release"
                )
                continue
        if target and target != code:
            # 归一目标存在但不是 official → 改名到目标
            dst = RANKINGS / f"{target}.json"
            if apply:
                shutil.move(str(f), str(dst))
            stats["kept"] += 1
            print(f"  [mv] rankings {code}.json → {target}.json")
            continue
        # 目录外：隔离
        if apply:
            QUARANTINE.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(QUARANTINE / f.name))
        stats["quarantined"] += 1
        print(f"  [quarantine] rankings {code}.json（不在 national 目录）")
    return stats


def clean_employment(codes: set[str], normed: dict[str, str], apply: bool) -> dict:
    stats = {"renamed": 0, "quarantined": 0, "kept": 0}
    for f in sorted(EMPLOYMENT.glob("*.json")):
        code = f.stem
        if code in codes:
            stats["kept"] += 1
            continue
        target = normed.get(_norm(code))
        if target and target != code and not (EMPLOYMENT / f"{target}.json").exists():
            if apply:
                shutil.move(str(f), str(EMPLOYMENT / f"{target}.json"))
            stats["renamed"] += 1
            print(f"  [mv] employment {code}.json → {target}.json")
            continue
        if target and target != code:
            # 目标已存在：删除漂移副本（麦可思同名专业重复抓取）
            if apply:
                f.unlink()
            stats["kept"] += 1
            print(f"  [del] employment {code}.json → 归一目标 {target} 已存在")
            continue
        if apply:
            QUARANTINE.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(QUARANTINE / f"employment_{f.name}"))
        stats["quarantined"] += 1
        print(f"  [quarantine] employment {code}.json（不在 national 目录）")
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    apply = args.apply and not args.dry_run

    codes, normed = _load_catalog_codes()
    print(f"[clean_drift] catalog_codes={len(codes)} apply={apply}")
    r = clean_rankings(codes, normed, apply)
    e = clean_employment(codes, normed, apply)
    print(f"[clean_drift] rankings={r} employment={e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

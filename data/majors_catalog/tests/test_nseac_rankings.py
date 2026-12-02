"""金平果（中评榜）本科专业排名旁路数据门禁。

金平果榜单与软科 BCSR 学科口径不同，独立存放于 rankings_nseac/<year>/，
不覆盖主榜。本测试防止：空榜单、伪造分数、证据缺失、代码漂移。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NSEAC_DIR = ROOT / "data" / "majors_catalog" / "rankings_nseac" / "2026"
NATIONAL = ROOT / "data" / "majors_catalog" / "national" / "2026.json"
MIN_FILES = 400


def _docs() -> list[tuple[str, dict]]:
    if not NSEAC_DIR.is_dir():
        return []
    return [
        (f.stem, json.loads(f.read_text(encoding="utf-8")))
        for f in sorted(NSEAC_DIR.glob("*.json"))
    ]


def test_nseac_coverage() -> None:
    docs = _docs()
    assert len(docs) >= MIN_FILES, f"金平果 2026 覆盖不足：{len(docs)} < {MIN_FILES}"


def test_nseac_records_have_real_rankings() -> None:
    empty = [code for code, d in _docs() if not d.get("rankings")]
    assert empty == [], f"以下金平果文件无排名条目: {empty[:20]}"


def test_nseac_does_not_fabricate_scores() -> None:
    """金平果只公布等级，不公布分数；score 必须为 null。"""
    bad = []
    for code, doc in _docs():
        for r in doc.get("rankings", []):
            if r.get("score") is not None:
                bad.append(f"{code}:{r.get('school')}")
                break
    assert bad == [], f"金平果榜单不得编造分数: {bad[:10]}"


def test_nseac_provenance_and_identity() -> None:
    national = json.loads(NATIONAL.read_text(encoding="utf-8"))
    names = {m["code"]: m["name"] for m in national.get("majors", [])}
    broken = []
    for code, doc in _docs():
        p = doc.get("provenance") or {}
        missing = [
            k for k in ("evidence_level", "publisher", "source_url", "verified_by")
            if not p.get(k)
        ]
        if p.get("evidence_level") != "official_release":
            missing.append("level")
        if doc.get("major_code") != code:
            missing.append("code")
        if names.get(code) and doc.get("major_name") != names[code]:
            missing.append("name")
        if missing:
            broken.append(f"{code}:{missing}")
    assert broken == [], f"金平果数据证据/身份异常: {broken[:10]}"


def test_nseac_is_official_release_with_url() -> None:
    for code, doc in _docs():
        url = (doc.get("provenance") or {}).get("source_url", "")
        assert "nseac.com" in url, f"{code}: source_url 非金平果官方站: {url}"

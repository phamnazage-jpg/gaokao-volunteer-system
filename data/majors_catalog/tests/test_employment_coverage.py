"""就业官方数据覆盖与质量门禁（2026-11 批量扩展后）。

背景：
- 学职平台（教育部学生服务与素质发展中心）是专业级就业维度的官方来源；
- 2026-10 前仅 194/692 专业有官方数据，2026-11 批量扩展后应显著覆盖；
- 官方不公布专业级直接就业率与薪资，故不得在官方文件中出现这两项。

本测试防止：覆盖回退、空文件冒充数据、证据字段缺失、伪薪资字段。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OFFICIAL_DIR = ROOT / "data" / "majors_catalog" / "employment_official" / "2024"
NATIONAL_2026 = ROOT / "data" / "majors_catalog" / "national" / "2026.json"
MIN_COVERAGE = 600  # 883 专业中至少 600 个可匹配学职平台并有实质数据


def _official_docs() -> list[tuple[str, dict]]:
    if not OFFICIAL_DIR.is_dir():
        return []
    return [
        (f.stem, json.loads(f.read_text(encoding="utf-8")))
        for f in sorted(OFFICIAL_DIR.glob("*.json"))
    ]


def test_official_coverage_is_substantial() -> None:
    docs = _official_docs()
    assert len(docs) >= MIN_COVERAGE, (
        f"官方就业数据覆盖不足：{len(docs)} < {MIN_COVERAGE}"
    )


def test_official_files_have_substantive_data() -> None:
    empties = []
    for code, doc in _official_docs():
        off = doc.get("official") or {}
        substantial = bool(
            off.get("employment_satisfaction")
            or off.get("occupation_directions")
            or off.get("expected_directions")
            or off.get("entrepreneurship_industries")
            or off.get("postgraduate_majors")
        )
        if not substantial:
            empties.append(code)
    assert empties == [], f"以下官方就业文件无任何实质数据: {empties[:20]}"


def test_official_files_have_complete_provenance() -> None:
    broken = []
    for code, doc in _official_docs():
        p = doc.get("provenance") or {}
        missing = [
            k for k in ("evidence_level", "publisher", "source_url", "verified_by")
            if not p.get(k)
        ]
        if p.get("evidence_level") != "official_release":
            missing.append("evidence_level=official_release")
        if missing:
            broken.append(f"{code}:{missing}")
    assert broken == [], f"官方就业数据证据字段缺失: {broken[:10]}"


def test_official_files_do_not_fabricate_salary_or_employment_rate() -> None:
    fabricated = []
    for code, doc in _official_docs():
        off = doc.get("official") or {}
        for key in ("salary", "avg_salary", "employment_rate"):
            if key in off:
                fabricated.append(f"{code}:{key}")
    assert fabricated == [], f"官方维度不得含伪薪资/就业率字段: {fabricated[:10]}"


def test_official_codes_align_with_national_catalog() -> None:
    if not NATIONAL_2026.exists():
        return
    national = json.loads(NATIONAL_2026.read_text(encoding="utf-8"))
    known = {m["code"] for m in national.get("majors", [])}
    # 允许少量历史快照代码（2024 版）不在 2026 目录中
    docs = _official_docs()
    unknown = [code for code, _ in docs if code not in known]
    assert len(unknown) <= 40, f"大量就业文件代码不在 2026 国家目录中: {unknown[:20]}"


def test_low_sample_satisfaction_keeps_sample_count() -> None:
    """低样本评分必须在数据层保留样本量，前端才能给出置信度警示。"""
    broken = []
    for code, doc in _official_docs():
        sat = (doc.get("official") or {}).get("employment_satisfaction")
        if not sat:
            continue
        n = sat.get("sample_count")
        if not isinstance(n, int) or n < 1:
            broken.append(f"{code}:sample_count={n!r}")
        if sat.get("weighted_avg") is None:
            broken.append(f"{code}:weighted_avg 缺失")
    assert broken == [], f"满意度记录缺少可核验样本量: {broken[:10]}"


def test_student_rating_is_verifiable_and_not_mislabelled() -> None:
    """basicVo 学生评价必须带样本量，不得伪装成薪资或就业率。"""
    broken = []
    rated = 0
    for code, doc in _official_docs():
        rating = (doc.get("official") or {}).get("rating")
        if not isinstance(rating, dict):
            continue
        item = rating.get("employment")
        if isinstance(item, dict) and (item.get("sample_count") or 0) > 0:
            rated += 1
        for key in ("employment", "overall", "teaching_quality", "school_condition"):
            entry = rating.get(key)
            if entry is None:
                continue
            n, score = entry.get("sample_count"), entry.get("score")
            if not isinstance(n, int) or n < 1:
                broken.append(f"{code}:{key}.sample_count={n!r}")
            if not isinstance(score, (int, float)) or not 0 < score <= 5:
                broken.append(f"{code}:{key}.score={score!r}")
        for key in ("salary", "avg_salary", "salary_index", "employment_rate"):
            if key in rating:
                broken.append(f"{code}:rating.{key} 不得存在")
        scope = rating.get("salary_index_scope")
        if scope is not None and scope not in ("本专业", "专业类"):
            broken.append(f"{code}:salary_index_scope={scope!r}")
    assert rated >= 500, f"学生评价维度覆盖不足: {rated} < 500"
    assert broken == [], f"学生评价维度字段异常: {broken[:10]}"


def test_xz_catalog_snapshot_is_versioned() -> None:
    """学职平台目录缓存被 .gitignore 忽略，需版本化快照保证扩展可复现。"""
    snapshot = (
        ROOT
        / "data"
        / "majors_catalog"
        / "cache"
        / "xz_catalog_2026-10-15.json"
    )
    assert snapshot.exists(), f"缺少学职平台目录快照: {snapshot}"
    data = json.loads(snapshot.read_text(encoding="utf-8"))
    assert len(data) >= 1700, f"快照条目不足: {len(data)}"
    broken = [k for k, v in data.items() if not v.get("specId") or not v.get("zymc")]
    assert broken == [], f"快照条目缺少 specId/zymc: {broken[:5]}"

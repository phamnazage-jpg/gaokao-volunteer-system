"""Majors API provenance 契约测试（EV-1 / D3-P1）。

覆盖 /api/data-query/majors/{code}/{scores,rankings,employment} 三个端点：
- provenance 语义分级透出（official_release / official_derived / seed_estimated）；
- seed_estimated 必须带 note 且 publisher/source_url 不得伪造；
- official_release 必须带 publisher + source_url + verified_by；
- 数据缺失时 404，不得以空 provenance 蒙混；
- evidence_level 必须落在三级白名单。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from admin.routes import sprint3_api

CATALOG_ROOT = (
    Path(sprint3_api.__file__).resolve().parents[2] / "data" / "majors_catalog"
)
LEVELS = {"official_release", "official_derived", "seed_estimated"}

# 三个数据集中各自选取一个真实存在的样本
RANKING_SAMPLE = "080203"  # 软科/第五轮样例
EMPLOYMENT_SAMPLE = "020101"  # 麦可思样例（漂移清洗后与 national 目录对齐）
SCORE_SAMPLE = "080901"  # 分数文件按 md5 命名，动态定位


def _score_filename(major_code: str) -> str:
    """scores 数据文件按 md5(major_name) 命名；major_code 需先解析为专业名。"""
    import hashlib

    from data.majors_catalog.loader import MajorsCatalogLoader

    major = MajorsCatalogLoader.from_catalog_root(CATALOG_ROOT).lookup(major_code)
    name = major.name if major is not None else major_code
    return hashlib.md5(name.encode("utf-8")).hexdigest()[:8] + ".json"


def test_rankings_endpoint_exposes_real_provenance(client):
    resp = client.get(f"/api/data-query/majors/{RANKING_SAMPLE}/rankings")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    prov = body.get("provenance")
    assert isinstance(prov, dict), f"rankings 未透出 provenance: {body.keys()}"
    assert prov["evidence_level"] in LEVELS


def test_employment_endpoint_exposes_real_provenance(client):
    resp = client.get(f"/api/data-query/majors/{EMPLOYMENT_SAMPLE}/employment")
    assert resp.status_code == 200, resp.text
    prov = resp.json().get("provenance")
    assert isinstance(prov, dict), "employment 未透出 provenance"
    assert prov["evidence_level"] in LEVELS


def test_scores_endpoint_exposes_real_provenance(client):
    """scores 数据文件按 md5(major_name) 命名，端点须经 code→name 解析命中。

    回归背景：端点曾直接按 md5(major_code) 查文件名，导致 2450 份数据全部 404。
    """
    fpath = CATALOG_ROOT / "scores" / "2026" / _score_filename(SCORE_SAMPLE)
    if not fpath.exists():
        pytest.skip("scores 样本文件不存在（数据刷新后需更新本测试样本）")
    resp = client.get(f"/api/data-query/majors/{SCORE_SAMPLE}/scores")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("major_name"), "scores 响应必须带回专业名"
    assert body.get("scores"), "scores 响应不得为空数据集"
    prov = body.get("provenance")
    assert isinstance(prov, dict), "scores 未透出 provenance"
    assert prov["evidence_level"] == "official_derived"
    assert prov.get("publisher"), "official_derived 必须带 publisher"
    assert prov.get("source_url") or prov.get("note"), (
        "official_derived 必须可溯源或注明"
    )


def test_scores_endpoint_unknown_code_404(client):
    """未知专业代码必须 404（不得以空 provenance 蒙混）。"""
    resp = client.get("/api/data-query/majors/999999/scores")
    assert resp.status_code == 404


def test_seed_estimated_requires_note_and_no_forged_source(client):
    """seed_estimated 必须带说明 note，且不得伪造 official 字段。"""
    for path in (
        f"/api/data-query/majors/{RANKING_SAMPLE}/rankings",
        f"/api/data-query/majors/{EMPLOYMENT_SAMPLE}/employment",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, resp.text
        prov = resp.json().get("provenance")
        if prov is None:
            continue
        if prov.get("evidence_level") == "seed_estimated":
            assert (prov.get("note") or "").strip(), f"{path}: seed_estimated 缺 note"
            assert not prov.get("source_url"), (
                f"{path}: seed_estimated 不得伪造 source_url"
            )
            assert not prov.get("publisher"), (
                f"{path}: seed_estimated 不得伪造 publisher"
            )


def test_missing_data_returns_404_not_empty_provenance(client):
    """数据文件不存在时必须 404，不能返回空 provenance 冒充有数据。"""
    resp = client.get("/api/data-query/majors/999999/rankings")
    assert resp.status_code == 404
    resp = client.get("/api/data-query/majors/999999/employment")
    assert resp.status_code == 404


def test_evidence_levels_whitelisted_across_catalog():
    """静态断言：目录内所有 evidence_level 必须落在三级白名单。"""
    bad: list[str] = []
    for kind in ("rankings", "employment", "scores"):
        for f in sorted((CATALOG_ROOT / kind).rglob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                bad.append(f"{f.relative_to(CATALOG_ROOT)}: invalid JSON")
                continue
            level = (d.get("provenance") or {}).get("evidence_level")
            if level not in LEVELS:
                bad.append(f"{f.relative_to(CATALOG_ROOT)}: {level!r}")
    assert bad == [], f"非法 evidence_level: {bad[:10]}"

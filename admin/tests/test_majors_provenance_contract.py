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


def test_rankings_endpoint_keeps_bcsr_fields(client):
    """软科官方文件不得在 API 层丢掉 ranking_system / discipline_code / prev_rank。

    回归背景：官方文件用 ranking_system 而非 source，旧实现导致 source 恒为空串，
    且 prev_rank（名次变化）被静默丢弃。
    """
    resp = client.get("/api/data-query/majors/100601K/rankings?year=2024")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["source"], "官方榜单来源不得退化为空串"
    assert body["ranking_system"], "必须透出榜单体系名称"
    assert body["discipline_code"] == "1006"
    first = body["rankings"][0]
    assert "prev_rank" in first, "必须透出上年名次（含 null）"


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
    for kind in ("rankings", "employment", "scores", "employment_official"):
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


# ---- 官方维度（学职平台）双证据契约：official 与估算 metrics 严格分离 ----

OFFICIAL_SAMPLE = "080901"  # 官方维度样本（学职平台有数据）


def _fetch_employment(client, code: str) -> dict:
    resp = client.get(f"/api/data-query/majors/{code}/employment")
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_official_dimension_has_valid_provenance(client):
    """official 维度存在时必须透出 official_release + publisher + source_url。"""
    body = _fetch_employment(client, OFFICIAL_SAMPLE)
    official = body.get("official")
    assert official is not None, "该专业无官方维度数据"
    prov = official.get("provenance")
    assert isinstance(prov, dict), "official 必须带 provenance"
    assert prov["evidence_level"] == "official_release"
    assert prov.get("publisher"), "official_release 必须带 publisher"
    assert prov.get("source_url"), "official_release 必须带 source_url"
    assert (prov.get("note") or "").strip(), "official_release 必须带口径 note"


def test_official_separated_from_estimated_metrics(client):
    """双证据严格分离：估算 metrics 与官方维度各自独立、级不同。

    反虚假完成铁律：不得把官方维度混进估算 metrics，也不得为凑绿改
    evidence_level。测试样本的估算仍为 seed_estimated，官方为 official_release。
    """
    body = _fetch_employment(client, OFFICIAL_SAMPLE)
    official = body.get("official")
    assert official is not None, "该专业无官方维度数据"
    assert body["provenance"]["evidence_level"] == "seed_estimated", (
        "官方维度引入后不得改动估算证据级（仍应为 seed_estimated）"
    )
    assert official["provenance"]["evidence_level"] == "official_release"


def test_official_dimension_excludes_unavailable_metrics(client):
    """官方维度不得伪造薪酬/直接就业率——这两项官方不公布，须保持缺席。"""
    body = _fetch_employment(client, OFFICIAL_SAMPLE)
    official = body.get("official")
    assert official is not None, "该专业无官方维度数据"
    # 官方维度字段白名单：不得出现 salary / employment_rate 伪字段
    assert "salary" not in official and "employment_rate" not in official
    # 就业满意度为 1-5 分制评分，不得被解读为就业率（语义字段名为 satisfaction）


# ---- 身份完整性：官方文件不得挂到错误的专业代码下（年际代码漂移回归） ----

# 教育部对同一代码的年际更名（同一专业身份，非错挂）。仅允许此处列出的差异化。
KNOWN_RENAMES = {
    "082009T": {"旧名": "无人机系统工程", "现名": "无人驾驶航空器系统工程"},
}


def test_official_files_are_identity_consistent():
    """官方维度文件 major_name 必须与其专业代码对应专业的名称一致。

    回归背景：学职平台专业目录存在年际代码漂移（如本地 081801=飞行器设计与工程，
    而学职 081801=交通运输），早期 importer 仅按代码匹配，导致 35 份官方数据被
    挂到错误专业下。必须以「专业名称」为身份匹配依据。
    """
    est_dir = CATALOG_ROOT / "employment" / "2024"
    off_dir = CATALOG_ROOT / "employment_official" / "2024"
    if not off_dir.exists():
        pytest.skip("官方维度目录不存在")
    mismatches: list[str] = []
    for est in sorted(est_dir.glob("*.json")):
        code = est.stem
        off = off_dir / f"{code}.json"
        if not off.exists():
            continue
        local_name = json.loads(est.read_text(encoding="utf-8")).get("major_name")
        off_name = json.loads(off.read_text(encoding="utf-8")).get("major_name")
        if local_name == off_name:
            continue
        renamed = KNOWN_RENAMES.get(code, {})
        if renamed.get("旧名") == local_name and renamed.get("现名") == off_name:
            continue
        mismatches.append(f"{code}: 本地={local_name!r} 官方={off_name!r}")
    assert mismatches == [], (
        "官方维度文件与专业代码身份不一致（代码漂移错挂）: "
        + "; ".join(mismatches[:10])
    )


# ---- 仅官方数据分支：2026-11 批量扩展后多数专业无估算指标 ----

OFFICIAL_ONLY_SAMPLE = "010101"  # 哲学：学职平台有官方数据，无麦可思估算文件


def test_employment_official_only_returns_200_with_empty_estimated_metrics(client):
    """只有官方维度时接口须返回 200，估算指标全部留空，不得编造。"""
    ofpath = CATALOG_ROOT / "employment_official" / "2024" / f"{OFFICIAL_ONLY_SAMPLE}.json"
    estpath = CATALOG_ROOT / "employment" / "2024" / f"{OFFICIAL_ONLY_SAMPLE}.json"
    if not ofpath.exists() or estpath.exists():
        pytest.skip("该样本不满足仅官方数据条件")
    body = _fetch_employment(client, OFFICIAL_ONLY_SAMPLE)
    assert body["official"] is not None
    assert body["official"]["provenance"]["evidence_level"] == "official_release"
    # 估算区必须为空，顶层证据亦为空；官方证据只在 official.provenance
    assert all(v is None for v in body["metrics"].values()), body["metrics"]
    assert body.get("provenance") is None
    assert body["top_industries"] == [] and body["top_employers"] == []

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEVELS = {"official_release", "official_derived", "seed_estimated"}
KINDS = ("rankings", "employment", "scores")


def _all_files():
    for kind in KINDS:
        base = ROOT / kind
        if base.is_dir():
            yield from sorted(base.rglob("*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", KINDS)
def test_every_file_has_provenance(kind: str):
    base = ROOT / kind
    files = sorted(base.rglob("*.json")) if base.is_dir() else []
    missing = [f for f in files if not isinstance(_load(f).get("provenance"), dict)]
    assert not missing, (
        f"{len(missing)} files missing provenance: {[str(f) for f in missing[:3]]}"
    )


@pytest.mark.parametrize("kind", KINDS)
def test_evidence_level_is_valid(kind: str):
    base = ROOT / kind
    files = sorted(base.rglob("*.json")) if base.is_dir() else []
    for f in files:
        prov = _load(f)["provenance"]
        assert prov.get("evidence_level") in LEVELS, (
            f"{f}: bad level {prov.get('evidence_level')!r}"
        )


def test_official_release_has_full_fields():
    for f in _all_files():
        prov = _load(f)["provenance"]
        if prov.get("evidence_level") == "official_release":
            for k in ("publisher", "source_url", "verified_by"):
                assert prov.get(k), f"{f}: official_release missing {k}"


def test_seed_estimated_has_note():
    for f in _all_files():
        prov = _load(f)["provenance"]
        if prov.get("evidence_level") == "seed_estimated":
            assert prov.get("note"), f"{f}: seed_estimated missing note"


def test_seed_estimated_note_must_disclaim_official():
    """防把样例数据当官方：note 必须含免责措辞，否则消费者会误读 source 字段。

    rankings/employment 历史上 source 写「教育部第五轮学科评估」「麦可思…报告」，
    但 evidence_level=seed_estimated（未核验）；若 note 不含免责，前端/报告只会
    展示 source 而形成事实上的虚假官方背书。
    """
    # 免责措辞白名单：既覆盖早期样例数据（样例/示意/待官方），
    # 也覆盖第五轮 moe 数据的强免责（未对外公开发布/网络整理版本/不作为录取依据）
    disclaimers = (
        "未核验",
        "未官方核验",
        "待官方",
        "样例",
        "示意",
        "未对外公开发布",
        "网络整理版本",
        "不作为录取依据",
        "仅供参考",
    )
    for f in _all_files():
        prov = _load(f)["provenance"]
        if prov.get("evidence_level") != "seed_estimated":
            continue
        note = str(prov.get("note") or "")
        assert any(d in note for d in disclaimers), (
            f"{f}: seed_estimated note 缺少免责措辞（需含 {disclaimers} 之一），"
            f"当前 note={note!r}"
        )


def test_official_levels_must_declare_source():
    """official_release / official_derived 必须有可追溯的来源声明。"""
    for f in _all_files():
        prov = _load(f)["provenance"]
        if prov.get("evidence_level") in ("official_release", "official_derived"):
            assert prov.get("declared_source") or prov.get("source_url"), (
                f"{f}: {prov['evidence_level']} 缺少 declared_source/source_url"
            )

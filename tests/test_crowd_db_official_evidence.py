from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_crowd_db_official_evidence.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("official_evidence_gate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_province(root: Path, name: str, payload: dict[str, Any]) -> None:
    (root / f"{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def test_gate_passes_on_real_data():
    module = _load_module()
    counts, problems = module.check(module.DEFAULT_ROOT)
    assert problems == []
    # D2 完成后 31 省均已补结构化 official_evidence → cross_checked
    assert counts.get("cross_checked", 0) >= 1
    assert counts.get("manual", 0) == 0


def test_gate_flags_official_claim_without_evidence(tmp_path: Path):
    module = _load_module()
    _write_province(tmp_path, "某省", {"province": "某省", "source_type": "official_release"})

    counts, problems = module.check(tmp_path)

    assert counts == {"manual": 1}
    assert any("official_evidence" in p for p in problems)


def test_gate_flags_incomplete_evidence(tmp_path: Path):
    module = _load_module()
    _write_province(
        tmp_path,
        "某省",
        {
            "province": "某省",
            "source_type": "official_release",
            "official_evidence": {"url": "ftp://bad"},
        },
    )

    _counts, problems = module.check(tmp_path)

    assert problems, "不完整 evidence 必须被标记"


def test_gate_passes_with_complete_evidence(tmp_path: Path):
    module = _load_module()
    _write_province(
        tmp_path,
        "某省",
        {
            "province": "某省",
            "source_type": "official_release",
            "official_evidence": {
                "publisher": "某省教育考试院",
                "url": "https://example.gov.cn/2026",
                "doc_title": "2026 招生规定",
                "fetched_at": "2026-09-22",
                "verified_by": "reviewer",
                "fields_verified": ["score_distribution", "score_ranges"],
            },
        },
    )

    counts, problems = module.check(tmp_path)

    assert problems == []
    assert counts == {"official": 1}
    assert module.main(["--root", str(tmp_path)]) == 0


def test_gate_flags_official_without_recommendation_coverage(tmp_path: Path):
    """D3：声明 official_release 但证据只覆盖 score_distribution（推荐项未覆盖）必须 FAIL。"""
    module = _load_module()
    _write_province(
        tmp_path,
        "某省",
        {
            "province": "某省",
            "source_type": "official_release",
            "official_evidence": {
                "publisher": "某省教育考试院",
                "url": "https://example.gov.cn/2026",
                "doc_title": "2026 招生规定",
                "fetched_at": "2026-09-22",
                "verified_by": "reviewer",
                "fields_verified": ["score_distribution"],
            },
        },
    )

    counts, problems = module.check(tmp_path)

    assert counts == {"cross_checked": 1}
    assert any("推荐项" in p for p in problems)

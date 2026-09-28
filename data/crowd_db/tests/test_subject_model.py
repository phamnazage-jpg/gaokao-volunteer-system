from __future__ import annotations

import json
from pathlib import Path

from data.crowd_db.risk_report import normalize_subjects

ROOT = Path(__file__).resolve().parents[1]
VALID_MODES = {"phys_history", "comprehensive", "arts_science"}


def _load(slug: str) -> dict:
    return json.loads((ROOT / f"{slug}.json").read_text(encoding="utf-8"))


def test_all_provinces_have_valid_subject_mode():
    for path in sorted(ROOT.glob("*.json")):
        if path.name.startswith("special"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        sd = data.get("score_distribution") or {}
        normalized = normalize_subjects(sd)
        assert normalized["mode"] in VALID_MODES, path.name
        assert normalized["labels"], path.name


def test_comprehensive_and_arts_science_use_new_keys():
    beijing = _load("beijing")["score_distribution"]
    assert beijing["mode"] == "comprehensive"
    assert set(beijing["subjects"]) == {"综合"}

    xinjiang = _load("xinjiang")["score_distribution"]
    assert xinjiang["mode"] == "arts_science"
    assert set(xinjiang["subjects"]) == {"理科", "文科"}

    xizang = _load("xizang")["score_distribution"]
    assert xizang["mode"] == "arts_science"
    assert set(xizang["subjects"]) == {"理工", "文史"}

    guangdong = _load("guangdong")["score_distribution"]
    assert guangdong["mode"] == "phys_history"
    assert {"物理", "历史"}.issubset(guangdong["subjects"])


def test_normalize_subjects_backward_compatible():
    legacy = {
        "subjects": {
            "物理": {"bachelor_score_line": 400},
            "历史": {"bachelor_score_line": 446},
        }
    }
    assert normalize_subjects(legacy) == {
        "mode": "phys_history",
        "labels": ["物理", "历史"],
    }
    assert normalize_subjects({"subjects": {"综合": {}}})["mode"] == "comprehensive"
    assert normalize_subjects(None)["mode"] == "phys_history"

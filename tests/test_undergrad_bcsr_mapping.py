"""本科专业类 → 软科 BCSR 一级学科映射表完整性测试（EV-2 / D3-P1）。

防漂移：
- 92 个本科专业类必须全覆盖（与 national/2024.json 对齐）；
- 每条映射必须有非空 rationale（逐条人工依据，用户 2026-10-15 决策）；
- bcsr_code 必须是软科 2024 榜单真实存在的学科代码；
- 软科 94 个学科代码白名单硬编码，防止拼写漂移。
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAPPING = (
    PROJECT_ROOT / "data" / "majors_catalog" / "mappings" / "undergrad_to_bcsr.json"
)
NATIONAL = PROJECT_ROOT / "data" / "majors_catalog" / "national" / "2024.json"

# 软科 BCSR 2024 全部 94 个一级学科代码（2026-10-15 实测索引页解析）
BCSR_CODES = {
    "0101",
    "0201",
    "0202",
    "0301",
    "0302",
    "0303",
    "0304",
    "0305",
    "0401",
    "0402",
    "0403",
    "0501",
    "0502",
    "0503",
    "0601",
    "0602",
    "0603",
    "0701",
    "0702",
    "0703",
    "0704",
    "0705",
    "0706",
    "0707",
    "0708",
    "0709",
    "0710",
    "0711",
    "0712",
    "0713",
    "0714",
    "0801",
    "0802",
    "0803",
    "0804",
    "0805",
    "0806",
    "0807",
    "0808",
    "0809",
    "0810",
    "0811",
    "0812",
    "0813",
    "0814",
    "0815",
    "0816",
    "0817",
    "0818",
    "0819",
    "0820",
    "0821",
    "0822",
    "0823",
    "0824",
    "0825",
    "0826",
    "0827",
    "0828",
    "0829",
    "0830",
    "0831",
    "0832",
    "0833",
    "0835",
    "0836",
    "0837",
    "0839",
    "0901",
    "0902",
    "0903",
    "0904",
    "0905",
    "0906",
    "0907",
    "0908",
    "0909",
    "1001",
    "1002",
    "1003",
    "1004",
    "1005",
    "1006",
    "1007",
    "1008",
    "1009",
    "1011",
    "1201",
    "1202",
    "1203",
    "1204",
    "1205",
    "1301",
    "1403",
}


def _load() -> tuple[dict, list[dict]]:
    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    national = json.loads(NATIONAL.read_text(encoding="utf-8"))
    return mapping, national["majors"]


def test_all_92_undergrad_categories_mapped() -> None:
    mapping, majors = _load()
    cats = {m["category"] for m in majors}
    mapped = {x["undergrad_category"] for x in mapping["mappings"]}
    assert cats == mapped, (
        f"未映射: {sorted(cats - mapped)}; 多余: {sorted(mapped - cats)}"
    )


def test_every_mapping_has_rationale() -> None:
    mapping, _ = _load()
    missing = [
        x["undergrad_category"]
        for x in mapping["mappings"]
        if not str(x.get("rationale") or "").strip()
    ]
    assert missing == [], f"缺人工依据: {missing}"


def test_bcsr_codes_valid() -> None:
    mapping, _ = _load()
    bad = [
        (x["undergrad_category"], x["bcsr_code"])
        for x in mapping["mappings"]
        if x["bcsr_code"] is not None and x["bcsr_code"] not in BCSR_CODES
    ]
    assert bad == [], f"软科 2024 榜单不存在的学科代码: {bad}"


def test_none_confidence_mappings_have_no_code() -> None:
    mapping, _ = _load()
    bad = [
        x["undergrad_category"]
        for x in mapping["mappings"]
        if x.get("confidence") == "none" and x.get("bcsr_code") is not None
    ]
    assert bad == [], f"confidence=none 却指定了 bcsr_code: {bad}"


def test_confidence_levels_whitelisted() -> None:
    mapping, _ = _load()
    allowed = set(mapping["_meta"]["confidence_levels"])
    bad = [
        x["undergrad_category"]
        for x in mapping["mappings"]
        if x.get("confidence") not in allowed
    ]
    assert bad == [], f"非法 confidence: {bad}"


def test_mapping_meta_has_official_sources() -> None:
    mapping, _ = _load()
    meta = mapping["_meta"]
    assert "shanghairanking.cn" in meta["bcsr_source"]
    assert "national" in meta["undergrad_source"]

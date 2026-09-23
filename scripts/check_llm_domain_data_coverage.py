#!/usr/bin/env python3
"""Validate LLM prompt special-program coverage against data/rules files.

与旧版"关键词出现即通过"不同，本门禁按 `program_schools` 的真实条目数校验：
每个 prompt 承诺的特殊路径都必须映射到非空的院校数据；确实暂无数据的路径
必须登记在 `KNOWN_EMPTY_EXEMPTIONS` 中并写明原因，否则门禁失败。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "data" / "llm" / "prompts.py"
DATA = ROOT / "data" / "crowd_db" / "special_programs.json"
RULES = ROOT / "data" / "rules" / "special_programs_rules.json"

# (prompt 关键词, special_programs.json 中的 program_type, 同义词用于数据文本匹配)
REQUIRED_COVERAGE: list[tuple[str, str, tuple[str, ...]]] = [
    ("公费农科生", "public_agriculture", ("公费农科生", "public_agriculture")),
    ("定向基层医疗", "rural_medical", ("定向基层医疗", "农村订单定向免费医学生", "rural_medical")),
    ("公费消防", "fire_rescue", ("公费消防", "消防", "fire_rescue")),
    ("司法", "judicial_directed", ("司法", "judicial_directed")),
    ("公费师范", "public_teacher", ("公费师范", "public_teacher")),
    ("定向培养军士", "military_nco", ("定向培养军士", "军士", "military_nco")),
    ("铁路", "railway_directed", ("铁路", "railway_directed")),
    ("订单班", "enterprise_order", ("订单班", "enterprise_order")),
    ("预科", "minority_prep", ("预科", "minority_prep")),
    ("专项计划", "targeted_poverty", ("专项计划", "targeted_poverty")),
    ("定向西藏", "tibet_directed", ("定向西藏", "tibet_directed")),
    ("军校", "military_academy", ("军校", "military_academy")),
    ("强基", "strong_foundation", ("强基", "strong_foundation")),
]

# 允许存在但当前无院校数据的 program_type；必须写明原因，否则视为门禁失败。
KNOWN_EMPTY_EXEMPTIONS: dict[str, str] = {
    "military_academy": "军校院校名单数据待补；prompt 已提及，但 program_schools.military_academy 暂为空",
    "police_academy": "警校院校名单数据待补",
    "navigation": "航海类院校名单数据待补",
    "sino_foreign": "中外合作院校名单数据待补",
}


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def evaluate(
    prompt_text: str, data: dict, rules: dict
) -> tuple[list[str], list[str], list[str], list[str]]:
    """返回 (missing_prompt, missing_data, empty_unexempted, empty_exempted)。"""
    program_schools: dict[str, list] = data.get("program_schools", {})
    combined = json.dumps(data, ensure_ascii=False) + chr(10) + json.dumps(rules, ensure_ascii=False)

    missing_prompt: list[str] = []
    missing_data: list[str] = []
    empty_unexempted: list[str] = []
    empty_exempted: list[str] = []
    for prompt_kw, program_type, synonyms in REQUIRED_COVERAGE:
        if prompt_kw not in prompt_text:
            missing_prompt.append(prompt_kw)
        if program_type not in program_schools:
            missing_data.append(program_type)
            continue
        if len(program_schools[program_type]) == 0:
            if program_type in KNOWN_EMPTY_EXEMPTIONS:
                empty_exempted.append(program_type)
            else:
                empty_unexempted.append(program_type)
        elif not _has_any(combined, synonyms):
            missing_data.append(program_type)
    return missing_prompt, missing_data, empty_unexempted, empty_exempted


def main() -> int:
    prompt_text = PROMPTS.read_text(encoding="utf-8")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    rules = json.loads(RULES.read_text(encoding="utf-8"))

    missing_prompt, missing_data, empty_unexempted, empty_exempted = evaluate(
        prompt_text, data, rules
    )
    program_count = len(data.get("programs", []))
    school_groups = len(data.get("program_schools", {}))
    rule_count = len(rules.get("rules", []))

    failed = (
        bool(missing_prompt)
        or bool(missing_data)
        or bool(empty_unexempted)
        or program_count < 12
        or school_groups < 12
        or rule_count < 12
    )
    if failed:
        print(
            json.dumps(
                {
                    "missing_prompt": missing_prompt,
                    "missing_data": missing_data,
                    "empty_program_without_data": empty_unexempted,
                    "program_count": program_count,
                    "school_groups": school_groups,
                    "rule_count": rule_count,
                },
                ensure_ascii=False,
            )
        )
        return 1

    suffix = ""
    if empty_exempted:
        reasons = "；".join(f"{k}({KNOWN_EMPTY_EXEMPTIONS[k]})" for k in empty_exempted)
        suffix = f" exempted_empty={empty_exempted} reasons={reasons}"
    print(
        f"llm domain data coverage ok: programs={program_count} "
        f"school_groups={school_groups} rules={rule_count}{suffix}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

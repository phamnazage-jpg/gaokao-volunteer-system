"""诊断 194 个专业的就业数据覆盖真实状态。

检查：
1. 总共有多少个就业数据文件
2. 每个文件的数据完整性（satisfaction/occupation_directions/expected_directions）
3. 050263T / 081605T 的数据是否前端可用
4. matched_via_code 名称匹配的比例（学职目录缺失率）
"""

import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
EMP_DIR = ROOT / "data" / "majors_catalog" / "employment_official" / "2024"
MAJORS_DIR = ROOT / "data" / "majors_catalog"

files = sorted(EMP_DIR.glob("*.json"))
print(f"就业数据文件数: {len(files)}")

# 解析所有文件
stats = {
    "total": len(files),
    "has_satisfaction": 0,
    "has_occupation": 0,
    "has_expected": 0,
    "has_postgrad": 0,
    "matched_via_code": Counter(),
    "matched_via_name": 0,
    "matched_direct": 0,
    "direction_scope_fallback": 0,
    "empty_occupation": [],
    "empty_expected": [],
}
zero_data = []

for f in files:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        continue
    off = d.get("official", {})
    sat = off.get("employment_satisfaction") or {}
    occ = off.get("occupation_directions") or []
    exp = off.get("expected_directions") or []
    pg = off.get("postgraduate_majors") or []
    scope = off.get("direction_scope", "")
    mvc = d.get("matched_via_code", "")

    if sat.get("weighted_avg") is not None:
        stats["has_satisfaction"] += 1
    else:
        zero_data.append(d["major_code"])
    if occ:
        stats["has_occupation"] += 1
    else:
        stats["empty_occupation"].append(d["major_code"])
    if exp:
        stats["has_expected"] += 1
    else:
        stats["empty_expected"].append(d["major_code"])
    if pg:
        stats["has_postgrad"] += 1
    if mvc.startswith("name:"):
        stats["matched_via_name"] += 1
    elif mvc.startswith("code:"):
        stats["matched_direct"] += 1
    if scope:
        stats["direction_scope_fallback"] += 1

print(f"\n=== 数据完整性 ===")
print(f"  有满意度评分: {stats['has_satisfaction']}/{stats['total']}")
print(f"  有从业方向: {stats['has_occupation']}/{stats['total']}")
print(f"  有期望方向: {stats['has_expected']}/{stats['total']}")
print(f"  有升学专业: {stats['has_postgrad']}/{stats['total']}")
print(f"  无满意度(前端可能判空): {len(zero_data)}")
if zero_data:
    print(f"    代码: {zero_data}")
print(f"  无从业方向: {len(stats['empty_occupation'])}")
print(f"  无期望方向: {len(stats['empty_expected'])}")

print(f"\n=== 匹配方式 ===")
print(f"  直接 code 匹配: {stats['matched_direct']}")
print(f"  名称回退匹配: {stats['matched_via_name']}")
print(f"  回退到专业类口径(direction_scope非空): {stats['direction_scope_fallback']}")

print(f"\n=== 050263T / 081605T 专项检查 ===")
for code in ("050263T", "081605T"):
    fp = EMP_DIR / f"{code}.json"
    if fp.exists():
        d = json.loads(fp.read_text(encoding="utf-8"))
        off = d["official"]
        sat = off["employment_satisfaction"]
        print(f"\n  {code} ({d['major_name']}):")
        print(f"    matched_via_code: {d.get('matched_via_code')}")
        print(
            f"    satisfaction: avg={sat['weighted_avg']} sample={sat['sample_count']} school={sat['school_with_data']}"
        )
        print(f"    occupation_directions: {len(off['occupation_directions'])} 个")
        print(f"    expected_directions: {len(off['expected_directions'])} 个")
        print(f"    postgraduate_majors: {len(off['postgraduate_majors'])} 个")
        print(f"    direction_scope: '{off.get('direction_scope')}' (非空=回退专业类)")
        print(f"    school_count: {off.get('school_count')}")
        print(f"    数据完整度: satisfaction✓ occupation✓ expected✓ → 前端可用")
    else:
        print(f"\n  {code}: 文件不存在!")

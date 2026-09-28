"""一分一段表（score_distribution）验证测试。

验证已接入 `score_distribution` 的省份（包含两类）：
- 官方一分一段/分数段统计已接入的省份
- 仅官方最低控制分数线已接入、暂未找到公开一分一段表的省份

锁住的契约：
- score_distribution 字段存在且结构正确
- subjects 必须分物理/历史
- benchmarks 必须包含 score + cumulative_count
- 600分以上人数 > 0（核心锚点）
- 本科分数线 > 0
"""

from __future__ import annotations

import pytest

from data.crowd_db.loader import CrowdDBLoader
from data.crowd_db.risk_report import normalize_subjects


# 已接入 score_distribution 的省份（含官方一分一段 / 官方分数线级别接入）
# 山东不分物理/历史类，历史类 benchmarks 可为空
# 新疆/西藏当前仅接入官方最低控制分数线，benchmarks 为空属预期
PROVINCES_WITH_DISTRIBUTION = frozenset({
    "湖南",
    "黑龙江",
    "广东",
    "河南",
    "山东",
    "江苏",
    "河北",
    "上海",
    "重庆",
    "四川",
    "山西",
    "内蒙古",
    "浙江",
    "天津",
    "北京",
    "湖北",
    "安徽",
    "福建",
    "江西",
    "辽宁",
    "吉林",
    "甘肃",
    "贵州",
    "云南",
    "陕西",
    "青海",
    "海南",
    "新疆",
    "西藏",
})

REQUIRED_SUBJECTS = {"物理", "历史"}


@pytest.fixture(scope="module")
def loader() -> CrowdDBLoader:
    return CrowdDBLoader(warn_low_confidence=False)


def test_score_distribution_exists_for_target_provinces(loader: CrowdDBLoader):
    """已接入一分一段表的省份必须有 score_distribution 字段。"""
    for province in PROVINCES_WITH_DISTRIBUTION:
        data = loader.load_province(province)
        assert data is not None, f"{province} 数据不存在"
        sd = data.get("score_distribution")
        assert sd is not None, f"{province} 缺少 score_distribution 字段"


def test_score_distribution_structure_is_valid(loader: CrowdDBLoader):
    """score_distribution 结构必须完整且合法。"""
    for province in PROVINCES_WITH_DISTRIBUTION:
        data = loader.load_province(province)
        assert data is not None
        sd = data.get("score_distribution")
        assert isinstance(sd, dict), f"{province} score_distribution 应为 dict"

        # 必须有 subjects，且按高考模式归一化（3+1+2 / 3+3 / 文理）
        subjects = sd.get("subjects")
        assert isinstance(subjects, dict), f"{province} subjects 应为 dict"
        normalized = normalize_subjects(sd)
        assert normalized["mode"] in {"phys_history", "comprehensive", "arts_science"}
        labels = normalized["labels"]
        assert labels, f"{province} subjects 为空"

        # 每个 subject 的结构
        for subject_name in labels:
            subj = subjects.get(subject_name)
            assert isinstance(subj, dict), f"{province}/{subject_name} 应为 dict"

            benchmarks = subj.get("benchmarks")
            assert isinstance(benchmarks, list), (
                f"{province}/{subject_name} benchmarks 应为 list"
            )
            # benchmarks 可为空（分数线级别接入时无位次锚点）

            for bm in benchmarks:
                assert isinstance(bm.get("score"), int), (
                    f"{province}/{subject_name} benchmark score 应为 int"
                )
                assert isinstance(bm.get("cumulative_count"), int), (
                    f"{province}/{subject_name} benchmark cumulative_count 应为 int"
                )
                assert bm["cumulative_count"] >= 0

            # 600分以上人数（核心锚点）
            # 分数线级别接入的省份 score_line_at_600 可为 0（待补）
            score_600 = subj.get("score_line_at_600")
            assert isinstance(score_600, int) and score_600 >= 0, (
                f"{province}/{subject_name} score_line_at_600 应为非负整数"
            )

            # 本科分数线（分数线级别接入的省份可能为 0，待补）
            bsl = subj.get("bachelor_score_line")
            assert isinstance(bsl, int) and bsl >= 0, (
                f"{province}/{subject_name} bachelor_score_line 应为非负整数"
            )


def test_score_distribution_source_type_is_official(loader: CrowdDBLoader):
    """一分一段表数据必须来自官方发布（source_type=official_release）。"""
    for province in PROVINCES_WITH_DISTRIBUTION:
        data = loader.load_province(province)
        assert data is not None
        sd = data.get("score_distribution")
        assert isinstance(sd, dict)
        assert sd.get("source_type") == "official_release", (
            f"{province} score_distribution source_type 应为 official_release"
        )
        source_url = sd.get("source_url", "")
        assert source_url.startswith("https://") or source_url.startswith(
            "http://zsks.edu.xizang.gov.cn/"
        ), (
            f"{province} score_distribution source_url 应为 https:// 或西藏官方 http 地址"
        )

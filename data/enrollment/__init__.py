"""D3-P1 官方投档/录取数据接入（骨架）。

本包含：
- `models`：院校级投档记录数据模型
- `loader`：按省份加载 `data/enrollment/<slug>.json`
- `competition`：由投档线/位次推导竞争度指标

当前为骨架，尚未接入真实官方数据（见 `data/enrollment/README.md`）。
"""

from __future__ import annotations

from .bridge import (
    SchoolCompetition,
    build_school_lookup,
    enrich_recommendations,
    lookup_for_province,
)
from .competition import (
    CompetitionMetrics,
    aggregate_by_school,
    competition_index,
    rank_percentile,
    score_lift,
)
from .loader import EnrollmentLoader, ProvinceEnrollment
from .models import EnrollmentDataError, EnrollmentRecord

__all__ = [
    "CompetitionMetrics",
    "EnrollmentDataError",
    "EnrollmentLoader",
    "EnrollmentRecord",
    "ProvinceEnrollment",
    "SchoolCompetition",
    "build_school_lookup",
    "enrich_recommendations",
    "lookup_for_province",
    "aggregate_by_school",
    "competition_index",
    "rank_percentile",
    "score_lift",
]

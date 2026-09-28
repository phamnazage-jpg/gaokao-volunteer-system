"""把官方投档竞争度桥接到 crowd_db 推荐项。

目标（D3-P1 收尾）：为「推荐院校」提供**可核验的官方竞争度**，用于替代/佐证
crowd_db 中来自 LLM 平台的 `frequency`（提及次数）启发式。

竞争度来源优先级：
1. `min_rank`（官方投档最低位次）
2. `estimated_rank`（由一分一段插值，标注为估算）
3. `min_score`（无位次时的投档最低分）

注意：即使有官方投档数据，推荐项的"是否值得推荐"仍属估计；本模块只输出官方竞争度，
不改变 crowd_db 的 `verification_level`（推荐项仍为 manual）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from .loader import EnrollmentLoader
from .models import EnrollmentRecord


@dataclass(frozen=True)
class SchoolCompetition:
    school: str
    matched_records: int
    min_score: Optional[int]
    min_rank: Optional[int]          # 官方最佳（最小）位次
    estimated_rank: Optional[int]    # 估算最佳位次
    competitiveness: Optional[float]  # 1 - 位次百分位（需 total_candidates）
    source: str                      # official_rank / estimated_rank / score / none

    def to_dict(self) -> dict[str, Any]:
        return {
            "school": self.school,
            "matched_records": self.matched_records,
            "min_score": self.min_score,
            "min_rank": self.min_rank,
            "estimated_rank": self.estimated_rank,
            "competitiveness": self.competitiveness,
            "source": self.source,
        }


def _best(values: Iterable[Optional[int]]) -> Optional[int]:
    present = [v for v in values if v is not None]
    return min(present) if present else None


def _competitiveness(rank: Optional[int], total_candidates: Optional[int]) -> Optional[float]:
    if rank is None or not total_candidates or total_candidates <= 0:
        return None
    return round(1.0 - min(1.0, rank / total_candidates), 6)


def build_school_lookup(
    records: Iterable[EnrollmentRecord],
    *,
    total_candidates: Optional[int] = None,
) -> dict[str, SchoolCompetition]:
    """按院校名聚合官方竞争度（同校内取最热=位次最小/分数最高）。"""
    grouped: dict[str, list[EnrollmentRecord]] = {}
    for record in records:
        grouped.setdefault(record.school, []).append(record)

    lookup: dict[str, SchoolCompetition] = {}
    for school, items in grouped.items():
        official_rank = _best(r.min_rank for r in items)
        est_rank = _best(r.estimated_rank for r in items)
        scores = [r.min_score for r in items if r.min_score is not None]
        best_score = max(scores) if scores else None
        rank = official_rank if official_rank is not None else est_rank
        if official_rank is not None:
            source = "official_rank"
        elif est_rank is not None:
            source = "estimated_rank"
        elif best_score is not None:
            source = "score"
        else:
            source = "none"
        lookup[school] = SchoolCompetition(
            school=school,
            matched_records=len(items),
            min_score=best_score,
            min_rank=official_rank,
            estimated_rank=est_rank,
            competitiveness=_competitiveness(rank, total_candidates),
            source=source,
        )
    return lookup


def lookup_for_province(
    province: str,
    *,
    loader: EnrollmentLoader | None = None,
    total_candidates: Optional[int] = None,
) -> dict[str, SchoolCompetition]:
    loader = loader or EnrollmentLoader.from_root()
    records = list(loader.iter_records(province=province))
    return build_school_lookup(records, total_candidates=total_candidates)


def enrich_recommendations(
    province: str,
    recommendations: Iterable[dict[str, Any]],
    *,
    loader: EnrollmentLoader | None = None,
    total_candidates: Optional[int] = None,
    school_key: str = "name",
) -> list[dict[str, Any]]:
    """为推荐项附加 `official_competition`（未匹配则为 None）。

    不修改入参；返回浅拷贝列表。
    """
    lookup = lookup_for_province(
        province, loader=loader, total_candidates=total_candidates
    )
    enriched: list[dict[str, Any]] = []
    for item in recommendations:
        copy = dict(item)
        school = str(item.get(school_key) or "").strip()
        match = lookup.get(school)
        copy["official_competition"] = match.to_dict() if match else None
        enriched.append(copy)
    return enriched

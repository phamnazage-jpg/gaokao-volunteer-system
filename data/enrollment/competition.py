from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from .models import EnrollmentRecord


@dataclass(frozen=True)
class CompetitionMetrics:
    """院校级竞争度聚合结果。"""

    school: str
    subject: str
    records: int
    best_rank: Optional[int]
    min_score: Optional[int]
    total_plan: Optional[int]
    rank_percentile: Optional[float]


def rank_percentile(min_rank: Optional[int], total_candidates: Optional[int]) -> Optional[float]:
    """投档最低位次百分位（越小越热门，0~1）。"""
    if min_rank is None or total_candidates is None:
        return None
    if total_candidates <= 0 or min_rank < 0:
        return None
    return min(1.0, min_rank / total_candidates)


def score_lift(min_score: Optional[int], batch_line: Optional[int]) -> Optional[int]:
    """投档线相对批次线的涨幅（分）。"""
    if min_score is None or batch_line is None:
        return None
    return min_score - batch_line


def competition_index(
    record: EnrollmentRecord,
    *,
    batch_line: Optional[int] = None,
    total_candidates: Optional[int] = None,
) -> dict[str, Any]:
    """单条记录的竞争度指标。

    - `rank_percentile`：位次百分位（需 total_candidates）
    - `score_lift`：投档线涨幅（需 batch_line）
    - `competitiveness`：1 - rank_percentile（有位次时给出；越高越热）
    """
    percentile = rank_percentile(record.min_rank, total_candidates)
    lift = score_lift(record.min_score, batch_line)
    return {
        "school": record.school,
        "subject": record.subject,
        "major_group": record.major_group,
        "rank_percentile": percentile,
        "score_lift": lift,
        "competitiveness": None if percentile is None else round(1.0 - percentile, 6),
    }


def aggregate_by_school(
    records: Iterable[EnrollmentRecord],
    *,
    total_candidates: Optional[int] = None,
) -> list[CompetitionMetrics]:
    """按 (院校, 科类) 聚合，输出按竞争度降序（位次更优者在前）。"""
    grouped: dict[tuple[str, str], list[EnrollmentRecord]] = {}
    for record in records:
        grouped.setdefault((record.school, record.subject), []).append(record)

    metrics: list[CompetitionMetrics] = []
    for (school, subject), items in grouped.items():
        ranks = [r.min_rank for r in items if r.min_rank is not None]
        scores = [r.min_score for r in items if r.min_score is not None]
        plans = [r.plan_count for r in items if r.plan_count is not None]
        best_rank = min(ranks) if ranks else None
        metrics.append(
            CompetitionMetrics(
                school=school,
                subject=subject,
                records=len(items),
                best_rank=best_rank,
                min_score=min(scores) if scores else None,
                total_plan=sum(plans) if plans else None,
                rank_percentile=rank_percentile(best_rank, total_candidates),
            )
        )
    metrics.sort(key=_competitiveness_sort_key)
    return metrics


def _competitiveness_sort_key(m: CompetitionMetrics) -> tuple[int, float, float]:
    """排序：优先按位次百分位升序；无位次时按投档分降序；都没有则最后。"""
    if m.rank_percentile is not None:
        return (0, m.rank_percentile, 0.0)
    if m.min_score is not None:
        return (1, 0.0, -float(m.min_score))
    return (2, 0.0, 0.0)

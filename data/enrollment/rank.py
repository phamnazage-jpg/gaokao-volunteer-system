from __future__ import annotations

from typing import Any, Iterable, Optional


def score_to_rank(score: Optional[int], benchmarks: Iterable[dict[str, Any]]) -> Optional[int]:
    """由一分一段 benchmarks 线性插值估算位次。

    benchmarks: `[{"score": int, "cumulative_count": int}, ...]`（累计人数）。
    仅当分数落在 benchmarks 覆盖区间内才返回估算值；区间外或点数 <2 返回 None。
    注意：结果写入 `estimated_rank`，不与官方 `min_rank` 混用。
    """
    if score is None:
        return None
    points = sorted(
        (
            (int(b["score"]), int(b["cumulative_count"]))
            for b in benchmarks
            if b.get("score") is not None and b.get("cumulative_count") is not None
        ),
        key=lambda p: -p[0],
    )
    if len(points) < 2:
        return None
    if score > points[0][0] or score < points[-1][0]:
        return None
    for (hi_score, hi_count), (lo_score, lo_count) in zip(points, points[1:]):
        if lo_score <= score <= hi_score:
            if hi_score == lo_score:
                return hi_count
            frac = (hi_score - score) / (hi_score - lo_score)
            return int(round(hi_count + frac * (lo_count - hi_count)))
    return None

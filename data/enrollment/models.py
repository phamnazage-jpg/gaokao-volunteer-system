from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


class EnrollmentDataError(ValueError):
    """投档记录数据非法时抛出。"""


@dataclass
class EnrollmentRecord:
    """院校级投档/录取记录（官方投档线/录取最低分）。"""

    province: str
    year: int
    batch: str
    subject: str
    school: str
    school_code: Optional[str] = None
    major_group: Optional[str] = None
    major_code: Optional[str] = None
    major: Optional[str] = None
    exam_type: Optional[str] = None
    select_requirement: Optional[str] = None
    min_score: Optional[int] = None
    min_rank: Optional[int] = None
    estimated_rank: Optional[int] = None
    plan_count: Optional[int] = None
    admitted_count: Optional[int] = None
    source_url: Optional[str] = None
    fetched_at: Optional[str] = None
    verified_by: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.province, str) or not self.province.strip():
            raise EnrollmentDataError("province 必填")
        if not isinstance(self.school, str) or not self.school.strip():
            raise EnrollmentDataError("school 必填")
        if not isinstance(self.year, int) or self.year <= 0:
            raise EnrollmentDataError(f"year 非法: {self.year!r}")
        if not isinstance(self.batch, str) or not self.batch.strip():
            raise EnrollmentDataError("batch 必填")
        if not isinstance(self.subject, str) or not self.subject.strip():
            raise EnrollmentDataError("subject 必填")
        for name in ("min_score", "min_rank", "estimated_rank", "plan_count", "admitted_count"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, int) or value < 0):
                raise EnrollmentDataError(f"{name} 必须为非负整数: {value!r}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EnrollmentRecord":
        return cls(
            province=str(data.get("province") or ""),
            year=int(data.get("year") or 0),
            batch=str(data.get("batch") or ""),
            subject=str(data.get("subject") or ""),
            school=str(data.get("school") or ""),
            school_code=_opt_str(data.get("school_code")),
            major_group=_opt_str(data.get("major_group")),
            major_code=_opt_str(data.get("major_code")),
            major=_opt_str(data.get("major")),
            exam_type=_opt_str(data.get("exam_type")),
            select_requirement=_opt_str(data.get("select_requirement")),
            min_score=_opt_int(data.get("min_score")),
            min_rank=_opt_int(data.get("min_rank")),
            estimated_rank=_opt_int(data.get("estimated_rank")),
            plan_count=_opt_int(data.get("plan_count")),
            admitted_count=_opt_int(data.get("admitted_count")),
            source_url=_opt_str(data.get("source_url")),
            fetched_at=_opt_str(data.get("fetched_at")),
            verified_by=_opt_str(data.get("verified_by")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "province": self.province,
            "year": self.year,
            "batch": self.batch,
            "subject": self.subject,
            "school": self.school,
            "school_code": self.school_code,
            "major_group": self.major_group,
            "major_code": self.major_code,
            "major": self.major,
            "exam_type": self.exam_type,
            "select_requirement": self.select_requirement,
            "min_score": self.min_score,
            "min_rank": self.min_rank,
            "estimated_rank": self.estimated_rank,
            "plan_count": self.plan_count,
            "admitted_count": self.admitted_count,
            "source_url": self.source_url,
            "fetched_at": self.fetched_at,
            "verified_by": self.verified_by,
        }


def _opt_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise EnrollmentDataError(f"布尔值不能作为整数字段: {value!r}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise EnrollmentDataError(f"无法转换为整数: {value!r}") from exc


def _opt_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    return str(value)

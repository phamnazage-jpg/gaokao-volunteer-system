"""web_public 包 · profile 域（T2-2 由单文件拆分）。"""

from __future__ import annotations

from typing import Any
from data.orders.models import utc_now_iso


def _normalized_profile_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    def _clean_list(value: Any) -> list[str]:
        return [str(item).strip() for item in list(value or []) if str(item).strip()]

    return {
        "candidate_province": str(payload.get("candidate_province") or "").strip(),
        "candidate_subjects": _clean_list(payload.get("candidate_subjects")),
        "candidate_score": payload.get("candidate_score"),
        "candidate_rank": payload.get("candidate_rank"),
        "target_cities": _clean_list(payload.get("target_cities")),
        "target_majors": _clean_list(payload.get("target_majors")),
        "target_schools": _clean_list(payload.get("target_schools")),
        "school_region_preferences": _clean_list(
            payload.get("school_region_preferences")
        ),
        "school_preference_types": _clean_list(payload.get("school_preference_types")),
        "disliked_majors": _clean_list(payload.get("disliked_majors")),
        "employment_region_preferences": _clean_list(
            payload.get("employment_region_preferences")
        ),
        "candidate_interests": str(payload.get("candidate_interests") or "").strip(),
        "university_preferences": str(
            payload.get("university_preferences") or ""
        ).strip(),
        "priority_strategy": str(payload.get("priority_strategy") or "").strip(),
        "graduation_plan": str(payload.get("graduation_plan") or "").strip(),
        "tuition_preference": str(payload.get("tuition_preference") or "").strip(),
        "family_background": str(payload.get("family_background") or "").strip(),
        "industry_resources": str(payload.get("industry_resources") or "").strip(),
        "extra_notes": str(payload.get("extra_notes") or "").strip(),
        "interest_assessment_type": str(
            payload.get("interest_assessment_type") or ""
        ).strip(),
        "interest_assessment_result": str(
            payload.get("interest_assessment_result") or ""
        ).strip(),
        "interest_assessment_notes": str(
            payload.get("interest_assessment_notes") or ""
        ).strip(),
        "existing_plan_summary": str(
            payload.get("existing_plan_summary") or ""
        ).strip(),
        "guardian_notes": str(payload.get("guardian_notes") or "").strip(),
    }


def _profile_stage_label(index: int) -> str:
    labels = ["初始档案方案", "查分后校准方案", "正式填报前调整方案"]
    if index < len(labels):
        return labels[index]
    return f"第 {index + 1} 次档案快照"


def _profile_version_id(index: int) -> str:
    return f"profile_v{index + 1}"


def _ensure_profile_version_metadata(
    payload: dict[str, Any], *, source: str = "portal"
) -> dict[str, Any]:
    updated = dict(payload)
    snapshot = _normalized_profile_snapshot(updated)
    versions = [
        item
        for item in list(updated.get("profile_versions") or [])
        if isinstance(item, dict)
    ]
    if versions and versions[-1].get("snapshot_payload") == snapshot:
        updated["profile_versions"] = versions
        updated["latest_profile_version_id"] = str(
            versions[-1].get("profile_version_id")
            or _profile_version_id(len(versions) - 1)
        )
        return updated
    version = {
        "profile_version_id": _profile_version_id(len(versions)),
        "stage_label": _profile_stage_label(len(versions)),
        "snapshot_payload": snapshot,
        "created_at": utc_now_iso(),
        "source": source,
    }
    versions.append(version)
    updated["profile_versions"] = versions
    updated["latest_profile_version_id"] = version["profile_version_id"]
    return updated


def _latest_profile_version(payload: dict[str, Any]) -> dict[str, Any] | None:
    versions = [
        item
        for item in list(payload.get("profile_versions") or [])
        if isinstance(item, dict)
    ]
    latest_id = str(payload.get("latest_profile_version_id") or "").strip()
    for item in versions:
        if str(item.get("profile_version_id") or "") == latest_id:
            return item
    return versions[-1] if versions else None


def _ensure_report_version_metadata(
    payload: dict[str, Any],
    *,
    report_version_id: str,
    profile_version_id: str,
    review_result_version_id: str | None,
    artifact_refs: dict[str, Any],
) -> dict[str, Any]:
    updated = dict(payload)
    versions = [
        item
        for item in list(updated.get("report_versions") or [])
        if isinstance(item, dict)
    ]
    for item in versions:
        if str(item.get("report_version_id") or "") == report_version_id:
            updated["latest_report_version_id"] = report_version_id
            return updated
    versions.append(
        {
            "report_version_id": report_version_id,
            "profile_version_id": profile_version_id,
            "review_result_version_id": review_result_version_id,
            "artifact_refs": artifact_refs,
            "created_at": utc_now_iso(),
        }
    )
    updated["report_versions"] = versions
    updated["latest_report_version_id"] = report_version_id
    return updated


def _profile_version_label(context: dict[str, Any]) -> str:
    intake_summary = context.get("intake_summary") or {}
    if context.get("profile_minimum_complete"):
        province = intake_summary.get("candidate_province") or "unknown"
        score = intake_summary.get("candidate_score") or "x"
        rank = intake_summary.get("candidate_rank") or "x"
        return f"profile-step1-{province}-{score}-{rank}"
    return "profile-step1-incomplete"

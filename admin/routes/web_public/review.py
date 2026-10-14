"""web_public 包 · review 域（T2-2 由单文件拆分）。"""

from __future__ import annotations

from typing import Any, Literal
from data.crowd_db.loader import CrowdDBLoader
from fastapi import Depends, Form, HTTPException
from data.orders.intake_store import IntakeStore
from data.llm import LLMClient, LLMError, build_audit_prompt
from fastapi.responses import RedirectResponse
from admin.config import Settings, get_settings_dep
import json
import secrets
from admin.routes.web_public._base import (
    ReviewActionResponse,
    ReviewResultContract,
    _is_profile_minimum_complete,
    _resolve_order_from_token,
    router,
)
from admin.routes.web_public.portal import (
    _build_portal_context,
)


def _get_crowd_db_recs_for_review(constraints: dict[str, Any]) -> list[dict[str, Any]]:
    """根据当前约束从 crowd_db 取同分段参考。"""
    province = str(constraints.get("candidate_province") or "").strip()
    score = constraints.get("candidate_score")
    if not province or score in (None, ""):
        return []
    try:
        score_int = int(str(score))
    except (TypeError, ValueError):
        return []
    try:
        loader = CrowdDBLoader(warn_low_confidence=False)
        return loader.find_recommendations(province, score_int)
    except Exception:
        return []


def _start_review_result(
    *,
    source: Literal["home", "status", "report", "direct"],
    token: str | None,
    settings: Settings,
    review_input_summary: str | None = None,
    review_constraints: dict[str, Any] | None = None,
) -> ReviewResultContract:
    resolved_summary = (review_input_summary or "").strip()
    resolved_constraints = dict(review_constraints or {})
    resolved_attachments: list[str] = []
    order = None
    if token:
        order = _resolve_order_from_token(token, settings)
        context = _build_portal_context(order, settings)
        intake_summary = context.get("intake_summary") or {}
        if not resolved_summary:
            resolved_summary = str(
                intake_summary.get("existing_plan_summary") or ""
            ).strip()
        if not resolved_constraints:
            resolved_constraints = {
                "candidate_province": intake_summary.get("candidate_province")
                or order.candidate_province
                or "",
                "candidate_subjects": intake_summary.get("candidate_subjects")
                or order.candidate_subjects
                or [],
                "candidate_score": intake_summary.get("candidate_score")
                or order.candidate_score,
                "candidate_rank": intake_summary.get("candidate_rank")
                or order.candidate_rank,
            }
        resolved_attachments = [
            str(item.get("original_name") or item.get("stored_name") or "").strip()
            for item in list(context.get("attachments") or [])
            if isinstance(item, dict)
            and (item.get("original_name") or item.get("stored_name"))
        ]
        existing = _load_latest_review_result(order.id, settings)
        if existing is not None:
            existing_summary = (existing.review_input_summary or "").strip()
            if existing_summary == "未提供现有方案说明":
                existing_summary = ""
            existing_constraints = dict(existing.review_constraints or {})
            existing_attachments = [
                str(item).strip()
                for item in existing.review_input_attachments
                if str(item).strip()
            ]
            if (
                existing_summary == resolved_summary
                and existing_constraints == resolved_constraints
                and existing_attachments == resolved_attachments
            ):
                return existing

    review_result_id = f"rvw_{secrets.token_hex(4)}"
    profile_ready = _is_profile_minimum_complete(resolved_constraints)
    recommended_action: Literal["go_cwb", "go_step1", "go_full_plan"] = (
        "go_cwb" if profile_ready else "go_step1"
    )

    contract = _llm_review_contract(
        settings=settings,
        review_result_id=review_result_id,
        source=source,
        resolved_summary=resolved_summary,
        resolved_constraints=resolved_constraints,
        resolved_attachments=resolved_attachments,
    )
    if contract is None:
        top_finding = (
            "Step 1 已齐全，可直接进入冲稳保微调，再决定是否进入完整规划。"
            if profile_ready
            else "当前方案建议先补充 Step 1 后再继续判断梯度风险。"
        )
        contract = ReviewResultContract(
            review_result_id=review_result_id,
            risk_level="medium",
            top_findings=[top_finding],
            recommended_action=recommended_action,
            available_actions=["go_cwb", "go_step1", "go_full_plan"],
            review_entry_source=source,
            review_followup_action="none",
            review_input_summary=resolved_summary,
            review_input_attachments=resolved_attachments,
            review_constraints=resolved_constraints,
        )
    if order is not None:
        intake_store = IntakeStore.for_db(settings.orders_db_path)
        try:
            current = intake_store.get(order.id)
            payload = dict(current.payload) if current is not None else {}
            payload["latest_review_result_id"] = contract.review_result_id
            review_map = dict(payload.get("review_results") or {})
            review_map[contract.review_result_id] = contract.model_dump()
            payload["review_results"] = review_map
            intake_store.save(
                order_id=order.id,
                payload=payload,
                submit=(current.status == "submitted")
                if current is not None
                else False,
            )
        finally:
            intake_store.close()
    return contract


def _llm_review_contract(
    *,
    settings: Settings,
    review_result_id: str,
    source: Literal["home", "status", "report", "direct"],
    resolved_summary: str,
    resolved_constraints: dict[str, Any],
    resolved_attachments: list[str],
) -> ReviewResultContract | None:
    """尝试用 LLM 生成审核结果；未配置或失败时返回 None。"""
    client = LLMClient(settings)
    if not client.is_configured:
        return None

    province = (
        str(resolved_constraints.get("candidate_province") or "").strip() or "湖南"
    )
    score = resolved_constraints.get("candidate_score")
    rank = resolved_constraints.get("candidate_rank")
    subjects = list(resolved_constraints.get("candidate_subjects") or [])
    crowd_recs = _get_crowd_db_recs_for_review(resolved_constraints)
    system, user = build_audit_prompt(
        province=province,
        score=int(str(score)) if score not in (None, "") else None,
        rank=int(str(rank)) if rank not in (None, "") else None,
        subjects=[str(s) for s in subjects],
        existing_plan=resolved_summary,
        crowd_db_recs=crowd_recs,
    )
    try:
        resp = client.chat_with_system(system, user, temperature=0.3)
        data = json.loads(resp.content)
    except (LLMError, json.JSONDecodeError, TypeError, ValueError):
        return None

    risk_level = str(data.get("risk_level") or "medium").lower()
    if risk_level not in {"low", "medium", "high"}:
        risk_level = "medium"
    findings = [
        str(x).strip() for x in list(data.get("key_findings") or []) if str(x).strip()
    ][:5]
    if not findings:
        findings = [str(data.get("risk_summary") or "当前方案可继续复核")]
    cwb = data.get("cwb_suggestions") or {}
    cwb_suggestions = {
        "rush": [
            f"{item.get('school', '?')} - {item.get('major', '?')}"
            for item in list(cwb.get("rush") or [])
            if isinstance(item, dict)
        ],
        "stable": [
            f"{item.get('school', '?')} - {item.get('major', '?')}"
            for item in list(cwb.get("stable") or [])
            if isinstance(item, dict)
        ],
        "safety": [
            f"{item.get('school', '?')} - {item.get('major', '?')}"
            for item in list(cwb.get("safety") or [])
            if isinstance(item, dict)
        ],
    }

    profile_ready = _is_profile_minimum_complete(resolved_constraints)
    recommended_action: Literal["go_cwb", "go_step1", "go_full_plan"] = (
        "go_cwb" if profile_ready else "go_step1"
    )

    return ReviewResultContract(
        review_result_id=review_result_id,
        risk_level=risk_level,  # type: ignore[arg-type]
        top_findings=findings,
        recommended_action=recommended_action,
        available_actions=["go_cwb", "go_step1", "go_full_plan"],
        review_entry_source=source,
        review_followup_action="none",
        review_input_summary=resolved_summary or "未提供现有方案说明",
        review_input_attachments=resolved_attachments,
        review_constraints=resolved_constraints,
        llm_generated=True,
        llm_summary=str(data.get("risk_summary") or ""),
        llm_cwb_suggestions=cwb_suggestions,
    )


def _apply_review_followup_action(
    token: str, action: Literal["cwb", "step1", "full_plan"], settings: Settings
) -> ReviewActionResponse:
    order = _resolve_order_from_token(token, settings)
    intake_store = IntakeStore.for_db(settings.orders_db_path)
    try:
        current = intake_store.get(order.id)
        if current is None:
            raise HTTPException(status_code=404, detail="review result not found")
        payload = dict(current.payload)
        review_id = payload.get("latest_review_result_id")
        review_map = dict(payload.get("review_results") or {})
        contract_raw = review_map.get(review_id) if review_id else None
        if not isinstance(contract_raw, dict):
            raise HTTPException(status_code=404, detail="review result not found")
        contract = ReviewResultContract.model_validate(contract_raw)
        updated = contract.model_copy(update={"review_followup_action": action})
        review_map[updated.review_result_id] = updated.model_dump()
        payload["review_results"] = review_map
        intake_store.save(
            order_id=order.id,
            payload=payload,
            submit=(current.status == "submitted"),
        )
    finally:
        intake_store.close()
    next_href = {
        "cwb": f"/portal/{token}/cwb",
        "step1": f"/portal/{token}/info",
        "full_plan": f"/portal/{token}/full-plan",
    }[action]
    return ReviewActionResponse(
        review_result_id=updated.review_result_id,
        review_followup_action=action,
        next_href=next_href,
    )


@router.post("/review/action", include_in_schema=False)
def review_action_endpoint(
    token: str = Form(...),
    action: Literal["cwb", "step1", "full_plan"] = Form(...),
    settings: Settings = Depends(get_settings_dep),
) -> RedirectResponse:
    result = _apply_review_followup_action(token, action, settings)
    return RedirectResponse(url=result.next_href, status_code=303)


def _load_latest_review_result(
    order_id: str, settings: Settings
) -> ReviewResultContract | None:
    intake_store = IntakeStore.for_db(settings.orders_db_path)
    try:
        current = intake_store.get(order_id)
    finally:
        intake_store.close()
    if current is None:
        return None
    review_id = current.payload.get("latest_review_result_id")
    review_map = dict(current.payload.get("review_results") or {})
    contract_raw = review_map.get(review_id) if review_id else None
    if not isinstance(contract_raw, dict):
        return None
    return ReviewResultContract.model_validate(contract_raw)

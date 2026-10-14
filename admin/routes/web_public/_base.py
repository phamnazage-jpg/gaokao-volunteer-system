"""web_public 包 · _base 域（T2-2 由单文件拆分）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from typing import Any, Literal
from pydantic import BaseModel, Field
from data.orders.models import Order
from data.orders.dao import OrderNotFound, OrdersDAO
from pathlib import Path
from data.payments.service import PaymentService
from data.customer_portal.token import (
    PortalTokenError,
    verify_portal_token,
)
from admin.config import Settings
import logging


router = APIRouter(tags=["web-public"])


logger = logging.getLogger(__name__)


ServiceVersion = Literal["audit", "basic", "standard", "premium"]


_SERVICE_PRICES = {
    "audit": 4900,
    "basic": 4900,
    "standard": 9900,
    "premium": 19900,
}


class PublicOrderCreated(BaseModel):
    order_id: str
    source: str
    status: str
    service_version: str
    amount_cents: int
    next_step: str
    checkout_url: str
    portal_status_url: str
    portal_info_url: str


class WebhookAck(BaseModel):
    payment_id: str
    processed: bool
    idempotent: bool
    order_status: str


class PortalIntakeResponse(BaseModel):
    intake_status: str
    stage: str
    order_id: str
    profile_minimum_complete: bool
    profile_missing_fields: list[str]


class PortalAttachmentUploaded(BaseModel):
    order_id: str
    intake_status: str
    stage: str
    attachments: list[dict[str, Any]]


class ReviewResultContract(BaseModel):
    review_result_id: str
    risk_level: Literal["high", "medium", "low"]
    top_findings: list[str]
    recommended_action: Literal["go_cwb", "go_step1", "go_full_plan"]
    available_actions: list[Literal["go_cwb", "go_step1", "go_full_plan"]]
    review_entry_source: Literal["home", "status", "report", "direct"]
    review_followup_action: Literal["cwb", "step1", "full_plan", "none"]
    review_input_summary: str = ""
    review_input_attachments: list[str] = Field(default_factory=list)
    review_constraints: dict[str, Any] = Field(default_factory=dict)
    llm_generated: bool = False
    llm_summary: str = ""
    llm_cwb_suggestions: dict[str, list[str]] = Field(default_factory=dict)


class ReviewActionRequest(BaseModel):
    token: str
    action: Literal["cwb", "step1", "full_plan"]


class ReviewActionResponse(BaseModel):
    review_result_id: str
    review_followup_action: Literal["cwb", "step1", "full_plan"]
    next_href: str


class DeletionRequestCreate(BaseModel):
    # 2026-06-19 T12-C: scope 锁定到白名单, confirm_guardian 强制要求
    requester_name: str = Field(..., min_length=1, max_length=64)
    requester_contact: str = Field(..., min_length=1, max_length=128)
    reason: str = Field(..., min_length=1, max_length=2000)
    scope: Literal["order_only", "order_and_attachments", "full_account"]
    confirm_guardian: bool = Field(...)


class DeletionRequestCreated(BaseModel):
    order_id: str
    request_logged: bool
    next_step: str


def _payment_service(settings: Settings) -> PaymentService:
    return PaymentService.for_db(
        settings.orders_db_path,
        base_url=settings.payment_base_url,
        webhook_secret=settings.payment_webhook_secret,
        provider_name=settings.payment_provider,
        notify_url=settings.payment_notify_url,
        return_url=settings.payment_return_url,
        app_id=settings.payment_app_id,
        merchant_id=settings.payment_merchant_id,
        private_key_path=settings.payment_private_key_path,
        alipay_public_key_path=settings.payment_alipay_public_key_path,
    )


def _resolve_order_from_token(token: str, settings: Settings) -> Order:
    try:
        payload = verify_portal_token(token, settings.portal_token_secret)
    except PortalTokenError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    with OrdersDAO.connect(settings.orders_db_path) as dao:
        jti = payload.get("jti")
        if isinstance(jti, str) and jti:
            revoked = dao.conn.execute(
                "SELECT 1 FROM portal_token_revocations WHERE jti=?", (jti,)
            ).fetchone()
            if revoked is not None:
                raise HTTPException(status_code=401, detail="portal token revoked")
        try:
            return dao.get(str(payload["order_id"]))
        except OrderNotFound as exc:
            raise HTTPException(status_code=404, detail="order not found") from exc


def _is_trusted_report_path(path: str | None, settings: Settings) -> bool:
    if not path:
        return False
    candidate = Path(path).resolve()
    trusted_roots = (
        Path(settings.share_report_dir).resolve(),
        (
            Path(settings.portal_upload_dir).resolve().parent / "order_artifacts"
        ).resolve(),
        Path("data/examples").resolve(),
    )
    return any(root == candidate or root in candidate.parents for root in trusted_roots)


def _is_profile_minimum_complete(payload: dict[str, Any]) -> bool:
    return bool(
        payload.get("candidate_province")
        and payload.get("candidate_subjects")
        and payload.get("candidate_score") is not None
        and payload.get("candidate_rank") is not None
    )


def _profile_missing_fields(payload: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    if not payload.get("candidate_province"):
        missing.append("candidate_province")
    if payload.get("candidate_score") is None:
        missing.append("candidate_score")
    if payload.get("candidate_rank") is None:
        missing.append("candidate_rank")
    if not payload.get("candidate_subjects"):
        missing.append("candidate_subjects")
    return missing

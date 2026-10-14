"""web_public 包 · share 域（T2-2 由单文件拆分）。"""

from __future__ import annotations

from typing import Any
from admin.errors.exceptions import BusinessError
from admin.errors import DATA_NOT_FOUND, DATA_VALIDATION_FAILED
from fastapi import Depends, Request
from data.orders.models import Order
from admin.config import Settings, get_settings_dep
from data.share.short_link import ShortLinkService, build_url
from admin.routes.web_public._base import (
    _resolve_order_from_token,
    router,
)
from admin.routes.web_public.review import (
    _load_latest_review_result,
)


def _portal_share_target(
    *,
    result_type: str,
    target_token: str,
    settings: Settings,
) -> tuple[Order, str]:
    order = _resolve_order_from_token(target_token, settings)
    if result_type == "review_result":
        contract = _load_latest_review_result(order.id, settings)
        if contract is None:
            raise BusinessError(
                DATA_NOT_FOUND,
                detail={"reason": "review_result not found"},
            )
        return order, contract.review_result_id
    if result_type == "report":
        if order.status not in {"delivered", "completed"} or not order.audit_report:
            raise BusinessError(
                DATA_NOT_FOUND,
                detail={"reason": "report not ready"},
            )
        return order, order.id
    raise BusinessError(
        DATA_VALIDATION_FAILED,
        detail={"reason": "result_type must be review_result or report"},
    )


def _latest_portal_share_link(
    *,
    svc: ShortLinkService,
    target_id: str,
    result_type: str,
    order_id: str,
) -> Any | None:
    prefix = f"{result_type}:{order_id}"
    links = svc.list_by_report(target_id)
    active = [
        link
        for link in links
        if str(link.note or "") == prefix and not link.revoked and not link.is_expired()
    ]
    if active:
        return active[0]
    for link in links:
        if str(link.note or "") == prefix:
            return link
    return None


def _portal_share_response(
    *,
    request: Request,
    link: Any,
    result_type: str,
    target_id: str,
    stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "code": link.code,
        "share_url": build_url(link.code, base=str(request.base_url).rstrip("/")),
        "permission": link.permission,
        "result_type": result_type,
        "target_id": target_id,
        "expires_at_iso": link.to_dict().get("expires_at_iso"),
        "revoked": bool(link.revoked),
        "access_count": link.access_count,
        "last_access_at_iso": link.to_dict().get("last_access_at_iso"),
    }
    if stats is not None:
        payload["stats"] = stats
    return payload


@router.get("/portal/share-link/latest")
def portal_latest_share_link(
    result_type: str,
    target_token: str,
    request: Request,
    settings: Settings = Depends(get_settings_dep),
) -> dict[str, Any]:
    order, target_id = _portal_share_target(
        result_type=result_type,
        target_token=target_token,
        settings=settings,
    )
    svc = ShortLinkService(db_path=settings.share_db_path)
    link = _latest_portal_share_link(
        svc=svc,
        target_id=target_id,
        result_type=result_type,
        order_id=order.id,
    )
    if link is None:
        raise BusinessError(
            DATA_NOT_FOUND,
            detail={"reason": "share_link not found", "target_id": target_id},
        )
    return _portal_share_response(
        request=request,
        link=link,
        result_type=result_type,
        target_id=target_id,
        stats=svc.get_stats(link.code),
    )


@router.post("/portal/share-link", status_code=201)
def portal_create_share_link(
    payload: dict[str, Any],
    request: Request,
    settings: Settings = Depends(get_settings_dep),
) -> dict[str, Any]:
    result_type = str(payload.get("result_type") or "").strip()
    target_token = str(payload.get("target_token") or "").strip()
    permission = str(payload.get("permission") or "read").strip()
    ttl_days_raw = payload.get("ttl_days")
    replace_existing = bool(payload.get("replace_existing"))
    if not target_token:
        raise BusinessError(
            DATA_VALIDATION_FAILED,
            detail={"reason": "target_token is required"},
        )
    ttl_days: int | None = None
    if ttl_days_raw is not None:
        try:
            ttl_days = int(ttl_days_raw)
        except (TypeError, ValueError) as exc:
            raise BusinessError(
                DATA_VALIDATION_FAILED,
                detail={"reason": "ttl_days must be integer"},
            ) from exc
        if ttl_days <= 0:
            raise BusinessError(
                DATA_VALIDATION_FAILED,
                detail={"reason": "ttl_days must be > 0"},
            )

    order, target_id = _portal_share_target(
        result_type=result_type,
        target_token=target_token,
        settings=settings,
    )
    svc = ShortLinkService(db_path=settings.share_db_path)
    existing = _latest_portal_share_link(
        svc=svc,
        target_id=target_id,
        result_type=result_type,
        order_id=order.id,
    )
    if replace_existing and existing is not None and not existing.revoked:
        svc.revoke(existing.code)

    link = svc.create(
        report_id=target_id,
        owner_id=f"portal:{order.id}",
        permission=permission,
        ttl_days=ttl_days,
        note=f"{result_type}:{order.id}",
    )
    return _portal_share_response(
        request=request,
        link=link,
        result_type=result_type,
        target_id=target_id,
    )


@router.post("/portal/share-link/{code}/revoke")
def portal_revoke_share_link(
    code: str,
    payload: dict[str, Any],
    request: Request,
    settings: Settings = Depends(get_settings_dep),
) -> dict[str, Any]:
    result_type = str(payload.get("result_type") or "").strip()
    target_token = str(payload.get("target_token") or "").strip()
    order, target_id = _portal_share_target(
        result_type=result_type,
        target_token=target_token,
        settings=settings,
    )
    svc = ShortLinkService(db_path=settings.share_db_path)
    link = _latest_portal_share_link(
        svc=svc,
        target_id=target_id,
        result_type=result_type,
        order_id=order.id,
    )
    if link is None or link.code != code:
        raise BusinessError(DATA_NOT_FOUND, detail={"code": code})
    changed = svc.revoke(code)
    current = svc.get(code)
    if current is None:
        raise BusinessError(DATA_NOT_FOUND, detail={"code": code})
    payload = _portal_share_response(
        request=request,
        link=current,
        result_type=result_type,
        target_id=target_id,
        stats=svc.get_stats(code),
    )
    payload["changed"] = changed
    return payload

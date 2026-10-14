"""web_public 包 · orders 域（T2-2 由单文件拆分）。"""

from __future__ import annotations

from admin.errors import BIZ_RATE_LIMITED
from admin.errors.exceptions import BusinessError
from fastapi import Depends, HTTPException, Request
from data.orders.dao import DuplicateOrder, OrdersDAO
from data.orders.crypto import MissingEncryptionKey
from data.payments.service import PaymentError
from data.orders.public_flow import (
    PublicOrderCreate,
    create_public_order,
)
from admin.config import Settings, get_settings_dep
from data.orders import crypto
from collections import deque
from data.customer_portal.token import (
    issue_portal_token,
)
import threading
import time
from admin.routes.web_public._base import (
    PublicOrderCreated,
    _payment_service,
    logger,
    router,
)


_PUBLIC_ORDER_RATE_LIMIT = 5


_PUBLIC_ORDER_RATE_LIMIT_WINDOW_SECONDS = 60.0


_MAX_RATE_LIMIT_BUCKETS = 10000


_PUBLIC_ORDER_RATE_LIMIT_BUCKETS: dict[str, deque[float]] = {}


_PUBLIC_ORDER_RATE_LIMIT_LOCK = threading.Lock()


def _same_order_identity(existing: object, payload: PublicOrderCreate) -> bool:
    """H-1: 校验幂等回放请求与既有订单是否同一身份。

    规则：请求提供的每个联系方式（phone/wechat）都必须与既有订单一致；
    若请求未提供任何联系方式则拒绝（不应发生，PublicOrderCreate 已强制至少一个）。
    existing 为 Order 实例，其 customer_phone 已解密为明文。
    """
    req_phone = (payload.customer_phone or "").strip().lower()
    req_wechat = (payload.customer_wechat or "").strip().lower()
    if not req_phone and not req_wechat:
        return False
    existing_phone = (getattr(existing, "customer_phone", None) or "").strip().lower()
    existing_wechat = (getattr(existing, "customer_wechat", None) or "").strip().lower()
    if req_phone and req_phone != existing_phone:
        return False
    if req_wechat and req_wechat != existing_wechat:
        return False
    return True


def _public_order_rate_limit_key(
    request: Request, payload: PublicOrderCreate, settings: Settings
) -> str:
    client_host = request.client.host if request.client else "unknown"
    contact = (
        (payload.customer_phone or payload.customer_wechat or "unknown").strip().lower()
    )
    return f"{settings.orders_db_path}:{client_host}:{contact}"


def _prune_rate_limit_buckets(cutoff: float) -> None:
    if len(_PUBLIC_ORDER_RATE_LIMIT_BUCKETS) <= _MAX_RATE_LIMIT_BUCKETS:
        return
    for key in list(_PUBLIC_ORDER_RATE_LIMIT_BUCKETS.keys()):
        bucket = _PUBLIC_ORDER_RATE_LIMIT_BUCKETS[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if not bucket:
            del _PUBLIC_ORDER_RATE_LIMIT_BUCKETS[key]


def _assert_public_order_rate_limit(
    request: Request, payload: PublicOrderCreate, settings: Settings
) -> None:
    now = time.time()
    key = _public_order_rate_limit_key(request, payload, settings)
    cutoff = now - _PUBLIC_ORDER_RATE_LIMIT_WINDOW_SECONDS
    # M-2: 全路径加锁，避免并发下计数失真/竞态（对齐 auth.py 登录限流）。
    with _PUBLIC_ORDER_RATE_LIMIT_LOCK:
        _prune_rate_limit_buckets(cutoff)
        bucket = _PUBLIC_ORDER_RATE_LIMIT_BUCKETS.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _PUBLIC_ORDER_RATE_LIMIT:
            raise BusinessError(
                BIZ_RATE_LIMITED,
                detail={
                    "retry_after_seconds": int(_PUBLIC_ORDER_RATE_LIMIT_WINDOW_SECONDS)
                },
                http_status=429,
            )
        bucket.append(now)


def reset_public_order_rate_limit_for_tests() -> None:
    _PUBLIC_ORDER_RATE_LIMIT_BUCKETS.clear()


@router.post("/api/public/orders", response_model=PublicOrderCreated, status_code=201)
def create_public_order_endpoint(
    payload: PublicOrderCreate,
    request: Request,
    settings: Settings = Depends(get_settings_dep),
) -> PublicOrderCreated:
    _assert_public_order_rate_limit(request, payload, settings)

    try:
        payment_service = _payment_service(settings)
    except PaymentError as exc:
        logger.warning(
            "public order create blocked by payment provider readiness: %s", exc
        )
        raise HTTPException(
            status_code=503,
            detail="当前暂时无法创建订单，请稍后重试或联系客服获取人工协助。",
        ) from exc

    try:
        with OrdersDAO.connect(settings.orders_db_path) as dao:
            try:
                order = create_public_order(dao, payload)
            except DuplicateOrder:
                if not payload.idempotency_key:
                    raise
                existing = dao.get_by_external_id(
                    "web", f"idempotency:{payload.idempotency_key}"
                )
                if existing is None:
                    raise
                # H-1: 幂等回放必须校验请求者身份，禁止匿名用他人 key 回放并获取
                # 受害者 order_id / checkout_url / portal token（30 天全权凭证）。
                if not _same_order_identity(existing, payload):
                    logger.warning(
                        "public order idempotency replay rejected: identity mismatch "
                        "for key=%s",
                        payload.idempotency_key,
                    )
                    raise HTTPException(
                        status_code=409,
                        detail="该请求与已有订单信息不一致，请勿重复提交或用他人信息回放。",
                    )
                order = existing
    except MissingEncryptionKey as exc:
        crypto.get_fernet.cache_clear()
        logger.warning("public order create blocked by missing encryption key: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="当前暂时无法创建订单，请稍后重试或联系客服获取人工协助。",
        ) from exc

    portal_token = issue_portal_token(order.id, settings.portal_token_secret)
    try:
        checkout = payment_service.create_checkout(order.id)
    except PaymentError as exc:
        with OrdersDAO.connect(settings.orders_db_path) as dao:
            dao.delete(order.id, actor="public_web", reason="checkout_creation_failed")
        logger.warning("public order checkout creation failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="当前暂时无法创建订单，请稍后重试或联系客服获取人工协助。",
        ) from exc
    return PublicOrderCreated(
        order_id=order.id,
        source=order.source,
        status=order.status,
        service_version=order.service_version,
        amount_cents=order.amount_cents,
        next_step="payment",
        checkout_url=checkout.checkout_url,
        portal_status_url=f"/portal/{portal_token}/status",
        portal_info_url=f"/portal/{portal_token}/info",
    )

from __future__ import annotations

from types import SimpleNamespace

import pytest

from admin.errors.exceptions import BusinessError
from admin.routes import web_public as wp


def _request(host: str = "1.2.3.4") -> SimpleNamespace:
    return SimpleNamespace(client=SimpleNamespace(host=host))


def _payload(**overrides) -> SimpleNamespace:
    base = {
        "customer_phone": "13800000000",
        "customer_wechat": None,
        "idempotency_key": "same-key",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _settings() -> SimpleNamespace:
    return SimpleNamespace(orders_db_path="orders.db")


def test_rate_limit_not_bypassed_by_idempotency_key():
    """M1：带 idempotency_key 的请求也必须计入限流（防止随机 key 绕过）。"""
    wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS.clear()
    request = _request()
    payload = _payload()
    settings = _settings()

    for _ in range(wp._PUBLIC_ORDER_RATE_LIMIT):
        wp._assert_public_order_rate_limit(request, payload, settings)

    with pytest.raises(BusinessError):
        wp._assert_public_order_rate_limit(request, payload, settings)


def test_prune_removes_stale_buckets_when_over_cap(monkeypatch):
    """M1：桶数量超上界时清理过期桶，避免内存无限增长。"""
    import time
    from collections import deque

    from admin.routes.web_public import orders as wp_orders

    wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS.clear()
    wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS["old"] = deque([0.0])  # 远古时间戳
    wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS["new"] = deque([time.time()])
    # T2-2 拆分后，标量归属 orders 子模块，monkeypatch 需打到符号真正所在处。
    monkeypatch.setattr(wp_orders, "_MAX_RATE_LIMIT_BUCKETS", 1)

    wp._prune_rate_limit_buckets(
        time.time() - wp._PUBLIC_ORDER_RATE_LIMIT_WINDOW_SECONDS
    )

    assert "old" not in wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS
    assert "new" in wp._PUBLIC_ORDER_RATE_LIMIT_BUCKETS

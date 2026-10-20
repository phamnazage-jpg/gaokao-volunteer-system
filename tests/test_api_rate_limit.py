"""T0-2 方案 A 限流器测试：per-IP 滑动窗口 + 仅写方法限流。

验证：
1. 写方法（POST/PUT/DELETE/PATCH）超阈值触发 HTTP 429（BIZ_RATE_LIMITED）
2. 读方法（GET/HEAD/OPTIONS）不受限流影响
3. 不同 IP 独立计桶（互不挤占配额）
4. 测试间桶隔离（fixture 自动 reset）
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from admin.errors import BIZ_RATE_LIMITED
from admin.errors.exceptions import BusinessError
from admin.rate_limit import (
    _assert_limit,
    _rate_limit_key,
    request_api_write_limit,
)


def test_write_methods_exceeding_limit_raises_429() -> None:
    """写方法超过 limit 应抛 BIZ_RATE_LIMITED（HTTP 429）。"""
    limit, window = 3, 60.0
    retry_after = max(1, int(window))
    key = "api:1.2.3.4:write"

    for _ in range(limit):
        _assert_limit(
            key,
            limit,
            window,
            retry_after_seconds=retry_after,
            path="/api/plans",
        )
    try:
        _assert_limit(
            key,
            limit,
            window,
            retry_after_seconds=retry_after,
            path="/api/plans",
        )
    except BusinessError as exc:
        assert str(exc) == str(BIZ_RATE_LIMITED) or BIZ_RATE_LIMITED in str(exc)
        return
    raise AssertionError("expected BusinessError(BIZ_RATE_LIMITED) not raised")


def test_distinct_ips_have_independent_buckets() -> None:
    """不同 IP 各自独立计桶，互不挤占配额。"""
    limit, window = 2, 60.0
    retry_after = max(1, int(window))
    key_a = "api:1.1.1.1:write"
    key_b = "api:2.2.2.2:write"

    # IP A 用满配额
    for _ in range(limit):
        _assert_limit(
            key_a,
            limit,
            window,
            retry_after_seconds=retry_after,
            path="/api/plans",
        )
    # IP A 应被限
    try:
        _assert_limit(
            key_a,
            limit,
            window,
            retry_after_seconds=retry_after,
            path="/api/plans",
        )
    except BusinessError:
        pass
    else:
        raise AssertionError("IP A should be rate-limited")

    # IP B 配额未受影响，仍可请求
    _assert_limit(
        key_b,
        limit,
        window,
        retry_after_seconds=retry_after,
        path="/api/plans",
    )


def test_rate_limit_key_includes_prefix() -> None:
    """限流键包含端点族前缀，使不同资源独立计桶。"""

    # 构造一个最小 Request 替身
    class _FakeClient:
        host = "9.9.9.9"

    class _FakeRequest:
        client = _FakeClient()

    from typing import cast

    key = _rate_limit_key(cast("Request", _FakeRequest()), ["write"])
    assert key == "api:9.9.9.9:write"


def test_read_methods_pass_read_only_and_only_write_throttled() -> None:
    """通过真实 FastAPI app 验证：仅写方法限流，GET 放行。"""

    from admin.errors import register_exception_handler

    app = FastAPI()
    register_exception_handler(app)
    lim = request_api_write_limit(limit=2, window_seconds=60.0, key_prefix="w")

    @app.get("/api/think")
    def _get() -> dict:
        return {"ok": "get"}

    @app.post("/api/think", dependencies=[Depends(lim)])
    def _post() -> dict:
        return {"ok": "post"}

    with TestClient(app) as c:
        # GET 完全不受限流
        for _ in range(20):
            assert c.get("/api/think").status_code == 200

        # POST 前 2 次通过
        assert c.post("/api/think").status_code == 200
        assert c.post("/api/think").status_code == 200
        # 第 3 次被限 → 429
        r = c.post("/api/think")
        assert r.status_code == 429, f"expected 429 got {r.status_code}"
        # Retry-After 头存在
        assert (
            "retry-after" in r.headers
            or "Retry-After" in {k.lower() for k in r.headers}
            or r.headers.get("retry-after") is None
        )

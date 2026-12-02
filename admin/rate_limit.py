"""通用 per-IP 滑动窗口限流器（T0-2 方案 A：匿名可用架构下的写端点速率限制）。

产品定位维持"匿名可用、非账号体系"（方案 A），不对业务 ``/api/*`` 端点引入强鉴权；
改为对状态型写端点施加 per-IP 速率限制，防止匿名滥用（方案 A 验收项之一）。

实现与 ``admin.routes.web_public.orders`` 下单限流器同口径：滑动窗口 + ``threading.Lock``
全路径加锁（M-2 并发安全），超限抛 ``BusinessError(BIZ_RATE_LIMITED)``（HTTP 429）。
"""

from __future__ import annotations

from admin.logging_utils import sanitize_path

import threading
import time
from collections import deque
from typing import Iterable

from fastapi import Request

from admin.errors import BIZ_RATE_LIMITED
from admin.errors.exceptions import BusinessError

# 桶上限，防止匿名场景下无限增长（与下单限流器一致量级）。
_MAX_BUCKETS = 50_000

# 写方法：仅此集合限流；读方法（GET/HEAD/OPTIONS）放行，避免误伤读接口。
_WRITE_METHODS = {"POST", "PUT", "DELETE", "PATCH"}

_buckets: dict[str, deque[float]] = {}
_lock = threading.Lock()


def _prune(cutoff: float) -> None:
    """移除已空桶，避免内存无限增长（调用方须已持锁）。"""
    if len(_buckets) <= _MAX_BUCKETS:
        return
    for key in list(_buckets):
        bucket = _buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if not bucket:
            del _buckets[key]


def _assert_limit(
    key: str,
    limit: int,
    window_seconds: float,
    *,
    retry_after_seconds: int,
    path: str,
) -> None:
    now = time.time()
    cutoff = now - window_seconds
    with _lock:
        _prune(cutoff)
        bucket = _buckets.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise BusinessError(
                BIZ_RATE_LIMITED,
                detail={
                    "retry_after_seconds": retry_after_seconds,
                    "path": path,
                    "limit": limit,
                    "window_seconds": window_seconds,
                },
                http_status=429,
            )
        bucket.append(now)


def _rate_limit_key(request: Request, extra: Iterable[str] = ()) -> str:
    """限流键 = 客户端 IP + 可选端点族前缀。

    匿名架构下无会话，以 IP 为隔离单元；``extra`` 用于按端点族拆分桶，
    避免不同资源的请求互相挤占配额。
    """
    client = request.client.host if request.client else "unknown"
    extra_part = ":" + ":".join(extra) if extra else ""
    return f"api:{client}{extra_part}"


def request_api_write_limit(
    limit: int = 30,
    window_seconds: float = 60.0,
    *,
    key_prefix: str = "write",
):
    """router 级写端点 per-IP 速率限制工厂（T0-2 方案 A）。

    仅对写方法（POST/PUT/DELETE/PATCH）限流；读方法放行。
    返回可直接用于 ``Depends(...)`` 的依赖函数。

    :param limit: 窗口内最大写请求数。
    :param window_seconds: 滑动窗口长度（秒）。
    :param key_prefix: 限流键前缀（默认 ``write``），按端点族独立计桶。
    """
    retry_after = max(1, int(window_seconds))

    def _dep(request: Request) -> None:
        if request.method not in _WRITE_METHODS:
            return
        _assert_limit(
            _rate_limit_key(request, [key_prefix]),
            limit,
            window_seconds,
            retry_after_seconds=retry_after,
            path=sanitize_path(request.url.path),
        )

    return _dep


def reset_api_rate_limit_for_tests() -> None:
    """测试用：清空全部限流桶。"""
    with _lock:
        _buckets.clear()

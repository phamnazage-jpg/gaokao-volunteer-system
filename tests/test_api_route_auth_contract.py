"""API 路由鉴权契约：禁止新增无任何保护的 /api/* 端点。

方案 A（匿名业务 API + per-IP 限流）是产品决策，已落地。
每个 /api/* 路由必须至少满足以下之一：
1. admin 鉴权（require_role）
2. 用户鉴权（get_current_user）
3. per-IP 限流（request_api_write_limit）——匿名写端点用
4. portal token 校验（verify_portal_token 在 handler 内）

新增路由若三者皆无，本测试报红。
"""

from __future__ import annotations

from admin.app import create_app


def _dep_qualnames(route) -> list[str]:
    out: list[str] = []

    def walk(dep) -> None:
        if dep is None:
            return
        call = getattr(dep, "call", None)
        if call is not None:
            out.append(getattr(call, "__qualname__", str(call)))
        for child in getattr(dep, "dependencies", []) or []:
            walk(child)

    walk(getattr(route, "dependant", None))
    return out


# 显式例外：这些端点本身不依赖上述保护，但各有独立机制。
# - auth/login: 认证入口本身，靠密码校验 + 登录限流（5 次/300s）
# - auth/logout: 无副作用的会话清理
# - public/orders: 匿名下单是方案 A 的产品决策，靠 handler 内 per-IP 限流
# - public/payments/*: webhook 在 handler 内验签（hmac.compare_digest / RSA2）
_EXPLICIT_ALLOWLIST = {
    "/api/auth/login",
    "/api/auth/logout",
    "/api/public/orders",
    "/api/public/payments/mock/webhook",
    "/api/public/payments/alipay/notify",
}


def _is_protected(route) -> bool:
    path = getattr(route, "path", "")
    if path in _EXPLICIT_ALLOWLIST:
        return True
    names = _dep_qualnames(route)
    joined = " ".join(names)
    return any(
        marker in joined
        for marker in (
            "require_role",
            "get_current_user",
            "request_api_write_limit",
            "verify_portal_token",
        )
    )


def test_all_api_routes_have_auth_or_rate_limit():
    app = create_app()
    unprotected = [
        getattr(r, "path", "")
        for r in app.routes
        if getattr(r, "path", "").startswith("/api/") and not _is_protected(r)
    ]
    assert unprotected == [], f"未保护的 /api/* 路由: {unprotected}"


def test_contract_covers_meaningful_number_of_routes():
    """防止测试本身因路由枚举失效而变成 no-op。"""
    app = create_app()
    api_routes = [r for r in app.routes if getattr(r, "path", "").startswith("/api/")]
    assert len(api_routes) >= 50, f"枚举到的 API 路由过少: {len(api_routes)}"

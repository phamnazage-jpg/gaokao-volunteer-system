"""H-1 幂等回放 IDOR 回归测试。

背景：匿名请求携带他人 idempotency_key 时，修复前会回放既有订单并重新签发
portal token（30 天全权凭证），泄露受害者 order_id / checkout_url / portal token。
修复后：异身份 → 409 且不返回任何凭证；同身份 → 201 且 order_id 与首次一致。
"""

from __future__ import annotations


def _create_payload(**overrides):
    base = {
        "service_version": "standard",
        "amount_cents": 9900,
        "customer_name": "张家长",
        "customer_phone": "13800138000",
        "candidate_name": "张三",
        "candidate_province": "湖南",
        "idempotency_key": "replay-key-001",
    }
    base.update(overrides)
    return base


def test_same_identity_same_key_returns_same_order(client):
    """同身份 + 同 key → 201 且返回同一 order_id（防回归）。"""
    first = client.post("/api/public/orders", json=_create_payload())
    assert first.status_code == 201, first.text
    first_body = first.json()

    second = client.post("/api/public/orders", json=_create_payload())
    assert second.status_code == 201, second.text
    assert second.json()["order_id"] == first_body["order_id"]


def test_different_identity_same_key_is_rejected(client):
    """H-1: 异身份 + 同 key → 409，且响应不得含 portal token / checkout_url。"""
    first = client.post("/api/public/orders", json=_create_payload())
    assert first.status_code == 201, first.text

    # 攻击者用同一 idempotency_key 但换成自己的手机号
    attack = client.post(
        "/api/public/orders",
        json=_create_payload(customer_phone="13900000002", candidate_name="李四"),
    )
    assert attack.status_code == 409, attack.text
    # 关键：不得泄露受害者凭证
    assert "portal_status_url" not in attack.text
    assert "portal_info_url" not in attack.text
    assert "checkout_url" not in attack.text
    assert first.json()["order_id"] not in attack.text


def test_different_wechat_same_key_is_rejected(client):
    """H-1: 仅微信与既有订单不一致时同样拒绝。"""
    first = client.post(
        "/api/public/orders",
        json=_create_payload(customer_phone=None, customer_wechat="wx-victim"),
    )
    assert first.status_code == 201, first.text

    attack = client.post(
        "/api/public/orders",
        json=_create_payload(
            customer_phone=None,
            customer_wechat="wx-attacker",
            idempotency_key="replay-key-001",
        ),
    )
    assert attack.status_code == 409, attack.text

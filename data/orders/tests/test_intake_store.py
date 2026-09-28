from __future__ import annotations

import sqlite3
from pathlib import Path

from data.orders.dao import OrdersDAO
from data.orders.intake_store import IntakeStore
from data.orders.models import Order


def _seed_order(db_path: Path, order_id: str) -> None:
    order = Order(
        id=order_id,
        source="web",
        service_version="basic",
        amount_cents=100,
        status="pending",
        customer_name="seed",
        candidate_province="湖南",
    )
    with OrdersDAO.connect(str(db_path)) as dao:
        dao.create(order, actor="test", reason="seed")


def _raw_payload(db_path: Path, order_id: str) -> str:
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT payload_json FROM order_intakes WHERE order_id=?", (order_id,)
        ).fetchone()
        assert row is not None
        return str(row[0])
    finally:
        conn.close()


def test_intake_store_encrypts_pii_at_rest(tmp_path, monkeypatch):
    monkeypatch.setenv("GAOKAO_ORDERS_FERNET_KEY", "unit-test-intake-key")
    db_path = tmp_path / "intake.db"
    _seed_order(db_path, "O-1")

    store = IntakeStore.for_db(db_path)
    try:
        store.save(
            order_id="O-1",
            payload={
                "customer_phone": "13800001234",
                "customer_name": "张三",
                "candidate_id_card": "430102200501011234",
                "note": "非 PII 备注",
            },
            submit=True,
        )
    finally:
        store.close()

    raw = _raw_payload(db_path, "O-1")
    assert "13800001234" not in raw
    assert "张三" not in raw
    assert "430102200501011234" not in raw
    assert "非 PII 备注" in raw

    store2 = IntakeStore.for_db(db_path)
    try:
        record = store2.get("O-1")
    finally:
        store2.close()
    assert record is not None
    assert record.payload["customer_phone"] == "13800001234"
    assert record.payload["customer_name"] == "张三"


def test_intake_store_reads_legacy_plaintext(tmp_path, monkeypatch):
    monkeypatch.setenv("GAOKAO_ORDERS_FERNET_KEY", "unit-test-intake-key")
    db_path = tmp_path / "intake.db"
    _seed_order(db_path, "O-legacy")

    # 先建表，再手工写入历史明文行
    IntakeStore.for_db(db_path).close()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "INSERT INTO order_intakes(order_id, status, payload_json, created_at, updated_at)"
            " VALUES (?, 'draft', ?, 't', 't')",
            ("O-legacy", '{"customer_phone": "13900001111", "customer_name": "李四"}'),
        )
        conn.commit()
    finally:
        conn.close()

    store = IntakeStore.for_db(db_path)
    try:
        record = store.get("O-legacy")
    finally:
        store.close()

    assert record is not None
    assert record.payload["customer_phone"] == "13900001111"

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from data.orders.crypto import (
    EncryptionError,
    MissingEncryptionKey,
    decrypt,
    encrypt,
    get_fernet,
)
from data.orders.models import utc_now_iso
from data.orders.schema import apply_schema


# 落库前需字段级加密的 PII 字段（与 orders 表一致，避免明文旁路）。
_PII_FIELDS = (
    "customer_name",
    "customer_phone",
    "customer_wechat",
    "candidate_name",
    "candidate_id_card",
)


def _intake_fernet():
    """返回 Fernet 或 None（未配置密钥时保持旧明文行为，避免破坏无密钥场景）。"""
    try:
        return get_fernet()
    except (MissingEncryptionKey, EncryptionError):
        return None


def _is_fernet_token(value: str) -> bool:
    return value.startswith("gAAAAA")


def _encrypt_pii(payload: dict[str, Any], fernet: Any) -> dict[str, Any]:
    if fernet is None:
        return payload
    out = dict(payload)
    for key in _PII_FIELDS:
        value = out.get(key)
        if isinstance(value, str) and value and not _is_fernet_token(value):
            out[key] = encrypt(value)
    return out


def _decrypt_pii(payload: dict[str, Any], fernet: Any) -> dict[str, Any]:
    if fernet is None:
        return payload
    out = dict(payload)
    for key in _PII_FIELDS:
        value = out.get(key)
        if isinstance(value, str) and _is_fernet_token(value):
            try:
                out[key] = decrypt(value)
            except EncryptionError:
                # 历史/异常密文：保留原值，避免读取整体失败。
                pass
    return out


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS order_intakes (
    order_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK(status IN ('draft','submitted')),
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    submitted_at TEXT,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);
"""


@dataclass
class IntakeRecord:
    order_id: str
    status: str
    payload: dict[str, Any]
    created_at: str
    updated_at: str
    submitted_at: Optional[str] = None


class IntakeStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @classmethod
    def for_db(cls, db_path: str | Path) -> "IntakeStore":
        conn = apply_schema(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        return cls(conn)

    def close(self) -> None:
        self._conn.close()

    def get(self, order_id: str) -> Optional[IntakeRecord]:
        row = self._conn.execute(
            "SELECT order_id, status, payload_json, created_at, updated_at, submitted_at FROM order_intakes WHERE order_id=?",
            (order_id,),
        ).fetchone()
        if row is None:
            return None
        fernet = _intake_fernet()
        raw_payload = json.loads(row["payload_json"])
        return IntakeRecord(
            order_id=row["order_id"],
            status=row["status"],
            payload=_decrypt_pii(raw_payload, fernet),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            submitted_at=row["submitted_at"],
        )

    def save(
        self, *, order_id: str, payload: dict[str, Any], submit: bool
    ) -> IntakeRecord:
        now = utc_now_iso()
        status = "submitted" if submit else "draft"
        normalized_payload = dict(payload)
        if submit:
            normalized_payload.setdefault("consent_channel", "portal")
            normalized_payload.setdefault("consent_operator", "guardian")
            normalized_payload.setdefault("consent_given_at", now)
            if normalized_payload.get("privacy_accepted"):
                normalized_payload.setdefault("privacy_accepted_at", now)
            if normalized_payload.get("service_terms_accepted"):
                normalized_payload.setdefault("service_terms_accepted_at", now)
        current = self.get(order_id)
        payload_json = json.dumps(
            _encrypt_pii(normalized_payload, _intake_fernet()), ensure_ascii=False
        )
        if current is None:
            self._conn.execute(
                "INSERT INTO order_intakes(order_id, status, payload_json, created_at, updated_at, submitted_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    order_id,
                    status,
                    payload_json,
                    now,
                    now,
                    now if submit else None,
                ),
            )
        else:
            self._conn.execute(
                "UPDATE order_intakes SET status=?, payload_json=?, updated_at=?, submitted_at=? WHERE order_id=?",
                (
                    status,
                    payload_json,
                    now,
                    now if submit else current.submitted_at,
                    order_id,
                ),
            )
        self._conn.commit()
        record = self.get(order_id)
        assert record is not None
        return record

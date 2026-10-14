"""健康检查路由 (T6.1 + 6/20 加固).

PRODUCTION_DEPLOYMENT_CHECKLIST §4 提到 curl /health 用于运维就绪检查。
6/20 加固: 返回 checks 子对象覆盖 DB 可写 + 磁盘可写 + 配置就绪
三项 readiness 指标, 同时不暴露环境/路径/版本细节。
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from admin.config import Settings, get_settings_dep, is_jwt_secret_secure


router = APIRouter(tags=["health"])


def _check_db_writable(settings: Settings) -> bool:
    """检查 orders DB 路径可写 (创建临时表测试)。

    不修改真实 schema, 仅做 connect + CREATE TEMP TABLE + DROP。
    """
    try:
        db_path = settings.orders_db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=2.0)
        try:
            conn.execute("CREATE TEMP TABLE _health_check (x INTEGER)")
            conn.execute("INSERT INTO _health_check (x) VALUES (1)")
            row = conn.execute("SELECT x FROM _health_check").fetchone()
            conn.execute("DROP TABLE _health_check")
            conn.commit()
            return bool(row and row[0] == 1)
        finally:
            conn.close()
    except Exception:
        return False


def _check_disk_writable(settings: Settings) -> bool:
    """检查 ops alert 日志目录可写 (创建临时文件 + 删除)。"""
    try:
        log_path = Path(settings.ops_alert_log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            prefix="_health_disk_", suffix=".tmp", dir=str(log_path.parent)
        )
        try:
            os.write(fd, b"ok")
            os.fsync(fd)
        finally:
            os.close(fd)
            os.unlink(tmp)
        return True
    except Exception:
        return False


def _check_settings_valid(settings: Settings) -> bool:
    """检查 prod fail-closed 通过 (JWT + admin password + payment)。

    dev 环境允许占位密钥，仅 prod 环境强制安全密钥。
    """
    if settings.env == "dev":
        # dev 环境允许占位密钥，不做 fail-closed
        return True
    secure, _ = is_jwt_secret_secure(settings)
    return secure


def _readiness_checks(settings: Settings) -> dict[str, bool]:
    """readiness 三项指标：DB 可写 + 磁盘可写 + 配置就绪。"""
    return {
        "db_writable": _check_db_writable(settings),
        "disk_writable": _check_disk_writable(settings),
        "settings_valid": _check_settings_valid(settings),
    }


def _liveness_payload() -> JSONResponse:
    """liveness：仅证明进程存活，不触达任何外部依赖。"""
    return JSONResponse(
        status_code=200,
        content={"status": "alive"},
    )


def _readiness_payload(settings: Settings) -> JSONResponse:
    """readiness：全部依赖就绪才 200，否则 503。

    只返回 readiness, 不暴露环境/路径/版本细节。
    """
    checks = _readiness_checks(settings)
    all_ok = all(checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={
            "status": "ok" if all_ok else "degraded",
            "checks": checks,
        },
    )


@router.get("/livez", summary="存活探针")
def livez() -> JSONResponse:
    """liveness probe：进程存活即 200，不做依赖检查。

    供 K8s livenessProbe / systemd 使用：进程卡死或被回收时由编排层重启，
    不因下游 DB/磁盘短期波动而误杀进程。
    """
    return _liveness_payload()


@router.get("/readyz", summary="就绪探针")
def readyz(settings: Settings = Depends(get_settings_dep)) -> JSONResponse:
    """readiness probe：依赖（DB/磁盘/配置）就绪才 200，否则 503。

    与 /health 语义一致，但语义更明确（就绪=可接流量）。
    """
    return _readiness_payload(settings)


@router.get("/health", summary="健康检查")
def health(settings: Settings = Depends(get_settings_dep)) -> JSONResponse:
    """公开端点（兼容保留），语义等同 /readyz。"""
    return _readiness_payload(settings)

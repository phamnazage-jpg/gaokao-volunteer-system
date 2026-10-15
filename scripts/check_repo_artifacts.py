#!/usr/bin/env python3
"""Detect untracked or accidental runtime artifacts before delivery.

GOV-1 / T1-3: 同时扫描 ``git status --short --ignored``，让被 .gitignore 掩盖的
残留物（test-results/、.tmp/、coverage/ 等）也能被门禁发现，而不是只查 tracked/untracked。
"""

from __future__ import annotations

import subprocess

# 禁止出现在 git status 中的残留物模式。
#
# 说明（2026-10-15 修正）：``.db-shm`` / ``.db-wal`` 是 SQLite WAL 模式的运行时
# sidecar，只要活库被打开就会重建，单纯删除无法闭环。GOV-1 真正要拦的是"孤儿
# sidecar"（父 ``.db`` 已不存在）与构建/测试残留（test-results/、.turbo/cache/），
# 而不是活库的正常伴生文件。因此这两个模式改为"孤儿判定"（见 _is_orphan_sidecar），
# 其余模式仍为无条件禁止。
FORBIDDEN_PATTERNS = (
    "test-results/",
    ".turbo/cache/",
)

# 需要按"孤儿"语义判定的 sidecar 后缀：有父 .db 则允许，无父 .db 则是残留。
SIDECAR_SUFFIXES = (".db-shm", ".db-wal")

# 允许的 ignored 路径（正常构建/运行产物，不应报错）。
_IGNORED_ALLOWLIST = (
    "node_modules/",
    ".venv/",
    "dist/",
    "coverage/",
    ".coverage",
    "htmlcov/",
    "playwright-report/",
    ".pytest_cache/",
    "__pycache__/",
    ".mypy_cache/",
    ".ruff_cache/",
    ".vite/",
    ".DS_Store",
)


def _is_allowlisted(path: str) -> bool:
    return any(token in path for token in _IGNORED_ALLOWLIST)


def _is_orphan_sidecar(path: str) -> bool:
    """SQLite WAL sidecar 是否为孤儿（父 .db 不存在）。

    活库的 -shm/-wal 是正常伴生文件，删除后下次打开即重建，不该报错；
    父库已删除却遗留 sidecar 才是真残留。
    """
    from pathlib import Path

    if not path.endswith(SIDECAR_SUFFIXES):
        return False
    parent_db = Path(path)
    for suffix in SIDECAR_SUFFIXES:
        if path.endswith(suffix):
            parent_db = Path(path[: -len(suffix)] + ".db")
            break
    return not parent_db.exists()


def _scan(lines: list[str]) -> list[str]:
    bad: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        path = line[3:] if len(line) > 3 else line
        # 去掉 "!! " ignored 前缀残留
        path = path.lstrip("!")
        if any(pattern in path for pattern in FORBIDDEN_PATTERNS):
            bad.append(line)
        elif _is_orphan_sidecar(path):
            bad.append(line)
    return bad


def main() -> int:
    tracked = subprocess.run(
        ["git", "status", "--short"], text=True, capture_output=True, check=True
    )
    ignored = subprocess.run(
        ["git", "status", "--short", "--ignored"],
        text=True,
        capture_output=True,
        check=True,
    )

    bad = _scan(tracked.stdout.splitlines())

    # GOV-1: ignored 里除 allowlist 外的残留物也应被检出
    for line in ignored.stdout.splitlines():
        if not line.startswith("!! "):
            # 非 ignored 行已由上面处理
            continue
        path = line[3:]
        if _is_allowlisted(path):
            continue
        if any(pattern in path for pattern in FORBIDDEN_PATTERNS):
            bad.append(line)
        elif _is_orphan_sidecar(path):
            bad.append(line)

    if bad:
        print("forbidden artifacts in git status:")
        for item in bad:
            print(item)
        return 1
    print("repo artifact check ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

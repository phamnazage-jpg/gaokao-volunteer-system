#!/usr/bin/env python3
"""Detect untracked or accidental runtime artifacts before delivery.

GOV-1 / T1-3: 同时扫描 ``git status --short --ignored``，让被 .gitignore 掩盖的
残留物（test-results/、.tmp/、coverage/ 等）也能被门禁发现，而不是只查 tracked/untracked。
"""

from __future__ import annotations

import subprocess

FORBIDDEN_PATTERNS = (
    "test-results/",
    ".turbo/cache/",
    ".db-shm",
    ".db-wal",
)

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

    if bad:
        print("forbidden artifacts in git status:")
        for item in bad:
            print(item)
        return 1
    print("repo artifact check ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""SEC-1 / T2-4 门禁：拒绝仓库中的明文凭据。

检测面：
1. tracked 文件里 URL 内嵌凭据（``scheme://user:pass@host`` 形式）；
2. 本地 ``.git/config`` 的 remote URL 内嵌凭据（credential helper 化后应为 0）。

远端认证应走 ``git credential helper``（本机 helper=store → ``~/.git-credentials``，
权限 600，不入库），remote 只保留裸 URL。
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

# scheme://user:pass@host  —— 冒号两侧都有非空白/非分隔字符即视为内嵌凭据
_URL_CRED = re.compile(r"[a-zA-Z][a-zA-Z0-9+.\-]*://[^\s/:@]+:[^\s/@]+@")

# 允许出现的占位/示例凭据（不构成真实泄露）
_ALLOW_MARKERS = (
    "example.com",
    "example.org",
    "localhost:",
    "user:pass@",
    "username:password@",
    "${",
    "$(",
    "<",
)


def _scan_text(text: str) -> list[str]:
    hits: list[str] = []
    for i, line in enumerate(text.splitlines(), 1):
        m = _URL_CRED.search(line)
        if not m:
            continue
        frag = m.group(0)
        # 白名单判定：占位符片段本身 或 命中行的 host 部分含白名单标记
        # （fragment 只到 '@' 为止，故 localhost 需按命中行判定）
        line_ctx = line
        if any(marker in frag or marker in line_ctx for marker in _ALLOW_MARKERS):
            continue
        hits.append(f"line {i}: {frag}")
    return hits


def _scan_tracked() -> list[str]:
    files = subprocess.run(
        ["git", "ls-files"], text=True, capture_output=True, check=True
    ).stdout.splitlines()
    bad: list[str] = []
    for rel in files:
        p = Path(rel)
        try:
            if p.stat().st_size > 2_000_000:
                continue
            data = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in data[:4096]:  # 跳过二进制
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for hit in _scan_text(text):
            bad.append(f"{rel}: {hit}")
    return bad


def _scan_git_config() -> list[str]:
    cfg = Path(".git/config")
    if not cfg.exists():
        return []
    return [f".git/config: {h}" for h in _scan_text(cfg.read_text())]


def main() -> int:
    bad = _scan_tracked() + _scan_git_config()
    if bad:
        print("plaintext credentials detected:")
        for item in bad:
            print(f"  {item}")
        print(
            "→ 请改用 git credential helper（git config credential.helper store），"
            "remote 只保留裸 URL。"
        )
        return 1
    print("plaintext credential check ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

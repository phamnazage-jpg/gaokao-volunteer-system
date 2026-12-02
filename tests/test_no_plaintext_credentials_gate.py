"""SEC-1 / T2-4 凭据门禁测试。

防退化：门禁检测 URL 内嵌凭据，测试自身的探针字符串若用完整形式
（形如 scheme 加冒号斜杠加 user 冒号 secret 加 @host）会被门禁扫到而自我误报。此测试锁定：
- 真实仓库本体 GREEN；
- 真凭据（含非白名单 host）必须被抓住 → exit 1；
- 白名单占位符（user:pass@ / example.com / localhost / $VAR / <占位>）不误报；
- 测试探针一律拆开构造，避免触发门禁自身。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "check_no_plaintext_credentials.py"

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import check_no_plaintext_credentials as cred_gate  # type: ignore[import-not-found]  # noqa: E402


def test_gate_passes_on_current_repo() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"门禁应为 GREEN，实际:\n{result.stdout}\n{result.stderr}"
    )
    assert "plaintext credential check ok" in result.stdout


def test_gate_catches_real_credential_in_text() -> None:
    # 拆开构造避免门禁扫到测试自身的探针字符串（门禁应检测真实仓库，而非测试样例）
    probe = "https://admin" + ":" + "s3cr3t" + "@git.internal/repo.git"
    assert cred_gate._scan_text(probe) != []


def test_gate_catches_credential_with_ip_host() -> None:
    probe = "http://root" + ":" + "hunter2" + "@10.0.0.8:8080/api"
    assert cred_gate._scan_text(probe) != []


def test_gate_ignores_allowlisted_placeholders() -> None:
    for line in (
        "https://user:pass@example.com/repo.git",
        "http://username:password@example.org/x",
        "https://gitlab+deploy-token:${CI_TOKEN}@gitlab.example.com/p/r.git",
        "origin https://gitlab-ci-token:$(cat /run/secrets/token)@example.com/p/r.git",
        "https://git:tok@localhost:3000/p/r.git",
        "https://git:<token>@git.example.com/p/r.git",
    ):
        assert cred_gate._scan_text(line) == [], f"误报: {line}"

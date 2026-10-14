"""T2-3: 文档一致性门禁防回退测试。

保证 `scripts/check_docs_consistency.py` 在真实仓库本体为 GREEN，
且注入漂移后能可靠变 RED，防止门禁被绕过或空转。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GATE = PROJECT_ROOT / "scripts/check_docs_consistency.py"
README = PROJECT_ROOT / "README.md"


def _run_gate() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PROJECT_ROOT / ".venv/bin/python"), str(GATE)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )


def test_gate_passes_on_current_repo() -> None:
    result = _run_gate()
    assert result.returncode == 0, (
        f"门禁应为 GREEN，实际:\n{result.stdout}\n{result.stderr}"
    )


def test_gate_detects_readme_drift() -> None:
    original = README.read_text(encoding="utf-8")
    try:
        README.write_text(
            original.replace("输出 31 省 province-level", "输出 27 省 province-level"),
            encoding="utf-8",
        )
        result = _run_gate()
        assert result.returncode == 1, "注入 README 省数漂移后门禁应为 RED"
        assert "crowd_db 省数" in result.stdout
    finally:
        README.write_text(original, encoding="utf-8")

    assert _run_gate().returncode == 0, "恢复后门禁应回到 GREEN"

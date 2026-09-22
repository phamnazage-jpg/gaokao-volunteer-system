"""规则真相源对未覆盖省份的行为回归。

背景：`rules/_truth/province/` 仅覆盖 27 省，而 crowd_db 覆盖 31 省。
对未覆盖省份（如 山西/内蒙古/陕西/宁夏），loader 必须给出显式错误而不是
`KeyError` 崩溃。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from data.rules.loader import RuleLoader, UnsupportedProvinceError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "gaokao-cli"


def test_loader_raises_unsupported_province() -> None:
    loader = RuleLoader.from_truth_root(PROJECT_ROOT / "rules" / "_truth")

    assert "湖南" in loader.active_provinces()
    with pytest.raises(UnsupportedProvinceError) as exc:
        loader.list_province_rules("山西")

    assert exc.value.province == "山西"
    assert "湖南" in exc.value.supported


def test_rules_list_cli_reports_unsupported_province(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "rules", "list", "--province", "山西", "--json"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    assert proc.returncode != 0
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False
    assert payload["error"] == "UNSUPPORTED_PROVINCE"
    assert payload["province"] == "山西"
    assert "Traceback" not in proc.stderr


def test_audit_run_cli_reports_unsupported_province(tmp_path: Path) -> None:
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"candidates": []}), encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "audit",
            "run",
            "--province",
            "山西",
            "--plan",
            str(plan),
            "--json",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    assert proc.returncode != 0
    payload = json.loads(proc.stdout)
    assert payload["error"] == "UNSUPPORTED_PROVINCE"
    assert "Traceback" not in proc.stderr

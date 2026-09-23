from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


def test_llm_domain_data_coverage_gate_passes() -> None:
    proc = subprocess.run(
        [sys.executable, "scripts/check_llm_domain_data_coverage.py"],
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "llm domain data coverage ok" in proc.stdout


def _load_gate_module():
    spec = importlib.util.spec_from_file_location(
        "check_llm_domain_data_coverage",
        ROOT / "scripts" / "check_llm_domain_data_coverage.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_gate_flags_empty_program_without_exemption() -> None:
    """未被豁免的空院校数据必须让门禁失败（防再次假阴性放行）。"""
    mod = _load_gate_module()
    prompt_text = "\n".join(kw for kw, _pt, _syn in mod.REQUIRED_COVERAGE)
    data: dict[str, Any] = {
        "programs": [{} for _ in range(16)],
        "program_schools": {pt: [{"school": "x"}] for _kw, pt, _syn in mod.REQUIRED_COVERAGE},
    }
    data["program_schools"]["public_agriculture"] = []
    data["program_schools"]["military_academy"] = []  # 已登记豁免
    rules: dict[str, Any] = {"rules": [{} for _ in range(44)]}

    _missing_prompt, _missing_data, empty_unexempted, empty_exempted = mod.evaluate(
        prompt_text, data, rules
    )

    assert "public_agriculture" in empty_unexempted
    assert "military_academy" in empty_exempted

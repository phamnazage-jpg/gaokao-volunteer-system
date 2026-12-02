"""check_majors_evidence gate 防退化测试（EV-1 / D3-P1）。

证明门禁真能抓问题，不是 no-op：
- 缺 provenance → exit 1
- 非法 evidence_level → exit 1
- official_release 缺 publisher/source_url/verified_by → exit 1
- seed_estimated 缺 note → exit 1
- 合法样本 → exit 0
- 真实仓库本体必须 GREEN
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GATE = PROJECT_ROOT / "scripts" / "check_majors_evidence.py"

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import check_majors_evidence as gate  # type: ignore[import-not-found]  # noqa: E402


def _write(kind: str, tmp_path: Path, payload: dict) -> None:
    fpath = tmp_path / kind / "2024" / "x.json"
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _init(tmp_path: Path) -> None:
    for kind in ("rankings", "employment", "employment_official", "scores"):
        (tmp_path / kind / "2024").mkdir(parents=True, exist_ok=True)


def test_gate_passes_on_current_repo() -> None:
    """真实仓库本体必须 GREEN。"""
    result = subprocess.run(
        [sys.executable, str(GATE)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"门禁应为 GREEN，实际:\n{result.stdout}\n{result.stderr}"
    )
    assert "majors evidence gate: PASS" in result.stdout


def test_gate_rejects_missing_provenance(tmp_path, capsys) -> None:
    _init(tmp_path)
    _write("rankings", tmp_path, {"major_name": "x", "rankings": []})
    assert gate.run_gate(tmp_path, root=tmp_path) == 1
    assert "missing provenance" in capsys.readouterr().out


def test_gate_rejects_bad_evidence_level(tmp_path, capsys) -> None:
    _init(tmp_path)
    _write("rankings", tmp_path, {"provenance": {"evidence_level": "trusted"}})
    assert gate.run_gate(tmp_path, root=tmp_path) == 1
    assert "bad evidence_level" in capsys.readouterr().out


def test_gate_rejects_invalid_json(tmp_path, capsys) -> None:
    _init(tmp_path)
    fpath = tmp_path / "rankings" / "2024" / "x.json"
    fpath.write_text("{not json", encoding="utf-8")
    assert gate.run_gate(tmp_path, root=tmp_path) == 1
    assert "invalid JSON" in capsys.readouterr().out


def test_gate_rejects_official_release_missing_fields(tmp_path, capsys) -> None:
    _init(tmp_path)
    _write(
        "employment",
        tmp_path,
        {
            "provenance": {
                "evidence_level": "official_release",
                "publisher": "P",
                # 缺 source_url / verified_by
            }
        },
    )
    assert gate.run_gate(tmp_path, root=tmp_path) == 1
    out = capsys.readouterr().out
    assert "official_release missing" in out
    assert "source_url" in out and "verified_by" in out


def test_gate_rejects_seed_estimated_without_note(tmp_path, capsys) -> None:
    _init(tmp_path)
    _write(
        "scores",
        tmp_path,
        {"provenance": {"evidence_level": "seed_estimated"}},
    )
    assert gate.run_gate(tmp_path, root=tmp_path) == 1
    assert "seed_estimated" in capsys.readouterr().out


def test_gate_accepts_valid_samples(tmp_path, capsys) -> None:
    _init(tmp_path)
    _write(
        "rankings",
        tmp_path,
        {
            "provenance": {
                "evidence_level": "official_release",
                "publisher": "上海软科",
                "source_url": "https://www.shanghairanking.cn/",
                "verified_by": "agent:test",
                "note": "ok",
            }
        },
    )
    _write(
        "employment",
        tmp_path,
        {
            "provenance": {
                "evidence_level": "seed_estimated",
                "note": "估算数据，仅供参考",
            }
        },
    )
    _write(
        "scores",
        tmp_path,
        {
            "provenance": {
                "evidence_level": "official_derived",
                "publisher": "省级教育考试院",
            }
        },
    )
    assert gate.run_gate(tmp_path, root=tmp_path) == 0
    assert "PASS" in capsys.readouterr().out

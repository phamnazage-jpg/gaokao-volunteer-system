"""周度数据巡检工具的防退化测试。

`scripts/weekly_data_refresh.py` 的价值全在「判断准确性」上：
- 探测错 → 该抓的不抓（数据陈旧）或不该抓的疯抓（流量与写坏风险）
- 覆盖统计错 → 报告给出虚假的覆盖率
- 异常漏报 → 用户以为一切正常

因此本测试用**打桩**隔离网络与子进程，只验证判断逻辑。
真实网络探测由工具自身运行时完成，不放进 CI（会受源站波动影响而假红）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "weekly_data_refresh.py"

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists(), reason="weekly_data_refresh.py 不存在"
)


def _load():
    spec = importlib.util.spec_from_file_location("weekly", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- 探测逻辑


def test_probe_bcsr_detects_new_year(monkeypatch):
    """软科返回比本地更新的年份时，必须报 new_available。

    lookahead=2 会探测 2026/2027/2028，取最大可达年份。
    """
    mod = _load()
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 200)
    r = mod.probe_bcsr(local_latest=2026, lookahead=2)
    assert r["remote_latest"] == 2028
    assert r["new_available"] is True
    assert r["reachable"] is True


def test_probe_bcsr_detects_immediate_next_year(monkeypatch):
    """只有 next year 可达、更远年份 404 → remote_latest 应为 next year。"""

    def fake(url: str, timeout: int = 20) -> int:
        if "/2027/" in url:
            return 200
        return 404

    mod = _load()
    monkeypatch.setattr(mod, "http_status", fake)
    r = mod.probe_bcsr(local_latest=2026, lookahead=2)
    assert r["remote_latest"] == 2027
    assert r["new_available"] is True


def test_probe_bcsr_no_new_when_latest_is_current(monkeypatch):
    """未来年份 404、当前年份 200 → 不得误报有新版本。"""

    def fake(url: str, timeout: int = 20) -> int:
        return 200 if "/2026/" in url else 404

    mod = _load()
    monkeypatch.setattr(mod, "http_status", fake)
    r = mod.probe_bcsr(local_latest=2026, lookahead=2)
    assert r["remote_latest"] == 2026
    assert r["new_available"] is False
    assert r["reachable"] is True


def test_probe_bcsr_unreachable_is_not_new(monkeypatch):
    """全部请求失败时不得报有新版本，且 reachable=False。"""
    mod = _load()
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 0)
    r = mod.probe_bcsr(local_latest=2026, lookahead=2)
    assert r["new_available"] is False
    assert r["reachable"] is False


def test_probe_nseac_reads_latest_year_from_index(monkeypatch):
    """索引里混有多年标题时取最大年份。"""
    html = (
        "<a>校友会2024年中国大学分专业竞争力排行榜</a>"
        "<a>校友会2026年中国大学分专业竞争力排行榜</a>"
        "<a>校友会2025年中国大学分专业竞争力排行榜</a>"
    )
    mod = _load()
    monkeypatch.setattr(mod, "fetch_text", lambda url, timeout=20: html)
    r = mod.probe_nseac(local_latest=2026)
    assert r["remote_latest"] == 2026
    assert r["new_available"] is False
    assert r["reachable"] is True


def test_probe_nseac_flags_newer_year(monkeypatch):
    mod = _load()
    monkeypatch.setattr(
        mod,
        "fetch_text",
        lambda url, timeout=20: "<a>校友会2027年中国大学分专业竞争力</a>",
    )
    r = mod.probe_nseac(local_latest=2026)
    assert r["new_available"] is True
    assert r["remote_latest"] == 2027


def test_probe_nseac_unreachable(monkeypatch):
    mod = _load()
    monkeypatch.setattr(mod, "fetch_text", lambda url, timeout=20: "")
    r = mod.probe_nseac(local_latest=2026)
    assert r["reachable"] is False
    assert r["new_available"] is False


def test_probe_xz_reports_reachability(monkeypatch):
    mod = _load()
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 200)
    assert mod.probe_xz()["reachable"] is True
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 503)
    assert mod.probe_xz()["reachable"] is False


# ---------------------------------------------------------------- 本地年份识别


def test_detect_local_years_matches_repo():
    """真实仓库里应能识别出 bcsr / nseac / moe 三个源的本地年份。"""
    mod = _load()
    years = mod.detect_local_years()
    assert years.get("bcsr") == 2026, f"软科本地年份异常: {years}"
    assert years.get("nseac") == 2026, f"金平果本地年份异常: {years}"
    assert years.get("moe") == 2026, f"目录本地年份异常: {years}"


# ---------------------------------------------------------------- 覆盖统计


def test_coverage_stats_shape_and_consistency():
    """覆盖统计必须自洽：union = bcsr + nseac - overlap，且 missing = total - union。"""
    mod = _load()
    cov = mod.coverage_stats()
    assert "error" not in cov, cov
    assert cov["catalog_total"] == 883
    assert cov["union"] == cov["bcsr"] + cov["nseac"] - cov["overlap"]
    assert cov["missing"] == cov["catalog_total"] - cov["union"]
    # 当前已知口径：788 / 883，缺 95
    assert cov["union"] == 788, f"并集口径漂移: {cov}"
    assert cov["missing"] == 95, f"缺口口径漂移: {cov}"
    assert cov["orphans_bcsr"] == [], f"软科出现目录外代码: {cov['orphans_bcsr']}"
    assert cov["orphans_nseac"] == [], f"金平果出现目录外代码: {cov['orphans_nseac']}"


# ---------------------------------------------------------------- 门禁编排


def test_run_gate_captures_exit_code(monkeypatch):
    """门禁的退出码必须被如实捕获，失败不能被吞成成功。"""

    class FakeProc:
        def __init__(self, rc: int):
            self.returncode = rc
            self.stdout = "line1\nline2\nline3"
            self.stderr = ""

    mod = _load()
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: FakeProc(1))
    r = mod.run_gate(["true"], "fake")
    assert r["ok"] is False
    assert r["exit"] == 1

    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: FakeProc(0))
    r = mod.run_gate(["true"], "fake")
    assert r["ok"] is True


def test_run_gate_timeout_is_failure(monkeypatch):
    mod = _load()

    def boom(*a, **k):
        raise mod.subprocess.TimeoutExpired(cmd="x", timeout=1)

    monkeypatch.setattr(mod.subprocess, "run", boom)
    r = mod.run_gate(["true"], "fake")
    assert r["ok"] is False
    assert r["exit"] == -1


def test_build_argv_splits_args_correctly():
    """命令模板必须拆成独立参数 —— 曾把 `--year 2026` 当整体传入导致子进程报错。"""
    mod = _load()
    argv = mod._build_argv("scripts/fetch_bcsr_rankings.py --all --year 2026 --apply")
    assert argv[0] == mod.PY
    assert argv[1].endswith("scripts/fetch_bcsr_rankings.py")
    assert Path(argv[1]).is_absolute()
    # 关键断言：--year 与 2026 必须是两个独立元素
    assert "--year" in argv
    assert "2026" in argv
    assert "--year 2026" not in argv


def test_all_source_fetchers_point_to_existing_scripts():
    """SOURCES 里每个 fetcher 模板的第一个 token 必须是真实存在的脚本。"""
    mod = _load()
    missing: list[str] = []
    for src, spec in mod.SOURCES.items():
        template = spec["fetcher"]
        script = template.split()[0]
        if not (mod.ROOT / script).exists():
            missing.append(f"{src}: {script}")
    assert not missing, f"fetcher 指向不存在的脚本: {missing}"


# ---------------------------------------------------------------- 主流程返回值


def test_main_returns_2_when_all_sources_unreachable(monkeypatch, capsys):
    """所有源站都不可达 → 退出码 2（无法完成巡检），不是 0。"""
    mod = _load()
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 0)
    monkeypatch.setattr(mod, "fetch_text", lambda url, timeout=20: "")
    rc = mod.main(["--no-gates"])
    assert rc == 2


def test_main_returns_1_on_gate_failure(monkeypatch):
    """门禁失败 → 退出码 1，不能静默通过。"""
    mod = _load()
    monkeypatch.setattr(mod, "http_status", lambda url, timeout=20: 200)
    monkeypatch.setattr(
        mod,
        "fetch_text",
        lambda url, timeout=20: "<a>校友会2026年中国大学分专业竞争力</a>",
    )
    monkeypatch.setattr(
        mod,
        "run_gates",
        lambda: [{"gate": "fake", "ok": False, "exit": 1, "tail": ["boom"]}],
    )
    rc = mod.main([])
    assert rc == 1

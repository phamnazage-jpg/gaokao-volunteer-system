from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_repo_artifacts as gate  # type: ignore[import-not-found]  # noqa: E402


def test_live_db_sidecar_is_allowed():
    """活库的 -shm/-wal 是正常伴生文件，不得报残留。

    2026-10-15：门禁曾无条件禁止 .db-shm/.db-wal，导致每次 pytest 打开
    short_links.db 后门禁必红，且删除无法闭环。改为孤儿判定。
    """
    assert not gate._is_orphan_sidecar("data/share/short_links.db-shm")
    assert not gate._is_orphan_sidecar("data/share/short_links.db-wal")


def test_orphan_sidecar_is_forbidden(tmp_path: Path, monkeypatch):
    """父 .db 已删除却遗留 -shm/-wal → 必须报残留（防门禁被放宽成 no-op）。"""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "gone.db-shm").write_bytes(b"")
    assert gate._is_orphan_sidecar("gone.db-shm")

    # 端到端：git status --short 里出现孤儿 sidecar → 门禁返回 1
    class _Proc:
        stdout = "!! gone.db-shm\n"

    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: _Proc())
    assert gate.main() == 1


def test_build_residuals_still_forbidden(monkeypatch):
    """放宽 sidecar 后，test-results/ 与 .turbo/cache/ 仍必须被拦。"""

    class _Proc:
        stdout = "!! apps/web/test-results/x.json\n!! .turbo/cache/abc\n"

    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: _Proc())
    assert gate.main() == 1


def test_clean_repo_passes(monkeypatch):
    """clean 状态（仅 allowlist 内产物）→ 门禁返回 0。"""

    class _Proc:
        stdout = "!! node_modules/foo/index.js\n!! apps/web/dist/assets/a.js\n"

    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: _Proc())
    assert gate.main() == 0

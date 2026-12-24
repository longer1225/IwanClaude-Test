"""IWA-54/55 回归：文档口径（2026-12-24）

功能：CONTRIBUTING 的单测统计与 README 基线一致（日期+通过/跳过数）；
      TEAM_SETUP 的排障表区分已有后台 / 其他程序占用 / 拒绝连接 / 响应超时。
设计：直接读仓库根的两份 Markdown，断言关键字；不依赖网络或 Python 环境。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_contributing_stats_match_readme_baseline() -> None:
    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "1396 passed / 2 skipped" in contributing
    assert "2026-12-24" in contributing
    assert "数量随版本变化" in contributing
    # 与 README 的同一统计口径
    assert "1396 通过 / 2 跳过" in readme
    assert "2026-12-24" in readme


def test_team_setup_troubleshooting_distinguishes_causes() -> None:
    setup = (ROOT / "TEAM_SETUP.md").read_text(encoding="utf-8")

    for keyword in (
        "IWAN_PORT",
        "iwan core status",
        "iwan ping",
        "port occupied by another program",
        "connection refused",
        "no response from daemon",
    ):
        assert keyword in setup

"""IWA-36 回归：懒启动的日志路径遵守 IWAN_LOG_FILE；日志打不开时降级但不阻断启动

功能：原实现把懒启动的 stdout/stderr 固定重定向到 ~/.iwan/logs/daemon.log，
      忽略 IWAN_LOG_FILE；该目录不可写时直接放弃启动（只打一条 error 就 return None）。
设计：分两层钉住——日志路径解析（优先级）与打开失败时的降级（返回 DEVNULL 而不是抛/中断）。
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from iwan_claude.cli.daemon_guard import (
    _DEFAULT_DAEMON_LOG,
    _open_daemon_log,
    _resolve_daemon_log,
)


# 功能：设置 IWAN_LOG_FILE 时，懒启动日志跟着走
# 设计：这是测试隔离/只读家目录场景的关键路径（IWA-36 的原始现场）
def test_resolve_uses_iwan_log_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    custom = tmp_path / "logs" / "daemon.log"
    monkeypatch.setenv("IWAN_LOG_FILE", str(custom))

    assert _resolve_daemon_log() == custom


# 功能：没设置时退回默认路径
# 设计：保持原有行为，避免影响普通用户
def test_resolve_falls_back_to_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IWAN_LOG_FILE", raising=False)

    assert _resolve_daemon_log() == Path(_DEFAULT_DAEMON_LOG).expanduser()


# 功能：日志目录可写时返回真实文件对象（追加模式）
# 设计：确认降级逻辑不会误伤正常路径
def test_open_log_returns_file_when_writable(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "daemon.log"

    fp = _open_daemon_log(target)
    try:
        assert fp is not subprocess.DEVNULL
        fp.write("hello\n")  # type: ignore[union-attr]
    finally:
        fp.close()  # type: ignore[union-attr]

    assert target.read_text(encoding="utf-8") == "hello\n"


# 功能：日志打不开（父路径是个文件）时降级为 DEVNULL，不抛异常
# 设计：这一条是缺陷的核心——旧实现此时 return None，导致懒启动整体失败
def test_open_log_degrades_to_devnull(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    target = blocker / "daemon.log"  # 父路径是文件 → mkdir 必失败

    fp = _open_daemon_log(target)

    assert fp is subprocess.DEVNULL


# 功能：日志目录不存在时会自动创建
# 设计：首次运行/改道到新目录是常见场景
def test_open_log_creates_parent_dir(tmp_path: Path) -> None:
    target = tmp_path / "deep" / "nested" / "daemon.log"

    fp = _open_daemon_log(target)
    try:
        assert os.path.isdir(target.parent)
    finally:
        fp.close()  # type: ignore[union-attr]

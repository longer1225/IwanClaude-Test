"""IWA-21 回归：懒启动就绪窗口 5s→20s（可配），超时后清理刚起的进程

功能：验证三件事——
  1. 默认超时是 20.0s（旧值 5.0s 在 Windows 冷启动 7.3—7.9s 场景下假失败）；
  2. 可用 IWAN_DAEMON_READY_TIMEOUT 覆盖（非法值按默认）；
  3. 超时后必须终止刚 spawn 的进程并清 PID 文件，不能留下“无 PID 记录的监听进程”。
设计：用注入的 spawn_fn / connect_fn 驱动 ensure_daemon，不真起 daemon；
      _terminate_pid 换成记录器，断言超时路径确实调用了它。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from iwan_claude.cli import daemon_guard as dg
from iwan_claude.core.config import IwanConfig


def _cfg(port: int = 7471) -> IwanConfig:
    cfg = IwanConfig()
    cfg.port = port
    return cfg


# 功能：默认就绪超时为 20s
# 设计：钉住常量与解析结果，防止被改回 5.0
def test_default_ready_timeout_is_20(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IWAN_DAEMON_READY_TIMEOUT", raising=False)

    assert dg._DEFAULT_READY_TIMEOUT_S == 20.0
    assert dg._resolve_ready_timeout(None) == 20.0


# 功能：显式入参优先于环境变量
def test_explicit_timeout_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IWAN_DAEMON_READY_TIMEOUT", "3")

    assert dg._resolve_ready_timeout(7.5) == 7.5


# 功能：环境变量可覆盖默认值
def test_env_override_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IWAN_DAEMON_READY_TIMEOUT", "30")

    assert dg._resolve_ready_timeout(None) == 30.0


# 功能：非法环境变量按默认处理（不抛异常）
@pytest.mark.parametrize("bad", ["abc", "0", "-5"])
def test_invalid_env_falls_back(monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setenv("IWAN_DAEMON_READY_TIMEOUT", bad)

    assert dg._resolve_ready_timeout(None) == 20.0


# 功能：超时路径必须终止刚起的进程（IWA-21 的“遗留无 PID 监听”根因）
# 设计：spawn 返回假 PID、连接永远失败、超时 0.05s → 断言 _terminate_pid 被调用且 PID 文件被清
def test_timeout_terminates_spawned_pid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    terminated: list[int] = []
    monkeypatch.setattr(dg, "_terminate_pid", lambda pid: terminated.append(pid) or True)
    pid_file = tmp_path / "iwan-core-7471.pid"

    ok = dg.ensure_daemon(
        _cfg(),
        timeout=0.05,
        pid_file=pid_file,
        log_file=tmp_path / "daemon.log",
        spawn_fn=lambda cfg, pid_path, log_path: 43210,
        connect_fn=lambda h, p: False,
    )

    assert ok is False
    assert terminated == [43210], "超时后必须终止刚 spawn 的进程，否则会留下无 PID 记录的监听"
    assert not pid_file.exists(), "超时后 PID 文件应被清理"


# 功能：窗口边界上已经就绪时不算超时（最后再探一次）
# 设计：connect_fn 第 1 次（快速路径）False，之后永远 True；timeout=0 使轮询循环不执行，
#      只能靠“超时后再探测一次”这条路径救回来
def test_boundary_reprobe_returns_true(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def connect(h: str, p: int) -> bool:
        calls["n"] += 1
        return calls["n"] > 1

    monkeypatch.setattr(dg, "_terminate_pid", lambda pid: False)

    ok = dg.ensure_daemon(
        _cfg(),
        timeout=0.0,
        pid_file=tmp_path / "odd.pid",
        log_file=tmp_path / "daemon.log",
        spawn_fn=lambda cfg, pid_path, log_path: 55555,
        connect_fn=connect,
    )

    assert ok is True, "轮询窗口结束时已就绪，应判成功而不是报超时"


# 功能：快速路径（已在运行）不 spawn、不终止
def test_fast_path_when_already_running(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    spawned: list[int] = []
    monkeypatch.setattr(dg, "_terminate_pid", lambda pid: False)

    ok = dg.ensure_daemon(
        _cfg(),
        pid_file=tmp_path / "x.pid",
        log_file=tmp_path / "daemon.log",
        spawn_fn=lambda cfg, pid_path, log_path: spawned.append(1) or 1,
        connect_fn=lambda h, p: True,
    )

    assert ok is True
    assert spawned == []

"""IWA-45 回归：core start 等就绪、status 三态、重复 start 不重复 spawn

功能：验证 core start 在 daemon 协议就绪后才报成功；status 区分 starting / running /
      not running；已有存活 pid（正在启动）时重复 start 不重复 spawn。
设计：用 pid_dir 把 PID 文件改道到 tmp，monkeypatch _probe_daemon / Popen / _wait_for_running
      避免真起进程或真等 20 秒；IWAN_DAEMON_READY_TIMEOUT 设小值兜底。
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from iwan_claude.cli.commands import core as core_cmd
from iwan_claude.core.config import IwanConfig


def _cfg(port: int = 7438) -> IwanConfig:
    return IwanConfig(host="127.0.0.1", port=port)


@pytest.fixture
def pid_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "pids"
    monkeypatch.setattr(core_cmd, "_PID_DIR", target)
    monkeypatch.delenv("IWAN_PID_FILE", raising=False)
    monkeypatch.setenv("IWAN_DAEMON_READY_TIMEOUT", "0.2")
    return target


# 功能：端口未就绪但本实例 pid 还活着 → status 输出 starting（不是 not running）
# 设计：直接写一条带端口的 pid 记录并 patch 存活判断，覆盖 IWA-45 的“启动中”文案
def test_status_reports_starting_when_pid_alive(
    pid_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _cfg()
    core_cmd._write_pid_record(core_cmd._pid_file(cfg), 1111, cfg)
    monkeypatch.setattr(core_cmd, "_pid_alive", lambda pid: pid == 1111)

    async def _down(_config: IwanConfig, timeout: float = 2.0) -> str:
        return core_cmd.PROBE_DOWN

    monkeypatch.setattr(core_cmd, "_probe_daemon", _down)
    core_cmd.cmd_core_status(cfg)

    out = capsys.readouterr().out
    assert "starting" in out and "pid=1111" in out
    assert "not running" not in out


# 功能：没有 pid 记录且端口没监听 → 仍是 not running（原语义不回归）
def test_status_not_running_without_pid(
    pid_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def _down(_config: IwanConfig, timeout: float = 2.0) -> str:
        return core_cmd.PROBE_DOWN

    monkeypatch.setattr(core_cmd, "_probe_daemon", _down)
    core_cmd.cmd_core_status(_cfg(7439))

    assert "not running" in capsys.readouterr().out


# 功能：start 要等到 daemon 协议就绪才打印 started；随后 status 是 running 带 pid
# 设计：首次探测（start 前）DOWN，就绪等待阶段 RUNNING；断言 Popen 只建一次进程
def test_start_waits_until_ready_then_status_running(
    pid_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _cfg()
    spawns: list[Any] = []
    fake_proc = SimpleNamespace(pid=4321, poll=lambda: None, returncode=None)

    def _popen(*args: Any, **kwargs: Any) -> Any:
        spawns.append((args, kwargs))
        return fake_proc

    calls = {"n": 0}

    async def _probe(_config: IwanConfig, timeout: float = 2.0) -> str:
        calls["n"] += 1
        # 第一次是 start 的前置探测（down）；之后是等待就绪（running）
        return core_cmd.PROBE_DOWN if calls["n"] == 1 else core_cmd.PROBE_RUNNING

    monkeypatch.setattr(core_cmd.subprocess, "Popen", _popen)
    monkeypatch.setattr(core_cmd, "_probe_daemon", _probe)
    monkeypatch.setattr(core_cmd, "_pid_alive", lambda pid: pid == 4321)

    core_cmd.cmd_core_start(cfg)
    out = capsys.readouterr().out
    assert "started  pid=4321" in out
    assert len(spawns) == 1
    assert calls["n"] >= 2

    core_cmd.cmd_core_status(cfg)
    out2 = capsys.readouterr().out
    assert f"running  ({cfg.host}:{cfg.port})" in out2
    assert "pid=4321" in out2


# 功能：子进程在启动期间退出 → start 报错退出 1，并清理脏 PID 记录
def test_start_reports_early_exit_and_cleans_pid(
    pid_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _cfg()
    exited = SimpleNamespace(pid=5555, poll=lambda: 1, returncode=1)
    monkeypatch.setattr(core_cmd.subprocess, "Popen", lambda *a, **k: exited)

    async def _down(_config: IwanConfig, timeout: float = 2.0) -> str:
        return core_cmd.PROBE_DOWN

    monkeypatch.setattr(core_cmd, "_probe_daemon", _down)

    with pytest.raises(SystemExit) as ei:
        core_cmd.cmd_core_start(cfg)

    assert ei.value.code == 1
    assert "exited during startup" in capsys.readouterr().err
    assert not core_cmd._pid_file(cfg).exists()


# 功能：已有存活 pid（上一次 start 正在起）时重复 start 不重复 spawn，等就绪后报 already running
# 设计：Popen 一被调用就 fail，证明没有起第二个 daemon；_wait_for_running patch 成直接成功
def test_duplicate_start_while_starting_does_not_spawn(
    pid_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _cfg()
    core_cmd._write_pid_record(core_cmd._pid_file(cfg), 1111, cfg)
    monkeypatch.setattr(core_cmd, "_pid_alive", lambda pid: pid == 1111)

    async def _down(_config: IwanConfig, timeout: float = 2.0) -> str:
        return core_cmd.PROBE_DOWN

    async def _ready(_config: IwanConfig, timeout: float, proc: Any = None) -> bool:
        return True

    def _no_spawn(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("重复 start 不应再 spawn 一个 daemon")

    monkeypatch.setattr(core_cmd, "_probe_daemon", _down)
    monkeypatch.setattr(core_cmd, "_wait_for_running", _ready)
    monkeypatch.setattr(core_cmd.subprocess, "Popen", _no_spawn)

    core_cmd.cmd_core_start(cfg)

    out = capsys.readouterr().out
    assert "starting" in out and "pid=1111" in out
    assert "already running" in out

"""IWA-47 回归：ping 区分“连接被拒 / 协议异常 / 等待响应超时”

功能：验证三种失败给出不同提示且退出码均为 1；不再把“连上但不回包”误报为 not running。
设计：monkeypatch ping.asyncio.open_connection 返回假 reader/writer（不碰真网络）：
      hang=True 模拟静默连接；返回 HTTP 文本模拟协议异常；抛 ConnectionRefusedError 模拟未运行。
      _RESPONSE_TIMEOUT_S 改小到 0.1s，避免测试等 10 秒。
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from iwan_claude.cli.commands import ping as ping_cmd
from iwan_claude.core.config import IwanConfig


class _FakeWriter:
    def __init__(self) -> None:
        self.data = b""
        self.closed = False

    def write(self, data: bytes) -> None:
        self.data += data

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True

    async def wait_closed(self) -> None:
        return None


class _FakeReader:
    def __init__(self, line: bytes = b"", hang: bool = False) -> None:
        self.line = line
        self.hang = hang

    async def readline(self) -> bytes:
        if self.hang:
            await asyncio.sleep(5)
        return self.line


def _cfg(port: int = 7438) -> IwanConfig:
    return IwanConfig(host="127.0.0.1", port=port)


# 功能：连接被拒绝 → 明确说 connection refused，退出码 1
def test_ping_connection_refused_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def _open(host: str, port: int) -> tuple[Any, Any]:
        raise ConnectionRefusedError("refused")

    monkeypatch.setattr(ping_cmd.asyncio, "open_connection", _open)
    with pytest.raises(SystemExit) as ei:
        ping_cmd.cmd_ping(_cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "core not running" in err
    assert "connection refused" in err


# 功能：已连上但等不到响应 → 报“no response … TCP connected”，不能报 not running
def test_ping_timeout_after_connect_is_not_not_running(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    writer = _FakeWriter()

    async def _open(host: str, port: int) -> tuple[Any, Any]:
        return _FakeReader(hang=True), writer

    monkeypatch.setattr(ping_cmd, "_RESPONSE_TIMEOUT_S", 0.1)
    monkeypatch.setattr(ping_cmd.asyncio, "open_connection", _open)
    with pytest.raises(SystemExit) as ei:
        ping_cmd.cmd_ping(_cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "no response from daemon within 0.1s" in err
    assert "TCP connected" in err
    assert "core not running" not in err
    assert writer.closed is True


# 功能：端口上是普通 HTTP 服务 → 协议异常提示，退出码 1
def test_ping_protocol_error_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def _open(host: str, port: int) -> tuple[Any, Any]:
        return _FakeReader(line=b"HTTP/1.1 200 OK\r\n\r\n"), _FakeWriter()

    monkeypatch.setattr(ping_cmd.asyncio, "open_connection", _open)
    with pytest.raises(SystemExit) as ei:
        ping_cmd.cmd_ping(_cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "protocol error" in err
    assert "occupied by another program" in err
    assert "Traceback" not in err


# 功能：正常 pong 响应仍工作（重构 _ping 后的回归护栏）
def test_ping_success_still_prints_pong(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    resp = {
        "jsonrpc": "2.0",
        "id": "cli-1",
        "result": {
            "server_version": "0.0.1",
            "uptime_ms": 12,
            "received_at": "2026-12-21T00:00:00Z",
        },
    }
    line = (json.dumps(resp) + "\n").encode()

    async def _open(host: str, port: int) -> tuple[Any, Any]:
        return _FakeReader(line=line), _FakeWriter()

    monkeypatch.setattr(ping_cmd.asyncio, "open_connection", _open)
    ping_cmd.cmd_ping(_cfg())

    out = capsys.readouterr().out
    assert "pong server=0.0.1" in out
    assert "uptime=12ms" in out

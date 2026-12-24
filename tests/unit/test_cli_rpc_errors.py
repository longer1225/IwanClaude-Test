"""IWA-51/52/53 回归：runctl/trust 共用 `_send_rpc` 的三类失败（2026-12-24）

功能：
  IWA-51：配置令牌后先 auth.hello 握手——cancel/steer/trust list 不再 -32001。
  IWA-52：对端返回普通 HTTP 文本时提示协议错误（不打印 JSONDecodeError 堆栈）。
  IWA-53：TCP 已连接但等响应超时单独提示（不误报为 core not running）。
设计：monkeypatch asyncio.open_connection 返回假 reader/writer，不碰真网络；
      _RESPONSE_TIMEOUT_S 改小避免等待。
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from iwan_claude.cli.commands import runctl
from iwan_claude.cli.commands.runctl import cmd_cancel, cmd_steer
from iwan_claude.cli.commands.trust import cmd_trust
from iwan_claude.core.config import IwanConfig


def _cfg(token: str = "") -> IwanConfig:
    cfg = IwanConfig(host="127.0.0.1", port=7438)
    cfg.token = token
    return cfg


class _FakeWriter:
    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.closed = False

    def write(self, data: bytes) -> None:
        self.chunks.append(data)

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True

    async def wait_closed(self) -> None:
        return None

    def sent(self) -> list[dict[str, Any]]:
        return [json.loads(c.decode()) for c in self.chunks]


class _FakeReader:
    def __init__(self, lines: list[bytes] | None = None, hang: bool = False) -> None:
        self.lines = list(lines or [])
        self.hang = hang

    async def readline(self) -> bytes:
        if self.hang:
            await asyncio.sleep(5)
        if self.lines:
            return self.lines.pop(0)
        return b""


def _patch_open(
    monkeypatch: pytest.MonkeyPatch,
    *,
    lines: list[bytes] | None = None,
    hang: bool = False,
    exc: BaseException | None = None,
) -> dict[str, Any]:
    box: dict[str, Any] = {"writer": None}

    async def _open(host: str, port: int) -> tuple[Any, Any]:
        if exc is not None:
            raise exc
        writer = _FakeWriter()
        box["writer"] = writer
        return _FakeReader(lines, hang), writer

    monkeypatch.setattr(runctl.asyncio, "open_connection", _open)
    return box


_AUTH_OK = b'{"jsonrpc":"2.0","id":"cli-auth","result":{"type":"auth.hello","ok":true}}\n'


# 功能：配了令牌时先握手，再发 run.cancel；两帧都带方法名
def test_cancel_with_token_does_handshake(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ok = b'{"jsonrpc":"2.0","id":"cli-run.cancel","result":{"accepted":true}}\n'
    box = _patch_open(monkeypatch, lines=[_AUTH_OK, ok])

    cmd_cancel("run-1", _cfg("tok-123"))

    sent = box["writer"].sent()
    assert [m["method"] for m in sent] == ["auth.hello", "run.cancel"]
    assert sent[0]["params"]["token"] == "tok-123"
    assert "cancelling run run-1" in capsys.readouterr().out


# 功能：steer 配令牌后握手成功、accepted=false 仍按原语义退出 2
def test_steer_with_token_reaches_rpc_and_exit_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    false = b'{"jsonrpc":"2.0","id":"cli-run.steer","result":{"accepted":false}}\n'
    box = _patch_open(monkeypatch, lines=[_AUTH_OK, false])

    with pytest.raises(SystemExit) as ei:
        cmd_steer("run-1", "msg", _cfg("tok-123"))

    assert ei.value.code == 2
    assert box["writer"].sent()[1]["method"] == "run.steer"
    assert "不在运行中" in capsys.readouterr().err


# 功能：trust list 配令牌后握手成功，返回空表（不再是 -32001）
def test_trust_list_with_token_handshake(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = b'{"jsonrpc":"2.0","id":"cli-trust.list","result":{"entries":{}}}\n'
    box = _patch_open(monkeypatch, lines=[_AUTH_OK, empty])

    cmd_trust("list", "", _cfg("tok-123"))

    assert [m["method"] for m in box["writer"].sent()] == ["auth.hello", "trust.list"]
    assert "no trust entries" in capsys.readouterr().out


# 功能：错误令牌时 auth.hello 被拒 → 退出 1、不再发送目标请求
def test_auth_rejected_exits_without_second_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = b'{"jsonrpc":"2.0","id":"cli-auth","error":{"code":-32001,"message":"auth failed"}}\n'
    box = _patch_open(monkeypatch, lines=[bad])

    with pytest.raises(SystemExit) as ei:
        cmd_cancel("run-1", _cfg("wrong-tok"))

    assert ei.value.code == 1
    assert "鉴权失败" in capsys.readouterr().err
    assert len(box["writer"].sent()) == 1


# 功能：对端回普通 HTTP 时提示协议错误、无堆栈
def test_http_response_reports_protocol_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    box = _patch_open(monkeypatch, lines=[b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"])

    with pytest.raises(SystemExit) as ei:
        cmd_steer("run-1", "msg", _cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "protocol error" in err
    assert "occupied by another program" in err
    assert "Traceback" not in err
    assert box["writer"].closed is True


# 功能：已连接但等不到响应 → timeout 提示（不是 core not running）
def test_connected_but_silent_reports_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(runctl, "_RESPONSE_TIMEOUT_S", 0.1)
    _patch_open(monkeypatch, hang=True)

    with pytest.raises(SystemExit) as ei:
        cmd_cancel("run-1", _cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "no response from daemon within 0.1s" in err
    assert "TCP connected" in err
    assert "core not running" not in err


# 功能：连接被拒 → core not running (connection refused)
def test_connection_refused_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch_open(monkeypatch, exc=ConnectionRefusedError("refused"))

    with pytest.raises(SystemExit) as ei:
        cmd_trust("list", "", _cfg())

    assert ei.value.code == 1
    err = capsys.readouterr().err
    assert "core not running (connection refused)" in err


# 功能：三者的公共路径都不泄漏令牌到标准输出/错误
def test_token_not_printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ok = b'{"jsonrpc":"2.0","id":"cli-run.cancel","result":{"accepted":true}}\n'
    _patch_open(monkeypatch, lines=[_AUTH_OK, ok])

    cmd_cancel("run-1", _cfg("super-secret-token"))

    captured = capsys.readouterr()
    assert "super-secret-token" not in captured.out
    assert "super-secret-token" not in captured.err

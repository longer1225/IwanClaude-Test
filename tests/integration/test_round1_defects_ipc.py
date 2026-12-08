"""首轮执行四条缺陷的端到端回归（IWA-16 / IWA-17 / IWA-18 / IWA-19）

功能：在真实 daemon 上钉住这四条的行为，防止只改了单元层却在协议层回退。
设计：
- IWA-16 / IWA-19 用 SocketClient（正常字符串 id）验证 session.create 参数校验与错误码；
- IWA-17 用裸 TCP 发整数 id（SocketClient 只生成字符串 id），验证请求被接受且响应回显整数；
- IWA-18 用 SocketClient 对一个不存在的 tool_use_id 回应审批，断言 ok=False。
"""
from __future__ import annotations

import asyncio
import json
import subprocess

import pytest

from iwan_claude.core.transport.socket_client import IpcError, SocketClient


async def _connect(port: int) -> tuple[SocketClient, asyncio.Task[None]]:
    client = SocketClient("127.0.0.1", port)
    await client.connect()
    task = asyncio.create_task(client.run_event_loop())
    return client, task


# 功能：用不存在的 cwd 创建会话必须被拒（IWA-16）
# 设计：cwd 指向一个绝不存在的路径，断言拿到 error 而不是 active 会话
async def test_session_create_rejects_missing_cwd(
    running_daemon: subprocess.Popen[bytes], free_port: int, tmp_path_factory: pytest.TempPathFactory
) -> None:
    missing = tmp_path_factory.mktemp("round1") / "definitely-not-here"
    client, task = await _connect(free_port)
    try:
        with pytest.raises(IpcError) as ei:
            await client.send_command(
                "session.create",
                {"type": "session.create", "mode": "chat", "title": "t", "cwd": str(missing)},
            )
    finally:
        task.cancel()
        await client.close()

    assert ei.value.code == -32602
    assert "cwd" in str(ei.value)


# 功能：cwd 指向一个"文件"而非目录时也要被拒
# 设计：边界值——存在但不是目录，防止只判 exists 的实现漏掉
async def test_session_create_rejects_cwd_that_is_file(
    running_daemon: subprocess.Popen[bytes], free_port: int, tmp_path_factory: pytest.TempPathFactory
) -> None:
    f = tmp_path_factory.mktemp("round1") / "a-file.txt"
    f.write_text("x", encoding="utf-8")
    client, task = await _connect(free_port)
    try:
        with pytest.raises(IpcError) as ei:
            await client.send_command(
                "session.create",
                {"type": "session.create", "mode": "chat", "title": "t", "cwd": str(f)},
            )
    finally:
        task.cancel()
        await client.close()

    assert ei.value.code == -32602


# 功能：参数校验失败返回 -32602 而不是 -32600（IWA-19）
# 设计：session.send_message 缺必填字段，断言码与文案一致
async def test_invalid_params_returns_32602(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    client, task = await _connect(free_port)
    try:
        with pytest.raises(IpcError) as ei:
            await client.send_command("session.send_message", {"type": "session.send_message"})
    finally:
        task.cancel()
        await client.close()

    assert ei.value.code == -32602
    assert "Invalid params" in str(ei.value)


# 功能：对不存在的 tool_use_id 回应审批返回 ok=False（IWA-18）
# 设计：不发任何 run，直接回一个不存在的 id，断言不再谎报成功
async def test_permission_respond_unknown_id_returns_ok_false(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    client, task = await _connect(free_port)
    try:
        r = await client.send_command(
            "permission.respond",
            {"type": "permission.respond", "tool_use_id": "not-exist", "decision": "allow_once"},
        )
    finally:
        task.cancel()
        await client.close()

    assert r["ok"] is False, r


# 功能：整数 id 的请求被接受且响应回显同一个整数（IWA-17）
# 设计：SocketClient 只发字符串 id，所以这里用裸 TCP 发一行 JSON，读回第一行响应
async def test_integer_id_accepted_over_wire(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    reader, writer = await asyncio.open_connection("127.0.0.1", free_port)
    try:
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": 42, "method": "core.ping", "params": {"type": "core.ping"}}
        )
        writer.write((payload + "\n").encode())
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), timeout=10)
        resp = json.loads(line)
    finally:
        writer.close()
        await writer.wait_closed()

    assert resp.get("id") == 42, resp
    assert "result" in resp, resp
    assert resp["result"]["server_version"]

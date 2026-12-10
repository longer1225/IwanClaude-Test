"""IWA-20 回归：permission.respond 的 decision 只接受四个合法枚举值

功能：非法 decision（如 "allow"、"deny"、"maybe"）必须在协议层被拒（-32602），
      不能静默接受后被下游按“未知=拒绝”处理。
设计：两条路各钉一次——模型层（pydantic Literal）与协议层（真实 daemon 的 -32602），
      避免只改模型却在 handler 里再次用 str 接收。
"""
from __future__ import annotations

import asyncio
import subprocess

import pytest
from pydantic import ValidationError

from iwan_claude.core.bus.commands import PermissionRespondCommand
from iwan_claude.core.transport.socket_client import IpcError, SocketClient

LEGAL = ["allow_once", "always_allow", "deny_once", "always_deny"]


# 功能：四个合法值都能通过模型校验
# 设计：先钉住合法集合，防止收窄时误伤真实取值
@pytest.mark.parametrize("decision", LEGAL)
def test_legal_decisions_accepted(decision: str) -> None:
    cmd = PermissionRespondCommand(tool_use_id="t1", decision=decision)  # type: ignore[arg-type]

    assert cmd.decision == decision


# 功能：非法值在模型层被拒
# 设计：allow/deny/maybe 是客户端最容易拼错的写法（漏了 _once/_always 前缀）
@pytest.mark.parametrize("decision", ["allow", "deny", "maybe", "ALLOW_ONCE", ""])
def test_illegal_decisions_rejected_by_model(decision: str) -> None:
    with pytest.raises(ValidationError):
        PermissionRespondCommand(tool_use_id="t1", decision=decision)  # type: ignore[arg-type]


# 功能：协议层对非法 decision 返回 -32602（IWA-20 的端到端复现）
# 设计：真实 daemon + SocketClient；IpcError 里断言码，而不是只看“报错了”
async def test_illegal_decision_returns_32602(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    client = SocketClient("127.0.0.1", free_port)
    await client.connect()
    task = asyncio.create_task(client.run_event_loop())
    try:
        with pytest.raises(IpcError) as ei:
            await client.send_command(
                "permission.respond",
                {"type": "permission.respond", "tool_use_id": "no-such", "decision": "allow"},
            )
    finally:
        task.cancel()
        await client.close()

    assert ei.value.code == -32602


# 功能：合法 decision 仍走原有语义（不存在的 id → ok=False）
# 设计：确认收窄没有把合法路径一起拦掉
async def test_legal_decision_still_returns_ok_false_for_unknown_id(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    client = SocketClient("127.0.0.1", free_port)
    await client.connect()
    task = asyncio.create_task(client.run_event_loop())
    try:
        r = await client.send_command(
            "permission.respond",
            {"type": "permission.respond", "tool_use_id": "no-such", "decision": "allow_once"},
        )
    finally:
        task.cancel()
        await client.close()

    assert r["ok"] is False

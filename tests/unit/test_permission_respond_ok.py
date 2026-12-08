"""IWA-18 回归：permission.respond 对未知 tool_use_id 必须回报 ok=False

功能：验证 PermissionManager.respond 现在返回 bool，让上层能区分"审批被接受"与"这个请求早就不存在"。
设计：两条路径——真实挂起请求（True）与不存在的 id（False）；后者是缺陷单的原始复现，
      再用 PermissionRespondResult 钉住 RPC 层的 ok 字段语义。
"""
from __future__ import annotations

import asyncio

from iwan_claude.core.bus.commands import PermissionRespondResult
from iwan_claude.core.permissions.manager import PermissionManager


# 构造一个最小可用的 manager（与 test_permission_manager.py 同口径）
def _make_manager() -> PermissionManager:
    return PermissionManager()


# 收集事件用的 emitter
async def _collect_emitted() -> tuple[list[dict], object]:
    emitted: list[dict] = []

    async def emitter(event: dict) -> None:
        emitted.append(event)

    return emitted, emitter


# 功能：存在挂起请求时 respond 返回 True
# 设计：用 bash（默认 ASK）触发挂起，后台协程 respond，主协程拿到 allowed 后断言返回值
async def test_respond_returns_true_for_pending_request() -> None:
    mgr = _make_manager()
    emitted, emitter = await _collect_emitted()
    accepted: dict[str, bool] = {}

    async def _auto_respond() -> None:
        await asyncio.sleep(0)
        accepted["value"] = mgr.respond("t-ok", "allow_once")

    task = asyncio.create_task(_auto_respond())
    allowed, decision = await mgr.check_and_wait(
        tool_use_id="t-ok", tool_name="bash",
        params={"command": "echo hi"}, session_id="s1",
        event_emitter=emitter,
    )
    await task

    assert allowed is True
    assert decision == "allow_once"
    assert accepted["value"] is True


# 功能：tool_use_id 不存在时 respond 返回 False（IWA-18 的原始复现：此前无返回值，RPC 层报 ok=True）
# 设计：直接调用 respond，确认不再"静默成功"
def test_respond_returns_false_for_unknown_id() -> None:
    mgr = _make_manager()

    assert mgr.respond("not-exist", "allow_once") is False


# 功能：重复 respond 同一个 id，第二次返回 False
# 设计：第一次消费掉挂起请求后，pending 里已经没有它；重复点击应被识别为"没有可处理的请求"
async def test_respond_twice_second_returns_false() -> None:
    mgr = _make_manager()
    emitted, emitter = await _collect_emitted()
    first: dict[str, bool] = {}

    async def _auto_respond() -> None:
        await asyncio.sleep(0)
        first["value"] = mgr.respond("t-twice", "allow_once")

    task = asyncio.create_task(_auto_respond())
    await mgr.check_and_wait(
        tool_use_id="t-twice", tool_name="bash",
        params={"command": "echo hi"}, session_id="s1",
        event_emitter=emitter,
    )
    await task

    assert first["value"] is True
    assert mgr.respond("t-twice", "allow_once") is False


# 功能：PermissionRespondResult 的 ok 字段默认为 True，但可显式置 False
# 设计：RPC 层用 ok 表达"是否命中挂起请求"；默认值保持不变，避免影响其它调用方
def test_permission_respond_result_ok_field() -> None:
    assert PermissionRespondResult().ok is True
    assert PermissionRespondResult(ok=False).ok is False

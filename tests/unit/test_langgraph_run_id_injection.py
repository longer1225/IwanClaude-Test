"""IWA-46 / IWA-48 回归：langgraph 引擎拿不到 run_id 导致转向丢失、事件无 run_id

功能：验证 LangGraphAgentLoop 的节点能从 config 拿到 run_id（LangGraph 只对注解为
      RunnableConfig/Optional[RunnableConfig] 的参数注入 config）：
      1) llm provider 收到的 run_id 非空且等于 ctx.run_id
      2) 事件（StepStartedEvent）带同一个 run_id
      3) 已入队的 steer 在下一次 LLM 请求的 messages 中出现
      4) 构造/运行不回 “should be typed as RunnableConfig” 警告
设计：用 MagicMock provider（AsyncMock.chat）+ 真 ToolRegistry / EventBus，
      不连网络；steer 走 run_registry 的真注册表，finally 注销避免污染其他用例。
"""
from __future__ import annotations

import asyncio
import warnings
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from iwan_claude.core import run_registry
from iwan_claude.core.context import ExecutionContext
from iwan_claude.core.events.bus import EventBus
from iwan_claude.core.langgraph_loop import LangGraphAgentLoop
from iwan_claude.core.llm.types import LlmResponse, UsageStats
from iwan_claude.core.tools.registry import ToolRegistry


def _provider() -> MagicMock:
    provider = MagicMock()
    provider.chat = AsyncMock(
        return_value=LlmResponse(
            stop_reason="end_turn",
            tool_calls=[],
            text="hello",
            usage=UsageStats(input_tokens=1, output_tokens=1),
        )
    )
    return provider


async def _run(
    loop: LangGraphAgentLoop, run_id: str
) -> ExecutionContext:
    ctx = ExecutionContext(run_id=run_id, goal="test", max_steps=3)
    ctx.messages = [{"role": "user", "content": "hi"}]
    await loop.run(ctx)
    return ctx


# 功能：llm.chat 收到的 run_id == ctx.run_id，且事件带同一 run_id（修复前为 ""）
@pytest.mark.asyncio
async def test_langgraph_nodes_receive_run_id_from_config() -> None:
    bus = EventBus()
    events: list[Any] = []

    async def _collect(event: Any) -> None:
        events.append(event)

    bus.subscribe(_collect)
    provider = _provider()
    loop = LangGraphAgentLoop(provider, ToolRegistry(), bus, checkpointer=None)

    ctx = await _run(loop, "t7-run-1")

    assert ctx.status == "success"
    first_call = provider.chat.await_args_list[0]
    assert first_call.kwargs["run_id"] == "t7-run-1"
    started = [e for e in events if type(e).__name__ == "StepStartedEvent"]
    assert started, "应发布 StepStartedEvent"
    assert all(e.run_id == "t7-run-1" for e in started)


# 功能：run.steer 入队的修正在下一次 LLM 请求前恰好注入一次（修复前 pop_steers("") 取不到）
@pytest.mark.asyncio
async def test_langgraph_steer_is_injected_into_next_request() -> None:
    provider = _provider()
    loop = LangGraphAgentLoop(provider, ToolRegistry(), EventBus(), checkpointer=None)
    run_id = "t7-steer-1"

    async def _dummy() -> None:
        return None

    task = asyncio.create_task(_dummy())
    run_registry.register_run(run_id, "sess-1", task)
    try:
        run_registry.add_steer(run_id, "停止探索，改为汇总目录")
        await _run(loop, run_id)
    finally:
        run_registry.unregister_run(run_id)
        await task

    first_call = provider.chat.await_args_list[0]
    messages: list[dict[str, object]] = first_call.kwargs["messages"]
    assert any("停止探索，改为汇总目录" in str(m.get("content", "")) for m in messages)
    # 修正只注入一次：reflect 节点的第二次 chat 不应再出现
    if len(provider.chat.await_args_list) > 1:
        second = provider.chat.await_args_list[1].kwargs["messages"]
        assert not any("停止探索，改为汇总目录" in str(m.get("content", "")) for m in second)


# 功能：节点注解修复后构造/运行不再出现 LangGraph 的 config 注解警告
@pytest.mark.asyncio
async def test_langgraph_has_no_config_annotation_warning() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        loop = LangGraphAgentLoop(_provider(), ToolRegistry(), EventBus(), checkpointer=None)
        await _run(loop, "t7-warn-1")

    bad = [w for w in caught if "should be typed as" in str(w.message)]
    assert bad == []

"""IWA-15 回归：用户取消后 run.finished 的 status 必须是 cancelled，不是 failed

功能：覆盖取消路径的两个入口——ExecutionContext.mark_cancelled 的语义，以及 AgentRunner
      在收到 asyncio.CancelledError 时发布的 run.finished 事件状态。
设计：用不会返回的 provider 让 run 停在 LLM 调用处，取消 task 后检查收集到的事件；
      同时断言 reason="cancelled"，保证客户端既能区分“失败”又能拿到取消原因。
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from pydantic import BaseModel

from iwan_claude.core.config import IwanConfig
from iwan_claude.core.context import ExecutionContext
from iwan_claude.core.events.bus import EventBus
from iwan_claude.core.runner import AgentRunner


class _HangingProvider:
    """永远不返回的 provider，用来把 run 卡在 LLM 调用里等取消。"""

    def __init__(self) -> None:
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, object]],
        tool_schemas: list[dict[str, object]],
        bus: EventBus,
        run_id: str,
        *,
        step: int = 0,
        system: str | None = None,
    ) -> object:
        self.calls += 1
        await asyncio.sleep(3600)
        raise AssertionError("不应到达：run 应在 sleep 期间被取消")


# 功能：mark_cancelled 把状态置为 cancelled 并记录原因
# 设计：直接构造 ExecutionContext，验证状态机的新增分支，不依赖 runner 的异步流程
def test_mark_cancelled_sets_status_and_reason() -> None:
    ctx = ExecutionContext(run_id="r1", goal="g", max_steps=3)

    ctx.mark_cancelled("cancelled")

    assert ctx.status == "cancelled"
    assert ctx.reason == "cancelled"
    assert ctx.is_done() is True


# 功能：mark_cancelled 的默认原因也是 cancelled
# 设计：调用处只传状态时不应出现 None 原因，避免客户端显示空白
def test_mark_cancelled_default_reason() -> None:
    ctx = ExecutionContext(run_id="r2", goal="g", max_steps=3)

    ctx.mark_cancelled()

    assert ctx.status == "cancelled"
    assert ctx.reason == "cancelled"


# 功能：用户取消 run 后，run.finished 的 status 为 cancelled（IWA-15 的原始复现）
# 设计：用 task.cancel() 触发 CancelledError，收集 extra_handlers 的事件后断言状态与原因
async def test_run_finished_status_is_cancelled_after_user_cancel(tmp_path: Path) -> None:
    collected: list[BaseModel] = []

    async def _collect(event: BaseModel) -> None:
        collected.append(event)

    cfg = IwanConfig()
    cfg.agent.max_steps = 3
    runner = AgentRunner(
        cfg,
        provider=_HangingProvider(),  # type: ignore[arg-type]
        extra_handlers=[_collect],
        runs_dir=tmp_path,
    )

    task = asyncio.create_task(runner.run("取消我"))
    # 等 run.started 出现再取消，确保取消点在 run 内部而不是启动前
    for _ in range(500):
        if any(getattr(e, "type", None) == "run.started" for e in collected):
            break
        await asyncio.sleep(0.01)

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    finished = [e for e in collected if getattr(e, "type", None) == "run.finished"]
    assert finished, "取消后必须仍然发布 run.finished"
    assert finished[-1].status == "cancelled"  # type: ignore[attr-defined]
    assert finished[-1].reason == "cancelled"  # type: ignore[attr-defined]


# 功能：取消后仍写入 events.jsonl，且里面记录的是 cancelled
# 设计：事件文件是客户端与报告的证据来源，确认落盘内容与内存事件一致
async def test_cancelled_status_persisted_in_events_jsonl(tmp_path: Path) -> None:
    import json

    cfg = IwanConfig()
    cfg.agent.max_steps = 3
    runner = AgentRunner(
        cfg,
        provider=_HangingProvider(),  # type: ignore[arg-type]
        runs_dir=tmp_path,
    )

    task = asyncio.create_task(runner.run("取消我"))
    await asyncio.sleep(0.2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    event_files = list(tmp_path.glob("**/events.jsonl"))
    assert event_files, "run 目录下应生成 events.jsonl"
    records = [json.loads(line) for line in event_files[0].read_text(encoding="utf-8").splitlines() if line.strip()]
    finished = [r for r in records if r.get("type") == "run.finished"]
    assert finished and finished[-1]["status"] == "cancelled"

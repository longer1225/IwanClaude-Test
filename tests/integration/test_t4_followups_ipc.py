"""T4 复测追加的两个端到端回归（IWA-21 / IWA-22，第二轮）

功能：
- IWA-21：`iwan run` 走 agent.run 的一次性任务，命中技能自动匹配（如“汇总测试目录”→内置 tests 技能）
  时旧实现会因 send_message 只回 skill_match 而不启动 run 导致 CLI 挂起；修复后必须正常 run.started/finished。
- IWA-22：会话里 `@demo.txt` 的正文必须出现在 run.started 的 goal 里（并排除 daemon CWD 的同名 DECOY），
  缺失文件提示也要出现在 goal 里。
设计：真实 daemon（running_daemon）+ SocketClient 订阅 run.*；LLM 用假 key + 死端点，
      因此 run 会很快 llm_error 结束——我们只断言“事件链走通/内容正确”，不依赖真实模型。
"""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Any

from iwan_claude.core.transport.socket_client import SocketClient


async def _collect_run_started(
    port: int,
    action,
    timeout: float = 20.0,
    tasks: list[asyncio.Task] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """订阅 run.*，执行 action(client)，返回 (run.started, run.finished) 事件"""
    client = SocketClient("127.0.0.1", port)
    await client.connect()
    started: asyncio.Event = asyncio.Event()
    finished: asyncio.Event = asyncio.Event()
    started_ev: dict[str, Any] = {}
    finished_ev: dict[str, Any] = {}

    async def on_event(event: dict[str, Any]) -> None:
        if event.get("type") == "run.started" and not started.is_set():
            started_ev.update(event)
            started.set()
        elif event.get("type") == "run.finished" and not finished.is_set():
            finished_ev.update(event)
            finished.set()

    client.on_event(on_event)
    loop_task = asyncio.create_task(client.run_event_loop())
    try:
        await client.send_command("event.subscribe", {"topics": ["run.*"], "scope": "global"})
        await action(client)
        await asyncio.wait_for(started.wait(), timeout=timeout)
        try:
            await asyncio.wait_for(finished.wait(), timeout=timeout)
        except TimeoutError:
            # 记录一下：没等到 run.finished 也算可观察结果
            finished_ev.setdefault("type", "run.finished-timeout")
    finally:
        for task in tasks or []:
            task.cancel()
        loop_task.cancel()
        await asyncio.gather(loop_task, *(tasks or []), return_exceptions=True)
        await client.close()
    return started_ev, finished_ev


# 功能：agent.run 的 goal 命中技能关键字时不能挂起（IWA-21 第二轮）
# 设计：用 A 的原句“汇总测试目录”（匹配内置 tests 技能，score 2.0）触发；旧实现无 run.started
async def test_agent_run_with_skill_keyword_reaches_run_started(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    async def action(client: SocketClient) -> None:
        result = await client.send_command("agent.run", {"goal": "汇总测试目录"})
        assert result.get("run_id")

    started, _finished = await _collect_run_started(free_port, action, timeout=20.0)

    assert started.get("type") == "run.started", "agent.run 命中技能关键字后没有启动 run（会挂起）"
    assert started.get("goal") == "汇总测试目录"


# 功能：@文件正文要进入 run.started 的 goal（IWA-22 第二轮）
# 设计：会话 cwd 放 demo.txt=T4-REF-572；daemon CWD 下放同名 DECOY；断言标记在、DECOY 不在
async def test_file_reference_expanded_into_run_goal(
    running_daemon: subprocess.Popen[bytes],
    free_port: int,
    tmp_path: Path,
) -> None:
    session_dir = tmp_path / "session"
    session_dir.mkdir()
    (session_dir / "demo.txt").write_text("T4-REF-572", encoding="utf-8")
    decoy_dir = tmp_path / "daemon-cwd"
    decoy_dir.mkdir()
    (decoy_dir / "demo.txt").write_text("DECOY", encoding="utf-8")
    tasks: list[asyncio.Task] = []

    async def action(client: SocketClient) -> None:
        created = await client.send_command(
            "session.create",
            {"type": "session.create", "mode": "chat", "title": "t4", "cwd": str(session_dir)},
        )
        sid = created.get("session_id") or created.get("session", {}).get("id")
        assert sid, f"session.create 没给 session_id: {created}"
        # 信任闸门：新会话目录默认 trust=ask，不先放行 send_message 会一直挂着（等 run.started 会超时）
        answered = await client.send_command(
            "trust.respond",
            {"session_id": sid, "cwd": str(session_dir), "decision": "allow", "persistent": False},
        )
        assert answered.get("ok") is True
        # send_message 的 RPC 会一直等到 run 结束；测试只等 run.started，故放后台 task
        tasks.append(
            asyncio.create_task(
                client.send_command(
                    "session.send_message",
                    {
                        "type": "session.send_message",
                        "session_id": sid,
                        "content": "核查 @demo.txt 的内容",
                        "skip_auto_skill": True,
                    },
                )
            )
        )

    started, _finished = await _collect_run_started(free_port, action, timeout=30.0, tasks=tasks)

    goal = str(started.get("goal", ""))
    assert "T4-REF-572" in goal, f"@文件正文没有进入首个 run 的 goal: {goal[:200]}"
    assert "DECOY" not in goal


# 功能：缺失文件的提示要进入 run.started 的 goal（IWA-22 第二轮）
async def test_missing_file_notice_in_run_goal(
    running_daemon: subprocess.Popen[bytes],
    free_port: int,
    tmp_path: Path,
) -> None:
    session_dir = tmp_path / "session2"
    session_dir.mkdir()
    tasks: list[asyncio.Task] = []

    async def action(client: SocketClient) -> None:
        created = await client.send_command(
            "session.create",
            {"type": "session.create", "mode": "chat", "title": "t4b", "cwd": str(session_dir)},
        )
        sid = created.get("session_id") or created.get("session", {}).get("id")
        assert sid
        answered = await client.send_command(
            "trust.respond",
            {"session_id": sid, "cwd": str(session_dir), "decision": "allow", "persistent": False},
        )
        assert answered.get("ok") is True
        tasks.append(
            asyncio.create_task(
                client.send_command(
                    "session.send_message",
                    {
                        "type": "session.send_message",
                        "session_id": sid,
                        "content": "看看 @gone.txt",
                        "skip_auto_skill": True,
                    },
                )
            )
        )

    started, _finished = await _collect_run_started(free_port, action, timeout=30.0, tasks=tasks)

    goal = str(started.get("goal", ""))
    assert "引用的文件不存在" in goal
    assert "gone.txt" in goal

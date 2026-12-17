"""T4 复测追加修复回归（IWA-21 / IWA-22 第二轮）

功能：
  IWA-21 追加——`iwan run` 走 agent.run → 一次性会话，若命中技能自动匹配，
  send_message 直接返回 skill_match 而不启动 run，CLI 等 run.finished 永远等不到（挂起）；
  修复：agent.run 传 skip_auto_skill=True。
  IWA-22 追加——模型首请求取自 store 里的预填充历史（用户原文），展开后的 goal（含 @文件正文）
  没进去；修复：有会话时把最后一条用户消息 content 换成 goal。
设计：IWA-21 用 CoreApp.__new__ + 假 sessions 断言传参；IWA-22 直接测纯函数，
      并串一遍“@引用展开 → 历史替换”，断言模型首请求含会话目录文件标记、且不含同名 DECOY。
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from iwan_claude.core.app import CoreApp
from iwan_claude.core.runner import _apply_goal_to_history
from iwan_claude.core.session.manager import _expand_file_references


class _FakeSessions:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    async def create(self, **_kw: object) -> SimpleNamespace:
        return SimpleNamespace(id="sess-fake")

    async def send_message(self, sid: str, content: str, **kw: object) -> SimpleNamespace:
        self.calls.append((sid, content, dict(kw)))
        return SimpleNamespace(run_id="r-fake", skill_match=None)


# 功能：agent.run 必须带 skip_auto_skill=True
# 设计：不带就会被技能预检卡住（A 的 R1/R2 65s 未结束、模型 0 请求）
async def test_agent_run_skips_auto_skill() -> None:
    app = CoreApp.__new__(CoreApp)
    fake = _FakeSessions()
    app._sessions = fake  # type: ignore[attr-defined]
    app._running_runs = set()  # type: ignore[attr-defined]

    result = await CoreApp._agent_run_handler(app, {"type": "agent.run", "goal": "汇总测试目录"})
    await asyncio.sleep(0)

    assert result.run_id
    assert fake.calls, "send_message 未被调用"
    sid, content, kw = fake.calls[0]
    assert content == "汇总测试目录"
    assert kw.get("skip_auto_skill") is True, "一次性任务必须跳过技能自动匹配，否则会挂起"
    assert kw.get("run_id"), "应把 agent.run 的 run_id 传给 send_message"


# 功能：最后一次用户消息被替换为 goal（含文件展开正文）
def test_history_last_user_message_replaced_by_goal() -> None:
    history = [
        {"role": "user", "content": "旧问题"},
        {"role": "assistant", "content": "旧回答"},
        {"role": "user", "content": "核查 @demo.txt 的内容"},
    ]
    goal = "核查 @demo.txt 的内容\n\n[File References]\n--- demo.txt ---\nT4-REF-572\n--- end demo.txt ---"

    out = _apply_goal_to_history(history, goal)

    assert out[-1]["content"] == goal
    assert out[-2] == history[-2], "非末条消息不能动"
    assert history[-1]["content"] == "核查 @demo.txt 的内容", "原列表不应被就地修改"


# 功能：最后一条不是 user（例如 assistant）时不替换
def test_history_last_assistant_untouched() -> None:
    history = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}]

    out = _apply_goal_to_history(history, "new goal")

    assert out == history


# 功能：goal 与原文相同则原样返回（同一对象）
def test_history_no_change_when_goal_equals_content() -> None:
    history = [{"role": "user", "content": "same"}]

    out = _apply_goal_to_history(history, "same")

    assert out is history


# 功能：空历史也没问题
def test_history_empty() -> None:
    assert _apply_goal_to_history([], "g") == []


# 功能：端到端串一遍——A 的 U1 场景：会话目录 demo.txt 有标记，daemon 目录有同名 DECOY
# 设计：展开按会话 cwd → 历史替换 → 断言模型首请求含会话文件标记、排除 DECOY
def test_first_request_contains_session_file_marker_not_decoy(
    tmp_path: Path, monkeypatch
) -> None:
    session_dir = tmp_path / "session"
    daemon_dir = tmp_path / "daemon"
    session_dir.mkdir()
    daemon_dir.mkdir()
    (session_dir / "demo.txt").write_text("T4-REF-572", encoding="utf-8")
    (daemon_dir / "demo.txt").write_text("DECOY", encoding="utf-8")
    monkeypatch.chdir(daemon_dir)  # daemon 进程 CWD 在别处

    content = "核查 @demo.txt 的内容"
    goal = _expand_file_references(content, str(session_dir))
    history = [{"role": "user", "content": content}]

    first_request_messages = _apply_goal_to_history(history, goal)

    sent = first_request_messages[-1]["content"]
    assert "T4-REF-572" in sent, "会话目录的文件正文没进首请求"
    assert "DECOY" not in sent, "误读了 daemon 工作目录的同名文件"


# 功能：缺失文件的提示也要进首请求（A 的第 2 点）
def test_missing_file_notice_reaches_first_request(tmp_path: Path) -> None:
    content = "看看 @gone.txt"
    goal = _expand_file_references(content, str(tmp_path))

    out = _apply_goal_to_history([{"role": "user", "content": content}], goal)

    assert "引用的文件不存在" in out[-1]["content"]
    assert "gone.txt" in out[-1]["content"]

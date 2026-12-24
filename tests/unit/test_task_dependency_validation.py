"""IWA-49/50 回归：任务依赖字段严格整数数组 + 不存在依赖统一拒绝（2026-12-24）

功能：
  IWA-49：task_create / task_update 的 blocked_by、add_blocked_by、remove_blocked_by
          只接受 list[int]，字符串 "12" / 布尔 / 数字字符串 / null / 混合类型均字段级报错且不落盘。
  IWA-50：创建与追加统一拒绝不存在的依赖（不支持前向引用），失败不改状态、不写盘。
设计：真实 TaskManager（tmp_path）+ 真实工具 invoke；从磁盘重读验证无副作用。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from iwan_claude.core.task.manager import TaskManager
from iwan_claude.core.tools.builtin.task_create import TaskCreateTool
from iwan_claude.core.tools.builtin.task_update import TaskUpdateTool


def _setup(tmp_path: Path) -> tuple[TaskManager, TaskCreateTool, TaskUpdateTool]:
    mgr = TaskManager(tmp_path)
    mgr.create("one")
    mgr.create("two")
    mgr.create("target", blocked_by=[1, 2])
    return mgr, TaskCreateTool(mgr), TaskUpdateTool(mgr)


def _files(tmp_path: Path) -> list[str]:
    return sorted(p.name for p in tmp_path.glob("task_*.json"))


# ---------------- IWA-49：创建 ----------------
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad",
    ["12", 12, ["a"], [None], [True], ["1"], None, [1.0], {"a": 1}, [[1]]],
)
async def test_create_rejects_invalid_blocked_by(tmp_path: Path, bad: object) -> None:
    _, create, _ = _setup(tmp_path)
    before = _files(tmp_path)

    result = await create.invoke({"subject": "x", "blocked_by": bad})

    assert result.is_error is True
    assert "blocked_by" in result.content
    assert _files(tmp_path) == before


@pytest.mark.asyncio
async def test_create_accepts_omitted_empty_and_valid_list(tmp_path: Path) -> None:
    mgr, create, _ = _setup(tmp_path)

    plain = await create.invoke({"subject": "plain"})
    empty = await create.invoke({"subject": "empty", "blocked_by": []})
    valid = await create.invoke({"subject": "dep", "blocked_by": [1, 2]})

    assert plain.is_error is False
    assert empty.is_error is False
    assert valid.is_error is False
    data = json.loads(valid.content)
    assert data["blocked_by"] == [1, 2]
    assert mgr.get(int(data["id"])).blocked_by == [1, 2]


# ---------------- IWA-49：更新 ----------------
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("add_blocked_by", "12"),
        ("add_blocked_by", [True]),
        ("add_blocked_by", ["1"]),
        ("add_blocked_by", None),
        ("remove_blocked_by", "12"),
        ("remove_blocked_by", [None]),
        ("remove_blocked_by", {"a": 1}),
    ],
)
async def test_update_rejects_invalid_dependency_fields(
    tmp_path: Path, field: str, bad: object
) -> None:
    mgr, _, update = _setup(tmp_path)
    before = _files(tmp_path)

    result = await update.invoke({"task_id": 3, field: bad})

    assert result.is_error is True
    assert field in result.content
    assert _files(tmp_path) == before
    # 字符串 "12" 旧实现会把 [1,2] 清空/改写——必须保持原样
    assert TaskManager(tmp_path).get(3).blocked_by == [1, 2]
    assert mgr.get(3).blocked_by == [1, 2]


@pytest.mark.asyncio
async def test_update_valid_add_remove_and_empty(tmp_path: Path) -> None:
    _, _, update = _setup(tmp_path)

    added = await update.invoke({"task_id": 3, "add_blocked_by": [2]})
    assert added.is_error is False
    removed = await update.invoke({"task_id": 3, "remove_blocked_by": [1]})
    assert removed.is_error is False
    assert json.loads(removed.content)["blocked_by"] == [2]
    # 缺省 / 空数组不应报错
    ok = await update.invoke({"task_id": 3, "add_blocked_by": [], "remove_blocked_by": []})
    assert ok.is_error is False


# ---------------- IWA-50：不存在依赖 ----------------
def test_manager_update_rejects_missing_dependency_without_side_effects(tmp_path: Path) -> None:
    mgr, _, _ = _setup(tmp_path)

    with pytest.raises(ValueError, match="blocked_by task 99 not found"):
        mgr.update(3, status="in_progress", add_blocked_by=[99])

    reloaded = TaskManager(tmp_path).get(3)
    assert reloaded.blocked_by == [1, 2]
    assert reloaded.status == "pending"


@pytest.mark.asyncio
async def test_tool_update_rejects_missing_dependency(tmp_path: Path) -> None:
    _, _, update = _setup(tmp_path)

    result = await update.invoke({"task_id": 3, "add_blocked_by": [99]})

    assert result.is_error is True
    assert "blocked_by task 99 not found" in result.content
    assert TaskManager(tmp_path).get(3).blocked_by == [1, 2]


def test_remove_missing_dependency_is_noop(tmp_path: Path) -> None:
    mgr, _, _ = _setup(tmp_path)

    task = mgr.update(3, remove_blocked_by=[99])

    assert task.blocked_by == [1, 2]

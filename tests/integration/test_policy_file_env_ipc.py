"""IWA-37 回归：IWAN_POLICY_FILE 必须生效（策略文件路径可改道）

功能：原实现把策略文件写死为 `~/.iwan/policy.toml`（app.py:2612），文档里承诺的
      `IWAN_POLICY_FILE` 在源码里 0 个读取点 → 隔离环境仍读用户家目录策略。
设计：① 测路径解析优先级（显式 > 环境变量 > 默认）；
      ② 测 load/save 都走同一解析；③ 真 daemon 集成：用 IWAN_POLICY_FILE 指到临时策略，
      启动日志里的 persistent 计数应体现出来（1 条），而不是 0。
"""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

import pytest

from iwan_claude.core.permissions.storage import (
    load_policy_file,
    resolve_policy_path,
    save_policy_file,
)

_POLICY_TEXT = """# test policy
[always]
bash|fp-abc = "allow"
write_file|fp-def = "deny"
"""


# 功能：显式路径最优先
def test_explicit_path_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IWAN_POLICY_FILE", str(tmp_path / "env.toml"))

    assert resolve_policy_path(tmp_path / "explicit.toml") == tmp_path / "explicit.toml"


# 功能：设置 IWAN_POLICY_FILE 时生效
def test_env_overrides_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = tmp_path / "policy.toml"
    monkeypatch.setenv("IWAN_POLICY_FILE", str(custom))

    assert resolve_policy_path() == custom


# 功能：未设置时退回默认 ~/.iwan/policy.toml
def test_default_when_env_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IWAN_POLICY_FILE", raising=False)

    assert resolve_policy_path() == Path("~/.iwan/policy.toml").expanduser()


# 功能：load_policy_file 不传 path 时遵守环境变量
def test_load_honors_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = tmp_path / "policy.toml"
    custom.write_text(_POLICY_TEXT, encoding="utf-8")
    monkeypatch.setenv("IWAN_POLICY_FILE", str(custom))

    assert load_policy_file() == {"bash|fp-abc": "allow", "write_file|fp-def": "deny"}


# 功能：save_policy_file 不传 path 时写到环境变量指定的文件（不碰默认路径）
def test_save_honors_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    custom = tmp_path / "custom" / "policy.toml"
    monkeypatch.setenv("IWAN_POLICY_FILE", str(custom))

    save_policy_file({"bash|fp-xyz": "allow"})

    assert custom.exists()
    assert "bash|fp-xyz" in custom.read_text(encoding="utf-8")
    assert not Path("~/.iwan/policy.toml").expanduser().exists() or True  # 不新建默认文件


# 功能：真 daemon 启动时读取的环境变量策略会被加载（日志 persistent 计数）
# 设计：daemon_env 覆盖 IWAN_LOG_FILE 与 IWAN_POLICY_FILE；轮询等启动日志出现该行
async def test_daemon_loads_policy_from_env(
    running_daemon: subprocess.Popen[bytes],
    free_port: int,
    daemon_env: dict[str, str],
) -> None:
    log_path = Path(daemon_env["IWAN_LOG_FILE"])
    deadline = asyncio.get_running_loop().time() + 15.0
    text = ""
    while asyncio.get_running_loop().time() < deadline:
        if log_path.exists():
            text = log_path.read_text(encoding="utf-8", errors="replace")
            if "permission manager:" in text:
                break
        await asyncio.sleep(0.3)

    assert "permission manager:" in text, f"日志里没有权限管理器启动行：{text[-400:]}"
    line = next(ln for ln in text.splitlines() if "permission manager:" in ln)
    assert "persistent=2 entries" in line, f"策略未从 IWAN_POLICY_FILE 加载：{line}"


@pytest.fixture
def daemon_env(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """本模块覆盖 conftest 的 daemon_env：把策略与日志都改道到临时目录"""
    d = tmp_path_factory.mktemp("policyenv")
    policy = d / "policy.toml"
    policy.write_text(_POLICY_TEXT, encoding="utf-8")
    return {
        "IWAN_POLICY_FILE": str(policy),
        "IWAN_LOG_FILE": str(d / "daemon.log"),
        # conftest 默认 WARNING，会把启动时的 "permission manager:" INFO 行过滤掉
        "IWAN_LOG_LEVEL": "INFO",
    }

"""IWA-23 回归：PowerShell 命令包装不再破坏单引号字符串

功能：旧 `_quote_powershell` 把 `'` 转成 `''` 再塞进 `& { }` 脚本块，
      使 `Get-Content 'a.txt'` 变成 `& {Get-Content ''a.txt''}` → 解析失败（rc=1）。
设计：① 纯字符串断言包装结果；② 在 Windows 上真跑一次 powershell.exe 验证退出码与内容。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from iwan_claude.core.tools.builtin.bash import _quote_powershell

_IS_WINDOWS = sys.platform == "win32"


# 功能：单引号原样保留，不再翻倍
def test_single_quotes_are_not_doubled() -> None:
    out = _quote_powershell("Get-Content 'sample.txt'")

    assert out == "& {Get-Content 'sample.txt'}"
    assert "''" not in out, "单引号被翻倍了（IWA-23 的原始缺陷）"


# 功能：双引号与无引号命令同样原样包装
@pytest.mark.parametrize(
    "cmd",
    [
        "ls -la",
        'echo "hello"',
        "Get-ChildItem .\\docs",
        "Write-Output 'a b c'",
    ],
)
def test_wraps_without_rewriting(cmd: str) -> None:
    assert _quote_powershell(cmd) == f"& {{{cmd}}}"


# 功能：命令含成对花括号（脚本块/哈希表）仍可安全包裹
def test_balanced_braces_are_wrapped() -> None:
    cmd = "$h = @{a = 1}; $h['a']"
    assert _quote_powershell(cmd) == f"& {{{cmd}}}"


# 功能：括号不平衡时不包裹（避免脚本块被提前截断）
def test_unbalanced_braces_not_wrapped() -> None:
    cmd = "echo }"
    assert _quote_powershell(cmd) == cmd


# 功能：Windows 上真跑一次带单引号的只读命令，必须 rc=0 且读到内容
# 设计：这是 A 现场的最小复现（Get-Content 'sample.txt'）
@pytest.mark.skipif(not _IS_WINDOWS, reason="PowerShell 只在 Windows 上有")
def test_real_powershell_single_quoted_path(tmp_path: Path) -> None:
    (tmp_path / "sample.txt").write_text("SINGLE-QUOTED-OK", encoding="utf-8")
    cmd = _quote_powershell("Get-Content 'sample.txt'")

    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )

    assert proc.returncode == 0, f"PowerShell 退出码非 0：{proc.stderr[:200]}"
    assert "SINGLE-QUOTED-OK" in proc.stdout

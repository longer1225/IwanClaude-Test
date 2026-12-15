"""IWA-22 回归：@文件引用按“会话 cwd”解析、缺失有提示、支持含空格路径

功能：旧实现（session/manager.py:398-413）按 daemon 进程 CWD 解析且找不到就静默 pass，
      导致会话里的 @引用几乎全部拿不到正文、用户也看不到任何提示。
设计：直接测 `_expand_file_references`——它已从 send_message 的巨型函数里抽出来，
      用 tmp_path 当“会话 cwd”，并把进程 cwd 切到别处，确保解析不是靠进程 CWD 蒙对的。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from iwan_claude.core.session.manager import (
    _expand_file_references,
    _extract_file_refs,
)


# 功能：正文要拼进消息，且以“会话 cwd”为基准（不是进程 cwd）
# 设计：进程 cwd 切到另一个目录，会话 cwd 放文件；旧实现必然找不到
def test_resolves_relative_to_session_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_dir = tmp_path / "session-root"
    session_dir.mkdir()
    (session_dir / "notes.md").write_text("SECRET-NOTE-42", encoding="utf-8")
    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)

    out = _expand_file_references("请看 @notes.md 这份文件", str(session_dir))

    assert "SECRET-NOTE-42" in out, "正文没有带入（解析基准错了？）"
    assert "--- notes.md ---" in out


# 功能：文件不存在时必须给出显式提示
# 设计：旧实现 except: pass 静默丢弃——这正是 A 看到的“缺失文件没有提示”
def test_missing_file_gives_explicit_notice(tmp_path: Path) -> None:
    out = _expand_file_references("看看 @nope.md", str(tmp_path))

    assert "引用的文件不存在" in out
    assert "nope.md" in out
    assert "[File References]" not in out


# 功能：多个引用里部分存在、部分缺失，两者都要体现
def test_partial_missing(tmp_path: Path) -> None:
    (tmp_path / "here.md").write_text("CONTENT-HERE", encoding="utf-8")

    out = _expand_file_references("compare @here.md and @gone.md", str(tmp_path))

    assert "CONTENT-HERE" in out
    assert "引用的文件不存在" in out and "gone.md" in out


# 功能：引号包裹的含空格路径可用
def test_quoted_path_with_spaces(tmp_path: Path) -> None:
    (tmp_path / "two words.txt").write_text("DOUBLE-QUOTED", encoding="utf-8")
    (tmp_path / "other words.txt").write_text("SINGLE-QUOTED", encoding="utf-8")

    out = _expand_file_references('看 @"two words.txt" 和 @\'other words.txt\'', str(tmp_path))

    assert "DOUBLE-QUOTED" in out
    assert "SINGLE-QUOTED" in out, "单引号包裹的含空格路径也要生效"


# 功能：没有引用时原样返回（不加多余标题）
def test_no_refs_returns_unchanged(tmp_path: Path) -> None:
    assert _expand_file_references("普通消息", str(tmp_path)) == "普通消息"


# 功能：重复引用只读一次（去重、保序）
def test_duplicate_refs_deduped(tmp_path: Path) -> None:
    assert _extract_file_refs("@a.md @b.md @a.md") == ["a.md", "b.md"]


# 功能：绝对路径也可用
def test_absolute_path(tmp_path: Path) -> None:
    f = tmp_path / "abs.txt"
    f.write_text("ABS-CONTENT", encoding="utf-8")

    out = _expand_file_references(f"读 @{f}", str(tmp_path))

    assert "ABS-CONTENT" in out


# 功能：非 UTF-8（二进制）文件给出“无法读取”提示，而不是抛异常
def test_unreadable_file_notice(tmp_path: Path) -> None:
    (tmp_path / "bin.dat").write_bytes(b"\xff\xfe\x00\x01")

    out = _expand_file_references("看 @bin.dat", str(tmp_path))

    assert "引用无法读取" in out


# 功能：base_dir 为空时回退当前进程 cwd（保持向后兼容）
def test_falls_back_to_process_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "cwd.md").write_text("CWD-CONTENT", encoding="utf-8")

    out = _expand_file_references("@cwd.md", None)

    assert "CWD-CONTENT" in out

"""IWA-44 回归：security_scan / generate_docs 不再静默跳过读失败文件

功能：合成样本 = 1 个可读 good.py + 1 个非 UTF-8 的 bad.py：
      1) security_scan 计数只算成功读取的文件（Scanned 1 files），并列出 Skipped 1 unreadable file(s)
      2) generate_docs 的 index.md 与返回内容都明示 Skipped 1 unreadable file(s)，bad.py 不可静默消失
      3) 两处都写 warning 日志（文件路径 + 原因）
      4) 全部可读时输出保持原样（无 Skipped 提示）
设计：用 tmp_path 放样本，caplog 捕获日志；不启动 daemon、不碰用户目录。
"""
from __future__ import annotations

import logging
from pathlib import Path

import pytest

from iwan_claude.core.tools.builtin.code_quality import SecurityScanTool
from iwan_claude.core.tools.builtin.documentation import GenerateDocsTool


def _samples(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    src.mkdir()
    (src / "good.py").write_text(
        '"""Good module."""\n\nclass A:\n    def f(self):\n        return eval("1")\n',
        encoding="utf-8",
    )
    (src / "bad.py").write_bytes(b"\xff\xfe\x00 not utf8 \x80\n")
    return src


# 功能：security_scan 对坏文件报告 skipped，且 Scanned 计数按成功读取数
@pytest.mark.asyncio
async def test_security_scan_reports_skipped_files(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    src = _samples(tmp_path)
    with caplog.at_level(logging.WARNING):
        result = await SecurityScanTool().invoke({"directory": str(src)})

    assert result.is_error is False
    assert "Scanned 1 files" in result.content
    assert "Skipped 1 unreadable file(s)" in result.content
    assert "bad.py" in result.content
    assert any("skipped unreadable file" in m for m in caplog.messages)


# 功能：generate_docs 的 index.md 与返回内容都带 Skipped 提示
@pytest.mark.asyncio
async def test_generate_docs_reports_skipped_files(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    src = _samples(tmp_path)
    out = tmp_path / "docs"
    with caplog.at_level(logging.WARNING):
        result = await GenerateDocsTool().invoke(
            {"source_path": str(src), "output_path": str(out)}
        )

    index = (out / "index.md").read_text(encoding="utf-8")
    assert "Skipped 1 unreadable file(s)" in index
    assert "bad.py" in index
    assert "Skipped 1 unreadable file(s)" in result.content
    assert any("skipped unreadable file" in m for m in caplog.messages)


# 功能：全部文件可读时输出不含 Skipped（不误报）
@pytest.mark.asyncio
async def test_security_scan_no_skipped_when_all_readable(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "ok.py").write_text('print("hi")\n', encoding="utf-8")

    result = await SecurityScanTool().invoke({"directory": str(src)})

    assert "Skipped" not in result.content
    assert "No security vulnerabilities found." in result.content

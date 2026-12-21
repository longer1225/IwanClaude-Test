# B112 合成样本复核（IWA-41 §2）

受测：T6 `2bdfe8c` 的同版本源码（本地 venv 导入路径 `D:\IwanClaude-test\src\iwan_claude`）。
样本目录含 `good.py`（可读、含 `eval("1")`）与 `bad.py`（非 UTF-8 字节），独立运行两个工具：

```python
from iwan_claude.core.tools.builtin.code_quality import SecurityScanTool
from iwan_claude.core.tools.builtin.documentation import GenerateDocsTool
# SecurityScanTool().invoke({'directory': <样本目录>})
# GenerateDocsTool().invoke({'source_path': <样本目录>, 'output_path': <tmp>})
```

## 实际输出（摘录）

**security_scan**

```text
Security Scan Results
============================================================
Scanned 2 files

[HIGH] .../good.py:5 - Use of eval() is insecure

Total vulnerabilities: 1
```

- 坏文件被 `except Exception: continue` 跳过，**输出仍写 `Scanned 2 files`**（`len(files)` 而非成功读取数），无 skipped 提示、无日志。

**generate_docs**

```text
Documentation generated at: <tmp>/index.md

# API Documentation

## good
*File: `good.py`*
...
```

- `index.md` 只含 `good` 模块；`bad.py` 完全无痕迹；工具仍报成功；无日志。
- 捕获 `logging` 根 logger：0 条输出。

## 结论

两处都会让用户误以为「扫描/文档完整」；安全扫描风险更高（可能漏报且不提示）。已建 `IWA-44`，建议修复：计数改为成功读取数 + 列出 skipped + `logger.warning`；文档生成同样在 `index.md`/返回提示列出跳过文件。

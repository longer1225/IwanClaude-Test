# IWA-41 专项复核记录（Bandit 告警、六类人工审查、T6 安全分支）

- 复核人：龙嘉璟（D，开发与修复负责人）
- 受测版本：**T6 = `2bdfe8c`**（12-21，当前 main）；独立副本：`runs/t6-copy`（`git worktree --detach 2bdfe8c`）
- 环境：Windows 11；`uv run --with bandit`（Python 3.12.13）；**Bandit 1.9.4**
- 依据：`IWA-41`；《测试方案》第 5.4、6 章；《回归制度》regression-guide.md
- 结论摘要：
  1. T6 重扫 **146 条**（High 0 / Medium 3 / Low 143），首轮 145 条（High 0 / Medium 3 / Low 142）；差 3 处均已定位并解释（见 §1.3）；
  2. 三条 Medium（B104 / B102 / B314）的处置结论复核后**仍然成立**（§1.4）；
  3. 两处 B112（`code_quality.py:609`、`documentation.py:176`）**确认会误导用户**「分析已完整」→ 新建 `IWA-44`（§2）；
  4. 六类人工审查：5 类有独立记录，**TC-ST-06 缺 C 的独立证据**（§3）；
  5. 可达关键安全分支 **647/647（100%）**；另有 6 条未命中经逐条审查均不属「内置可达的安全拦截」（3 条自定义策略/future 防御 + 3 条沙箱容量统计，§4）。

---

## 1　Bandit 重扫（T6）

### 1.1 命令与原始输出

```powershell
cd runs\t6-copy          # T6=2bdfe8c 独立副本
uv run --with bandit python -m bandit -r src -f json -o runs\evidence\2026-12-21\t6-bandit.json
```

- 工具版本：Bandit **1.9.4**（Python 3.12.13, MSC v.1944 64-bit）
- 扫描范围：`src/` 全量；**退出码 = 1**（有告警，符合 Bandit 语义：>-1 有发现）
- 完整原件：本目录 `t6-bandit.json`（198.8 KB，脱敏检查通过，无密钥串）；规则对比 `T6-bandit-rules.csv`；变化明细 `T6-bandit-changed.csv`

### 1.2 与首轮对比

| 指标 | 首轮 D-bandit.json | T6（2bdfe8c） |
|---|---:|---:|
| 告警总数 | 145 | **146** |
| High / Medium / Low | 0 / 3 / 142 | 0 / 3 / 143 |
| 置信度 HIGH / MEDIUM | 141 / 4 | 142 / 4 |
| 代码行（loc） | 46,800 | 47,093 |
| nosec / skipped_tests | 0 / 0 | 0 / 0 |

**差 1 条告警 = 修了两个既有告警、新增两个子进程相关告警：**

| 变化 | 规则 | 位置 | 原因 |
|---|---|---|---|
| **+1** | B603 | `cli/daemon_guard.py:362` | IWA-21 修复新增 `taskkill /F /PID`（`_terminate_pid`）——常量 argv、`shell=False`、pid 为整数，**设计内** |
| **+1** | B607 | `cli/daemon_guard.py:362` | 同上，`taskkill` 以部分路径启动——系统自带工具，**设计内** |
| **-1** | B110 | `core/session/manager.py`（首轮 line 410） | IWA-22 修复把 `except Exception: pass` 改成显式处理不可读文件（写 `[引用无法读取]` 提示）——**告警被修复消除** |

其余规则计数不变（B101 94、B110 32、B603 6、B607 3、B107 3、B404 2、B112 2、B405 1、B314 1、B104 1、B102 1）。B603/B607 的 8 处均为参数列表 + `shell=False`（含 mcp/servers 的 http、daemon_guard 的 spawn、core.py 的 taskkill 等），已在 D-static-review.csv 逐条记录。

### 1.3 三条 Medium 处置复核（仍成立）

| 规则 | 位置（T6） | 严重度/置信度 | 原判断 | 复核结论 |
|---|---|---|---|---|
| B104 | `core/tools/builtin/http.py:84` | MEDIUM / MEDIUM | 误报 | 该行是 SSRF 防护的**禁止主机名集合** `_BLOCKED_HOSTS`（含 "0.0.0.0" 字面量），不是绑定地址。**误报维持** |
| B102 | `core/tools/builtin/performance.py:191` | MEDIUM / HIGH | 设计内 | 性能分析工具需执行目标文件；受沙箱路径归一化与五态审批约束，等价 bash 类工具。**设计内维持** |
| B314 | `core/rag/chunker.py:803` | MEDIUM / HIGH | 已知风险+加固 | `xml.etree.ElementTree.fromstring` 解析被索引文件：无外部实体（无 XXE 提权），内部实体膨胀可致 DoS；建议改 `defusedxml`。**已知风险维持**（B405 同源 LOW） |

---

## 2　两处 B112 复核（`try/except/continue`）

### 2.1 当前源码定位（T6 副本）

- `src/iwan_claude/core/tools/builtin/code_quality.py:609`（`SecurityScanTool.invoke` 文件遍历）：
  ```python
  except Exception:
      # 跳过读取失败的文件
      continue
  ```
- `src/iwan_claude/core/tools/builtin/documentation.py:176`（`GenerateDocsTool._generate_docs` 遍历）：
  ```python
  except Exception:
      # 跳过无法读取的文件
      continue
  ```

### 2.2 合成样本核对（输入 / 预期 / 实际）

样本：`src/good.py`（`eval("1")` + docstring/class）、`src/bad.py`（非 UTF-8 字节 `b"\xff\xfe\x00..."`）。

| 工具 | 输入 | 预期 | 实际 | 证据 |
|---|---|---|---|---|
| `security_scan`（directory=样本目录） | 1 个合法 + 1 个非 UTF-8 | 明确告知跳过/读取失败，或"已扫描 1/2" | 输出 `Security Scan Results … **Scanned 2 files**`（计数=文件总数，含坏文件），只报 good.py 的 1 条 HIGH，**无任何 skipped/警告/日志** | 本次复核运行输出（见 §2.3） |
| `generate_docs`（source=样本目录, output=tmp） | 同上 | 文档或返回提示缺失文件 | `index.md` 只含 good 模块，**完全无 bad.py 痕迹**；工具仍返回“Documentation generated at …”；**无日志** | 同上 |

- 捕获日志：0 条（`logging` 根 logger 无输出）。
- **判定：两处都会让用户误认为“分析完整/文档齐全”**（安全扫描风险更高：可能漏报且不提示）。不属误报，是真实的“静默跳过”缺陷。

### 2.3 处置（按 IWA-41 验收要求：输入、预期、实际、处置依据）

- 最小复现：见 `docs/lab2-test/evidence/D-2026-12-21/b112-samples.md`（命令 + 输出摘录）
- 建议修复（0.5 天）：
  - `security_scan`：计数改为**成功读取文件数**，输出增加 `Skipped N unreadable file(s): …`；`logger.warning` 记录文件名与异常
  - `generate_docs`：`index.md` 末尾与返回内容加 `Skipped N unreadable file(s)`；记录 warning
- **已新建 Linear `IWA-44`**（Bug，P3，Todo，指派验证人 A）：
  - 影响：安全扫描可能漏报且无提示；文档生成可能静默缺文件
  - 责任人：D（修复）；复验：A（正常+不可读样本，断言计数=1、存在 skipped 提示与 warning 日志）
  - 本次只记录、建单，**不改代码**（IWA-41 无新修复项；按流程等 A 定级排期，若冻结前不修按遗留风险登记）

---

## 3　六类人工审查汇合（TC-ST-01—06）

| 编号 | 主题 | 关键位置 | 触发/输入 | 结论 | 实际复核人 / 证据 | 缺项 |
|---|---|---|---|---|---|---|
| TC-ST-01 | 配置输入、空值和优先级 | `core/config.py` 解析与 `IWAN_*` 覆盖（590–644、1275–1285、1564–1569 等） | 配置文件/环境变量非法值、空值 | 优先级实现与文档一致；非法值 `SystemExit`；空值回落默认；端口越界问题已修（IWA-14） | **B**（`B-2026-12-12/static-review.csv`） | 无（T5/T6 已补 38—40） |
| TC-ST-02 | 异常处理与资源释放 | `core/session/store.py`、`trace/writer.py`、`transport/socket_server.py` | 存储/追踪写/对端断开 | 存储与追踪用上下文管理器关闭文件；连接退出清理连接列表与订阅；断连 OSError 已收敛 | **B**（同上） | **动态断连时序未由 B 重跑**（BUG-5 已修并有单测/集成，但属 D 自测/A 复测） |
| TC-ST-03 | 共享状态和会话并发 | `core/transport/socket_server.py`、`core/events/bus.py`、`core/session/manager.py` | 并发会话/关闭/事件分发 | 事件单循环分发；连接关闭按快照清理；同一会话忙时拒绝再次发送且不落盘；运行登记可清除 | **A**（`A-2026-12-12/regression/T1-static-review-ST03-05.csv`、`supplementary-T1.csv`） | **实际连接并发、跨客户端未独立验收**（A 备注；D 有 `test_s2_dual_process.py` 双客户端广播 + 双实例手工验证，可作参考） |
| TC-ST-04 | 日志与脱敏 | `core/secret_store.py`、`core/app.py`（key_hint）、`config.py`、`trace/provider.py` | 摘要显示、含正文模型追踪 | 长密钥只回尾号、短值不回显；**`include_llm_payload` 默认开启，可能把完整请求写盘** → 风险提醒保留 | **B**（`B-2026-12-12/static-review.csv`） | **合成数据落盘验证未做**（待补） |
| TC-ST-05 | 路径校验与 SSH 参数转接 | `read_file.py`、`write_file.py`、`ssh/argv.py`、`ssh_exec.py`、`bash.py` | 子进程参数、路径归一化 | SSH 参数测试通过；读写入口调用路径校验；**bash 按平台调不同解释器，不能把 SSH 结论推广到全部子进程**（范围已修正） | **A**（`T1-static-review-ST03-05.csv`）；D 修复 IWA-23 单引号转义 | **真实远端 SSH**（无凭据）；跨平台 bash 未独立核验 |
| TC-ST-06 | CLI/TUI 错误信息 | `cli/commands/*.py` 提示文案、`tui/` 错误回显 | 用户输入与错误路径 | 初审记“通过”：`already running` / `not running` / `stopped pid=N` 文案清晰；`core.info` 失败给 debug | **只有 D-static-review.csv 的初审行（署 C），C 未提交独立证据** | **缺 C 的独立复核记录**（IWA-43 已指派 C 复核 CLI 异常提示） |

> 我的 D-static-review.csv 里 145 条 Bandit + 6 条 TC-ST 初审行仍保留；本次汇合以上表为准。B/C 的 IWA-42、IWA-43 尚未交付，故 TC-ST-06 与 TC-ST-02/04 动态验证仍列缺项。

---

## 4　安全分支映射（T3 审计 ∩ T6 分支明细）

来源：`A-2026-12-14-T3/coverage/security-branch-audit-T3.csv`（分类）+ `A-2026-12-21-T6/branch-record.csv`（T6 C2 逐分支命中，按函数汇总，见下）。

| 类别（A 要求） | 命中/分母 | 主要函数（T6 分支数） | 命中节点示例 | 结论 |
|---|---|---|---|---|
| 越界及链接（沙箱路径） | **30 / 30** | `validate_path` 4/4、`is_path_allowed` 2/2、`_is_path_allowed` 2/2、`_resolve_rel` 2/2、`check_file_size` 4/4、`check_write_quota` 2/2、`set_sandbox_root` 2/2、`get_search_root` 2/2、`ensure_sandbox_exists` 2/2、`get_sandbox` 6/6、`_ensure_default_sandbox` 2/2 | `test_sandbox_quota_and_search_root` 等（T6 分支记录 C2 节点示例） | 全覆盖 |
| 拒绝与超时（审批/取消/信任） | **63 / 63**（另 3 条未命中见下表） | `check_and_wait` 27/28、`_apply_response` 8/8、`_mode_auto_allows` 6/6、`set_permission_mode` 4/4、`set_trust` 2/2、`set_auto_mode` 2/2、`respond` 3/4、`cancel_session` 3/4、`__init__` 4/4 等 | `test_permission_legacy_policy_drops_and_saves_deny` 等 | 3 条未命中见下表，均非内置可达 |
| Hook 强制阻断 | **2 / 2** | `run_post_tool_use_hooks` 2/2 | 权限回归节点 | 全覆盖 |
| 非法配置及密钥拒绝 | **542 / 542** | config 516/516（`_apply_toml` 372/372、`_apply_env` 126/126、`_validate_port` 2/2 等）+ `secret_store` 26/26（`read_secrets` 8/8、`validate_secret_value` 6/6、`delete_secret` 6/6 等） | `test_config_round2_validation.py`（T6 新增 2 条 env 分支：1621→1622/1625）、`test_secret_parser_skips_unset_and_invalid_names` 等 | 全覆盖（config 达成 516/516=100%） |
| 脱敏 | **10 / 10** | `scrub_env` 10/10 | `test_sandbox_scrub_with_empty_patterns` | 全覆盖 |
| **合计（可达关键安全分支）** | **647 / 647（100%）** | — | — | 全部有节点命中且有断言 |

### 未命中的 6 条（审批 3 + 沙箱 3）逐条说明

| 模块 | 分支 | T3 审计结论 | 是否影响安全判定 |
|---|---|---|---|
| permissions.manager | `check_and_wait` 586→587（`post.decision==DENY`）| 仅显式构造自定义 `ToolPolicy(default=DENY)` 时可达；内置 `DEFAULT_POLICIES` 无默认 DENY（`policy.py:637`） | 否——非内置默认路径；自定义策略场景未覆盖（若启用自定义策略可按需补测） |
| permissions.manager | `respond` 681→689 | `future.done()` 竞态防御（重复完成） | 否——防御性分支 |
| permissions.manager | `cancel_session` 808→805 | 同上（future 已完成防御） | 否——防御性分支 |
| sandbox | `get_total_used` 329→330（后缀排除） | 容量统计优化 | 否——不涉及越界/黑名单/脱敏 |
| sandbox | `check_total_quota` 359→360（>5GB 保护） | 大目录容量保护 | 否——非安全拦截 |
| sandbox | `check_total_quota` 373→374（extras 目录跳过） | 容量统计优化 | 否——非安全拦截 |

> 四模块总计 660/666（99.10%）；其中 config **516/516（100%）**（T6 第二轮白盒 620 节点，配置分母 514→516 来自环境变量 checkpoint_backend 校验新增两条路径）。未命中 6 条全部在上表；另 13 条“容量统计”分支已命中但不属安全类别。

---

## 5　遗留与交接

- **实验三留证**：Bandit 运行记录已具（本记录 §1：版本、命令、时间、退出码、原始 JSON、规则差异）；**Linear 智能建议实践未完成**（需要在 Linear 网页端用个人账号操作；API 无法发起 AI 建议）→ 标 **实验三待补**，由本人后续人工补上（保留操作前内容、本人输入、实际输出、采纳/拒绝理由、变更历史与验证效果）。
- **待别人**：B 的 IWA-42（T6 覆盖率复算、接管用例抽核、文档/Ruff 复查）；C 的 IWA-43（Mypy 与 CLI 异常提示）→ 其结论回来后再补 TC-ST-02/04/06 的动态验证与缺项。
- **环境受限**：真实在线模型无凭据；真实远端 SSH 无凭据；Windows 文件符号链接 `WinError 1314` 保持 Blocked。
- **交接**：12-25—31 冻结时向 A（刘显尘）交本记录 + `t6-bandit.json` + 两张 CSV；2027-01-04 13:20 前按模板提交实验三个人报告。

---

## 6　证据文件

| 文件 | 说明 |
|---|---|
| `t6-bandit.json` | T6（2bdfe8c）`bandit -r src -f json` 完整原始输出（198.8 KB） |
| `T6-bandit-rules.csv` | 规则 × 首轮/T6 计数与变化说明 |
| `T6-bandit-changed.csv` | 3 处变化的逐条定位与处置 |
| `b112-samples.md` | 两处 B112 的合成样本与运行输出摘录 |

复核人：龙嘉璟（D）　日期：2026-12-21　受测版本：T6 `2bdfe8c`

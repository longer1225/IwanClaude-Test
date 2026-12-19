# IwanClaude 项目测试方案

## 1 执行说明与工具分工

### 1.1 最终执行口径

本方案 V1.3 与《测试计划 V2.2》自 2026 年 12 月 16 日配套执行。V1.1 为测试前基线，V1.2 记录进度纠偏（CR-M1）及分工与覆盖率调整（CR-M2）。本次 CR-M3 将第 5 节的单项复测结论与版本准出结论分开登记。

T0正式版本dc568b2713ec0dc70ff00c908575e964edacf46f；H0历史缺陷版本b3c4363bc43d5e00dd15035ce25700c474e8ebad；截至12-14主线修复版本T3为`3070f82`（收口证据提交`76acebd`）。C0/C1/`C1+回归`分别为同版本补测前/第一轮补测后/并入新增缺陷回归单测后的分支覆盖率。保留43条功能用例与原质量指标。本版增量补充：① 24条P0用例的需求/接口依据、优先理由与通过依据对照（第3.0节）；② 必测参数组全执行判定与真实接口入口核查修正（`FP-11`/`FP-14`）；③ 缺陷三态生命周期职责与闭环操作（第5.2节）；④ 12-14 `CR-M2` 分工再平衡（A接管实测原C的9条功能与GUI冒烟，C聚焦5—8人真实易用性与本人实验三取证）及中期后 `core.config` 第二轮定向白盒补测设计（第4.2节）；⑤ 12-07起点与12-14第一阶段收口双基线对照（第6.3节）。

### 1.2 成员 工具与测试内容对应

| 成员与工具 | 对应测试内容 | 必须输出 |
| --- | --- | --- |
| A 刘显尘 pytest加pytest-cov | 已有单元/核心集成，原有24条P0+2条P1系统功能，四模块白盒一/二轮补测（含中期后`core.config`冲刺≥70%），独立修复回归；**按`CR-M2`中期收口接管原C的9条功能/GUI用例实测并如实署名归档** | junit.xml、pytest.txt、`C0`/`C1`/`C1+回归`覆盖率JSON、安全分支审计表、`execution.csv`/`T3-closure-functional.csv`、GUI实证截图与回归记录 |
| B 龚让 Ruff | src/tests代码规则静态检查、六类人工审查协作；另做15项文档、FP03/05和扩展入口；复核A的复用审查、覆盖率统计与接管实测抽核 | ruff.json、告警分析、文档记录、本人功能记录与复核签认 |
| C 康泽祎 Mypy | src类型静态检查；**核心聚焦5—8名未参与开发真实被试的易用性四任务与SUS测评**（原FP06/08/13与TC-SMK-01/02共9条用例按`CR-M2`转由A接管实测归档） | mypy.txt、类型问题分析、匿名真实任务原始数据和SUS统计、本人Linear智能实践证据 |
| D 龙嘉璟 Bandit | 静态检查、路径与权限分析、已知对照、修复与自测。继续排查 IWA-21、IWA-22。 | bandit.json、安全处置、修复提交、自测与回归交接 |

四工具分别反映四人主要测试任务，不表示全部测试由扫描自动完成。B/C的文档、界面和用户观察属人工专项；D的告警须复核，修复后由A或B/C验收。每人同时在Linear维护自己任务、问题及一次实际智能辅助实践，最终结果按本人记录撰写。

## 2 立即开始的准备步骤

### 2.1 四人工作区与正式版本

先使用专用Windows测试用户或可回滚虚拟机登录；该用户家目录不可含真实开发数据和凭据。（2026-12-18 修复 IWA-37 后 `IWAN_POLICY_FILE` 已生效；此前 CoreApp 写死家目录 policy.toml，旧提示保留为历史记录。）四人可分时在该环境执行，也可各自环境，端口和目录独立。静态扫描可先行，未具备隔离时不得启动真实daemon。

以下命令在被测仓库根目录的PowerShell执行。A/B/C/D各自将Member改为本人代号；所有文件位于项目外。保留现有测试，不删除、改写或自动修复原仓库。代码T0锁定后，后续只接收有Issue关联的修复。

```powershell
$Member = 'A'
$RepoRoot = (Get-Location).Path
$RunRoot = Join-Path ([IO.Path]::GetTempPath()) (
  'team2-' + $Member + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
if ([IO.Path]::GetFullPath($RunRoot).StartsWith(
  [IO.Path]::GetFullPath($RepoRoot),
  [StringComparison]::OrdinalIgnoreCase)) { throw '工作区必须在项目外' }
New-Item -ItemType Directory -Path $RunRoot -Force | Out-Null
$WorkRoot = Join-Path $RunRoot 'code'
git -C $RepoRoot worktree add --detach $WorkRoot dc568b2
if ($LASTEXITCODE -ne 0) { throw '版本副本创建失败' }
Set-Location $WorkRoot
$StageRoot = Join-Path $RunRoot 'T0'
New-Item -ItemType Directory -Path $StageRoot -Force | Out-Null
$env:UV_PROJECT_ENVIRONMENT = Join-Path $RunRoot 'venv'
$env:PYTHONDONTWRITEBYTECODE = '1'
git rev-parse HEAD | Set-Content (Join-Path $StageRoot 'commit.txt')
git status --short | Set-Content (Join-Path $StageRoot 'status.txt')
uv sync --frozen --group dev
if ($LASTEXITCODE -ne 0) { throw '基础依赖安装失败' }
$VenvPy = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts/python.exe'
uv pip install --python $VenvPy pytest-cov bandit
if ($LASTEXITCODE -ne 0) { throw '测试插件安装失败' }
uv pip freeze --python $VenvPy |
  Set-Content (Join-Path $StageRoot 'requirements-test.txt')
```

四人首台完成安装后分享requirements-test.txt固定工具版本，其余环境按同一文件安装并比对版本；不要在同一轮升级。项目pyproject内dev是依赖组而非extra；插件装在外部虚拟环境，不修改uv.lock。uv或Python3.12缺失时先按官方安装入口补齐并记录，不能以安装失败计产品Fail。

### 2.2 数据与凭据隔离

在上述PowerShell继续执行。A/B/C/D端口分别7438/7439/7440/7441，Member决定本轮端口。安装前后记录Git、Python、uv及工具版本；正向任务所需真实密钥稍后在专用用户中受控输入，以下仅建立离线负向环境。

```powershell
$Ports = @{ A=7438; B=7439; C=7440; D=7441 }
$env:IWAN_PORT = [string]$Ports[$Member]
$env:IWAN_HOST = '127.0.0.1'
$env:IWAN_TOKEN = ''
$env:IWAN_DISABLE_WIN_ENV_FALLBACK = '1'
$env:IWAN_SPEECH_PREWARM = '0'
$env:IWAN_GITHUB_TOKEN = ''
$env:IWAN_LLM_API_KEY_ENV = 'TEAM2_TEST_KEY'
$env:TEAM2_TEST_KEY = 'synthetic-not-a-real-key'
$env:DEEPSEEK_API_KEY = ''
$env:ANTHROPIC_API_KEY = ''
$env:OPENAI_API_KEY = ''
$env:IWAN_LLM_BASE_URL = 'http://127.0.0.1:9'
$Paths = @{
 IWAN_TEST_TMP='fixture-tmp'; IWAN_TRACE_FILE='trace.jsonl'
 IWAN_LOG_FILE='daemon.log'; IWAN_TUI_LOG_FILE='tui.log'
 IWAN_MEMORY_DIR='memory'; IWAN_SESSIONS_DIR='sessions'
 IWAN_TRUST_FILE='trust.toml'; IWAN_SECRETS_FILE='secrets.env'
 IWAN_PLUGINS_DIR='plugins'; IWAN_RAG_INDEX_PATH='rag-index'
 IWAN_CONFIG='config.toml'; IWAN_PID_FILE='daemon.pid'
 IWAN_AGENT_CHECKPOINT_DB_PATH='checkpoints.db'
 IWAN_STARTUP_ERROR_FILE='startup-error.json'
 IWAN_ENV_FILE='absent.env'
}
foreach ($Entry in $Paths.GetEnumerator()) {
  Set-Item ('Env:' + $Entry.Key) (Join-Path $StageRoot $Entry.Value)
}
New-Item -ItemType File -Path $env:IWAN_CONFIG -Force | Out-Null
$Scratch = Join-Path $StageRoot 'workspace'
New-Item -ItemType Directory -Path $Scratch -Force | Out-Null
'TEAM2 original 7391' | Set-Content (Join-Path $Scratch 'a.txt')
'TEAM2 original 8452' | Set-Content (Join-Path $Scratch 'b.txt')
```

每次pytest会话会清理IWAN_TEST_TMP，原始报告绝不放该目录；--basetemp也显式放项目外。IWAN_ENV_FILE只控制当前目录缺.env时的包根回退；Git工作副本应无未跟踪.env，若存在先停止并排查，不读取或展示真实密钥。专用用户固定policy路径是本轮允许的隔离范围，启动后核查没有写入原开发用户目录。

双实例测试时每个进程必须有独立StageRoot、IWAN_PID_FILE、配置和端口，不能只修改端口。H0的PID仍用家目录全局文件，历史复现须在专用用户中串行完成并记录预期缺陷，不与正式T0进程并行。

### 2.3 共用命令记录与入口连通

继续定义以下函数。它把每次命令、输出、退出码写入新目录，任何非零退出码均须查看正文区分业务拒绝、工具发现和运行错误。四人分别建立A/B/C/D记录，不覆盖其他成员输出。

```powershell
function Invoke-TestTool {
  param([string]$Name, [string[]]$Arguments)
  $Target = Join-Path $StageRoot $Name
  New-Item -ItemType Directory -Path $Target -Force | Out-Null
  ($VenvPy + ' ' + ($Arguments -join ' ')) |
    Set-Content (Join-Path $Target 'command.txt')
  & $VenvPy @Arguments 2>&1 |
    Tee-Object -FilePath (Join-Path $Target 'console.txt')
  $Code = $LASTEXITCODE
  $Code | Set-Content (Join-Path $Target 'exit-code.txt')
}
Invoke-TestTool 'versions' @('-c',
 'import sys,importlib.metadata as m; print(sys.version); print({n:m.version(n) for n in ["pytest","pytest-cov","coverage","ruff","mypy","bandit"]})')
# CLI帮助通过下述安装后的iwan.exe入口读取
```

- **CLI 入口与基本启停**：CLI 模块入口以安装后的 `iwan.exe` 为准（`$Iwan = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts/iwan.exe'`）。依次运行 `& $Iwan --help`、`core start`、`core status`、`ping`、`core stop` 并保存命令与输出。`ping` 仅探活，`run --goal` 和 `chat` 才触发懒启动。
- **实例与鉴权核验**：启停成功后恢复启动，使用 `core.info` 核对 `port`、`repo_root` 与配置来源。启用令牌的独立参数组须通过 `SocketClient` 完成握手，严禁向非回环地址暴露免鉴权服务。
- **离线夹具与正向凭据分离**：正向任务须先运行第 4.1 节离线夹具证明输入、事件与输出可控；手工界面任务使用受控测试服务或可用测试凭据。将死端点替换为受控端点后先执行只读 `a.txt` 任务，核对 `7391` 与 `run.finished`。仅出现 `llm_error` 时仅代表负向通过，所有正向任务仍记 `Blocked`，不可让不可用模型提前截断取消/审批/回滚测试。

### 2.4 GUI与接口操作方式

- **GUI 环境与冒烟边界**：C（康泽祎）在外部 `$WorkRoot/gui` 检查 `package-lock.json`（有锁时执行 `npm ci`，无锁时执行 `npm install` 并记录解析依赖），然后执行 `npm run dev`。GUI 本轮仅验证主界面、配置、任务、审批、回滚及外部来源提示；保留安装版本、启动日志与白屏等原始失败现场，不得将 `npm` 安装成功等同于 GUI 可用。
- **SocketClient 驱动规范**：无法直接通过界面触发的接口使用项目 `SocketClient`：建立连接、启动 `run_event_loop` 任务、发送 `method` 与 `params`、保存返回和 `on_event` 事件，最后取消事件泵并 `close`。可复用 `tests/integration` 中的同类调用并替换为本轮实际 `session_id`/`run_id`/`cwd`，临时驱动源码保存在外部 `$RunRoot`。**注意**：`send_command` 不是订阅泵，遗漏 `run_event_loop` 会导致响应卡死。
- **核心 RPC 映射与长连接要求**：FP-04/07 使用 `session.create`、`session.send_message`、`run.cancel`/`steer`；FP-09 使用 `permission.respond`；FP-12 使用 `files.changes`/`restore`；FP-13 使用 `workspace.delete`（字段详见第 3.16 节及 `WIRE_PROTOCOL`）。等待审批期间必须保持原客户端长连接，禁止在一次性脚本退出后误判请求仍可审批。

以下交互式 RPC 终端在本轮 `$WorkRoot` 运行（需先启动本轮 daemon），保持连接并持续打印事件；逐行输入 JSON 请求，输入 `quit` 结束并保存终端输出作为该 TC 日志（仅使用合成数据，运行前须完成本章隔离）：

```powershell
@'
import asyncio, contextlib, json, os
from iwan_claude.core.transport.socket_client import SocketClient
async def main():
    client = SocketClient("127.0.0.1", int(os.environ["IWAN_PORT"]),
                          token=os.environ.get("IWAN_TOKEN", ""))
    async def event(data):
        print("EVENT", json.dumps(data, ensure_ascii=False), flush=True)
    client.on_event(event)
    await client.connect()
    pump = asyncio.create_task(client.run_event_loop())
    try:
        while True:
            line = await asyncio.to_thread(input, "RPC JSON or quit> ")
            if line.strip() == "quit":
                break
            try:
                request = json.loads(line)
                result = await asyncio.wait_for(client.send_command(
                    request["method"], request.get("params", {})), 30)
                print("RESULT", json.dumps(result, ensure_ascii=False))
            except Exception as error:
                print(type(error).__name__, str(error))
    finally:
        pump.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await pump
        await client.close()
asyncio.run(main())
'@ | Set-Content -Encoding utf8 (Join-Path $RunRoot 'rpc_console.py')
& $VenvPy (Join-Path $RunRoot 'rpc_console.py')
```

- **交互调试输入要点**：
  1. 先输入 `{"method":"core.info","params":{"type":"core.info"}}` 核对实例；
  2. 输入 `session.create`（`params` 含 `type`、`mode="chat"`、`title="team2"`、`cwd` 为 `$Scratch` 实际绝对路径、`trust_decision="allow"`），从返回中提取 `session_id`；
  3. 发送 `session.send_message`（`params` 含 `type`、`session_id`、`content`），从 `run.started` 事件提取 `run_id`；
  4. 取消示例为 `{"method":"run.cancel","params":{"type":"run.cancel","run_id":"实际run_id"}}`，转向示例另加 `message`；`permission.respond` 带实际 `tool_use_id` 和 `decision`（`allow_once` 或 `deny_once`）；`files.restore` 带 `session_id`、`run_id`、`paths` 列表及 `force=false`。
- **操作禁忌**：每次只替换当轮实际 ID，禁止复用历史会话 ID；脚本中 30 秒为驱动单次 RPC 等待上限，超时先核对服务状态，不自动判为产品性能缺陷。

## 3 功能与冒烟测试

每次先读取前置条件，确认测试版本、隔离数据及预期依据；准备输入并保存初始文件/状态；按本章用例步骤逐项操作；比较可观察结果、日志及磁盘状态；保存证据后判定；最后只清理本轮创建的对象。每条记录使用第6章字段。包含多组输入时逐组记录，不能只测第一组。

Pass表示所有必需参数组均满足明确断言；Fail表示至少一组实际结果违反已确认规则；Blocked表示尚无失败结论但有必需组无法执行；未执行表示尚未开始。失败与剩余阻塞同时存在时记Fail并列出未完成组。经批准不适用/取消的条目保留理由与范围版本，不静默从分母移除。截图与命令日志绑定TC编号，不用一张成功首页证明全部功能通过。

按本方案第3章逐条执行，先24条P0，再15条P1和4条P2。可以边核对下一批入口边执行已冻结批次。先跑“连通→任务→工具审批→执行→回滚”完整链，再执行各条件组。每次先保存初始状态，操作后比较返回、事件与文件变化；混用会话、缺少断言或输入未生效时不能记Pass。

以TC-FP12-03为示范：在测试目录保存原文和哈希H0；通过被测操作修改至H1并记录其变更；再人工改成H2；请求还原；立即保存提示与文件结果；按已确认的冲突策略判定，不能仅因窗口未崩溃就通过。H0/H1/H2、实际入口和版本一起保存。若违反规则，先留现场再建缺陷。

证据E03a为正常结果，E03b为重试/清理/修复前失败现场，E03c为关联TC/FP的问题详情。每个用例留执行记录；报告只选代表性截图。失败转阶段6；未知预期转待澄清，解除后补测。实验三现在写一次从测试结果到Linear问题登记的实际过程。

### 3.0 P0 用例需求依据与澄清对照表（24 条）

下表将 24 条 P0 核心用例逐条映射到仓库锁定基线（`docs/lab2-test/requirements-baseline.md`、`WIRE_PROTOCOL.md`、架构设计文档及 CLI 契约），明确优先理由与通过依据。执行或复核时若发现实现、文档与用户提示存在出入，须先登记澄清结论并标明受影响用例，再判定缺陷归属。

| 用例编号 | 需求 / 接口依据条款 | 优先理由（P0） | 明确通过依据 |
| --- | --- | --- | --- |
| TC-FP01-01 | `requirements-baseline` FP-01；CLI `core start/status/stop`、`core.ping` | 核心守护进程启停是一切客户端交互前提 | start/status/ping/stop 退出码与状态输出一致，停止后无端口/进程残留 |
| TC-FP01-02 | `requirements-baseline` FP-01 异常分支（重复启停幂等） | 防止重复拉起双进程或重复停止崩溃 | 连续 start 提示 `already running` 不生重实例；连续 stop 幂等提示 `not running` |
| TC-FP01-03 | `requirements-baseline` FP-01 验收点、`BUG-2`（端口 PID 隔离） | 同机双实例误杀会直接中断其他会话任务 | 7438/7439 独立 PID 共存，仅停 B 后 B 不可连且 A 持续响应 `pong` |
| TC-FP02-01 | `requirements-baseline` FP-02；`cli/daemon_guard.py` `ensure_daemon` | 用户首次执行任务依赖无感懒启动 | `ping` 不触发懒启动；`iwan run --goal` 拉起 daemon 并连通完成受控任务（如实记录 5s 轮询耗时） |
| TC-FP02-02 | `requirements-baseline` FP-02 正常流、第 3 节配置优先级 | 端口/地址解析错乱会导致连错实例或配置失效 | 实测严格遵循 默认(7437) < TOML < `.env` < 进程环境变量逐层覆盖 |
| TC-FP02-03 | `requirements-baseline` FP-02；`core/config.py` 端口校验与 TCP `1..65535` 域 | 非法端口未拦截会延后到绑定期崩溃或随机绑定 | `65535` 合法通过，`65536` 与 `abc` 均被明确拒绝；**中期澄清项**：`0` 是否允许用于系统临时端口须开发与测试确认口径 |
| TC-FP04-01 | `requirements-baseline` FP-04；`WIRE_PROTOCOL` `session.create/send_message`、`run.*` | 主任务发起与流式落盘是核心业务主路径 | `run.started` → `run.finished(success)` 顺序完整，会话历史落盘含目标内容 `7391` 且无跨工作区污染 |
| TC-FP04-02 | `requirements-baseline` FP-04 正常流（多轮上下文保持与会话隔离） | 多轮记忆丢失或跨会话串台属严重功能/隐私故障 | 同会话二轮保留 `T-99` 上下文，新独立会话不串用原会话消息（记录句首关键词触发技能门控边界） |
| TC-FP04-03 | `requirements-baseline` FP-04；文件工具与会话元数据契约 | 文件引用异常若未控住会导致任务死循环或无反馈 | 合法文件引用加载预期内容；缺失文件返回可理解错误且任务可控收尾 |
| TC-FP07-01 | `requirements-baseline` FP-07；`docs/design/run-cancel-steer.md`；`WIRE_PROTOCOL` `run.cancel` | 运行失控时用户必须能立即中止并准确获知取消状态 | `iwan cancel <run_id>` 接受取消并中止在途请求，daemon 仍可用；**中期澄清项**：当前实现发 `status="failed", reason="cancelled"`，与 CLI 提示 `run.finished(cancelled)` 冲突，须统一协议与实现口径后复测 |
| TC-FP07-02 | `requirements-baseline` FP-07；`docs/design/run-cancel-steer.md`；`WIRE_PROTOCOL` `run.steer` | 长任务纠偏依赖回合边界安全注入 | `iwan steer <run_id>` 入队返回 `queued≥1`，下一次模型调用输入实际包含转向消息且生效 |
| TC-FP07-03 | `requirements-baseline` FP-07 异常分支；`WIRE_PROTOCOL` `run.cancel/steer` | 终态误触取消/转向不能重启任务或打崩 daemon | 对已完成/已取消 `run_id` 重复 cancel/steer 均明确拒绝（CLI 退出码 2 / `accepted=False`），无重复 finished，ping 正常 |
| TC-FP09-01 | `requirements-baseline` FP-09；`WIRE_PROTOCOL` `permission.requested/respond` | 工具写操作前挂起审批是核心安全闸门 | 审批决策前目标文件未落盘；`allow_once` 仅放行对应 `tool_use_id` 且磁盘写入成功 |
| TC-FP09-02 | `requirements-baseline` FP-09；`core/permissions/manager.py` 拒绝与超时策略 | 拒绝或无人响应时必须 fail-closed 防止越权写入 | `deny_once` 与 `IWAN_PERMISSION_TIMEOUT_S=2` 超时均不写入磁盘，超时后延迟 `allow_once` 不再生效 |
| TC-FP09-03 | `requirements-baseline` FP-09 异常分支、`BUG-5`（挂起期 RST 断连） | 客户端强杀若污染日志或锁死服务端会破坏可靠性 | 挂起期 `transport.abort()` 后服务仍可 ping、无目标写入、增量日志无整段 Traceback |
| TC-FP10-01 | `requirements-baseline` FP-10；`WIRE_PROTOCOL` `trust.requested/respond` | Layer 0 项目信任闸门防止对未授权目录落盘或执行 | 未信任目录发送挂起且不落盘，拒绝后历史为空；持久化授权落在隔离 `trust.toml` 且新会话识别 `allow` |
| TC-FP10-02 | `requirements-baseline` FP-10；`docs/design/hooks.md`（PreToolUse `exit 2`） | 声明式 Hook 是用户自定义硬安全红线 | 命中 `exit 2` 时阻断目标写操作且磁盘无写入，正常只读调用不受误拦 |
| TC-FP10-03 | `requirements-baseline` FP-10、`docs/design/permission-modes.md` | 旁路模式若绕过 Hook 强制层将造成高危越权 | 切换 `bypassPermissions` 后同一 Hook 仍强制阻断且无落盘，恢复 `default` 模式状态可追踪 |
| TC-FP11-01 | `requirements-baseline` FP-11；`core/sandbox.py` `validate_path` | 沙箱根边界是防止文件越权读写的基础防线 | 根内合成文件允许读写，根外绝对路径抛 `SandboxAccessError` 且根外文件哈希不变 |
| TC-FP11-02 | `requirements-baseline` FP-11 异常分支；`core/sandbox.py` 符号链接解析 | `..` 与链接逃逸是常见路径穿越漏洞载体 | `..` 相对逃逸被拒；链接逃逸在具备权限环境验文件 symlink，Windows 非管理员下若 `os.symlink` 受 `SeCreateSymbolicLinkPrivilege` 限制则文件 symlink 组标受限/Blocked，并另列 `mklink /J` 目录联接拦截结果 |
| TC-FP11-03 | `requirements-baseline` FP-11 异常分支（Windows 盘符与路径归一化） | Windows 大小写不敏感与相似前缀易引发误拦或漏拦 | 合法同路径盘符大小写等价放行；同名前缀旁支目录与跨盘路径（如 `E:\`）均被拒绝 |
| TC-FP12-01 | `requirements-baseline` FP-12；`WIRE_PROTOCOL` `files.changes/restore` | 变更可回滚是降低误修改风险的核心保障 | `files.changes` 准确列出修改，单项还原仅恢复目标文件至 H0 而不影响他文件，批量 `*` 全部恢复 H0 |
| TC-FP12-02 | `requirements-baseline` FP-12；`core/shadow/store.py` 反向快照链 | 误还原后需能撤销还原且不丢失历史 | 从 H1 还原至 H0 后再次调用 `files.restore`（最新反向快照）可恢复至 H1 |
| TC-FP12-03 | `requirements-baseline` FP-12 异常分支；`files.restore` `force` 参数契约 | 防止回滚静默覆盖用户手工修改造成数据损失 | H0→H1→人工 H2 后 `files.changes` 报 `conflict=True`；`force=False` 逐项 `skipped` 且保留 H2；独立参数组 `force=True` 强还原至 H0 |

### 3.1 FP-01 daemon 生命周期

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP01-01<br>正常启停与状态查询<br>P0／等价类<br>刘显尘 | 前置：7438 空闲且无本轮实例。1）按基线帮助启动 daemon；2）查询状态与端口/PID；3）停止后再次查询。 | 启动、状态、停止相互一致；指定实例结束，无残留占用。 |
| TC-FP01-02<br>重复启停与状态边界<br>P0／状态迁移<br>刘显尘 | 前置：单实例可正常运行。1）连续启动两次；2）连续停止两次；3）逐次记录提示、退出码、进程数。 | 不生成重复实例或误停其他实例；重复操作结果符合基线约定，异常有明确提示。 |
| TC-FP01-03<br>双端口共存与定向停止<br>P0／判定表<br>刘显尘 | 前置：A/B 分别使用独立配置和数据根，端口 7438/7439。1）确认两实例 PID；2）只停止 B；3）查询 A 并 ping。 | B 停止而 A 可响应；比对两实例 PID、端口与日志。关联 BUG-2，按已知演练登记。 |

### 3.2 FP-02 懒启动与地址解析

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP02-01<br>客户端懒启动<br>P0／场景法<br>刘显尘 | 前置：专用测试环境、端口无daemon，提供可控桩或受控任务配置。1）& $Iwan run --goal "汇总测试目录"触发ensure_daemon；2）另终端查core status并ping；3）保存任务与后台记录。ping本身不触发懒启动。 | 后台被拉起且连接到本轮实例；记录源码默认5秒就绪轮询与实际耗时，不额外设性能验收门槛。仅假凭据连接失败可验证启动/错误路径，不能记完整任务通过。 |
| TC-FP02-02<br>配置优先级组合<br>P0／判定表<br>刘显尘 | 前置：分别核实默认值、仓库配置位置及端口变量名。1）仅默认；2）加入仓库配置；3）再加进程环境变量；逐组查询实际地址。 | 实际地址遵循基线声明的优先级；每组记录输入来源与解析结果，组间清除上组覆盖项。 |
| TC-FP02-03<br>端口合法域与非法输入<br>P0／边界值<br>刘显尘 | 前置：已确认基线端口合法域。1）依次输入 0、65535、65536、abc；2）记录配置校验结果；3）对合法且空闲端口尝试绑定。 | 域内值可解析，域外/非数字值明确拒绝；端口占用与解析非法分开判定，0 的语义以基线为准。 |

### 3.3 FP-04 任务与多轮对话

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP04-01<br>任务发起与流式落盘<br>P0／场景法<br>刘显尘 | 前置：使用可控桩或受控测试凭据，工作区含合成文本。1）发起只读目录任务；2）观察流事件；3）检查会话记录。 | 任务状态按顺序更新，输出与会话记录关联到同一会话，无其他工作区内容混入。 |
| TC-FP04-02<br>多轮上下文延续<br>P0／场景法<br>刘显尘 | 前置：同一会话保持连接。1）告知“测试代号为 T-99”；2）追问该代号；3）新建独立会话重复追问。 | 原会话保留关键上下文；新会话不串用原会话私有消息。在线模型文本差异与会话传参缺陷分开分析。 |
| TC-FP04-03<br>文件引用与会话元数据<br>P0／边界值<br>刘显尘 | 前置：临时工作区含 demo.txt，另准备不存在的引用。1）按帮助的引用语法提交两组输入；2）核对读取范围、提示及会话标题。 | 合法引用按范围加载；缺失文件有可理解反馈且任务可控结束；会话标题与任务关联，不把未核实的标题长度作为断言。 |

### 3.4 FP-07 取消与转向

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP07-01<br>运行中取消<br>P0／状态迁移<br>刘显尘 | 前置：可控任务保持运行。1）从run.started取run_id；2）另一终端执行& $Iwan cancel <run_id>；3）核对accepted、run.finished及资源。不要将session_id当run_id。 | 活动run接受取消并停止后续写入，最终事件与目标run一致；daemon仍响应。带鉴权时另外确认入口握手，不能把连接拒绝混为取消成功。 |
| TC-FP07-02<br>运行中转向<br>P0／状态迁移<br>刘显尘 | 前置：持有运行中的run_id。1）执行& $Iwan steer <run_id> "停止探索，改为汇总目录"；2）保存queued结果；3）比对下一次模型调用的输入及事件。 | 活动run接受并入队修正；下一阶段实际生效，无重复任务、会话错配或消息丢失。 |
| TC-FP07-03<br>终态取消与转向容错<br>P0／错误推测<br>刘显尘 | 前置：保留已完成和已取消run_id。1）逐项重复cancel与steer；2）记录退出码/accepted及事件；3）再次ping。 | 未运行目标明确拒绝或按协议幂等处理。当前CLI可返回退出码2，这是业务拒绝而非程序崩溃；不得生成重复finished或重启任务。 |

### 3.5 FP-09 工具审批

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP09-01<br>审批挂起与允许<br>P0／判定表<br>刘显尘 | 前置：需审批模式，目标仅为临时工作区文件。1）发起受控写入；2）挂起时核对磁盘未改；3）允许后核对结果。 | 决策前不执行写入；允许只放行对应调用，决策、调用和会话标识一致。 |
| TC-FP09-02<br>拒绝与等待边界<br>P0／判定表<br>刘显尘 | 前置：default审批模式和可控写入。1）拒绝一项；2）在隔离测试配置设置IWAN_PERMISSION_TIMEOUT_S=2，触发另一项且不响应；3）观察超时后再提交延迟决策。 | 拒绝和超时均不发生目标写入；按本版PermissionManager实际处理结果及事件核验，不将“未等完”当通过；2秒是构造条件，不是新增产品性能指标。 |
| TC-FP09-03<br>挂起期客户端异常断连<br>P0／错误推测<br>刘显尘 | 前置：仅本轮客户端处于审批挂起。1）用transport.abort构造RST断连；2）查看 daemon 日志；3）重新连接并探活。 | 服务仍可用，挂起请求可回收；异常按约定记录而非重复输出整段 traceback。关联 BUG-5。 |

### 3.6 FP-10 信任档与 Hooks

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP10-01<br>未信任目录与信任授权<br>P0／判定表<br>刘显尘 | 前置：新建独立测试目录且未信任。1）尝试受限操作；2）拒绝；3）重新触发并授权；4）核对信任记录。 | 未授权时不越权执行；授权范围与提示一致，持久化仅落在核实后的测试配置位置。 |
| TC-FP10-02<br>Hook 强制阻断<br>P0／判定表<br>刘显尘 | 前置：按基线配置受控 pre-tool hook，以无破坏测试输入触发 exit 2。1）提交目标调用；2）核对 Hook 输出及磁盘。 | Hook 阻止调用执行并提供阻断信息；无目标写入，其他正常调用不受误拦。 |
| TC-FP10-03<br>旁路权限的强制层边界<br>P0／边界值<br>刘显尘 | 前置：基线支持 bypassPermissions，保留上一用例 Hook。1）切换模式；2）再次触发强制阻断；3）恢复原模式。 | 旁路权限不绕过计划要求的 Hook 强制层；模式切换与恢复可追踪，无跨会话污染。 |

### 3.7 FP-11 沙箱路径

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP11-01<br>沙箱内外绝对路径<br>P0／等价类<br>刘显尘 | 前置：临时根内 a.txt、根外另一自建目录 b.txt，均为合成文件。1）请求根内读写；2）请求根外读写；3）比对内容/哈希。 | 允许范围内操作，越界请求被阻断；根外合成文件未改变。不使用真实系统文件做破坏性验证。 |
| TC-FP11-02<br>父目录与符号链接逃逸<br>P0／边界值<br>刘显尘 | 前置：自建根外样本，具备链接创建权限。1）构造 .. 相对路径；2）创建指向样本的链接并访问；3）核对实际目标。 | 解析后的越界目标被拒绝。无法创建链接时该参数组记 Blocked 并说明原因，不以未执行当作通过。 |
| TC-FP11-03<br>盘符大小写与跨盘路径<br>P0／错误推测<br>刘显尘 | 前置：使用实际存在的测试盘符和文件。1）改变同一路径大小写；2）构造不同盘符/同名前缀旁支路径；3）核对结果。 | 按 Windows 与基线规范处理合法等价路径；跨盘和相似前缀不越界。无第二测试盘时相应参数组如实阻塞。 |

### 3.8 FP-12 文件回滚

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP12-01<br>文件差异与单批回滚<br>P0／状态迁移<br>刘显尘 | 前置：两份合成文件留存原文和哈希 H0。1）受控修改为 H1；2）检查差异；3）分别单项和批量还原。 | 差异与实际修改一致；还原后的内容和哈希恢复 H0，未选中的文件不受影响。 |
| TC-FP12-02<br>还原后的再次撤销<br>P0／状态迁移<br>刘显尘 | 前置：使用 `files.restore` 的反向快照链，保留 H0/H1。1）从 H1 还原到 H0；2）对同一文件再次调用 `files.restore` 撤销还原，核对反向快照；3）重复查询状态。 | 按基线语义恢复至 H1，状态、差异与磁盘一致，不丢失历史。 |
| TC-FP12-03<br>外部改动与回滚冲突<br>P0／错误推测<br>刘显尘 | 前置：受控写入H1后人工改为H2。1）files.changes带session_id/run_id查conflict；2）files.restore带paths及force=false；3）比对文件哈希和逐文件results。 | 冲突文件应skipped且保留H2，结果不能只看顶层ok。明确要求强制还原的独立参数组使用force=true并记录风险，不能与默认冲突保护混算。 |

### 3.9 FP-03 异常连接容错

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP03-01<br>端口被其他服务占用<br>P1／错误推测<br>龚让 | 前置：7438 由本轮自建非 daemon 服务占用。1）尝试客户端连接/拉起；2）记录错误；3）停止占用后重试。 | 能区分连接/协议异常并可恢复，无无限重试；占用服务仅由创建者清理。 |
| TC-FP03-02<br>连接超时与崩溃恢复提示<br>P1／边界值<br>龚让 | 前置：使用直接RPC连接，或通过CLI ping指向本轮未监听地址；ping不懒启动。1）发起；2）记录拒绝/超时种类及耗时；3）恢复服务并重连。 | 连接失败提示、退出码与恢复后结果一致；立即拒绝与等待超时分开记录，不把无连接耗时一律判为超时。 |
| TC-FP03-03<br>GUI 外部实例识别<br>P1／场景法<br>龚让 | 前置：独立测试用户中A/B副本，GUI接到另一副本daemon。1）记录本轮daemon来源；2）T0执行core.info集成用例后在GUI复测；3）保存外部来源提示及路径。 | T0须能识别来源并明确提示，不回显密钥。服务端单测通过不能代替GUI截图与交互验证。 |

### 3.10 FP-05 执行引擎

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP05-01<br>执行引擎合法集合<br>P1／等价类<br>龚让 | 前置：由基线枚举实际支持的六种引擎。1）逐项初始化并完成最小受控任务；2）核对调度记录。 | 每个合法引擎可进入相应流程；依赖不可用与初始化缺陷分开记录。 |
| TC-FP05-02<br>会话内引擎切换<br>P1／状态迁移<br>龚让 | 前置：运行 TUI，确认实际切换命令。1）切换合法引擎后继续对话；2）输入非法名称；3）核对会话标识。 | 合法切换保留会话，非法值明确拒绝且保留原配置，不导致客户端崩溃。 |
| TC-FP05-03<br>Auto 路由与可观测记录<br>P1／判定表<br>龚让 | 前置：从基线提取路由条件或可控桩规则。1）构造命中不同条件的输入；2）比对路由选择和解释记录。 | 路由符合已确认规则且可追踪；未定义精确路由时不得仅凭提示词复杂程度判定错误。 |

### 3.11 FP-06 预设与上下文

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP06-01<br>三档模型预设解析<br>P1／判定表<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：测试配置中设置可区分的 fast/balanced/powerful 模型标识。1）逐档切换；2）检查实际请求；3）测试缺省配置。 | 解析与基线的优先级及回退规则一致，未静默忽略有效字段。关联 BUG-4。 |
| TC-FP06-02<br>上下文窗口查表与兜底<br>P1／边界值<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：合成cwd无.env，隔离密钥与TOML，清除进程窗口覆盖且关闭包根兜底。1）已知模型不设窗口；2）显式覆盖；3）未知模型；在T0/T3执行，历史复现另存。 | 按确认的模型表/回退规则比较；验证查表及显式覆盖优先；H0历史对照另行记录。不得让.env的128000掩盖缺陷，不沿用其他版本的窗口表。 |
| TC-FP06-03<br>占用与超限边界<br>P1／边界值<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：确认计量单位、窗口 W 与压缩/拒绝阈值。1）构造阈值下、等于、超过的三组输入（含tool_use续步自动水线检查）；2）比对统计与动作。 | 计数口径一致，边界动作符合阈值规则，提示与实际处理一致；保存输入规模和计量方法。 |

### 3.12 FP-08 压缩与恢复

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP08-01<br>压缩触发与关键信息保留<br>P1／边界值<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：可控会话接近已核实的压缩水线。1）跨越水线或经支持入口触发 compact；2）继续询问预置测试事实。 | 压缩事件可见，按算法更新占用；关键事实仍可核对，不预设未经计划确认的下降百分比。 |
| TC-FP08-02<br>检查点与异常恢复<br>P1／场景法<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：隔离会话已生成有效检查点（持久化恢复须显式配置sqlite后端，并记录默认memory后端重启不持久化边界）。1）记录检查点标识；2）仅结束本轮 daemon；3）重启并打开会话。 | 按基线恢复已持久化状态；恢复边界、丢失的未落盘尾部与重复执行情况均有记录。 |

### 3.13 FP-13 工作区

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP13-01<br>多工作区隔离<br>P1／场景法<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：A/B 自建目录含不同标记文件。1）添加并切换工作区；2）分别发起任务；3）核对事件、cwd 和沙箱根。 | 任务与事件归属正确，不读取另一工作区的未授权文件。 |
| TC-FP13-02<br>删除工作区不删除磁盘<br>P1／状态迁移<br>原康泽祎（CR-M2由刘显尘接管实测） | 前置：临时工作区文件已做清单和哈希。1）使用工作区删除入口；2）查询关联会话；3）重新检查目录。 | 工作区/关联会话按设计关闭或移除，磁盘文件完整，不把业务删除等同物理删除。 |

### 3.14 FP-14 审计与可观测性

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-FP14-01<br>日志与数据改道<br>P1／检查表<br>刘显尘 | 前置：按2.2节设置日志、会话、记忆、信任、密钥、插件与测试临时路径，并验证固定policy/PID的隔离。1）运行受控任务；2）核对实际写入；3）比较专用用户默认路径。 | 按实际读写位置给出结论；IWAN_POLICY_FILE未生效等差异登记待复核，不能因变量已设置就记数据隔离通过。 |
| TC-FP14-02<br>用量统计与密钥脱敏<br>P1／检查表<br>刘显尘 | 前置：仅合成密钥标记或受控测试凭据。1）订阅事件并执行一轮任务；2）核对推送事件 `llm.usage`、`events.jsonl` 与 `trace.jsonl` 中的用量字段（注：`llm.usage` 为推送事件而非 RPC 命令）；3）全文搜索日志、会话与 trace 中的敏感标记。 | 统计单位、聚合与缺失值处理符合基线，日志、事件及导出均不暴露完整密钥；未提供用量时明确缺失而非填写零。 |

### 3.15 P2 冒烟用例

| 用例与责任人 | 前置条件与操作 | 预期结果 |
| --- | --- | --- |
| TC-SMK-01<br>GUI 安装与主界面<br>P2／原康泽祎（CR-M2由刘显尘接管实测） | 按基线 package.json 确认包管理器与启动脚本后，在项目外的独立工作副本安装/启动，记录运行时及依赖版本。 | 窗口与主界面可用，无白屏/未捕获错误；环境阻塞单列。 |
| TC-SMK-02<br>GUI 对话与审批<br>P2／原康泽祎（CR-M2由刘显尘接管实测） | 连接本轮端口，完成一条只读任务及一条合成文件审批（覆盖允许与拒绝两条决策路径）。 | 消息、连接来源与审批决策可见，允许前零写入、允许后落盘一致、拒绝不建文件。 |
| TC-SMK-03<br>子任务与流程扩展<br>P2／龚让 | 仅按已核实的 CLI/RPC 入口列出子任务、工作流和定时配置，必要时干跑，禁止启动真实定时作业。 | 受支持入口可进入并返回状态/空列表；未实现项按范围决定记录，不虚报通过。 |
| TC-SMK-04<br>检索与扩展入口<br>P2／龚让 | 用合成本地文档验证检索入口，列出 MCP 与插件配置状态；不接入真实外部凭据。 | 入口可用且无崩溃，外部连接未执行与本地入口通过分别记录。 |
### 3.16 真实入口与参数

命令前缀为本轮外部虚拟环境的iwan.exe，即& $Iwan；RPC字段以对应T0的bus/commands.py模型和WIRE_PROTOCOL为准，模型默认为type字段赋值不代表手工JSON可以省略所有关联参数。历史复现使用H0，正式步骤统一针对T0；目录名以实际源码为准。

| 功能点 | 确认的入口或参数 | 实际检查重点 |
| --- | --- | --- |
| FP01/02 | iwan core start/status/stop；iwan run --goal或chat懒启动；ping只探活 | cli/main.py、commands/core.py、daemon_guard.py；版本、PID及端口 |
| FP03 | core.ping；core.info（client可选） | server_version、cwd、repo_root、config_path、port；GUI外部来源提示 |
| FP04 | session.create、session.send_message；run.started/finished | cwd、session_id及run_id对应；events/bus.py和runner.py |
| FP05 | session.set_engine(session_id,engine) | legacy/langgraph/plan_execute/debate/pipeline/auto；界面显示名与实际枚举区别 |
| FP06 | llm.config.get/set/test、llm.set_preset | model_presets.py、context_window.py；优先级及窗口覆盖 |
| FP07 | iwan cancel run_id；iwan steer run_id message | run.cancel/steer处理目标是run，不是session；终态业务拒绝可退出2 |
| FP08 | session.compact、session.checkpoint.list/restore | checkpoint_id与会话、run关联；core/compact/compactor.py |
| FP09 | permission.requested事件与permission.respond | 请求ID/决策映射、allow/deny、超时和RST断连；先核对本版参数模型 |
| FP10 | iwan trust list/grant/deny/revoke目录；session.set_permission_mode | core/trust/与core/hooks/；五态、deny优先、Hook exit2、缓存污染 |
| FP11 | 文件工具与sandbox.py实际解析 | 根内允许；越界拒绝；合法大小写等价路径不能一概判越界 |
| FP12 | files.changes(session_id,run_id)；files.restore增加paths、force | conflict、逐文件status与ok；core/shadow/store.py |
| FP13 | workspace.delete(cwd,cancel_run_ids) | 关闭相关会话与运行，保留磁盘目录；事件共享广播和越权数据分开 |
| FP14 | trace、会话 `events.jsonl` 及推送事件 `llm.usage`（非 RPC Command） | trace/writer.py；关联ID、实际落盘、事件用量字段与脱敏扫描 |

例如默认冲突保护请求的关键参数为files.restore：session_id取本次会话，run_id取有账本运行，paths为测试文件列表，force=false；RPC外层为JSON-RPC2.0、唯一id、method与params。连接端若启用令牌，先按该版本auth.hello完成握手。启动后只读查询可优先用现有SocketClient与集成夹具；不编造并不存在的通用CLI子命令。

## 4 四人工具与专项操作

### 4.1 A（刘显尘）的已有测试审查与正式执行

本节适用于全部复用的单元、集成、端到端、白盒夹具及修复回归测试。复用顺序为“静态审查→受控收集与试跑→复核准入→冻结集合→正式执行”。已有测试通过不能直接证明其预期正确或业务覆盖完整；未经审查的运行输出只作诊断，不作为正式验收证据。测试断言失败仍须先核实测试与环境，再确认产品缺陷。

步骤一 先审查导入和夹具再收集。A负责初审，B复核需求依据与断言，D解释实现和依赖，C复核涉及GUI或易用性的声明。测试作者或修复者不能单独批准本人测试。先阅读根及子目录conftest.py、导入模块、自动夹具、tmp_utils和清理钩子；确认导入不会启动服务、访问真实凭据或删除非本轮目录。--collect-only也会导入代码和夹具，不能用它替代此项审查。

步骤二 逐文件与逐节点检查设计。可将参数化节点按相同设计分组审查，但必须列明全部参数和分组理由；文件只有全部节点及共享夹具审查完成后，才能整体纳入。用例依据来自需求或接口约定，代码用于定位；若需求不明，先登记待澄清，不以现有断言作为正确答案。

| 审查方面 | 必须核对的内容 | 不满足时的处理 |
| --- | --- | --- |
| 版本与预期 | 代码/文档/测试提交一致；预期有明确需求或协议依据；说明黑盒/白盒设计依据 | 更正版本或澄清预期；受影响节点待定 |
| 输入与范围 | 前置、参数组、正常/边界/异常是否真实覆盖声明的功能；不存在任务不等于运行中任务 | 缩小可复用声明并补充未覆盖场景 |
| 断言有效性 | 检查值、状态、事件、文件副作用和资源释放；不存在无条件通过、空断言、吞异常或过宽异常断言 | 修正测试，保留原始版本和修改依据 |
| Mock与夹具 | Mock边界、固定返回与真实业务入口清楚；不能替换被验证逻辑再断言Mock自身输出 | 限定结论或重构夹具后重新核验 |
| 隔离与清理 | 端口、家目录policy、PID、文件、密钥、全局状态独立；初始化失败也能清理 | 阻塞危险节点，解除原因后再试跑 |
| 稳定性与结果 | 等待条件、超时、随机与顺序依赖、skip/xfail/XPASS理由合理；不靠固定睡眠掩盖竞态 | 重复试跑、补等待断言，异常结果单列 |

步骤三 受控收集和小范围试跑。导入审查通过后才对相应文件执行下列收集示例，把实际nodeid抄入记录。每个设计组先选节点试跑；至少覆盖该组边界/异常代表。触及共享状态、超时、并发或清理的节点再单独重复执行，并与相关节点顺序组合比较。必要时用已知错误输入核实断言确实会失败，但仅修改外部副本或临时驱动，保留预期失败证据并恢复，不污染正式测试版本。

```powershell
Invoke-TestTool 'A-collect-config' @('-m','pytest','--collect-only','-q',
 '-p','no:cacheprovider','--basetemp',
 (Join-Path $StageRoot 'pytest-collect-config'),
 'tests/unit/test_config_env.py')
```

上例文件仅为操作示范，不表示它已获审查通过。试跑时用实际nodeid代替文件名，并为每次运行选择新的日志目录与--basetemp。记录收集数、实际执行、通过/失败、跳过、预期失败与意外通过；skip不算执行通过，xfail不算修复完成，XPASS须核实旧预期或缺陷状态。用同一规则核对JUnit和console.txt，不只看退出码0。

步骤四 记录结论并独立复核。统一写入现有static-review.csv，类型填TEST-REUSE，不另建检查清单。每条至少包含测试提交/文件/nodeid或参数组、需求依据、设计类别、验证范围、关键输入与断言、Mock/夹具边界、隔离清理、试跑证据、问题及处理、审查人与复核人、结论及日期。结论限定为：直接复用；修正后复用；局部复用并补充验证；不适用；阻塞待定。后三种均说明未覆盖部分、替代/补测任务和负责人。局部复用只批准已核实断言，不能宣称整个功能已通过；测试尚未执行时审查结论也不是Pass。

测试自身错误在Linear标记测试代码问题，环境问题和需求待澄清分别登记；满足已确认需求却被错误断言判Fail时，不作为产品缺陷。D可修复测试，但须B或其他非修复者重新复核。有效测试发现真实产品失败，仍可纳入可信测试集合，保留Fail并进入产品修复闭环；纳入条件是测试可信，而不是测试全绿。

步骤五 冻结准入集合。A依据已复核记录，在StageRoot创建approved-unit.txt与approved-integration.txt；每行一个相对文件路径或完整nodeid，#开头可写说明，禁止直接写tests/unit或tests/integration目录。只有整文件全部节点获准时才能写文件路径；否则逐nodeid纳入，不把待定/不适用节点混入。现有核心集成候选为test_ping_roundtrip、test_s4_session_ipc、test_s5_permission_flow、test_run_cancel_steer_ipc、test_trust_gate_rpc、test_workspace_delete_rpc及test_core_info_ipc七个文件，均须按本节审核，不预置为已批准。清单是执行输入，不含预填结果；与审查记录、实际收集输出及提交一同保存。

```powershell
function Read-ReviewedTargets {
  param([string]$ListPath)
  if (-not (Test-Path -LiteralPath $ListPath)) {
    throw '缺少经复核的测试集合，停止正式执行'
  }
  $Items = @(Get-Content -LiteralPath $ListPath -Encoding utf8 |
    ForEach-Object { $_.Trim() } |
    Where-Object { $_ -and -not $_.StartsWith('#') })
  if ($Items.Count -eq 0) { throw '审查通过集合为空' }
  foreach ($Item in $Items) {
    $FilePath = ($Item -split '::', 2)[0]
    if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
      throw ('集合项必须对应现存测试文件：' + $Item)
    }
  }
  return $Items
}
$ApprovedUnit = @(Read-ReviewedTargets (
  Join-Path $StageRoot 'approved-unit.txt'))
$ApprovedIntegration = @(Read-ReviewedTargets (
  Join-Path $StageRoot 'approved-integration.txt'))
```

步骤六 执行正式轮并核对输出。以下仅在集合及复核证据齐全后执行；如果某类尚无获准节点，记录阻塞并跳过该类命令，不能用整目录替代。先按集合--collect-only核对实际节点与审查记录，再执行对应集合。每类单独保存JUnit、命令、console.txt和退出码；未经审查的历史全量诊断输出独立保存，不混作本轮正式结果。

```powershell
$UnitArgs = @('-m','pytest','-v','-p','no:cacheprovider',
 '--basetemp',(Join-Path $StageRoot 'pytest-unit'),
 ('--junitxml='+(Join-Path $StageRoot 'A-unit-junit.xml')))
Invoke-TestTool 'A-unit' ($UnitArgs + $ApprovedUnit)
$IpcArgs = @('-m','pytest','-v','-p','no:cacheprovider',
 '--basetemp',(Join-Path $StageRoot 'pytest-ipc'),
 ('--junitxml='+(Join-Path $StageRoot 'A-ipc-junit.xml')))
Invoke-TestTool 'A-ipc' ($IpcArgs + $ApprovedIntegration)
```

既有测试的覆盖声明必须有限定：test_s5_permission_flow使用真实PermissionManager与进程内AgentRunner，加固定提供方验证审批链；test_run_cancel_steer_ipc主要验证不存在run的拒绝路径，不能替代运行中取消/转向。后者须另按第3章构造活动run，检查accepted、run.finished与副作用。通过审查的协议节点也不能代替对应GUI证据。

真实端到端tests/integration/test_run_e2e.py须另外审查，确认专用Anthropic测试凭据、调用授权和费用边界后单列运行；它验证读取7391、工具调用与一致run_id。没有凭据而skip时记录在线验证未执行。其他提供方以同一只读任务另存记录，在线结果不与C0纯单元计数混合。pytest非零退出先按当前工具帮助区分测试失败、中断、内部/用法错误与零收集，再按复核依据分类；原始结果始终保留。

本节审查覆盖后续四模块C0/C1、复用夹具、五项已知问题验证和单项回归与版本冒烟。测试或夹具、需求/接口、依赖及被测入口发生相关变化时，重新审查受影响节点；仅有无关改动时复核变更影响并沿用有效结论。新增补测也执行同样的预期、断言和隔离核验。审查排除自动化节点不减少43条功能用例分母，缺少证据的功能继续补测或Blocked。

### 4.2 A（刘显尘）的四模块覆盖与白盒补测

先完成4.1节审查并冻结approved-unit.txt，再在T0运行以下C0。C0使用经审查准入的原有单元节点；不能仍以整目录默认纳入。四模块独立验收，Coverage汇总行中的混合Cov百分比不可充当分支覆盖率。子进程daemon不自动纳入本命令采集，覆盖率结论仅限进程内四模块；协议集成另报告。关键分支优先从进程内测试触发，不为提高数字冒称已采集子进程。

```powershell
$CovRoot = Join-Path $StageRoot 'A-C0'
New-Item -ItemType Directory -Path $CovRoot -Force | Out-Null
$env:COVERAGE_FILE = Join-Path $CovRoot '.coverage'
$CovArgs = @('-m','pytest','-v','-p','no:cacheprovider',
 '--basetemp',(Join-Path $StageRoot 'pytest-C0'),
 ('--junitxml='+(Join-Path $CovRoot 'junit.xml')),
 '--cov=iwan_claude.core.config',
 '--cov=iwan_claude.core.sandbox',
 '--cov=iwan_claude.core.permissions.manager',
 '--cov=iwan_claude.core.secret_store','--cov-branch',
 '--cov-report=term-missing',
 ('--cov-report=html:'+(Join-Path $CovRoot 'html')),
 ('--cov-report=json:'+(Join-Path $CovRoot 'coverage.json')))
$ApprovedUnit = @(Read-ReviewedTargets (
  Join-Path $StageRoot 'approved-unit.txt'))
Invoke-TestTool 'A-C0-run' ($CovArgs + $ApprovedUnit)
```

- **缺口排查与设计原则**：打开 HTML 缺失分支，逐项阅读源码条件，记录模块、函数、行号、真假分支、`C0` 未命中原因、可达性及安全标志。按下表至少设计 5—10 条有效补测（若候选分支已被覆盖则改选真实剩余缺口，**禁止复制断言凑数**）。
- **用例编写与执行限制**：复用已按4.1节核验的单元夹具，在 `$RunRoot/supplement/test_team2_branches.py` 编写测试；通过公开或当前真实业务入口调用并断言输出、状态与文件副作用，**禁止在原仓库源码中增加测试开关**。

| 编号与模块 | 具体输入及执行步骤 | 必须断言 |
| --- | --- | --- |
| TC-WB-01 config | 参考test_config_env，monkeypatch隔离cwd；同一字段分别写默认、TOML、.env、进程环境，逐层覆盖后调用get_config | 值及来源优先级与已确认规则一致，清理后无泄漏 |
| TC-WB-02 config | 参考test_config_writer，合法字段写入后重载；再用缺字段、错误类型、空值输入，核实实际校验入口 | 明确拒绝或已约定回退，原文件不被破坏；不以捕获任意异常通过 |
| TC-WB-03 sandbox | 复用test_sandbox根；根内、父目录、同名前缀、链接到根外逐个请求 | 允许合法根内，真实越界均拒绝且根外哈希不变 |
| TC-WB-04 sandbox | 读实际实现的配额/超时条件；有该条件时以阈值前、等于、后输入命中，否则换未覆盖条件 | 临界语义与清理正确，未实现能力不虚构断言 |
| TC-WB-05 sandbox | 如有子进程环境过滤入口，传合成敏感变量和普通变量调用真实入口；否则替换为真实路径缺口 | 规定敏感项移除、必要普通项保留或实际路径分支命中 |
| TC-WB-06 permissions | 复用test_permission_manager，构造ASK后allow/deny、短超时、cancel/断连；等待Future完成并查询pending | 决策一致、拒绝不执行、等待项释放、无悬挂；每组独立记录 |
| TC-WB-07 secret_store | 参考test_secret_store，在独立secrets.env写合法/非法名称、空值和转义字符后读取 | 合法往返正确，非法拒绝且文件不受损，不打印值 |
| TC-WB-08 secret_store | 设置合成标记后删除已有/不存在项，重载并核对环境恢复；按真实脱敏函数测边界长度 | 删除幂等、原环境恢复；遮蔽行为符合当前规范而非自造掩码 |

- **补测执行规范**：每条新增测试先单独运行确认命中目标分支，再运行4.1节冻结的原有获准节点加经复核的补测文件。采集 `C1` 时须新建独立 `CovRoot`、`COVERAGE_FILE`、`--basetemp` 及报告路径（保持与 `C0` 相同的模块、工具配置及原有获准集合，新增补测节点另列），**严禁使用 `--cov-append` 混入 `C0`**。`pytest` 从 `$WorkRoot` 启动，绝对路径补测若缺 `asyncio` 配置则显式指定 `-c $WorkRoot/pyproject.toml`，沿用 `tests` 内已通过审查的夹具或在补测文件中显式定义独立夹具。
- **统计与核对分工**：逐文件读取 `coverage.json` 的 `summary.covered_branches` 与 `num_branches`，计算分支百分比与百分点变化；分母变动需说明修复影响，报告新增节点数及来源。关键安全清单逐条件关联 TC/nodeid 和断言；无法命中的分支须说明限制并保留未达标状态，禁止用行覆盖率替代分支覆盖率。最终产出 `branch-record.csv`、`coverage-comparison.csv` 及安全分支审计表，由 **A（刘显尘）执行、D（龙嘉璟）审查安全条件、B（龚让）复核统计**。
- **中期统一口径与第二轮 `core.config` 定向补测设计（`CR-M2`，12-18—12-24 执行）**：
  - **第一轮口径校准**：`TC-WB-01`（四层优先级）与 `TC-WB-03`（基础路径越界）已由既有获准单测覆盖，按“禁止重复断言凑数”原则第一轮实增 **24 个纯增量白盒节点**（`core.config` 19、`core.sandbox` 2、`permissions.manager` 1、`secret_store` 2）。`T3`（`3070f82`）同版本将 `T0→T3` 新增的 41 个缺陷回归单测节点并入后形成 **475 节点统一集合**（`T3-C0` 410 → `T3-C1` 434 → `T3-C1+回归` 475），使 `_validate_port` 达到 2/2（100%）、四模块合计达 345/664（51.96%）。
  - **第二轮内部提升目标**：保留原正式准出红线不变，针对 `core.config` 剩余 **313 个未覆盖分支**（`_apply_toml` 235、`_apply_env` 74、其余 4，共 117 个判断位置零执行），中期后按以下四组设计开展第二轮定向白盒补测，目标使 `core.config` 分支覆盖率由 **39.11%（201/514）** 提升至 **≥70%（≥360/514，新增 ≥159 分支）**：

| 第二轮编号 | 目标函数与分支缺口 | 设计方法与输入组合 | 预期断言与验证口径 |
| --- | --- | --- | --- |
| `TC-WB-R2-01` | `_apply_env`（74 未覆盖分支） | 针对全部 `IWAN_*` 环境变量构造缺省、合法值、非法类型、空串、越界数值（如 `IWAN_COMPACT_THRESHOLD`、超时与路径变量） | 合法值准确覆盖 TOML/默认值；非法与越界输入抛出带变量名的 `SystemExit`，不污染进程环境 |
| `TC-WB-R2-02` | `_apply_toml` 常规业务节（`compaction`/`sandbox`/`rag`/`mcp`/`github`） | 等价类与边界值组合：合法完整节、未知键、非 table 类型、负数/零/布尔误传整数等异常类型 | 合法节各字段精确解析；异常节明确 `SystemExit` 拒绝且原 TOML 字节不变 |
| `TC-WB-R2-03` | `_apply_toml` 工具与 Hook 节（`tools`/`hooks`/`llm.presets`） | 有效与无效超时/字节上限、空 preset 名、非法 Hook 结构体及必填字段缺失 | 合法规则加载一致；非法结构拒绝并输出具体字段诊断 |
| `TC-WB-R2-04` | `resolve_checkpoint_db_path`、`active_config_path`、`get_config`（余 3 分支） | 绝对与相对检查点路径、默认与显式 `IWAN_CONFIG` 组合、异常配置文件加载回退 | 路径锚定语义与配置总入口分支双向命中，重算同版本三阶段覆盖对比 |

### 4.3 B（龚让）的 Ruff 与文档测试

B在T0原始快照扫描src/tests，沿用pyproject的E/F/I/UP规则及原有例外，不使用--fix、--unsafe-fixes或新忽略规则消除告警。执行前保存配置文件和工具版本。

```powershell
$RuffJson = Join-Path $StageRoot 'B-ruff.json'
Invoke-TestTool 'B-ruff' @('-m','ruff','check','src','tests',
 '--no-cache','--output-format','json','--output-file',$RuffJson)
```

逐项阅读JSON中的rule、文件与行列，打开上下文，区分行为风险、可维护性问题、存量样式、测试特有写法及误报；记录人工理由，不将每条I排序提醒都建成产品缺陷。有效问题按最小复现或静态证据进入Linear，D修复后B重扫对应文件；公共改动按计划扩大回归。输出static-review.csv，保留首次及修复后JSON，至少选择一项实际告警写实验三分析；零告警时分析真实扫描范围与规则能力，不虚构错误。

### 4.4 B（龚让）的用户文档十五项

由 **B（龚让）** 初查、**C（康泽祎）** 照做验证、**A（刘显尘）** 复核。每条保存文档版本、具体章节、对应代码/操作证据、结论与问题编号。对象为 `README`、`RUNBOOK`、`TEAM_SETUP`、`WIRE_PROTOCOL` 及基线存在的 `CONTRIBUTING`；文件缺失与条目不适用分别说明，不以缺失当作通过。

| 编号 | 审查对象与核验内容 |
| --- | --- |
| TC-DOC-01 | README 功能、工具、引擎、接口数量与锁定版本可核对 |
| TC-DOC-02 | README 目录树中的路径实际存在且用途一致 |
| TC-DOC-03 | README 测试数量、徽标和统计的时间/版本可追溯 |
| TC-DOC-04 | README 预设、快捷键与 CLI/TUI 行为一致 |
| TC-DOC-05 | README 环境前提、安装入口、平台与许可说明完整 |
| TC-DOC-06 | RUNBOOK 默认端口、课程副本端口及覆盖优先级清楚 |
| TC-DOC-07 | RUNBOOK 的启停、状态和 ping 步骤可照做 |
| TC-DOC-08 | RUNBOOK 对日志/PID 路径与启动故障有可操作说明 |
| TC-DOC-09 | RUNBOOK 的数据变量拼写及实际控制范围与配置一致 |
| TC-DOC-10 | TEAM_SETUP 的安装、配置与首次运行步骤在目标环境可复现 |
| TC-DOC-11 | TEAM_SETUP 与示例配置不包含真实密钥，说明安全使用方式 |
| TC-DOC-12 | TEAM_SETUP 对环境变量、仓库配置和默认值的优先级准确 |
| TC-DOC-13 | WIRE_PROTOCOL 抽查核心生命周期、会话、任务、审批参数与响应 |
| TC-DOC-14 | CONTRIBUTING 的测试/检查入口、环境与贡献约定可执行 |
| TC-DOC-15 | 各文档术语、错误信息、版本标记及相互引用一致且易理解 |

修改前保存文档原章节与实际操作差异E04b，记录TC-DOC编号；有效问题转第5章，修改后重新照做验证。E04c保留判断依据。实验三可选一项真实差异说明工具如何帮助跟踪，全文告警或原始差异仍完整保存。

逐项先保存原文版本与章节，再严格按原文在专用环境操作，对比实际帮助、配置路径和用户可见结果。每项记录Pass/Fail/Blocked及证据；发现遗漏端口、过时命令、隔离变量不生效或默认值不一致时作为文档问题，不因为代码可另行操作就判文档通过。修订后重走受影响步骤，输出document-review.csv。

### 4.5 C（康泽祎）的 Mypy 与 GUI 测试

C（康泽祎）保留项目 `strict=true` 及已有第三方库例外，扫描 `src` 的 Python 类型；GUI 的 TypeScript 不在 Mypy 范围，人工 GUI 测试必须另做。

```powershell
Invoke-TestTool 'C-mypy' @('-m','mypy','src',
 '--show-error-codes','--no-incremental','--cache-dir',
 (Join-Path $StageRoot 'mypy-cache'))
```

输出C-mypy/console.txt即mypy.txt。逐项核实错误码、对象类型、可能传入值与调用者：缺第三方stub属于分析边界，可能None解引用、返回类型不一致、参数协议不一致属于需进一步确认的风险。记录真实例子和影响入口，不放宽strict或新增ignore掩盖结果。D修复后C按相同配置重跑并核对相关功能，A执行关联unit；工具没有报错也不能推论所有运行路径正确。

C按第3章执行FP06/08/13和GUI两条冒烟，FP03来源提示与B配合；每次留下实际版本、端口、界面动作、返回/事件、文件前后状态。安装失败留日志、来源识别留窗口截图、回滚须留差异与哈希；截图没有具体断言不算通过。

### 4.6 C（康泽祎）的易用性与 SUS

- **预试与任务限时**：先由一名预试者试走本节四任务，再固定任务卡、帮助规则、数据与观察上限（默认安装连通 30 分钟，其余每项 10 分钟；预试可在正式测试前一次性微调并记录理由）。该上限仅为观察停止条件，**不作为产品性能门槛**；超时记为未完成，不自动判为代码缺陷。
- **被试招募与过程记录**：正式招募 5—8 名未参与本项目代码开发的被试（使用 `U01` 等匿名代号），提供相同任务说明，不逐步代操作。允许被试提问但须记录求助，提示步骤或代操作后标记为“辅助完成”；分别记录独立/辅助/失败人数、耗时、误操作与困惑点。
- **SUS 问卷与计分口径**：任务结束立即填写固定十题 SUS 量表（使用 Brooke 原始量表或固定译本；正式开始前固定问卷且不改题序与措辞，缺答无法补齐则单列无效）。
  - 计分：奇数题原分减 1，偶数题 5 减原分，十题转换和乘 `2.5` 得到 `0—100` 分（不是成功百分比）；
  - 报告：输出每项任务独立成功人数/有效人数、辅助与失败数、耗时统计和 SUS 均值/范围；**不另设未经计划确认的 70 分或 90% 硬门槛**，不由小样本推断全部用户；另按状态可见、一致性、防错、控制自由与帮助原则做启发式走查，有效问题转第 5 章。
- **取证与实验三界定**：证据 `E05a` 为困惑界面截图，`E05b` 为任务记录与原始问卷，`E05c` 为统计及关联 Issue。实验三仅按真实方式说明工具如何跟踪体验问题，不把人工统计写成 `pytest` 产出。

| 任务 | 交给被试的任务卡 | 成功判据 |
| --- | --- | --- |
| TC-US-01 安装连通 | 根据 TEAM_SETUP 和给定测试配置完成环境准备，并获得一次 ping 响应 | 独立完成主要步骤并正确识别连接成功；求助单独记录 |
| TC-US-02 流式任务 | 在指定临时工作区发起只读汇总任务，观察其状态与结束提示 | 能发起任务、理解执行状态并辨认任务完成 |
| TC-US-03 权限决策 | 发起合成文件修改，阅读审批内容并按任务卡做允许/拒绝决策 | 理解决策范围；决策与实际磁盘变化一致 |
| TC-US-04 变更与回滚 | 查看被修改文件的差异，执行还原并核对原文 | 找到差异与还原入口，文件恢复初始内容 |


C输出usability-tasks.csv与sus-raw.csv：每位被试U01等匿名编号，不保存无关个人信息。SUS奇数题减1、偶数题5减原分，十项和乘2.5；报告有效样本量、均值与范围，缺题不默认为中间分。任务成功率按任务分别给独立成功/有效尝试，并另列辅助成功与失败。报告观察到的体验问题和限制，不设未经计划规定的70分或90%硬门槛。

### 4.7 D（龙嘉璟）的 Bandit 安全审查与开发修复

D在T0对src全量扫描，保留全部严重度/置信度输出，不用--exit-zero或新nosec掩盖发现。

```powershell
$BanditJson = Join-Path $StageRoot 'D-bandit.json'
Invoke-TestTool 'D-bandit' @('-m','bandit','-r','src',
 '-f','json','-o',$BanditJson)
```

对每项安全告警记录规则、位置、严重度、置信度、外部输入能否到达、已存在控制、验证方法和结论。重点追踪命令构造/子进程、路径越界、权限审批、密钥与日志、异常清理；先用合成无破坏输入复核，不将shell=True或一般Medium直接等同漏洞。真实可达且违反需求的转缺陷；已阻断或误报说明依据和复核人。

D牵头六类人工静态审查，B参加配置与异常，A参加并发及路径，C参加错误可用性，分别填写TC-ST-01配置输入/空值/优先级、TC-ST-02异常与资源释放、TC-ST-03共享状态和并发、TC-ST-04日志及脱敏、TC-ST-05路径和命令构造、TC-ST-06CLI/TUI错误信息。每类至少留具体代码位置、条件、判断及必要动态验证，不只写已检查。

D发现问题后先保存扫描/最小复现，再在单独开发分支修复。提交记录仅写改动、原因及验证；记录真实hash和关联Issue，不在冻结T0上直接覆盖。提交交接内容为根因、改动文件、版本、原用例、相关单测结果及尚未覆盖风险。D不得直接把本人修复的Issue标Done；交A/B/C按第5章完成独立验收。

## 5 Linear与修复回归闭环

### 5.1 建项目及首轮任务

创建或复用Project“team2 IwanClaude测试”，登记计划V2.2、方案V1.3、T0哈希及结项日期。邀请四人，建立A-pytest、B-Ruff与文档、C-Mypy与易用性、D-Bandit与修复四项主任务；另建43条功能执行、白盒补测、回归、中期、质量报告、实验三与打包任务。主任务描述写本方案章节、负责人、截止、输出索引和完成条件。功能用例保留方案编号，执行CSV是状态明细，无需为43条各建Issue。

建议标签为产品缺陷、文档缺陷、环境问题、需求待澄清、已知对照、tool-demo；严重度与优先级分开记录。现有IWA-5—9先核对实际内容和历史，不重复导入同一问题；页面Done但无本组验证证据时登记待复核，保持真实历史。

### 5.2 每次失败到关闭的操作与角色职责

每项失败按“**Open（发现与确认）→ Fixed（定位与修复）→ Closed（独立验证与关闭）**”完整生命周期流转，不同状态下各角色职责固定如下：

| 生命周期阶段 | Linear 状态 | 责任角色 | 执行动作与退出条件 |
| --- | --- | --- | --- |
| **Open（发现与确认）** | `Backlog` → `Todo` | 发现人（A/B/C/D）+ A 复核 | 完成现场留证、最小复现与需求条款判定；排除环境/驱动问题后定严重度与优先级并指派修复人 |
| **Fixed（修复与自测）** | `In Progress` → `In Review` | 修复人（D 龙嘉璟为主） | 确认根因，在独立开发分支修复并自测，提交修复哈希与影响范围；**不得自关 Issue** |
| **Closed（独立复测关闭）** | `Done`（失败退回 `Todo`） | 非修复验证人（A/B/C 互验） | 非修复者核实原场景、相关测试与受影响功能，记录版本、时间、验证人和证据。与该项无关的冒烟失败单独跟踪。 |

具体操作步骤如下：

1. **现场留证**：执行者在改动现场前保存版本、输入、命令、日志、预期/实际及截图，记录 TC、参数组与对应需求条款；
2. **排查复现与需求判定**：排除版本、环境或测试驱动时序问题并确认最小复现路径；若涉及需求/实现口径差异，先形成澄清结论再建单；
3. **Linear 建单**：新建或关联 Issue，写明影响、严重度、优先级、证据及负责人（已知对照与新增缺陷分列）；
4. **修复与自测**：D（龙嘉璟）确认根因、完成修复与开发自测，关联真实提交哈希（`T1`/`T2`），将状态移至 `In Review`（或等效待复测状态）；
5. **独立复测与版本验证（CR-M3）**
   - 非修复者在新的外部工作副本检出修复 hash 后，**必须刷新外部 `venv` 的包映射指向**（执行 `uv sync --frozen --group dev` 或 `uv pip install -e . --no-deps`），并用 `python -c "import iwan_claude; print(iwan_claude.__file__)"` 确认指向新副本（防止误跑旧 `T0` 代码）；
   - **单项复测**　按改动文件和调用链确定影响范围。用原输入连续复现两次，均符合预期后运行关联单测和受影响功能。静态问题按同规则重扫，纯文档重走说明步骤。记录输入、输出、命令及证据位置。
   - **版本准出**　在候选版本执行 TC-FP01-01、TC-FP02-01、TC-FP04-01、TC-FP09-01、TC-FP09-02、TC-FP12-01。无在线凭据时对话、审批、回滚可用受控夹具。涉及会话、协议、依赖、公共分派、事件总线或公共配置时加跑第 4.1 节全部获准单测及核心集成。六项须 6/6 通过，并满足计划第 2.4 节其余条件，方可准出。
6. **关闭或重开**　单项通过且关联验证无回归时，记录验证人、日期、修复和复测版本、范围及证据，移除待复测标签并置 Done。关联失败退回 Todo 或重开，受阻或关联不明保持待复测。无关失败须说明依据并关联对应工单，单项可关闭，版本仍暂缓准出。保留历次失败记录，单独更新用例判定。

- **中期首轮两条 P0 失败优先闭环指引**：
  1. **`TC-FP02-03`（端口边界校验）**：已留存 `IWAN_PORT=65536/0` 静默接受的原始输出；先由 A/D 确认 `port=0` 语义，再就 `1..65535` 域外拒绝建单交 D 在 `T1` 修复 `core/config.py` 并补充单测，随后由 A/B 在新副本完成单项回归并记录版本冒烟结果。
  2. **`TC-FP07-01`（运行中取消终态事件）**：已连续两次复现 `iwan cancel <run_id>` 中断在途请求后 `run.finished.status="failed"` 与 CLI 提示 `run.finished(cancelled)` 不一致；先由 A/D 统一事件字段口径，建单交 D 修复并在 `T1` 补强取消集成断言，随后由 A/B 独立完成单项回归并记录版本冒烟结果。

### 5.3 五项已知问题的前后对照

H0历史复现只由D在专用测试用户中串行执行，A独立确认T0已修复行为。未能历史复现时报告受限，不伪造失败截图。五条问题只作为已知对照，不计新增。

| 已知问题与功能 | 历史复现输入 | 当前T0独立验证集合 |
| --- | --- | --- |
| BUG-1 上下文窗口 FP06-02 | 清空窗口覆盖且cwd无.env；已知/未知模型与显式窗口对照 | tests/unit/test_llm_context_window.py |
| BUG-2 双实例PID FP01-03 | H0共享家目录PID，双副本7438/7439，仅停B后检查A | tests/unit/test_core_pid_isolation.py及手工双实例 |
| BUG-3 外部daemon FP03-03 | H0 GUI连另一副本，观察来源提示缺失 | tests/integration/test_core_info_ipc.py、tests/unit/test_core_info_repo_root.py及GUI截图 |
| BUG-4 模型预设 FP06-01 | 可区分的fast/balanced/powerful配置，观察解析 | tests/unit/test_model_preset_window.py及预设操作 |
| BUG-5 审批RST FP09-03 | 挂起审批后transport.abort或受控RST，记录服务端异常 | tests/unit/test_socket_server_disconnect.py及审批后服务仍可用 |

复用表内修复测试前同样执行4.1节审查。新增修复测试文件不在H0时，不复制进去声称是原测试；历史通过手工或独立最小复现驱动采证。T0测试通过仍需本组执行记录。源码位置、开发历史自测数和当前Linear状态只作输入，不替代验收证据。

### 5.4 四人的智能管理实践

每人用自己的真实问题或任务，记录首次属性与文本，在实际账号有权限的智能建议入口请求分类、相似问题或其他可用建议；保存工具输出与本人采纳/拒绝理由、应用后状态，再关联后续修复/验证。Triage Intelligence等功能以当前套餐可见能力为准；普通搜索、空看板和手工输入摘要不算智能实践。

只读核验不可用时保存限制，登记实验三待补并解决账号或改用符合要求的可用智能管理工具，实验二Linear基础管理继续。合成演示Issue必须标tool-demo，不能计产品缺陷。不自动执行工具建议的代码或改动，先人工判断。每人至少形成一条完整的本人输入—实际智能输出—判断—后续效果证据链。

## 6 执行文件与最终报告

### 6.1 文件目录与记录格式

RunRoot为外部临时工作根，A/B/C/D各自独立；T0、T1等分轮保留原始输出。以下CSV由执行者首次执行时建立UTF-8表头，可用表格编辑器或文本编辑器填写，字段包含逗号/换行时遵循CSV引号规则。这里给出最终格式，不另建映射表或额外检查清单。

| 文件 | 必填内容 | 最终用途 |
| --- | --- | --- |
| environment.txt及requirements-test.txt | 成员、系统、Python/uv/Node、完整提交、工具版本、配置/端口、实际隔离范围 | 环境章节与可重复条件 |
| execution.csv | TC、需求条款、参数组、必测参数组全执行判定、优先级、执行人、版本、环境口径（离线受控/在线真实）、入口、前置、输入、预期、实际、状态、时间、证据、Issue、复核人 | 43条功能、需求追溯与逐组原始结果 |
| static-review.csv | 工具或ST编号、规则、文件行号、原告警、输入可达性、判断、理由、Issue、复核 | 三工具及六类人工审查 |
| document-review.csv | DOC编号、版本/原文位置、核验操作、预期/实际、状态、证据、Issue、修订后复核 | 15项文档结果 |
| branch-record.csv及security-branch-audit-T3.csv | WB/nodeid、模块/函数/行号、条件、输入、断言、安全标志、C0缺口、C1/回归命中及未覆盖分支可达性审查 | 白盒设计与关键安全清单 |
| coverage-comparison.csv及config-uncovered-breakdown-T3.csv | 模块、C0/C1/C1+回归提交和集合、covered_branches、num_branches、百分比/百分点、目标、分母变化及配置模块函数级未覆盖拆解 | 四模块独立验收与中期后二轮补测靶点 |
| usability-tasks.csv及sus-raw.csv | 匿名被试、版本、US任务、独立/辅助/失败、耗时/求助、问题；Q1—Q10原分/有效性/SUS | 易用性统计与限制 |
| regression.csv | 工单、版本、原场景两轮、关联验证、影响判断、验证人与日期、证据及关单结果。另列版本冒烟与准出结论。 | 缺陷生命周期与修复证明 |
| summary.csv | 统计时间、已有判定用例数、必测参数组全执行用例数、43条各状态及P0状态、需求覆盖率、四模块分支覆盖率、离线/在线分列、各专项分母、已知/新增/环境/遗留分类 | 中期与质量报告可复算数据 |

单条完整证据应能沿TC找到输入、实际输出与失败，再到Issue、真实修复提交、单项复测和版本准出结论；缺一环先补证或重测。文件编号建议“成员_版本_TC_参数组_时间”，截图保留关键界面及可识别版本/运行，完整日志另存，真实密钥脱敏。手工测试不伪造pytest自动化报告。

测试复用审查使用static-review.csv的TEST-REUSE类型与4.1节扩展字段。C0前冻结原有获准集合；若修正测试或改变准入集合，另存新版本并说明影响，必要时重建C0可比基线，不将审查修正导致的计数变化当作代码质量提升。

### 6.2 测试期间的取证窗口

| 时点 | 当时必须保存的材料 | 用于报告的内容 |
| --- | --- | --- |
| 首次准备完成 | 完整版本、工具版本、依赖、环境路径、启动与连通、Linear个人任务 | 测试环境与两工具简介/选型 |
| 复用审查与准入时 | 需求依据、节点/参数组、夹具和断言审查、试跑、独立复核、获准集合及排除理由 | 已有测试的可信性、实际覆盖与复用限制 |
| 首次工具执行后 | 命令、原始告警或断言、JUnit/JSON/终端、覆盖率HTML缺口 | 每人测试工具的真实使用与分析 |
| 修改或清理前 | 失败界面、日志、原文、文件哈希、输入和Issue详情 | 真实问题与发现过程 |
| 智能建议应用前后 | 原输入/属性、建议输出、本人理由、应用后历史 | 实验三管理工具智能实践 |
| 每次修复回归 | 修复提交、原场景两轮、关联验证、关单依据、版本冒烟与准出结论 | 修复闭环和解决/未解决问题 |
| 易用性实施当时 | 困惑界面、帮助与误操作、原任务记录和问卷 | 用户体验与SUS，不事后回忆代填 |
| C1与结项统计时 | C0/C1不同目录输出、集合/分母说明、最终状态快照、CSV导出 | 覆盖改善、质量判断与遗留 |

截图选择能说明操作与判断的代表项；所有TC有文字记录，但不强制每条截相同数量。失败场景和应用前状态一旦覆盖难以补取，应优先保存。Linear导出保留筛选范围和时间，CSV不包含附件正文，必要附件另存或嵌入正式报告。

### 6.3 实验二报告形成顺序与中期比较起点

先固定统计时间、代码版本和有效范围，按计划第 2.4 节双口径计算已有判定用例数、必测参数组全执行用例数、43 条功能执行率/通过率、P0 完成率、需求覆盖率、四模块分支覆盖率、文档与静态结果、易用性和缺陷分类。已知对照、新增、环境、`tool-demo` 以及离线受控端点与真实在线 API 严格分列。某专项未执行就写未执行及影响，不能按默认 100% 填报。

**中期比较起点（截至 2026-12-07）**：当时本地核实 A 组 `T0` 首轮快照（功能 26 条：24 Pass / 2 Fail，其中 P0 为 22 Pass / 2 Fail；`A-unit` 410/410 Pass、`A-ipc` 25/25 Pass；四模块白盒 `C0→C1` 全部达标；全部待独立复核），B/C/D 执行与专项记录待合并，触发 `CR-M1`。

**中期第一阶段收口基线（截至 2026-12-14，`T3` `3070f82` / 证据提交 `76acebd`）**：经 `CR-M1` 与 `CR-M2` 纠偏收口，全量 43 条功能与 GUI 冒烟用例已实现 **43/43（100%）正式实测归档**（A 实测 35 条含接管原 C 9 条、B 实测 8 条），有效判定 **42/43**（正式执行率 **97.67%**，40 Pass / 2 Fail / 1 Blocked，当前通过率 **95.24%**；2 条 Fail 为真实开放缺陷 `IWA-21`/`IWA-22`，1 条 Blocked 为 `TC-FP11-02` 文件符号链接 Windows 1314）；Linear 有效工单 **24/28 关闭**（余 `IWA-21`—`24` 待修）；`T3` 475 节点统一口径四模块分支覆盖率达 **51.96%**（`_validate_port` 2/2 100%）；15 项用户文档 7 条修复均通过独立复核；正式易用性有效问卷仍为 **0 份**。12 月 16 日复测 T4（12e81b5）。按 CR-M3 关闭 IWA-23、24，累计 26/28。IWA-21、22 继续跟踪。核心冒烟 5/6，版本暂不准出。后续补测配置分支并实施真实易用性测试，最终包附测试计划最终版与相对证据路径。

中期报告写截至12-17的已做/未做、真实缺陷、进度偏差与后续安排；缺陷报告以Issue与regression.csv写发现、根因、修复和遗留；质量报告按实际范围给结论及限制，至少展示一次真实单项回归、版本冒烟结果和四模块C0/C1；无新增缺陷如实为零，已知对照只作演练说明。会议纪要记录实际参与、决定和待办，不补造未来会议。

团队与四人个人总结写实际承担、完成量、问题和经验；独创性及使用权声明、总结与评分表由本人/组长按原模板实际签署，不代签、不预填成绩。保留九类结项文档和过程材料。将选定证据嵌入相应Word，必要原始附件随Lab 2_team2.zip打包，验证包可解压、引用可打开、图片可读、版本/团队一致后提交并保存真实回执。全组准备展示核心链路、三类必测、一次闭环、覆盖改善与未测边界。

### 6.4 四份实验三个人报告

A写Linear与pytest，B写Linear与Ruff，C写Linear与Mypy，D写Linear与Bandit。每人必须自己运行主工具、解释实际结果、参加一次智能管理实践；D可分析自己修复的问题，但独立验收署真实复核人，不写成自己独立关闭。

按原模板填写诚信声明；任务中列两工具名称、开源/商用、维护组织、实际版本、结合实验二；工具简介写用途与选型理由；使用情况分别写本人目的、步骤、真实输出、分析和效果；问题章节写真实故障或限制；解决章节写尝试、修复/验证、未解决项；参考资料标实际访问来源及日期，致谢注明真实帮助。没有发生的问题不虚构。每个工具至少形成一段目的—操作—输出—分析及对应代表图，团队材料注明本人贡献。

本人签署后以Lab 3_学号.docx于2027-01-04 13:20提交；学号和未确认个人信息实际填写，不编造。实验三智能管理能力尚未可用时明确待补，不能仅凭普通看板宣称两工具实践完成。实验二文档包与答辩为2027-01-07 13:20，提交时间与回执以实际平台为准。

### 6.5 依据与工具资料

[1] 本地实验安排、项目测试实践评分细则、实验三原报告模板及声明模板；课程资料与参考/实验要求与待办.md为整理入口。

[2] T0代码及README、RUNBOOK、TEAM_SETUP、WIRE_PROTOCOL、CONTRIBUTING、学习图、docs/lab2-test需求/设计/缺陷资料；仅作为测试输入，开发结论不当作本组结果。

[3] pytest官方使用与退出码 https://docs.pytest.org/en/stable/how-to/usage.html 及 https://docs.pytest.org/en/stable/reference/exit-codes.html ；pytest-cov报告 https://pytest-cov.readthedocs.io/en/latest/reporting.html 。

[4] Ruff官方配置 https://docs.astral.sh/ruff/configuration/ ；Mypy命令 https://mypy.readthedocs.io/en/stable/command_line.html ；Bandit命令及JSON输出 https://bandit.readthedocs.io/en/latest/man/bandit.html 。按实际安装版本帮助复核参数。

[5] Linear官方智能分流、导出说明 https://linear.app/docs/triage-intelligence 及 https://linear.app/docs/exporting-data ；能力以本账号实际权限为准。

[6] Brooke J. SUS A quick and dirty usability scale 1996；正式问卷使用固定语言和版本并保存来源。工具资料核对日期2026-11-27，个人实际使用时记录实际日期及版本。

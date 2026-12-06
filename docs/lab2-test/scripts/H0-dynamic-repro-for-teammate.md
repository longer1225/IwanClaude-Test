# H0 两项动态复现：交给同学在自己机器上跑（一页说明）

> 用途：补上 BUG-2（双实例互杀）与 BUG-5（客户端 RST 断连）的**动态**证据。
> 为什么不是开发方自己跑：这两条会写用户家目录、且 BUG-2 会**杀错进程**；
> 由非修复者在干净环境执行，既满足方案 2.1 的“专用环境、家目录无真实数据”，也满足 5.2 的“非修复者验收”。
> 预计耗时：**20—30 分钟**。

---

## 0　先确认你的环境是“干净”的（两条命令，留截图）

```powershell
# ① 家目录不应有真实 iwan 数据（不存在或为空才算干净）
if (Test-Path "$env:USERPROFILE\.iwan") { Get-ChildItem "$env:USERPROFILE\.iwan" } else { "无 ~/.iwan（干净）" }

# ② 不该有真实 Key
if ($env:DEEPSEEK_API_KEY) { "⚠ 存在真实 Key，请先清掉再测（$env:DEEPSEEK_API_KEY.Length 字符）" } else { "无 Key（干净）" }
```

若 `~/.iwan` 已存在：先把它改名备份（`Rename-Item "$env:USERPROFILE\.iwan" ".iwan.bak"`），测完再改回来。
**这条必须留截图**，报告中要写“家目录不含真实开发数据与凭据”。

---

## 1　准备：两个副本、两个端口、两套数据根

```powershell
# 仓库：H0 版本（历史缺陷版）
$Root = "$env:USERPROFILE\lab2-test"          # 全部落在你自己的家目录下，别放项目里
New-Item -ItemType Directory -Force -Path $Root | Out-Null

git clone https://github.com/longer1225/IwanClaude-Test.git "$Root\A"
git -C "$Root\A" checkout b3c4363

Copy-Item "$Root\A" "$Root\B" -Recurse

# 两套独立数据根 + 独立端口（A=7501，B=7502；避开常用的 7437/7438）
foreach ($n in @("A","B")) {
  $base = "$Root\$n-data"
  New-Item -ItemType Directory -Force -Path "$base\trace","$base\memory","$base\sessions" | Out-Null
}
```

> H0 版本**不支持** `IWAN_PID_FILE` 按端口分文件——这正是 BUG-2；
> 所以两个实例共用 `~/.iwan/iwan-core.pid`，**这就是要复现的现象**，不用去修它。

---

## 2　BUG-2：双实例互杀（H0 应复现“停 B 把 A 也停了”）

```powershell
# —— 终端 1：起 A（端口 7501）——
$env:IWAN_PORT="7501"
$env:IWAN_SESSIONS_DIR="$Root\A-data\sessions"; $env:IWAN_MEMORY_DIR="$Root\A-data\memory"
$env:IWAN_TRACE_FILE="$Root\A-data\trace\daemon.jsonl"
$env:DEEPSEEK_API_KEY="test-key-not-validated"; $env:IWAN_LLM_BASE_URL="http://127.0.0.1:9"
cd "$Root\A"; uv sync --quiet; uv run iwan core start; uv run iwan core status
# 记下 A 的 PID

# —— 终端 2：起 B（端口 7502）——
$env:IWAN_PORT="7502"
$env:IWAN_SESSIONS_DIR="$Root\B-data\sessions"; $env:IWAN_MEMORY_DIR="$Root\B-data\memory"
$env:IWAN_TRACE_FILE="$Root\B-data\trace\daemon.jsonl"
cd "$Root\B"; uv sync --quiet; uv run iwan core start; uv run iwan core status
# 记下 B 的 PID

# —— 在 B 里停掉 B，然后回 A 看 A 还在不在 ——
cd "$Root\B"; uv run iwan core stop
cd "$Root\A"; uv run iwan core status      # H0 预期：A 也不见了（这就是缺陷）
uv run iwan ping                            # H0 预期：连不上
```

**记录表**

| 步骤 | 命令 | 输出（原样贴） | 结论 |
|---|---|---|---|
| A 启动 | `core start` | | |
| B 启动 | `core start` | | |
| 停 B | `core stop` | | |
| 查 A | `core status` | | 是否被误杀：是 / 否 |
| ping A | `ping` | | 通 / 不通 |

> 对照组（可选，5 分钟）：把 `$Root\A` 切到 **T1**（`git checkout a87bb64`），重复上面流程，
> 预期 **A 仍 running**、B 停掉。这一组就是“已修复”的证据。

---

## 3　BUG-5：客户端 RST 断连（H0 应复现“daemon 喷整段 traceback”）

```powershell
# 前置：A 已在 7501 上跑（接上一节最后一步，或重新起一个）
$env:IWAN_LOG_FILE="$Root\A-data\core.log"

# 挂起一次审批：让 Agent 请求执行一条需要审批的命令（离线环境下会先失败到 llm_error，
# 因此这里改用"直接断开连接"的方式，足以触发读循环的断连分支）
$sock = [System.Net.Sockets.TcpClient]::new("127.0.0.1", 7501)
$sock.GetStream().Write([Text.Encoding]::UTF8.GetBytes('{"jsonrpc":"2.0","id":1,"method":"core.ping","params":{}}' + "`n"))
Start-Sleep -Milliseconds 300
$sock.Client.LingerState = [System.Net.Sockets.LingerOption]::new($true, 0)   # 关键：发 RST 而不是 FIN
$sock.Close()

Start-Sleep -Seconds 1
Get-Content "$Root\A-data\core.log" -Tail 40     # H0 预期：整段 Traceback（ConnectionResetError）
```

**记录表**

| 步骤 | 输出（原样贴 3—10 行） | 是否有 Traceback | 结论 |
|---|---|---|---|
| 发 RST 后看日志 | | 有 / 无 | |

> 对照组：`cd $Root\A; git checkout a87bb64`（T1）重启后重复，预期日志只有一行 debug/警告，**无 Traceback**。

---

## 4　清理与交付

```powershell
cd "$Root\A"; uv run iwan core stop
cd "$Root\B"; uv run iwan core stop
# 确认没有残留进程占用 7501/7502
Get-NetTCPConnection -LocalPort 7501,7502 -State Listen -ErrorAction SilentlyContinue
# 清掉测试数据
Remove-Item "$Root" -Recurse -Force
```

**交付三样东西**（贴到 Linear `IWA-6` / `IWA-9` 的评论，或交给龙嘉璟汇总）：

1. 环境截图：`~/.iwan` 为空、无真实 Key、`python/uv` 版本；
2. 上面两张记录表（H0 与 T1 各一组）；
3. 日志片段（BUG-5 的 Traceback / T1 的无 Traceback）。

---

## 5　注意事项（评审会问的）

- **必须串行**：别同时开别的 iwan daemon，否则 BUG-2 的结论会被干扰；
- **端口别用 7437/7438**：那是开发方和团队的常用端口，用 7501/7502 避免撞车；
- **测完清数据**：`~/.iwan` 恢复原状或删除，否则你机器上就“不再干净”；
- **不要用真实 Key**：本流程全程假 Key + 死端点，模型调用一定失败，不影响这两条结论。

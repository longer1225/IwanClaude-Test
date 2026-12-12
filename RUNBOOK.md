# 运维手册（RUNBOOK）

## 日常操作

### 启动守护进程

后台（推荐；进程号按端口保存）：

```powershell
uv run iwan core start      # 默认 127.0.0.1:7437
uv run iwan core status     # running (127.0.0.1:7437) pid=12345
```

前台（要盯着日志时用，`Ctrl+C` 退出）：

```powershell
uv run iwan-core
```

- 进程号文件：`~/.iwan/pids/iwan-core-<port>.pid`（可用 `IWAN_PID_FILE` 覆盖）。
- 同一台机器可并行多个副本，只要**端口与数据目录都不同**；`core stop` 只停当前端口对应的实例。
- 默认监听 `127.0.0.1:7437`；改端口见下文“端口与覆盖关系”。

### 验证连通

```powershell
uv run iwan ping
# → pong server=0.0.1 uptime=12ms latency=2ms
```

> `ping` 只做连通检查，**不会**懒启动 daemon；会懒启动的是 `iwan run` / `iwan chat` / `iwan trust` 与桌面 GUI 的连接重试。

### 停止守护进程

```powershell
uv run iwan core status     # 先确认端口与 pid
uv run iwan core stop       # 按端口停掉本实例；已停止时提示 not running
```

> 不要用 `kill $(taskkill ...)` 这类混合语法：在 PowerShell 下 `$( )` 与 `kill` 都不可用，
> 该写法会被解析器直接判为语法错误（`RedirectionNotSupported`）。若进程已僵死、`core stop` 无效，
> 再按 `core status` 打印的 pid 用 `Stop-Process -Id <pid> -Force` 收尾。

---

## 配置

优先级（低 → 高）：**内建默认值 → `~/.iwan/config.toml` → `.env` → 系统环境变量**。

### 端口与覆盖关系

- 软件默认端口 **7437**；仓库里的 `.env` 常把它改成别的值（本仓库副本为 `IWAN_PORT=7438`）。
- 实验 2 按成员分端口避免互相抢占：A=7438、B=7439、C=7440、D=7441（见《测试方案》2.2 节）。
  这些是**测试约定**，不是软件默认值，也不会写进代码。
- 同一端口只能有一个 daemon；换端口时**同时**换数据目录（`IWAN_SESSIONS_DIR` / `IWAN_TRACE_FILE` 等），
  否则两个副本会写同一份会话与轨迹。

### `~/.iwan/config.toml`

```toml
[core]
host = "127.0.0.1"
port = 7437

[logging]
level  = "INFO"
file   = "~/.iwan/logs/core.log"
format = "text"    # "text" | "json"
```

### `.env`

从 `.env.example` 复制后修改，存放本机配置与密钥（不提交 git）：

```bash
cp .env.example .env
```

### 系统环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `IWAN_CONFIG` | `~/.iwan/config.toml` | 覆盖配置文件路径 |
| `IWAN_HOST` | `127.0.0.1` | TCP 监听地址 |
| `IWAN_PORT` | `7437` | TCP 监听端口 |
| `IWAN_LOG_LEVEL` | `INFO` | 日志级别（DEBUG / INFO / WARNING / ERROR） |
| `IWAN_LOG_FILE` | `~/.iwan/logs/core.log` | 日志文件路径（留空则仅输出 stderr） |
| `IWAN_LOG_FORMAT` | `text` | 日志格式（`text` 或 `json`） |
| `IWAN_SESSIONS_DIR` | `~/.iwan/sessions` | 会话数据目录（多副本测试必须改道） |
| `IWAN_MEMORY_DIR` | `~/.iwan_claude/memory` | 长期记忆目录 |
| `IWAN_TRACE_FILE` | `~/.iwan/traces/daemon.jsonl` | 轨迹文件路径 |
| `IWAN_PID_FILE` | `~/.iwan/pids/iwan-core-<port>.pid` | 进程号文件；按端口分文件 |
| `IWAN_POLICY_FILE` | `~/.iwan/policy.toml` | 权限策略文件 |
| `IWAN_TRUST_FILE` | `~/.iwan/trust.toml` | 目录信任表 |
| `IWAN_SECRETS_FILE` | `~/.iwan/secrets.env` | 密钥文件（GUI 写入） |

---

## 开发

```bash
uv run ruff check src tests scripts   # lint
uv run mypy src                       # 类型检查
uv run pytest tests/ -v               # 全量测试
uv run pytest tests/unit/ -v         # 仅单元测试（无需启动 daemon）

make docs                             # 重新生成 WIRE_PROTOCOL.md
make verify-s0                        # 完整验证（lint + 类型 + 测试 + 协议同源检查）
```

---

## 日志

```bash
tail -f ~/.iwan/logs/core.log
```

---

## 常见错误

| 报错 | 原因 | 处理 |
|------|------|------|
| `core already running at 127.0.0.1:7437` | 已有守护进程在运行 | `uv run iwan core status` 看端口/pid，再 `uv run iwan core stop` |
| `core not running` | 未启动守护进程 | `uv run iwan-core` |
| `Address already in use` | 端口被其他进程占用 | `IWAN_PORT=8000 uv run iwan-core` |
| `Config error: IWAN_PORT must be an integer` | `.env` 或环境变量中端口值非整数 | 检查 `IWAN_PORT` 的值 |

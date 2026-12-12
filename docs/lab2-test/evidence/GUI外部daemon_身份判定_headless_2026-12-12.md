# BUG-3（IWA-7）GUI 外部 daemon 提示：证据与环境说明

> 日期：2026-12-12　被测版本：main `659d1f1`　执行人：龙嘉璟（D）
> 对应缺陷：`IWA-7` / BUG-3「GUI 连到外部 daemon 无任何提示」

## 1　GUI 启动方法（2026-12-12 实测可用，含截图）

### 1.1 真正的拦路石：Chromium 沙箱，不是“环境不支持”

排查过程（每次只改一个变量）：

| 尝试 | 结果 | 结论 |
|---|---|---|
| `electron.exe --version`（环境自带 `ELECTRON_RUN_AS_NODE=1`） | 输出 `v20.18.3` | 退化成 Node 模式，不是 GUI |
| 清空该变量后 `--version` | **exit -2147483645（0x80000003 STATUS_BREAKPOINT）** | Chromium 沙箱初始化失败 |
| 加 `--no-sandbox`（或 `ELECTRON_DISABLE_SANDBOX=1`） | 输出 `v33.4.11`，exit 0 | **沙箱是根因** |
| 起真实窗口（最小 BrowserWindow 探针 + `--user-data-dir`） | 打印 `WINDOW_OK` | 沙箱关闭 + 可写 userData 即可起窗 |
| `npm run dev`（此时仍失败） | `process_singleton_win.cc ... Error code: 5` | 旧 `%APPDATA%\iwan-desktop` 的单实例锁创建被拒（11-23 遗留） |

### 1.2 可复现的启动配方

```powershell
# 1) 环境变量：让 Electron 走 Chromium 模式且关闭沙箱
set ELECTRON_RUN_AS_NODE=
set ELECTRON_DISABLE_SANDBOX=1

# 2) 建议指定可写的 userData，绕开 %APPDATA% 里遗留的单实例锁
electron.exe --user-data-dir=<可写目录> out\main\index.js

# 生产构建产物在 gui/out；开发模式用 npm run dev（同样需要上面两个环境变量）
```

本次截图就是用生产产物直接起的：`gui/out/main/index.js`（`npm run build` 产物，构建时需把 `TEMP` 指到可写目录，
否则 esbuild 删临时文件会 Access denied）。

### 1.3 截图（BUG-3 验收证据）

![GUI 连到外部 daemon 的提示](GUI外部daemon_截图_2026-12-12.png)

窗口里两处提示同时成立：
- 顶栏红色 chip：`⚠ 外部 daemon`；
- 红色横幅：`已连接外部 daemon：D:\IwanClaude-test （改当前仓库的 src/ 不会生效）`。

复现条件：daemon 从**主仓库**起（`core.info.repo_root=D:\IwanClaude-test`，端口 7437），
GUI 从**另一份目录**起（`runs/gui-root`，内含 `pyproject.toml` + `src/iwan_claude`，本地根被判定为该目录），
两者不同即触发。主进程日志同样打印了判定：

```text
[rpc] daemon 目标 127.0.0.1:7437（来源：env）
[main] daemon 身份：外部实例（D:\IwanClaude-test），本地仓库 D:\IwanClaude-test\runs\gui-root
```

> 结论：BUG-3 的验收点（GUI 上能看到提示）**已取得截图证据**；此前“环境无法起窗”的判断作废，
> 记录保留为排查过程。

## 2　替代证据：GUI 主进程的身份判定逻辑（headless 验证）

GUI 展示提示的判定发生在主进程 `gui/src/main/index.ts`：
读 daemon 的 `core.info.repo_root`，与本地 `findRepoRoot()` 比较，不同则 `external=true` 并广播
`iwan:daemon-identity`，渲染层据此显示提示。

用同一套协议和比较逻辑做 headless 复现（`runs/gui_identity_check.js`）：

```json
{
  "daemonRoot": "D:\\IwanClaude-test",
  "localRoot": "D:\\IwanClaude-test\\runs\\gui-root",
  "external": true,
  "message": "已连接外部 daemon（D:\\IwanClaude-test）——改当前仓库的 src/ 不会生效"
}
```

| 项 | 值 |
|---|---|
| daemon 实际仓库根 | `D:\IwanClaude-test` |
| GUI 本地仓库根（模拟） | `D:\IwanClaude-test\runs\gui-root` |
| 判定 | `external = true` |
| 提示文案 | `已连接外部 daemon（D:\IwanClaude-test）——改当前仓库的 src/ 不会生效` |

即：**判定逻辑与文案都符合 BUG-3 的修复预期**（外部实例会被识别并给出可读提示）。

## 3　这为什么还不算“验收通过”

BUG-3 的验收点是“GUI 上能看到提示”，属于**用户可见行为**；headless 只证明了主进程逻辑正确，
没证明渲染层真的把 chip/banner 画出来。按方案 §5.2，这一条仍需：

1. 在能起 Electron 的环境里跑 `npm run dev`；
2. 让 daemon 的仓库根与 GUI 的仓库根不同（本次已备好 `runs/gui-root` 这套目录结构：里面放了
   `pyproject.toml` + `src/iwan_claude`，GUI 会把 `runs/gui-root` 当成自己的仓库根）；
3. 截图保存，贴到 `IWA-7` 评论里，再置 Done。

> 复现路径：daemon 用主仓库起（端口 7437，`core.info.repo_root=D:\IwanClaude-test`），
> GUI 从 `runs/gui-root/gui` 启动（本地根 `runs/gui-root`），两者不同即触发提示。

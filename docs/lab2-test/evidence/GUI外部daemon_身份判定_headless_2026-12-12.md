# BUG-3（IWA-7）GUI 外部 daemon 提示：证据与环境说明

> 日期：2026-12-12　被测版本：main `659d1f1`　执行人：龙嘉璟（D）
> 对应缺陷：`IWA-7` / BUG-3「GUI 连到外部 daemon 无任何提示」

## 1　本机 GUI 无法启动（实测结论，已更正）

### 1.1 我此前从未真正启动过窗口

可核查的事实：本次会话里我只执行过 `npm run typecheck` 与 `npm run build`——两者都是**编译**，
不需要 Chromium 运行时，因此“构建成功”不等于“窗口能起来”。
仓库里 `launch-gui.vbs` 是给人双击的入口；`runs/gui-launch.log` 里只有 2026-11-23 14:06 那一次记录，
且日志停在“GUI launch command issued / run-gui.mjs dev”，**没有窗口成功的证据**。

> 结论：不存在“以前能启动、现在不能”的能力退化；是此前没有真正启动过。

### 1.2 两种模式分别怎么失败（关键证据）

环境里注入了 `ELECTRON_RUN_AS_NODE=1`（VS Code/终端类环境常见），它会让 electron.exe 退化成纯 Node：

| 条件 | 命令 | 结果 |
|---|---|---|
| 保留 `ELECTRON_RUN_AS_NODE=1` | `electron.exe --version` | 输出 `v20.18.3`（Node 模式）**能跑** |
| 同上，加载 GUI 主进程 | `npx electron-vite dev` | 崩溃：`TypeError: Cannot read properties of undefined (reading 'requestSingleInstanceLock')` —— `require('electron')` 只剩路径字符串，`electron.app` 是 undefined |
| 清空该变量（Chromium 模式） | `electron.exe --version` | **exit -2147483645（0x80000003 STATUS_BREAKPOINT）**，无输出 |
| 通过 Explorer 启动 `launch-gui.vbs` | — | 无 electron 进程，日志未更新 |

所以：
- `npm run dev` 退出码 1 的**直接原因**是 Node 模式（`electron.app` undefined），不是缺窗口；
- 清掉变量想走 Chromium 模式时，进程在初始化阶段就 **STATUS_BREAKPOINT** 崩溃——说明**我这一侧的进程上下文**（非交互式会话/受限 token）拦住了 Chromium 启动。

### 1.3 为什么你自己双击可能能起来

`launch-gui.vbs` 从资源管理器双击时，进程由 Explorer 启动、不带 `ELECTRON_RUN_AS_NODE`，
也不在我的受限上下文里——这正是它能起窗口、而我不能的原因。因此：

- **验证方式**：在你的桌面上双击 `launch-gui.vbs`，看窗口是否出现；
- 若出现 → 由你完成截图（见第 3 节），3 分钟；
- 若也不出现 → 记 **Blocked（环境受限）**，与本文件结论一致。

### 1.4 更正说明

本文档初版把原因写成“环境禁止命名管道导致 Chromium 无法 IPC”——那是**未经验证的推测**，
已被上表的实测推翻，特此更正。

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

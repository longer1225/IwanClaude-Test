# BUG-3（IWA-7）GUI 外部 daemon 提示：证据与环境说明

> 日期：2026-12-12　被测版本：main `659d1f1`　执行人：龙嘉璟（D）
> 对应缺陷：`IWA-7` / BUG-3「GUI 连到外部 daemon 无任何提示」

## 1　本机 GUI 无法启动（环境限制，非产品缺陷）

尝试的三种方式都失败，退出码一致：

| 方式 | 结果 |
|---|---|
| `cd gui && npm run dev`（electron-vite dev） | 主进程/preload 构建成功、vite 起在 5173，随后 electron 退出，**exit code 1** |
| `npx electron`（最小 BrowserWindow 探针） | 无窗口，**exit -2147483645**（0x80000003） |
| `npx electron --no-sandbox --disable-gpu` | 报 `bad option`，说明进程退化成 Node 模式（环境注入了 `ELECTRON_RUN_AS_NODE`） |

清除 `ELECTRON_RUN_AS_NODE` 后仍然同样崩溃。判断：Chromium 需要命名管道做进程间通信，
而当前执行环境禁止程序打开命名管道（本会话的沙箱边界），因此 **Electron 无法在此环境起窗**。
结论：GUI 截图记 **Blocked（环境受限）**，不冒充通过；需要一台交互式桌面（或专用测试用户）才能补。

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

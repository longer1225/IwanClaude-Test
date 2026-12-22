# Linear 智能建议实践（实验三留证，依据 IWA-41）

- 时间：2026-12-22（UTC+8）
- 实践人：龙嘉璟（D，Linear 账号 Iwanna / 个人 API 凭据）
- 关联真实问题：**IWA-45**（`[TC-FP01-01] Windows 后台启动返回成功后立即查询状态未显示运行`），状态 Done、标签 Bug、优先级 P3、验证人 A（Dust和光）——操作前已由 D 修复并 T8 复测关闭，本次实践只读，不改工单。
- 工具能力：Linear 公共 GraphQL 的 `issueTitleSuggestionFromCustomerRequest`（AI 标题建议；`query` 只读，未做任何 mutation）。

## 操作前的内容与属性

- 标题：`[TC-FP01-01] Windows 后台启动返回成功后立即查询状态未显示运行`
- 状态：Done；标签：Bug；优先级：P3；负责人：Dust和光（A，验证人）；工单链接：https://linear.app/iwanclaude-test/issue/IWA-45

## 本人输入（request 原文）

```text
用户反馈：iwan core start 返回成功后立即查询 status 显示未运行；应区分启动中、已运行和已停止。
```

## 实际输出

```graphql
query($request: String!){
  issueTitleSuggestionFromCustomerRequest(request: $request) { lastSyncId title }
}
```

HTTP 200，`title = "修复 iwan core start 状态查询不准确问题"`，`lastSyncId = 0`（只读查询不产生同步变更）。

## 采纳/拒绝与理由

- **不采纳**：原标题带用例编号 `TC-FP01-01` 与精确现象（start 成功→立即 status 显示未运行），与测试方案用例、证据行号可直接互查；AI 标题更泛，替换会丢可追溯信息。
- 未修改工单任何字段；变更历史：无。
- 验证效果：查询返回 200 且给出可读标题；IWA-45 仍为 Done/Bug/P3/A，回归证据见 `A-2026-12-22-T8/`。

## 受限与待补

- 本次通过个人 API 凭据调用 Linear 的 AI 标题建议能力，未取得 Linear Web 界面中 AI 摘要/相似问题建议的截图；若课程要求界面截图，需本人登录 Linear 后在界面补一次操作并截图（标注“实验三待补”）。
- 未做任何自动变更（无 mutation），无风险字段修改。

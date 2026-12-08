# 首轮执行记录（测试人员：龙嘉璟）

- 被测版本：T1 `a87bb64`（main）　端口 7461　时间 2026-12-08T20:44:26
- 隔离目录：`D:\IwanClaude-test\runs\evidence\2026-12-08\tester`

| 用例 | 名称 | 期望 | 实际 | 结论 |
|---|---|---|---|---|
| TC-FP01-01 | daemon 启动与就绪 | core start 成功且 30s 内 ping 通 | ready | 通过 |
| TC-FP01-02 | core.ping 返回版本与运行时长 | result 含 server_version / uptime_ms | {"server_version": "0.0.1", "uptime_ms": 2718, "received_at": "2026-12 | 通过 |
| TC-FP03-03 | core.info 返回实例身份（端口/仓库根/cwd） | result 含 port=7461、repo_root、cwd | {"server_version": "0.0.1", "uptime_ms": 2718, "host": "127.0.0.1", "p | 通过 |
| TC-PROTO-04 | 数字型 id 是否被接受（JSON-RPC 2.0: id 可为 String/Number/NULL） | 按规范应接受；若只收字符串需在协议文档里写明 | error.code=None msg=None data=None | 通过 |
| TC-PROTO-01 | 未知方法返回 -32601 | error.code = -32601 | code=-32601 msg=Method not found: no.such.method | 通过 |
| TC-PROTO-02 | 非法 JSON 返回 -32700 且不崩 | error.code = -32700 | code=-32700 msg=Parse error: Expecting value: line 2 column 1 (char 38 | 通过 |
| TC-PROTO-03 | 缺必填参数返回 -32602 | error.code = -32602 | code=-32602 msg=Invalid params | 通过 |
| TC-FP09-04 | 对不存在的 tool_use_id 回应审批 | 应明确拒绝（error 或 ok=false），不得返回成功执行 | {"ok": false} | 通过 |
| TC-FP04-01 | 创建会话（有效 cwd） | 返回 session_id 且 non-empty | {"jsonrpc": "2.0", "id": "t1", "result": {"session_id": "sess-1351a118 | 通过 |
| TC-FP04-05 | session Id 形态 | session_id 为字符串且长度 > 8 | session_id=sess-1351a11868b7 | 通过 |
| TC-FP04-06 | 创建会话（不存在的 cwd） | 应拒绝并给出可读错误，而不是创建出指向不存在目录的会话 | {"jsonrpc": "2.0", "id": "t1", "error": {"code": -32602, "message": "s | 通过 |
| TC-FP04-07 | session.list 能看到刚创建的会话 | 列表里包含 sess-1351a11868b7 | count=5 | 通过 |
| TC-FP06-02 | llm.config.get 返回档位与有效上下文窗口 | 含 preset 与 context_window（>0） | {"provider": "anthropic", "base_url": "http://127.0.0.1:9", "api_key_e | 通过 |
| TC-FP13-01 | workspace.add 添加工作区 | 成功或明确参数错误（命令名/字段需核对） | {"jsonrpc": "2.0", "id": "t1", "error": {"code": -32601, "message": "M | 待确认 |
| TC-FP14-01 | trace 文件落盘 | IWAN_TRACE_FILE 指向的文件存在且非空 | exists=True size=61291 | 通过 |
| TC-FP14-04 | 日志不含明文密钥 | daemon.log 里不出现 test-key-not-validated | 命中=0 次 | 通过 |
| TC-FP01-03 | 正常停止 daemon | core stop 成功且端口释放 | stopped  pid=21284 | 通过 |

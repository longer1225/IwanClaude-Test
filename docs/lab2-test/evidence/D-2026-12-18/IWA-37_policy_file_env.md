# IWA-37：`IWAN_POLICY_FILE` 未生效（2026-12-18）

- 现象：方案 2.1 与设计说明都写了 `IWAN_POLICY_FILE` 可改道策略文件；A 的 TC-FP14-01 也注记
  “app.py 未直读 IWAN_POLICY_FILE 的已知差异”。源码检索该变量 0 个读取点，`app.py` 写死
  `Path("~/.iwan/policy.toml")`。
- 影响：隔离环境（测试/多副本）仍会读用户家目录的权限策略文件；文档与代码不一致。
- 修复：`permissions/storage.py` 新增 `resolve_policy_path()`（显式 > `IWAN_POLICY_FILE` > 默认），
  `load_policy_file` / `save_policy_file` 都走它；`app.py` 初始化权限管理器时改用 `resolve_policy_path()`。
- 回归：新增 `tests/integration/test_policy_file_env_ipc.py` 6 条（路径优先级、load/save 遵 env、
  真 daemon 启动日志 persistent=2 证明从 env 指定的策略文件加载）。
- 结果：unit 1313 passed / 2 skipped；ruff/mypy 全绿；PR #27 → main。
- 文档同步：`02_测试方案_team2.md` 2.1 的旧提示加历史注记；`defect-ledger.md` §9 增 IWA-37 行。

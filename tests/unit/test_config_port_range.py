"""IWA-14 回归：端口配置的合法域校验（0 / 65536 / 非数字必须被拒）

功能：验证 [core] port 与 IWAN_PORT 两条来源都做区间校验，且错误信息带字段名与实际值。
设计：TOML 与进程环境变量分别覆盖上下界与越界值；每条用例把 IWAN_ENV_FILE 指到不存在的文件，
      并用 IWAN_CONFIG 隔离配置文件，避免开发机真实 ~/.iwan/config.toml 与 .env 干扰。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from iwan_claude.core.config import get_config


# 准备隔离的配置来源：清掉真实 .env/环境变量，写指定 TOML，可选设置 IWAN_PORT
def _prepare(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    toml: str | None = None,
    env_port: str | None = None,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("IWAN_ENV_FILE", str(tmp_path / "absent.env"))
    monkeypatch.delenv("IWAN_PORT", raising=False)

    cfg_path = tmp_path / "config.toml"
    if toml is not None:
        cfg_path.write_bytes(toml.encode("utf-8"))
    monkeypatch.setenv("IWAN_CONFIG", str(cfg_path))

    if env_port is not None:
        monkeypatch.setenv("IWAN_PORT", env_port)


# 功能：TOML 上界 65535 必须被接受
# 设计：只写 port = 65535，断言解析结果，覆盖“合法域上端点不被误拒”
def test_toml_port_upper_bound_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = 65535\n")

    assert get_config().port == 65535


# 功能：TOML 下界 1 必须被接受
# 设计：写 port = 1，覆盖合法域下端点
def test_toml_port_lower_bound_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = 1\n")

    assert get_config().port == 1


# 功能：TOML 中 65536 必须被拒（IWA-14 的原始复现）
# 设计：这是缺陷单里“65536 被接受、配置检查返回 0”的直接回归，断言 SystemExit 且消息含 65535
def test_toml_port_65536_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = 65536\n")

    with pytest.raises(SystemExit, match="65535"):
        get_config()


# 功能：TOML 中 0 必须被拒（daemon 端口必须确定，不接受随机端口语义）
# 设计：测试方案 TC-FP02-03 把 0 的语义留给基线判定；本项目的口径是“确定端口”，故 0 视为越界
def test_toml_port_zero_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = 0\n")

    with pytest.raises(SystemExit, match="core.port"):
        get_config()


# 功能：TOML 中负数必须被拒
# 设计：-1 覆盖下界之外的负值，断言错误信息里带字段名
def test_toml_port_negative_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = -1\n")

    with pytest.raises(SystemExit, match="core.port"):
        get_config()


# 功能：TOML 中布尔值不能被当成整数接受
# 设计：Python 里 bool 是 int 子类，port = true 曾可能绕过 isinstance 检查，这里显式回归
def test_toml_port_bool_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = true\n")

    with pytest.raises(SystemExit, match="core.port"):
        get_config()


# 功能：IWAN_PORT=65536 必须被拒
# 设计：环境变量链路单独一条（原始代码走的是 int() 后直接赋值，没有区间校验）
def test_env_port_65536_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, env_port="65536")

    with pytest.raises(SystemExit, match="IWAN_PORT"):
        get_config()


# 功能：IWAN_PORT=0 必须被拒
# 设计：与 TOML 的 0 判定保持一致，避免两条来源口径不同
def test_env_port_zero_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, env_port="0")

    with pytest.raises(SystemExit, match="IWAN_PORT"):
        get_config()


# 功能：IWAN_PORT=abc 必须被拒且提示“必须是整数”
# 设计：非数字输入是缺陷单明确要求拒绝的一类，断言错误信息区分“非整数”与“越界”
def test_env_port_non_numeric_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, env_port="abc")

    with pytest.raises(SystemExit, match="must be an integer"):
        get_config()


# 功能：IWAN_PORT=65535 与新写入的 TOML 都要能正常解析
# 设计：确认修复没有把合法链路一起拦掉——两条来源同时给合法值时以环境变量为准
def test_env_port_upper_bound_overrides_toml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[core]\nport = 7438\n", env_port="65535")

    assert get_config().port == 65535

"""IWA-38 / 39 / 40 回归：配置解析第二轮的三个校验缺口

功能：
  IWA-38——10 个 TOML 整数字段必须拒绝 bool（bool 是 int 子类，旧校验放过了 true）
  IWA-39——permission.timeout_s / trust_timeout_s 在 TOML 与环境变量两个入口都必须拒绝 NaN
  IWA-40——IWAN_AGENT_CHECKPOINT_BACKEND 必须与 TOML 入口同口径校验（none/memory/sqlite）
设计：统一用 `_prepare` 把 IWAN_CONFIG / IWAN_ENV_FILE / 密钥文件全部改道到 tmp，
      避免读到开发机真实 ~/.iwan 与 .env。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from iwan_claude.core.config import get_config


def _prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, toml: str | None = None) -> None:
    monkeypatch.chdir(tmp_path)
    # 清掉全部 IWAN_*，避免同会话前序用例/开发机环境变量干扰（IWA-35 的教训）
    import os
    for name in [k for k in os.environ if k.startswith("IWAN_")]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("IWAN_ENV_FILE", str(tmp_path / "absent.env"))
    monkeypatch.setenv("IWAN_SECRETS_FILE", str(tmp_path / "absent.secret"))
    monkeypatch.setenv("IWAN_DISABLE_WIN_ENV_FALLBACK", "1")
    cfg = tmp_path / "config.toml"
    if toml is not None:
        cfg.write_text(toml, encoding="utf-8")
    monkeypatch.setenv("IWAN_CONFIG", str(cfg))


# ---------- IWA-38 ----------
_INT_FIELDS = [
    ("agent", "max_steps"),
    ("llm", "context_window"),
    ("compaction", "tool_result_limit"),
    ("compaction", "tool_result_keep"),
    ("sandbox", "max_file_size"),
    ("sandbox", "max_total_size"),
    ("rag", "max_chunk_size"),
    ("rag", "chunk_overlap"),
    ("rag", "top_k"),
    ("tools", "editor_max_bytes"),
]


# 功能：10 个整数字段都拒绝 TOML 的 true
# 设计：A 的 T5 白盒补测就是这 10 个字段 × true 全部漏过
@pytest.mark.parametrize(("section", "key"), _INT_FIELDS)
def test_toml_integer_field_rejects_bool(
    section: str, key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml=f"[{section}]\n{key} = true\n")

    with pytest.raises(SystemExit):
        get_config()


# 功能：同样的字段给合法整数必须通过（防止一刀切误伤）
@pytest.mark.parametrize(("section", "key"), _INT_FIELDS)
def test_toml_integer_field_accepts_int(
    section: str, key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml=f"[{section}]\n{key} = 7\n")

    cfg = get_config()

    assert getattr(getattr(cfg, section), key) == 7


# 功能：真正的布尔字段仍接受 true（排除逻辑不能误伤）
def test_boolean_field_still_accepts_true(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[sandbox]\nshadow_enabled = true\n")

    assert get_config().sandbox.shadow_enabled is True


# ---------- IWA-39 ----------
_TOML_TIMEOUTS = ["permission.timeout_s", "permission.trust_timeout_s"]
_ENV_TIMEOUTS = ["IWAN_PERMISSION_TIMEOUT_S", "IWAN_TRUST_TIMEOUT_S"]


# 功能：TOML 的超时字段拒绝 NaN
@pytest.mark.parametrize("field", _TOML_TIMEOUTS)
def test_toml_timeout_rejects_nan(
    field: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml=f"[permission]\n{field.split('.')[1]} = nan\n")

    with pytest.raises(SystemExit):
        get_config()


# 功能：环境变量的超时拒绝 NaN
@pytest.mark.parametrize("env", _ENV_TIMEOUTS)
def test_env_timeout_rejects_nan(env: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch)
    monkeypatch.setenv(env, "nan")

    with pytest.raises(SystemExit):
        get_config()


# 功能：TOML 的超时字段拒绝负数与布尔，接受 0 与正数
@pytest.mark.parametrize("bad", ["-1", "true"])
def test_toml_timeout_rejects_negative_and_bool(
    bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml=f"[permission]\ntimeout_s = {bad}\n")

    with pytest.raises(SystemExit):
        get_config()


# 功能：0 表示“不超时”的语义必须保留
def test_toml_timeout_zero_allowed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[permission]\ntimeout_s = 0\ntrust_timeout_s = 0\n")

    cfg = get_config()

    assert cfg.permission.timeout_s == 0.0
    assert cfg.permission.trust_timeout_s == 0.0


# 功能：正数仍被接受
def test_toml_timeout_positive_allowed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch, toml="[permission]\ntimeout_s = 12.5\n")

    assert get_config().permission.timeout_s == 12.5


# 功能：环境变量 -1 被拒、0 被接受（A 报告的对照行为保留）
def test_env_timeout_negative_rejected_zero_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch)
    monkeypatch.setenv("IWAN_PERMISSION_TIMEOUT_S", "-1")
    with pytest.raises(SystemExit):
        get_config()

    monkeypatch.setenv("IWAN_PERMISSION_TIMEOUT_S", "0")
    assert get_config().permission.timeout_s == 0.0


# ---------- IWA-40 ----------
# 功能：环境变量指定未知 checkpoint_backend 必须被拒（与 TOML 同口径）
def test_env_checkpoint_backend_unknown_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch)
    monkeypatch.setenv("IWAN_AGENT_CHECKPOINT_BACKEND", "unknown")

    with pytest.raises(SystemExit):
        get_config()


# 功能：TOML 写了合法 sqlite，但环境变量注入未知值时也要被拒（不能覆盖合法配置）
def test_env_checkpoint_backend_cannot_bypass_toml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml='[agent]\ncheckpoint_backend = "sqlite"\n')
    monkeypatch.setenv("IWAN_AGENT_CHECKPOINT_BACKEND", "unknown")

    with pytest.raises(SystemExit):
        get_config()


# 功能：三个合法值都接受，且环境变量可覆盖 TOML
@pytest.mark.parametrize("backend", ["none", "memory", "sqlite"])
def test_env_checkpoint_backend_valid(
    backend: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch)
    monkeypatch.setenv("IWAN_AGENT_CHECKPOINT_BACKEND", backend)

    assert get_config().agent.checkpoint_backend == backend


# 功能：TOML 的未知后端仍然被拒（原行为不回归）
def test_toml_checkpoint_backend_unknown_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare(tmp_path, monkeypatch, toml='[agent]\ncheckpoint_backend = "unknown"\n')

    with pytest.raises(SystemExit):
        get_config()

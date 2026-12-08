"""IWA-17 回归：JSON-RPC id 支持字符串与整数（规范允许 String/Number），拒绝 bool/float/None

功能：验证 JsonRpcRequest 的 id 类型放宽后，仍能挡住真正非法的类型。
设计：直接构造模型，覆盖 4 类合法（str/int/负数 int/长数字串）与 4 类非法（bool/float/None/对象），
      再验证响应模型能原样回显整数 id，避免"请求收得下、响应回不去"的不对称。
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from iwan_claude.core.bus.envelope import JsonRpcError, JsonRpcErrorObject, JsonRpcRequest, JsonRpcSuccess


# 功能：字符串 id 仍然可用（原有行为不能退化）
# 设计：最常见路径，先钉住基线
def test_string_id_accepted() -> None:
    req = JsonRpcRequest(id="req-01", method="core.ping", params={"type": "core.ping"})

    assert req.id == "req-01"


# 功能：整数 id 被接受（IWA-17 的原始复现：42 曾被判 -32600）
# 设计：直接给 42，断言模型能构造成功且保留整数类型（不被强转成字符串）
def test_integer_id_accepted() -> None:
    req = JsonRpcRequest(id=42, method="core.ping", params={"type": "core.ping"})

    assert req.id == 42
    assert isinstance(req.id, int)


# 功能：0 与负整数也合法（JSON Number 不限正负）
# 设计：边界值 0 与 -1，防止实现用 "truthy 判断" 误拒
@pytest.mark.parametrize("value", [0, -1, 2**53])
def test_integer_boundaries_accepted(value: int) -> None:
    req = JsonRpcRequest(id=value, method="core.ping")

    assert req.id == value


# 功能：bool 被拒绝（Python 里 True 是 int 的子类，必须显式挡）
# 设计：这是最容易漏的一类"看起来是整数"的输入
def test_bool_id_rejected() -> None:
    with pytest.raises(ValidationError):
        JsonRpcRequest(id=True, method="core.ping")


# 功能：浮点数被拒绝（JSON-RPC 的 Number 规范上含小数，但 id 用作请求标识，本项目只接受整数）
# 设计：显式钉住本项目的收窄口径，避免 1.5 这类值进入回显/匹配逻辑
def test_float_id_rejected() -> None:
    with pytest.raises(ValidationError):
        JsonRpcRequest(id=1.5, method="core.ping")


# 功能：null 被拒绝（本实现不支持 notification 语义）
# 设计：id 缺失/为 null 时应报请求非法，而不是静默当成 0
def test_null_id_rejected() -> None:
    with pytest.raises(ValidationError):
        JsonRpcRequest(id=None, method="core.ping")


# 功能：对象/数组等复合类型被拒绝
# 设计：覆盖非标量输入，确保校验不是"只挡 None"的宽松实现
@pytest.mark.parametrize("value", [{"a": 1}, ["x"]])
def test_structured_id_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        JsonRpcRequest(id=value, method="core.ping")


# 功能：成功响应能原样回显整数 id
# 设计：请求侧放宽后如果响应模型还是 str，整数 id 会在回包时炸掉——这里成对钉住
def test_success_response_echoes_integer_id() -> None:
    resp = JsonRpcSuccess(id=42, result={"ok": True})

    assert resp.id == 42
    assert resp.model_dump()["id"] == 42


# 功能：错误响应能带整数 id（并且仍允许 None 表示解析失败）
# 设计：`make_error` 的 id 参数已放宽，这里验证模型层
def test_error_response_accepts_integer_and_none() -> None:
    err = JsonRpcErrorObject(code=-32601, message="Method not found")

    assert JsonRpcError(id=7, error=err).id == 7
    assert JsonRpcError(id=None, error=err).id is None

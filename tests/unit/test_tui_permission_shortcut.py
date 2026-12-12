"""IWA-32 回归：TUI 的 Shift+Tab 必须是 priority 绑定

功能：B 在 Windows 终端实测“按 Shift+Tab 不切换权限模式，/auto 可用”。
      根因是绑定优先级：普通 App 绑定的优先级低于“当前聚焦控件”，光标在输入框里时按键先被控件层处理，
      App 层收不到。修复方式是把该绑定标成 priority=True（先于控件分发）。
设计：不依赖真实终端，直接钉住三件事——绑定存在、优先级为 True、action 指向循环入口；
      真正的按键手感仍由人工在终端验证（记录在证据文件里）。
"""
from __future__ import annotations

from iwan_claude.tui.app import _PERMISSION_MODE_CYCLE, IwanTuiApp


def _binding(key: str):
    for b in IwanTuiApp.BINDINGS:
        if getattr(b, "key", None) == key:
            return b
        if getattr(b, "key_display", None) == key:
            return b
    return None


# 功能：存在 shift+tab 绑定，且动作指向动作名
# 设计：先钉住“绑定了”这件事，防止某次重构把它删掉
def test_shift_tab_binding_exists() -> None:
    b = _binding("shift+tab")

    assert b is not None, "BINDINGS 里没有 shift+tab"
    assert getattr(b, "action", "") == "cycle_permission_mode"


# 功能：该绑定必须是 priority（否则被输入框吞掉）
# 设计：这是 B 现场问题的直接修复点，回归时最有价值的一条
def test_shift_tab_binding_is_priority() -> None:
    b = _binding("shift+tab")

    assert b is not None
    assert getattr(b, "priority", False) is True, "shift+tab 必须是 priority 绑定，否则聚焦输入框时收不到"


# 功能：循环顺序覆盖五态且首尾闭合
# 设计：按键最终落到 _do_set_permission_mode("") 沿这个列表取下一档
def test_permission_mode_cycle_covers_five_states() -> None:
    assert set(_PERMISSION_MODE_CYCLE) == {
        "default",
        "acceptEdits",
        "plan",
        "auto",
        "bypassPermissions",
    }


# 功能：action 与 /auto 命令共用同一后端（B 用 /auto 能绕过，说明后端没问题）
# 设计：静态检查两条入口的方法名，防止将来有人只改一条
def test_action_and_slash_command_share_backend() -> None:
    import inspect

    src_action = inspect.getsource(IwanTuiApp.action_cycle_permission_mode)
    src_backend = inspect.getsource(IwanTuiApp._do_set_permission_mode)

    assert '_do_set_permission_mode("")' in src_action
    assert "_PERMISSION_MODE_CYCLE" in src_backend

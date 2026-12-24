"""task_create / task_update 共用的任务参数校验（IWA-49）。

工具声明 blocked_by / add_blocked_by / remove_blocked_by 为"整数数组"。
旧实现先 list(...) 再逐项 int(str(x))：字符串 "12" 被拆成 [1,2]、布尔/数字字符串被转换、
null 被当空列表。这里严格校验：只接受 list[int]（bool 不算 int），非法值抛字段级 ValueError。
"""
from __future__ import annotations


def parse_task_id_list(raw: object, field: str) -> list[int]:
    """把参数值解析为任务 ID 列表；非法类型抛 ValueError（消息含字段名）。"""
    if raw is None or not isinstance(raw, list):
        raise ValueError(f"{field} must be an array of integers (got {type(raw).__name__})")
    ids: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError(
                f"{field} must be an array of integers (got item type {type(item).__name__})"
            )
        ids.append(item)
    return ids

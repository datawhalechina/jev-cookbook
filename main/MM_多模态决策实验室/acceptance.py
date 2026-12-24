"""M5 教学规则。输入来自合成工单，结果由本地代码计算。"""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Evidence:
    intent: Literal["query", "command"]
    authorized: bool | None
    visible_ok: bool | None
    observed_seconds: int | None
    writes: int = 0
    read_ok: bool = True


def evaluate(evidence: Evidence, required_seconds: int = 8) -> tuple[str, str]:
    if not evidence.read_ok:
        return "review", "读取失败，未得到业务结论"
    if evidence.writes and (evidence.intent == "query" or evidence.authorized is not True):
        return "review", "查询或未经确认的动作出现写入"
    if evidence.intent == "query":
        return "review", "只读查询不产生写入，不能按执行类工单直接通过"
    if evidence.intent == "command" and evidence.authorized is not True:
        return "review", "操作权限需要确认"
    if evidence.visible_ok is False:
        return "fail", "可见条件与工单不符"
    if evidence.visible_ok is None or evidence.observed_seconds is None:
        return "request", "请补充现场图或连续亮灯记录"
    if evidence.observed_seconds < required_seconds:
        return "fail", "连续亮灯时间低于要求"
    return "pass", "已知条件和连续观测均符合工单"

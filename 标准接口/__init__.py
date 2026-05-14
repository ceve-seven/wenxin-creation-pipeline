"""
文心创世·小说生成管道 — 标准接口模块

提供标准化的输入输出规范、API接口、错误处理体系。
"""

from .API接口 import PipelineAPI
from .输入输出规范 import 输入参数规范, 输出结果规范, 检查参数
from .错误处理 import 错误码定义, PipelineError, 获取错误信息

__all__ = [
    "PipelineAPI",
    "输入参数规范", "输出结果规范", "检查参数",
    "错误码定义", "PipelineError", "获取错误信息",
]

"""
文心创世·小说生成管道 — 优化系统模块

提供章节内容的多维度自动优化和作者手动提交优化建议功能。
"""

from .优化引擎 import OptimizationEngine
from .优化提示词 import (
    组装单章评价指令,
    组装合集评价指令,
    组装优化执行指令,
    组装冲突检测指令,
)
from .优化历史 import HistoryQuery
from .优化报告 import DiffGenerator, ReportFormatter, OptimizationStatistics
from .优化建议提交 import 优化建议管理器

__all__ = [
    "OptimizationEngine",
    "组装单章评价指令", "组装合集评价指令",
    "组装优化执行指令", "组装冲突检测指令",
    "HistoryQuery",
    "DiffGenerator", "ReportFormatter", "OptimizationStatistics",
    "优化建议管理器",
]

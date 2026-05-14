"""
文心创世·小说生成管道 — 核心引擎模块

版本: 1.0.0
"""

from .配置加载器 import ConfigLoader, PROJECT_ROOT, 深合并配置, 验证配置
from .设定集引擎 import LorebookEngine
from .LLM客户端 import LLMClient
from .细纲管理器 import OutlineManager
from .章节生成器 import ChapterGenerator
from .提示词模板 import (
    组装章节prompt,
    组装修改prompt,
    组装质检prompt,
    组装设定集更新prompt,
)
from .生产日志 import ProductionLog
from .小说管理器 import 小说管理器
from .工具函数 import (
    加载章节内容, 计算中文字数, 提取章节标题, 计算短段率, 计算对话密度,
    查找章节文件, 获取最新章节号, 提取已知角色,
    规范化文件名, 安全转换为整数, 安全转换为浮点数,
    生成文件哈希, 验证JSON文件, 截断文本, 格式化时长,
    解析范围字符串, 合并字典, 分批处理, 查找重复项,
    清理文本, 提取对话, 提取物品, 提取地点, 检测状态变化,
    计算阅读时间, 格式化数字, 获取文件大小字符串, 确保目录存在,
)

__all__ = [
    "ConfigLoader", "PROJECT_ROOT", "深合并配置", "验证配置",
    "LorebookEngine", "LLMClient", "OutlineManager", "ChapterGenerator",
    "组装章节prompt", "组装修改prompt", "组装质检prompt", "组装设定集更新prompt",
    "ProductionLog", "小说管理器",
    "加载章节内容", "计算中文字数", "提取章节标题",
    "计算短段率", "计算对话密度", "查找章节文件", "获取最新章节号",
    "提取已知角色", "规范化文件名", "安全转换为整数", "安全转换为浮点数",
    "生成文件哈希", "验证JSON文件", "截断文本", "格式化时长",
    "解析范围字符串", "合并字典", "分批处理", "查找重复项",
    "清理文本", "提取对话", "提取物品", "提取地点", "检测状态变化",
    "计算阅读时间", "格式化数字", "获取文件大小字符串", "确保目录存在",
]

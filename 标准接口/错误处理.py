"""
错误处理 — 标准错误码体系与异常处理

定义统一的错误码、错误信息、异常类。
"""

from typing import Dict, Optional

# 错误码定义
错误码定义 = {
    # 通用错误 (1000-1999)
    1000: {"message": "未知错误", "description": "未分类的错误"},
    1001: {"message": "参数错误", "description": "输入参数不符合规范"},
    1002: {"message": "文件不存在", "description": "指定的文件路径不存在"},
    1003: {"message": "文件读取失败", "description": "无法读取指定文件"},
    1004: {"message": "文件写入失败", "description": "无法写入目标文件"},
    1005: {"message": "JSON解析错误", "description": "JSON格式不正确"},
    1006: {"message": "操作超时", "description": "操作时间超过限制"},

    # 配置错误 (2000-2999)
    2000: {"message": "配置错误", "description": "配置加载或解析失败"},
    2001: {"message": "配置项不存在", "description": "请求的配置项未定义"},
    2002: {"message": "配置验证失败", "description": "配置不满足验证规则"},

    # LLM错误 (3000-3999)
    3000: {"message": "LLM调用失败", "description": "AI模型调用失败"},
    3001: {"message": "LLM响应超时", "description": "AI模型响应超时"},
    3002: {"message": "LLM响应解析失败", "description": "无法解析AI模型的响应"},
    3003: {"message": "API密钥未配置", "description": "未设置API密钥"},

    # 章节生成错误 (4000-4999)
    4000: {"message": "章节生成失败", "description": "章节内容生成失败"},
    4001: {"message": "章节不存在", "description": "指定章节的文件不存在"},
    4002: {"message": "细纲不存在", "description": "指定章节的细纲不存在"},
    4003: {"message": "字数校验失败", "description": "生成内容字数不达标"},
    4004: {"message": "章节内容为空", "description": "生成的章节内容为空"},

    # 设定集错误 (5000-5999)
    5000: {"message": "设定集加载失败", "description": "无法加载设定集文件"},
    5001: {"message": "设定集保存失败", "description": "无法保存设定集文件"},
    5002: {"message": "设定集数据验证失败", "description": "设定集数据不完整或格式错误"},

    # 审核错误 (6000-6999)
    6000: {"message": "审核未通过", "description": "内容审核未通过"},
    6001: {"message": "审核任务不存在", "description": "指定的审核任务ID不存在"},
    6002: {"message": "审核状态错误", "description": "当前审核状态不允许此操作"},
    6003: {"message": "未通过审核禁止发布", "description": "内容未通过审核，禁止输出"},

    # 优化错误 (7000-7999)
    7000: {"message": "优化执行失败", "description": "内容优化执行失败"},
    7001: {"message": "优化建议为空", "description": "没有生成任何优化建议"},

    # 系统错误 (9000-9999)
    9000: {"message": "系统内部错误", "description": "系统运行时发生未知错误"},
    9001: {"message": "内存不足", "description": "系统内存不足"},
    9002: {"message": "磁盘空间不足", "description": "磁盘空间不足"},
}


class PipelineError(Exception):
    """管道异常类"""

    def __init__(self, 错误码: int, 详细信息: str = "", 附加数据: Optional[Dict] = None):
        self.错误码 = 错误码
        self.详细信息 = 详细信息
        self.附加数据 = 附加数据

        错误信息 = 错误码定义.get(错误码, 错误码定义[1000])
        self.message = 错误信息["message"]
        super().__init__(f"[{错误码}] {self.message}: {详细信息}")

    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            "成功": False,
            "错误码": self.错误码,
            "错误信息": self.message,
            "详细信息": self.详细信息,
            "附加数据": self.附加数据,
        }


def 获取错误信息(错误码: int) -> str:
    """获取错误码对应的信息"""
    错误 = 错误码定义.get(错误码)
    if 错误:
        return f"[{错误码}] {错误['message']} - {错误['description']}"
    return f"[{错误码}] 未知错误码"


def 检查并抛出(条件: bool, 错误码: int, 详细信息: str = ""):
    """条件不满足时抛出异常"""
    if not 条件:
        raise PipelineError(错误码, 详细信息)

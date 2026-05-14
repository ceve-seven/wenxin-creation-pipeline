"""
创作辅助模块 — 从专业作家创作视角提供的辅助功能

功能说明:
  1. 角色关系图谱（可视化摘要）
  2. 情节发展建议（基于当前状态推荐下一步）
  3. 写作节奏分析（对话/动作/描写的比例分析）
  4. 创作质量指标评估
  5. 写作灵感触发
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from ..核心引擎.配置加载器 import PROJECT_ROOT, ConfigLoader
from ..核心引擎.设定集引擎 import LorebookEngine
from ..核心引擎.LLM客户端 import LLMClient
from ..核心引擎.工具函数 import 计算中文字数, 计算对话密度, 计算短段率


class WritingAssistant:
    """创作辅助模块 — 提供专业作家创作辅助功能"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.lorebook = LorebookEngine(小说名)
        self.lorebook.加载全部()
        self.llm = LLMClient(温度=0.5, 最大token=3000)

    def 获取角色关系图谱摘要(self) -> str:
        """获取角色关系图谱的文本摘要"""
        关系图谱 = self.lorebook.获取关系图谱()
        if not 关系图谱:
            return "（暂无角色关系数据）"

        行 = ["# 角色关系图谱\n"]
        for 角色, 关系 in sorted(关系图谱.items()):
            行.append(f"## {角色}")
            for 目标, 详情 in 关系.items():
                关系词 = "、".join(详情.get("关系", []))
                推断标记 = "（推断）" if 详情.get("推断") else ""
                行.append(f"- {目标}: {关系词}{推断标记}")
            行.append("")

        return "\n".join(行)

    def 获取情节发展建议(self, 当前章号: int, 详细: bool = False) -> str:
        """获取情节发展建议"""
        return self.lorebook.获取情节建议文本(当前章号, 5 if 详细 else 3)

    def 分析写作节奏(self, 章节内容: str) -> Dict[str, Any]:
        """分析章节的写作节奏

        返回:
            {"总字数": int, "中文字数": int, "对话密度": float, "短段率": float,
             "对话段数": int, "描写段数": int, "动作段数": int, "心理段数": int,
             "建议": str}
        """
        总字数 = len(章节内容)
        中文字数 = 计算中文字数(章节内容)
        对话密度 = 计算对话密度(章节内容)
        短段率 = 计算短段率(章节内容)

        # 段落类型分析
        段落 = [l.strip() for l in 章节内容.split("\n") if l.strip()]
        对话段数 = sum(1 for p in 段落 if '“' in p or '"' in p or '「' in p)
        描写段数 = sum(1 for p in 段落 if any(词 in p for 词 in ['的', '了', '着', '过', '像', '仿佛', '似乎']))
        动作段数 = sum(1 for p in 段落 if any(词 in p for 词 in ['走', '跑', '跳', '拿', '打', '冲', '抓', '推']))
        心理段数 = sum(1 for p in 段落 if any(词 in p for 词 in ['想', '觉得', '感觉', '认为', '知道', '明白']))

        # 生成建议
        建议 = []
        if 对话密度 > 0.5:
            建议.append("对话密度偏高，建议增加动作/场景描写")
        elif 对话密度 < 0.15:
            建议.append("对话密度偏低，建议增加角色对话")
        if 短段率 < 0.5:
            建议.append("短段率偏低，建议勤分段提升手机阅读体验")
        if 动作段数 < 对话段数 * 0.3:
            建议.append("动作描写不足，建议增加动作场景")

        return {
            "总字数": 总字数,
            "中文字数": 中文字数,
            "对话密度": round(对话密度, 3),
            "短段率": round(短段率, 3),
            "对话段数": 对话段数,
            "描写段数": 描写段数,
            "动作段数": 动作段数,
            "心理段数": 心理段数,
            "建议": "；".join(建议) if 建议 else "节奏良好",
        }

    def 评估章节质量(self, 章节内容: str, 章号: int) -> Dict[str, Any]:
        """评估章节质量

        使用量化指标：
        - 文学性、连贯性、设定一致性、可读性、创新性、情感共鸣
        """
        if not 章节内容:
            return {"章号": 章号, "错误": "章节内容为空"}

        # 基础统计
        节奏分析 = self.分析写作节奏(章节内容)

        # 调用LLM进行质量评估
        prompt = f"""请对以下小说章节进行6维度质量评估（1-10分）。

章节内容（前2000字）：
{章节内容[:2000]}

评估维度：
1. 文学性：语言质感、修辞丰富度、文学手法运用
2. 连贯性：章节内逻辑、前章衔接
3. 设定一致性：与世界观设定的吻合程度
4. 可读性：阅读流畅度、段落结构
5. 创新性：情节创新、表达独特
6. 情感共鸣：情绪感染力、代入感

以JSON格式输出评分（加权总分由各维度根据固定权重计算）：
{{
    "文学性": <1-10>,
    "连贯性": <1-10>,
    "设定一致性": <1-10>,
    "可读性": <1-10>,
    "创新性": <1-10>,
    "情感共鸣": <1-10>,
    "加权总分": <按权重计算>,
    "总体评价": "一句话总结",
    "改进建议": ["建议1", "建议2"]
}}

权重：文学性0.20, 连贯性0.25, 设定一致性0.20, 可读性0.15, 创新性0.10, 情感共鸣0.10"""

        llm结果 = self.llm.generate_json(prompt, timeout=120)
        if "错误" in llm结果:
            return {"章号": 章号, "错误": llm结果["错误"]}

        return {
            "章号": 章号,
            "统计": 节奏分析,
            "质量评分": {
                "文学性": llm结果.get("文学性", 5),
                "连贯性": llm结果.get("连贯性", 5),
                "设定一致性": llm结果.get("设定一致性", 5),
                "可读性": llm结果.get("可读性", 5),
                "创新性": llm结果.get("创新性", 5),
                "情感共鸣": llm结果.get("情感共鸣", 5),
            },
            "加权总分": llm结果.get("加权总分", 5.0),
            "总体评价": llm结果.get("总体评价", ""),
            "改进建议": llm结果.get("改进建议", []),
        }

    def 获取写作灵感(self, 主题: str = "") -> Dict[str, Any]:
        """获取写作灵感"""
        prompt = f"""作为一个创意写作助手，请根据主题'{主题 or '随机'}'生成一个新颖的小说创意。

以JSON格式输出：
{{
    "标题建议": ["标题1", "标题2", "标题3"],
    "一句话梗概": "用一句话概括故事核心",
    "核心冲突": "故事的核心冲突",
    "独特设定": "故事的独特设定",
    "开篇建议": "如何开篇吸引读者",
    "目标读者": "适合的读者群体",
    "创作难度": "简单/中等/困难"
}}"""

        result = self.llm.generate_json(prompt, timeout=60)
        if "错误" in result:
            return {"灵感": "暂时无法生成", "错误": result["错误"]}
        return result

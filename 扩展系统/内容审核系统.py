"""
内容审核系统 — 多层次内容质量与合规性约束机制

审核体系:
  自动审核：
    1. 内容合规性（敏感词/红线检查）
    2. 设定一致性（与世界观设定对比）
    3. 逻辑合理性（情节逻辑检查）
    4. 格式正确性（排版/标点/段落规范）
    5. 完整性（字数/章节结构）

  人工审核：
    1. 审核标准明确
    2. 操作流程清晰（通过/驳回/部分采纳）
    3. 审核状态标记
    4. 版本控制
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from ..核心引擎.配置加载器 import PROJECT_ROOT, ConfigLoader
from ..核心引擎.LLM客户端 import LLMClient
from ..核心引擎.工具函数 import 计算中文字数, 提取章节标题
from ..配置管理.小说配置管理器 import 小说配置管理器


class ContentReviewSystem:
    """内容审核系统 — 多层次自动+人工审核

    使用小说级独立审核配置（敏感词库、红线规则等）
    """

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.llm = LLMClient(温度=0.3)
        self.小说配置管理器 = 小说配置管理器(小说名)

        # 从小说级独立配置加载敏感词库和红线规则
        审核配置 = self.小说配置管理器.获取审核配置()
        自动审核 = 审核配置.get("自动审核", {})

        self.敏感词库 = 自动审核.get("敏感词库", [
            "法轮", "六四", "天安门", "藏独", "疆独", "台独",
        ])

        raw_rules = 自动审核.get("红线规则", [])
        self.红线规则 = [re.compile(r) for r in raw_rules] if raw_rules else [
            re.compile(r'(?:性[行交]|肉[欲体]|[露裸][体乳]|[淫荡]|[叫床])'),
            re.compile(r'(?:吸[毒粉]|贩[毒]|制[毒])'),
            re.compile(r'(?:碎[尸]|凌[迟]|虐[杀]|分[尸])'),
        ]

    def 刷新小说级配置(self):
        """重新加载小说级审核配置（敏感词库/红线规则）"""
        审核配置 = self.小说配置管理器.获取审核配置(刷新=True)
        自动审核 = 审核配置.get("自动审核", {})
        raw_敏感词 = 自动审核.get("敏感词库")
        if raw_敏感词:
            self.敏感词库 = list(raw_敏感词)
        raw_红线 = 自动审核.get("红线规则")
        if raw_红线:
            self.红线规则 = [re.compile(r) for r in raw_红线]

    def 设置敏感词库(self, 词库: List[str]):
        """设置自定义敏感词库"""
        self.敏感词库 = 词库

    def 设置红线规则(self, 规则: List[str]):
        """设置自定义红线规则"""
        self.红线规则 = [re.compile(r) for r in 规则]

    def 自动审核(self, 章节内容: str, 章号: int) -> Dict[str, Any]:
        """执行自动审核（五项检查）

        返回:
            {"通过": bool, "维度结果": {...}, "问题列表": [...], "总分": float}
        """
        if not 章节内容:
            return {"通过": False, "错误": "章节内容为空"}

        维度结果 = {
            "内容合规性": self._检查合规性(章节内容),
            "设定一致性": self._检查设定一致性(章节内容),
            "逻辑合理性": self._检查逻辑合理性(章节内容),
            "格式正确性": self._检查格式(章节内容),
            "完整性": self._检查完整性(章节内容, 章号),
        }

        问题列表 = []
        for 维度, 结果 in 维度结果.items():
            if not 结果.get("通过", True):
                问题列表.extend([f"[{维度}] {p}" for p in 结果.get("问题", [])])

        # 计算通过率
        通过维度 = sum(1 for v in 维度结果.values() if v.get("通过", False))
        总分 = 通过维度 / len(维度结果) * 100 if 维度结果 else 0

        return {
            "通过": 总分 >= 70,
            "维度结果": 维度结果,
            "问题列表": 问题列表,
            "通过率": round(总分, 1),
            "审核时间": datetime.now().isoformat(),
        }

    def _检查合规性(self, 内容: str) -> Dict:
        """检查内容合规性"""
        问题 = []

        # 敏感词检查
        for 词 in self.敏感词库:
            if 词 in 内容:
                问题.append(f"命中敏感词: {词}")

        # 红线规则检查
        for i, pattern in enumerate(self.红线规则):
            matches = pattern.findall(内容)
            if matches:
                问题.append(f"命中红线规则{i+1}: {matches[0]}")

        return {"通过": len(问题) == 0, "问题": 问题}

    def _检查设定一致性(self, 内容: str) -> Dict:
        """检查设定一致性（基于正则初步判断）"""
        问题 = []

        # 检查禁用词
        写作风格 = self.config.get("创作风格") or {}
        禁用词 = 写作风格.get("禁用词", [])
        for 词 in 禁用词:
            if 词 in 内容[:500]:  # 只检查前500字
                问题.append(f"使用禁用词: {词}")

        return {"通过": len(问题) == 0, "问题": 问题}

    def _检查逻辑合理性(self, 内容: str) -> Dict:
        """检查逻辑合理性（基础模式检测）"""
        问题 = []

        # 检测可能的逻辑矛盾
        if "同时" in 内容[:200] and "却" in 内容[:200]:
            pass  # 不一定是矛盾

        # 检测时间线跳跃
        时间词 = re.findall(r'(?:第二天|次日|一周后|一个月后|一年后)', 内容)
        if len(时间词) > 3:
            问题.append("时间跳跃过于频繁")

        return {"通过": len(问题) == 0, "问题": 问题}

    def _检查格式(self, 内容: str) -> Dict:
        """检查格式正确性"""
        问题 = []
        lines = 内容.strip().split("\n")
        if not lines:
            问题.append("空内容")
            return {"通过": False, "问题": 问题}

        # 检查标题
        if not any(l.strip().startswith("#") for l in lines[:3]):
            问题.append("缺少章节标题")

        # 检查段落长度
        段落 = [l for l in lines if l.strip()]
        长段 = sum(1 for p in 段落 if len(p) > 200)
        if 段落 and 长段 / len(段落) > 0.3:
            问题.append(f"长段落比例过高: {长段}/{len(段落)}")

        # 检查对话引号
        对话行 = [l for l in 段落 if '"' in l]
        for l in 对话行[:10]:
            if l.count('"') % 2 != 0:
                问题.append("对话引号不配对")
                break

        return {"通过": len(问题) == 0, "问题": 问题}

    def _检查完整性(self, 内容: str, 章号: int) -> Dict:
        """检查章节完整性"""
        问题 = []
        字数 = len(内容)
        cfg = self.config.get_all(章号)
        最少字数 = cfg.get("小说", {}).get("单章最少字数", 2880)
        最多字数 = cfg.get("小说", {}).get("单章最多字数", 3520)

        if 字数 < 最少字数:
            问题.append(f"字数不足: {字数} < {最少字数}")
        elif 字数 > 最多字数:
            问题.append(f"字数超限: {字数} > {最多字数}")

        if 字数 < 100:
            问题.append("内容过短，可能只有标题")

        return {"通过": len(问题) == 0, "问题": 问题}

    def LLM深度审核(self, 章节内容: str, 章号: int) -> Dict[str, Any]:
        """使用LLM进行深度审核"""
        prompt = f"""作为资深网文审核员，请对以下章节进行全面审核。

【章节内容摘要】
{章节内容[:3000]}

【审核维度】
1. 内容合规性：政治敏感、色情、暴力、违规内容
2. 设定一致性：是否符合作品世界观设定
3. 逻辑合理性：情节发展是否有逻辑矛盾
4. 格式规范性：排版、标点、段落是否规范
5. 内容质量：文笔、节奏、可读性

【输出格式】
严格以JSON格式输出：
{{
    "合规性": {{"通过": true/false, "问题": ["问题列表"]}},
    "设定一致性": {{"通过": true/false, "问题": ["问题列表"]}},
    "逻辑合理性": {{"通过": true/false, "问题": ["问题列表"]}},
    "格式规范性": {{"通过": true/false, "问题": ["问题列表"]}},
    "内容质量": {{"评分": 1-10, "评价": "评价", "问题": ["问题列表"]}},
    "总体通过": true/false,
    "建议": ["改进建议"]
}}"""

        result = self.llm.generate_json(prompt, timeout=180)
        if "错误" in result:
            return {"章号": 章号, "通过": False, "错误": result["错误"]}

        总体通过 = result.get("总体通过", False)
        return {
            "章号": 章号,
            "通过": 总体通过,
            "LLM结果": result,
            "审核类型": "LLM深度审核",
        }

    def 全流程审核(self, 章节内容: str, 章号: int) -> Dict[str, Any]:
        """全流程审核：自动审核 -> LLM深度审核 -> 综合判断"""
        # 第一步：自动审核
        自动结果 = self.自动审核(章节内容, 章号)

        # 第二步：LLM深度审核
        LLM结果 = self.LLM深度审核(章节内容, 章号)

        # 综合判断
        所有问题 = 自动结果.get("问题列表", [])
        if LLM结果.get("LLM结果"):
            for 维度, 数据 in LLM结果["LLM结果"].items():
                if isinstance(数据, dict) and not 数据.get("通过", True):
                    所有问题.extend([f"[{维度}] {p}" for p in 数据.get("问题", [])])

        自动通过 = 自动结果.get("通过", False)
        LLM通过 = LLM结果.get("通过", True)

        return {
            "章号": 章号,
            "总体通过": 自动通过 and LLM通过,
            "自动审核": {"通过": 自动通过, "通过率": 自动结果.get("通过率", 0)},
            "LLM审核": {"通过": LLM通过},
            "问题列表": 所有问题,
            "问题数": len(所有问题),
            "审核时间": datetime.now().isoformat(),
        }

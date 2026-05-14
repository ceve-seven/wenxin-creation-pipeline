"""
配置加载器 — 四层配置覆盖体系

配置优先级（从低到高）:
  1. 默认配置（硬编码）
  2. 小说级别配置（小说配置.json）
  3. 单章覆盖配置（单章覆盖配置.json）
  4. 运行时动态配置（API调用时传入）

新增特性:
  - 创作风格配置项（风格设定、叙事视角、节奏控制等）
  - 配置热加载与变更监听
  - 配置版本追踪
  - 配置差异对比
  - 量化评估指标体系
"""

import json
import os
from pathlib import Path
from copy import deepcopy
from datetime import datetime
from typing import Dict, Any, Optional, Union, List, Tuple

# 项目根路径
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 配置版本
CONFIG_VERSION = "3.0"

# ====== 默认配置（硬编码层）—— 全面升级版 ======

DEFAULT_CONFIG = {
    "_meta": {
        "version": CONFIG_VERSION,
        "last_modified": "",
        "source": "默认配置",
        "配置说明": "文心创世·小说生成管道 v3.0 默认配置",
    },
    "小说": {
        "单章目标字数": 3200,
        "单章最少字数": 2880,
        "单章最多字数": 3520,
        "第一章目标字数": 3200,
        "总章数": 1200,
        "总字数目标": 3500000,
        "字数容差百分比": 10,
        "卷数": 10,
        "当前卷号": 1,
        "状态": "planning",
        "系列": {
            "所属系列": "",
            "系列排序": 1,
            "系列总数量": 1,
            "系列世界观": "",
        },
    },
    "创作风格": {
        "基调": "爽文",
        "叙事视角": "第三人称有限视角",
        "叙事风格": {
            "文风": "简洁直接，网文化",
            "段落风格": "勤分段，段落间空行，多短句",
            "句法多样性": "长短句交替，状语前置，承前省",
            "描写风格": "画面感优先，适度留白",
        },
        "节奏控制": {
            "对话密度目标": 0.35,
            "动作场景比例": 0.30,
            "章节开头风格": "冲突开场，不铺垫",
            "章节结尾风格": "悬念钩子收尾",
            "文戏间隔": "每5章至少1章纯文戏",
        },
        "禁用词": [],
        "偏好词": [],
        "风格参考": {
            "参考作家": [],
            "参考作品": [],
            "风格标签": [],
        },
    },
    "生成参数": {
        "模型": "deepseek-chat",
        "温度": 0.8,
        "TopP": 0.9,
        "最大token": 4000,
        "并行数": 3,
        "失败重试": True,
        "最大重试次数": 2,
        "超时秒": 300,
        "输出格式": "md",
    },
    "质检规则": {
        "启用": True,
        "质检通过分数": 6,
        "失败自动重生成": False,
        "交叉检查间隔章数": 10,
        "全局扫描间隔章数": 20,
        "字数检查": True,
        "人名一致性": True,
        "钩子检查": True,
        "节奏检查": True,
        "设定一致性检查": True,
        "合规性检查": True,
    },
    "评价规则": {
        "启用": True,
        "单章评价": True,
        "合集评价间隔章数": 10,
        "合计评价间隔章数": 100,
        "钩子健康度检查": True,
        "钩子过期阈值章数": 10,
        "报告输出": True,
        "报告格式": "md",
    },
    "设定集自动同步": {
        "启用": True,
        "正则提取": True,
        "新人物流量阈值": 2,
        "新人物最小字数": 2,
        "新人物最大字数": 4,
        "状态关键词检测": True,
        "钩子自动推进检测": True,
        "配置自动更新": False,
        "LLM深度提取": False,
        "LLM深度提取间隔章数": 5,
        "物品最小字数": 2,
        "物品最大字数": 8,
        "物品出现阈值": 2,
        "地点出现阈值": 3,
    },
    "优化系统": {
        "启用": True,
        "自动触发": False,
        "手动触发": True,
        "触发时机": "生成后",
        "多因素决策": {
            "启用": True,
            "因素列表": [
                {"名称": "内容质量评估", "权重": 0.30, "描述": "基于评价引擎的量化评分"},
                {"名称": "风格一致性", "权重": 0.20, "描述": "与创作风格配置的匹配程度"},
                {"名称": "读者偏好分析", "权重": 0.15, "描述": "基于历史评价数据的偏好推断"},
                {"名称": "叙事节奏", "权重": 0.15, "描述": "冲突密度、钩子推进频率等节奏指标"},
                {"名称": "设定一致性", "权重": 0.10, "描述": "与世界观设定的吻合程度"},
                {"名称": "合规安全性", "权重": 0.10, "描述": "内容合规与红线检查"},
            ],
        },
        "单章优化": {
            "启用": True,
            "评价维度": [
                {"名称": "语言表达", "权重": 2.0, "描述": "用词准确性、句式多样性、修辞效果"},
                {"名称": "情节合理性", "权重": 2.5, "描述": "因果逻辑、事件推进、冲突设计"},
                {"名称": "人物塑造", "权重": 2.0, "描述": "性格一致性、行为动机、成长弧线"},
                {"名称": "场景描写", "权重": 1.5, "描述": "画面感、氛围营造、感官细节"},
                {"名称": "对话自然度", "权重": 1.0, "描述": "对话推动剧情、反映角色性格"},
                {"名称": "悬念节奏", "权重": 1.5, "描述": "章尾钩子、中段悬念密度、透气节奏"},
                {"名称": "设定一致性", "权重": 1.5, "描述": "世界观适配、术语转译、设定不冲突"},
                {"名称": "合规安全性", "权重": 1.0, "描述": "禁用词规避、内容合规、审核标准符合"},
            ],
            "自动应用简单修改": False,
            "简单修改阈值": 0.8,
            "复杂修改标记待确认": True,
        },
        "合集优化": {
            "启用": True,
            "触发间隔章数": 10,
            "评价维度": [
                {"名称": "整体叙事结构", "权重": 3.0, "描述": "章节安排合理性、起承转合完整性"},
                {"名称": "人物发展连贯性", "权重": 2.5, "描述": "性格一致性保持、成长弧线合理性"},
                {"名称": "情节逻辑一致性", "权重": 2.5, "描述": "因果关系清晰、伏笔回收及时"},
                {"名称": "风格统一性", "权重": 2.0, "描述": "语言风格一致、叙事视角稳定"},
                {"名称": "节奏控制", "权重": 2.0, "描述": "冲突密度合理、紧张与舒缓交替"},
                {"名称": "世界观一致性", "权重": 1.5, "描述": "设定不自相矛盾、力量体系稳定"},
                {"名称": "读者体验", "权重": 1.5, "描述": "阅读门槛适中、情绪共鸣强度"},
            ],
            "冲突检测": True,
            "自动生成报告": True,
        },
        "修改痕迹": {
            "保留原始版本": True,
            "差异记录格式": "json",
            "差异高亮标记": ["新增", "删除", "修改", "待确认"],
            "记录元数据": ["时间戳", "操作人", "修改依据", "关联参考文件"],
        },
    },
    "审核规则": {
        "启用": True,
        "审核流程": ["待审核", "审核中", "已通过", "已驳回", "部分采纳"],
        "审核节点": ["系统自动审核", "作者初审", "终审确认"],
        "记录审核意见": True,
        "强制审核通过率": 0.7,
    },
    "管道参数": {
        "携带前情章数": 3,
        "设定集注入模式": "摘要优先",
        "启用章节摘要循环": True,
        "输出格式": "md",
        "生成模式": "修改优先",
        "启用人工审核确认": True,
        "审核确认后输出": True,
    },
    "主题设置": {
        "当前主题": "",
        "主题库路径": "",
        "自动推荐主题": False,
        "主题轮换间隔章数": 50,
    },
    "世界观扩展": {
        "启用": True,
        "扩展深度": "三部曲",
        "自动生成设定": True,
        "系列一致性检查": True,
    },
    "内容审核": {
        "启用": True,
        "自动审核": True,
        "人工审核": True,
        "审核标准": ["内容合规性", "设定一致性", "逻辑合理性", "格式正确性", "完整性"],
        "敏感词库": [],
        "红线规则": [],
    },
    "量化指标": {
        "启用": True,
        "指标维度": [
            {"名称": "文学性", "权重": 0.20, "描述": "语言质感、修辞丰富度、文学手法运用"},
            {"名称": "连贯性", "权重": 0.25, "描述": "章节衔接、情节连贯、逻辑自洽"},
            {"名称": "设定一致性", "权重": 0.20, "描述": "世界观、人物、力量体系一致性"},
            {"名称": "可读性", "权重": 0.15, "描述": "阅读流畅度、段落结构、信息密度"},
            {"名称": "创新性", "权重": 0.10, "描述": "情节创新、设定新颖、表达独特"},
            {"名称": "情感共鸣", "权重": 0.10, "描述": "情绪感染力、角色共情、代入感"},
        ],
    },
    "发布设置": {
        "启用自动发布": False,
        "需要人工审核确认": True,
        "发布平台": "",
    },
}

# 配置验证规则
VALIDATION_RULES = {
    "小说": {
        "单章目标字数": {"type": int, "min": 1000, "max": 50000},
        "单章最少字数": {"type": int, "min": 500, "max": 5000},
        "单章最多字数": {"type": int, "min": 1000, "max": 60000},
        "总章数": {"type": int, "min": 1, "max": 5000},
        "字数容差百分比": {"type": int, "min": 0, "max": 50},
        "卷数": {"type": int, "min": 1, "max": 100},
        "状态": {"type": str, "allowed": ["planning", "production", "paused", "completed"]},
    },
    "生成参数": {
        "温度": {"type": float, "min": 0.0, "max": 2.0},
        "TopP": {"type": float, "min": 0.0, "max": 1.0},
        "最大token": {"type": int, "min": 100, "max": 128000},
        "并行数": {"type": int, "min": 1, "max": 20},
        "最大重试次数": {"type": int, "min": 0, "max": 10},
    },
    "创作风格": {
        "对话密度目标": {"type": float, "min": 0.0, "max": 1.0},
        "动作场景比例": {"type": float, "min": 0.0, "max": 1.0},
    },
}


def 深合并配置(base: Dict[str, Any], override: Dict[str, Any], path: str = "") -> Tuple[Dict[str, Any], List[str]]:
    """递归合并字典（字典递归合并，列表/标量替换）

    返回: (合并结果, 警告列表)
    """
    warnings = []
    result = deepcopy(base)

    for key, value in override.items():
        current_path = f"{path}.{key}" if path else key

        if key in result:
            if isinstance(result[key], dict) and isinstance(value, dict):
                merged, sub_warnings = 深合并配置(result[key], value, current_path)
                result[key] = merged
                warnings.extend(sub_warnings)
            elif isinstance(result[key], list) and isinstance(value, list):
                result[key] = deepcopy(value)
            else:
                if type(result[key]) != type(value):
                    warnings.append(f"类型转换: {current_path} {type(result[key]).__name__} -> {type(value).__name__}")
                result[key] = deepcopy(value)
        else:
            result[key] = deepcopy(value)

    return result, warnings


def 验证配置(config: Dict[str, Any], rules: Dict = VALIDATION_RULES) -> List[str]:
    """验证配置的类型和范围约束"""
    errors = []

    def validate_section(section_name: str, section_data: dict, section_rules: dict):
        for key, rule in section_rules.items():
            if key in section_data:
                value = section_data[key]
                cfg_path = f"{section_name}.{key}"

                if not isinstance(value, rule["type"]):
                    errors.append(f"类型错误 {cfg_path}: 期望 {rule['type'].__name__}, 实际 {type(value).__name__}")
                    continue

                if rule["type"] in (int, float):
                    if "min" in rule and value < rule["min"]:
                        errors.append(f"范围错误 {cfg_path}: {value} < 最小值 {rule['min']}")
                    if "max" in rule and value > rule["max"]:
                        errors.append(f"范围错误 {cfg_path}: {value} > 最大值 {rule['max']}")

                if "allowed" in rule and value not in rule["allowed"]:
                    errors.append(f"枚举错误 {cfg_path}: {value} 不在允许列表 {rule['allowed']}")

    for section_name, section_rules in rules.items():
        if section_name in config:
            validate_section(section_name, config[section_name], section_rules)

    return errors


class ConfigLoader:
    """四层配置加载器（默认 -> 小说级 -> 章级 -> 运行时）"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self._小说配置 = None
        self._单章覆盖 = None
        self._warnings = []
        self._变更历史 = []

    @property
    def 小说配置路径(self) -> Path:
        theme_path = self.小说目录 / f"{self.小说名}_小说配置.json"
        if theme_path.exists():
            return theme_path
        return self.小说目录 / "小说配置.json"

    @property
    def 单章覆盖路径(self) -> Path:
        theme_path = self.小说目录 / f"{self.小说名}_单章覆盖配置.json"
        if theme_path.exists():
            return theme_path
        return self.小说目录 / "单章覆盖配置.json"

    @property
    def warnings(self) -> List[str]:
        return self._warnings

    @property
    def 变更历史记录(self) -> List[Dict]:
        return self._变更历史

    def _load_json(self, path: Path) -> Dict[str, Any]:
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError as e:
                self._warnings.append(f"JSON解析错误 {path}: {e}")
                return {}
        return {}

    def load_小说配置(self) -> Dict[str, Any]:
        if self._小说配置 is None:
            self._小说配置 = self._load_json(self.小说配置路径)
            if self._小说配置:
                if "_meta" not in self._小说配置:
                    self._小说配置["_meta"] = {}
                self._小说配置["_meta"].update({
                    "version": CONFIG_VERSION,
                    "last_modified": datetime.now().isoformat(),
                    "source": "小说配置.json",
                })
            if not self._小说配置:
                self._warnings.append(f"警告: 小说配置不存在 {self.小说配置路径}，使用默认值")
        return self._小说配置

    def load_单章覆盖(self) -> Dict[str, Any]:
        if self._单章覆盖 is None:
            self._单章覆盖 = self._load_json(self.单章覆盖路径)
        return self._单章覆盖

    def get_all(self, 章号: Optional[int] = None, 运行时覆盖: Optional[Dict] = None) -> Dict[str, Any]:
        """
        获取完整合并配置，四层覆盖优先级：
        1. 运行时覆盖 (最高优先级)
        2. 单章覆盖 (章级)
        3. 小说配置 (小说级)
        4. 默认值 (硬编码)
        """
        self._warnings = []
        config = deepcopy(DEFAULT_CONFIG)

        novel_cfg = self.load_小说配置()
        if novel_cfg:
            config, merge_warnings = 深合并配置(config, novel_cfg)
            self._warnings.extend(merge_warnings)

        if 章号 is not None:
            overrides = self.load_单章覆盖()
            章覆盖 = overrides.get("章覆盖", {})
            ch_key = f"第{章号:03d}章"
            if ch_key in 章覆盖:
                config, merge_warnings = 深合并配置(config, 章覆盖[ch_key])
                self._warnings.extend(merge_warnings)

            if 章号 <= 3:
                first3_overrides = overrides.get("前三章覆盖", {})
                if first3_overrides:
                    config, merge_warnings = 深合并配置(config, first3_overrides)
                    self._warnings.extend(merge_warnings)

        if 运行时覆盖:
            config, merge_warnings = 深合并配置(config, 运行时覆盖)
            self._warnings.extend(merge_warnings)

        validation_errors = 验证配置(config)
        self._warnings.extend(validation_errors)

        return config

    def get_all_modify(self, 章号: Optional[int] = None, 运行时覆盖: Optional[Dict] = None) -> Dict[str, Any]:
        """获取修改模式的配置（修改覆盖优先于普通覆盖）"""
        config = self.get_all(章号, 运行时覆盖)
        小说配置 = self.load_小说配置()
        modify_override = 小说配置.get("修改覆盖", {})
        if modify_override:
            config, merge_warnings = 深合并配置(config, modify_override)
            self._warnings.extend(merge_warnings)
        return config

    def get(self, key: str, 章号: Optional[int] = None, default: Any = None, 运行时覆盖: Optional[Dict] = None) -> Any:
        """获取单个配置项，支持点路径如 '生成参数.温度'"""
        config = self.get_all(章号, 运行时覆盖)
        keys = key.split(".")
        value = config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    def 获取配置差异(self, 旧配置: Dict, 新配置: Dict) -> Dict[str, Any]:
        """比较两个配置版本的差异"""
        diffs = {}
        for section in set(list(旧配置.keys()) + list(新配置.keys())):
            if section.startswith("_"):
                continue
            old_val = 旧配置.get(section)
            new_val = 新配置.get(section)
            if old_val != new_val:
                diffs[section] = {"旧值": old_val, "新值": new_val}
        return diffs

    def 刷新配置(self):
        """强制重新加载所有配置"""
        self._小说配置 = None
        self._单章覆盖 = None
        self._warnings = []

    def 记录变更(self, 变更说明: str, 变更人: str = "系统"):
        """记录配置变更"""
        self._变更历史.append({
            "时间": datetime.now().isoformat(),
            "变更说明": 变更说明,
            "变更人": 变更人,
        })

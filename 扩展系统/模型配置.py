"""
模型配置 — API密钥管理与多模型切换系统

功能:
  1. DeepSeek API密钥集成（默认模型）
  2. 多模型添加/切换/删除
  3. 模型参数配置（温度/最大token/top_p）
  4. 持久化保存模型配置
  5. 一键切换到任意已配置模型
"""

import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from ..核心引擎.配置加载器 import PROJECT_ROOT


# 默认DeepSeek模型配置
DEEPSEEK_CONFIG = {
    "显示名称": "DeepSeek Chat",
    "模型ID": "deepseek-chat",
    "API地址": "https://api.deepseek.com/v1",
    "需要API密钥": True,
    "默认温度": 0.8,
    "默认最大token": 4000,
    "默认TopP": 0.9,
    "描述": "DeepSeek官方API，性价比高，适合长文生成",
}

# 预设模型库
预设模型库 = {
    "deepseek-chat": {
        "显示名称": "DeepSeek Chat",
        "模型ID": "deepseek-chat",
        "API地址": "https://api.deepseek.com/v1",
        "需要API密钥": True,
        "默认温度": 0.8,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "DeepSeek官方API，性价比高",
    },
    "deepseek-reasoner": {
        "显示名称": "DeepSeek Reasoner",
        "模型ID": "deepseek-reasoner",
        "API地址": "https://api.deepseek.com/v1",
        "需要API密钥": True,
        "默认温度": 0.7,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "DeepSeek推理模型，适合复杂逻辑",
    },
    "gpt-4o": {
        "显示名称": "GPT-4o",
        "模型ID": "gpt-4o",
        "API地址": "https://api.openai.com/v1",
        "需要API密钥": True,
        "默认温度": 0.8,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "OpenAI旗舰模型，综合能力最强",
    },
    "gpt-4o-mini": {
        "显示名称": "GPT-4o Mini",
        "模型ID": "gpt-4o-mini",
        "API地址": "https://api.openai.com/v1",
        "需要API密钥": True,
        "默认温度": 0.8,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "轻量快速，性价比之选",
    },
    "claude-3-sonnet": {
        "显示名称": "Claude 3 Sonnet",
        "模型ID": "claude-3-sonnet-20240229",
        "API地址": "https://api.anthropic.com/v1",
        "需要API密钥": True,
        "默认温度": 0.8,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "Anthropic Claude，细腻描写能力强",
    },
    "custom": {
        "显示名称": "自定义模型",
        "模型ID": "",
        "API地址": "",
        "需要API密钥": True,
        "默认温度": 0.8,
        "默认最大token": 4000,
        "默认TopP": 0.9,
        "描述": "添加你自己的模型",
    },
}

# 模型配置文件路径
模型配置路径 = PROJECT_ROOT / "配置模板" / "模型配置.json"


def _加载模型配置() -> Dict:
    """加载模型配置文件"""
    if 模型配置路径.exists():
        try:
            with open(模型配置路径, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    # 默认配置
    api_key = os.environ.get("NOVEL_API_KEY", "")
    return {
        "当前模型": "deepseek-chat",
        "API密钥": {
            "deepseek-chat": api_key,
        },
        "自定义模型": [],
        "激活的密钥": api_key,
    }


def _保存模型配置(配置: Dict):
    模型配置路径.parent.mkdir(parents=True, exist_ok=True)
    with open(模型配置路径, "w", encoding="utf-8") as f:
        json.dump(配置, f, ensure_ascii=False, indent=2)


class 模型管理器:
    """模型管理器 — 管理API密钥和多模型切换"""

    def __init__(self):
        self.配置 = _加载模型配置()
        self._当前模型ID = self.配置.get("当前模型", "deepseek-chat")
        self._API密钥 = self.配置.get("API密钥", {})
        self._自定义模型 = self.配置.get("自定义模型", [])

    @property
    def 当前模型(self) -> str:
        return self._当前模型ID

    @property
    def 当前模型信息(self) -> Dict:
        预设 = 预设模型库.get(self._当前模型ID, {})
        if 预设:
            return 预设
        for m in self._自定义模型:
            if m.get("模型ID") == self._当前模型ID:
                return m
        return 预设模型库["deepseek-chat"]

    @property
    def 当前API密钥(self) -> str:
        return self.配置.get("激活的密钥", "")

    def 获取所有可用模型(self) -> List[Dict]:
        """获取所有可用模型列表（预设+自定义）"""
        结果 = []
        for mid, info in 预设模型库.items():
            if mid == "custom":
                continue
            is_active = mid == self._当前模型ID
            结果.append({
                "模型ID": mid,
                "显示名称": info["显示名称"],
                "描述": info["描述"],
                "当前": is_active,
                "已配置密钥": bool(self._API密钥.get(mid)),
            })
        for m in self._自定义模型:
            is_active = m.get("模型ID") == self._当前模型ID
            结果.append({
                "模型ID": m["模型ID"],
                "显示名称": m["显示名称"],
                "描述": m.get("描述", "自定义模型"),
                "当前": is_active,
                "已配置密钥": bool(self._API密钥.get(m["模型ID"])),
            })
        return 结果

    def 切换模型(self, 模型ID: str) -> bool:
        """切换到指定模型"""
        if 模型ID in 预设模型库 or any(m.get("模型ID") == 模型ID for m in self._自定义模型):
            self._当前模型ID = 模型ID
            self.配置["当前模型"] = 模型ID
            self.配置["激活的密钥"] = self._API密钥.get(模型ID, self.配置.get("激活的密钥", ""))
            _保存模型配置(self.配置)
            # 同步环境变量
            os.environ["NOVEL_API_KEY"] = self.配置["激活的密钥"]
            os.environ["NOVEL_API_BASE"] = self.当前模型信息.get("API地址", "https://api.deepseek.com/v1")
            return True
        return False

    def 设置API密钥(self, 模型ID: str, 密钥: str):
        """为指定模型设置API密钥"""
        self._API密钥[模型ID] = 密钥
        self.配置["API密钥"] = self._API密钥
        if 模型ID == self._当前模型ID:
            self.配置["激活的密钥"] = 密钥
            os.environ["NOVEL_API_KEY"] = 密钥
        _保存模型配置(self.配置)

    def 添加自定义模型(self, 显示名称: str, 模型ID: str,
                       API地址: str, 描述: str = "") -> bool:
        """添加自定义模型"""
        if any(m.get("模型ID") == 模型ID for m in self._自定义模型):
            return False
        if 模型ID in 预设模型库:
            return False
        self._自定义模型.append({
            "显示名称": 显示名称,
            "模型ID": 模型ID,
            "API地址": API地址,
            "描述": 描述 or "自定义模型",
            "需要API密钥": True,
            "默认温度": 0.8,
            "默认最大token": 4000,
            "默认TopP": 0.9,
        })
        self.配置["自定义模型"] = self._自定义模型
        _保存模型配置(self.配置)
        return True

    def 删除自定义模型(self, 模型ID: str) -> bool:
        """删除自定义模型"""
        before = len(self._自定义模型)
        self._自定义模型 = [m for m in self._自定义模型 if m.get("模型ID") != 模型ID]
        if len(self._自定义模型) < before:
            self.配置["自定义模型"] = self._自定义模型
            if self._当前模型ID == 模型ID:
                self.切换模型("deepseek-chat")
            _保存模型配置(self.配置)
            return True
        return False

    def 获取模型参数(self, 模型ID: str) -> Dict:
        """获取模型运行参数"""
        info = 预设模型库.get(模型ID) or next(
            (m for m in self._自定义模型 if m.get("模型ID") == 模型ID),
            预设模型库["deepseek-chat"],
        )
        return {
            "模型": 模型ID,
            "温度": info.get("默认温度", 0.8),
            "最大token": info.get("默认最大token", 4000),
            "top_p": info.get("默认TopP", 0.9),
            "api_base": info.get("API地址", "https://api.deepseek.com/v1"),
        }

    def 导出统计(self) -> Dict:
        """导出模型使用统计"""
        return {
            "当前模型": self.当前模型信息.get("显示名称", self._当前模型ID),
            "可用模型数": len(self.获取所有可用模型()),
            "自定义模型数": len(self._自定义模型),
            "已配置密钥模型数": sum(1 for k in self._API密钥 if self._API密钥[k]),
        }

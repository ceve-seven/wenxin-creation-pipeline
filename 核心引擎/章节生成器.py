"""
章节生成器 — 核心章节生成引擎

基于细纲、设定集、创作风格，通过LLM生成小说章节内容。

功能:
  1. 单章生成（带细纲/设定/风格控制）
  2. 批量生成（多章连发）
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from .配置加载器 import ConfigLoader, PROJECT_ROOT
from .设定集引擎 import LorebookEngine
from .LLM客户端 import LLMClient
from .细纲管理器 import OutlineManager
from .提示词模板 import 组装章节prompt
from .工具函数 import 计算中文字数, 获取最新章节号


class ChapterGenerator:
    """章节生成器 — 核心生成引擎"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.lorebook = LorebookEngine(小说名)
        self.outline = OutlineManager(小说名)
        self.章节目录 = self.小说目录 / "产出" / "章节"
        self.章节目录.mkdir(parents=True, exist_ok=True)

    def _构建LLM(self, 温度: Optional[float] = None,
                 最大字数: Optional[int] = None) -> LLMClient:
        """根据配置和运行时参数构建LLM客户端"""
        生成参数 = self.config.get("生成参数") or {}
        return LLMClient(
            模型=生成参数.get("模型", "deepseek-chat"),
            温度=温度 if 温度 is not None else 生成参数.get("温度", 0.8),
            最大token=最大字数 or 生成参数.get("最大token", 4000),
            top_p=生成参数.get("TopP", 0.9),
        )

    def generate_单章(self, 章号: int, 温度: Optional[float] = None,
                      最大字数: Optional[int] = None,
                      运行时覆盖: Optional[Dict] = None) -> Dict:
        """生成单章小说内容

        参数:
            章号: 章节号
            温度: 可选，覆盖默认温度
            最大字数: 可选，覆盖默认最大token数
            运行时覆盖: 可选，运行时配置覆盖

        返回:
            {"成功": bool, "章号": int, "标题": str, "字数": int,
             "文件路径": str, "错误": str (失败时)}
        """
        try:
            llm = self._构建LLM(温度, 最大字数)

            # 获取细纲
            章细纲 = self.outline.get_chapter(章号) or {}
            章标题 = 章细纲.get("标题", f"第{章号}章")
            细纲事件 = 章细纲.get("核心事件", 章细纲.get("事件", ""))
            细纲目标 = 章细纲.get("目标", "")

            # 获取设定集摘要
            self.lorebook.加载全部()
            设定摘要 = self.lorebook.生成摘要(max_chars=2000)

            # 获取前情摘要（最近3章）
            前情 = self._获取前情摘要(章号, 3)

            # 获取配置
            全部配置 = self.config.get_all(章号)
            if 运行时覆盖:
                from .配置加载器 import 深合并配置
                全部配置, _ = 深合并配置(全部配置, 运行时覆盖)

            写作风格 = 全部配置.get("创作风格", {})
            小说配置 = 全部配置

            # 获取全部细纲用于全局视图
            全部细纲 = self.outline.get_all()

            # 构建prompt
            prompt = 组装章节prompt(
                小说名=self.小说名,
                章号=章号,
                章标题=章标题,
                细纲事件=细纲事件,
                细纲目标=细纲目标,
                设定集摘要=设定摘要,
                前情摘要=前情,
                写作风格=写作风格,
                小说配置=小说配置,
                小说简介=self._获取小说简介(),
                全部细纲=全部细纲,
            )

            # 调用LLM生成
            内容 = llm.generate(prompt, timeout=60)
            if not 内容 or 内容.startswith("[生成失败"):
                return {"成功": False, "错误": "LLM生成返回空内容", "章号": 章号}

            # 提取标题
            最终标题 = self._提取生成标题(内容) or 章标题

            # 保存文件
            文件路径 = self.章节目录 / f"第{章号:03d}章.md"
            文件路径.write_text(内容, encoding="utf-8")

            # 更新细纲状态
            self.outline.create_or_update(章号, {"状态": "已生成"})

            return {
                "成功": True,
                "章号": 章号,
                "标题": 最终标题,
                "字数": 计算中文字数(内容),
                "总字符数": len(内容),
                "文件路径": str(文件路径),
            }

        except Exception as e:
            return {"成功": False, "错误": str(e), "章号": 章号}

    def generate_批量(self, 起始章: int, 结束章: int, 并行数: int = 3) -> List[Dict]:
        """批量生成章节

        参数:
            起始章: 起始章节号
            结束章: 结束章节号
            并行数: 并行生成数（暂为串行，保留接口）

        返回: [各章生成结果]
        """
        结果列表 = []
        for 章号 in range(起始章, 结束章 + 1):
            print(f"  正在生成第{章号}章...")
            result = self.generate_单章(章号)
            结果列表.append(result)
            if result.get("成功"):
                print(f"    ✅ 第{章号}章完成: {result.get('字数', 0)}字")
            else:
                print(f"    ❌ 第{章号}章失败: {result.get('错误', '')}")
        return 结果列表

    def _获取前情摘要(self, 当前章号: int, 前情章数: int = 3) -> str:
        """获取前N章的摘要信息"""
        buffer = []
        for 章号 in range(max(1, 当前章号 - 前情章数), 当前章号):
            路径 = self.章节目录 / f"第{章号:03d}章.md"
            if 路径.exists():
                content = 路径.read_text(encoding="utf-8")
                lines = content.strip().split("\n")
                title = ""
                preview = ""
                for line in lines:
                    if line.startswith("## "):
                        title = line.replace("## ", "").strip()
                        break
                # 取前500字作为预览
                text_only = "".join(lines[1:])[:500]
                preview = text_only[:200] + "..." if len(text_only) > 200 else text_only
                buffer.append(f"【第{章号}章 {title}】\n{preview}")
        return "\n\n".join(buffer) if buffer else "（暂无前情，这是开头章节）"

    def _获取小说简介(self) -> str:
        """获取小说简介"""
        配置 = self.config.get("小说") or {}
        主题设置 = self.config.get("主题设置") or {}
        创作风格 = self.config.get("创作风格") or {}
        return (
            f"类型: {创作风格.get('基调', '')} | "
            f"视角: {创作风格.get('叙事视角', '')} | "
            f"主题: {主题设置.get('当前主题', '')} | "
            f"目标: {配置.get('总章数', 0)}章/{配置.get('总字数目标', 0)}字"
        )

    def _提取生成标题(self, 内容: str) -> str:
        """从生成的内容中提取章节标题"""
        for line in 内容.strip().split("\n"):
            line = line.strip()
            if line.startswith("## "):
                return line.replace("## ", "").strip()
            if line.startswith("# ") and not line.startswith("## "):
                return line.replace("# ", "").strip()
        return ""

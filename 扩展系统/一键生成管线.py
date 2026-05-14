"""
一键生成管线 — 从概念到审核的全自动创作流水线

流程:
  作者输入基础信息 → AI自动完成 → 设定生成
  → 章节生成 → 内容优化 → 提交审核

核心特性:
  1. 一键启动全流程，无需中间干预
  2. 自动生成世界观设定、人物、细纲
  3. 逐章自动生成+优化
  4. 完成后自动提交审核
  5. 支持单部/系列小说全线生成
"""

import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from ..核心引擎.配置加载器 import PROJECT_ROOT, ConfigLoader
from ..核心引擎.设定集引擎 import LorebookEngine
from ..核心引擎.LLM客户端 import LLMClient
from ..核心引擎.生产日志 import ProductionLog
from ..核心引擎.细纲管理器 import OutlineManager
from ..核心引擎.小说管理器 import 小说管理器
from ..扩展系统.主题库系统 import 主题管理器
from ..扩展系统.提示词优化器 import 提示词优化器
from ..审核管理.审核管理器 import AuditManager


class 一键生成管线:
    """一键生成管线 — 全自动创作流水线"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.llm = LLMClient(温度=0.8, 最大token=4000)
        self.优化器 = 提示词优化器(小说名)
        self.管理器 = 小说管理器()
        self.log = ProductionLog(小说名)

        self.状态 = {
            "阶段": "未开始",
            "进度": 0,
            "总步骤": 8,
            "当前步骤": 0,
            "错误": None,
            "开始时间": None,
            "结束时间": None,
        }

    def _更新状态(self, 阶段: str, 步骤说明: str = ""):
        self.状态["当前步骤"] += 1
        self.状态["进度"] = int(self.状态["当前步骤"] / self.状态["总步骤"] * 100)
        self.状态["阶段"] = 阶段
        print(f"\n  ⏳ [{self.状态['当前步骤']}/{self.状态['总步骤']}] {阶段}... {步骤说明}")

    def 执行全流程(
        self,
        主题名: str = "",
        风格基调: str = "爽文",
        叙事视角: str = "第三人称有限视角",
        创作说明: str = "",
        总章数: int = 20,
        卷数: int = 1,
        作者设定: str = "",
        自动提交审核: bool = True,
    ) -> Dict:
        """执行一键全流程生成

        流程: 创建小说 → 生成设定 → 生成细纲 → 逐章生成 → 优化 → 审核
        """
        全局开始 = time.time()
        self.状态["开始时间"] = datetime.now().isoformat()
        self.状态["总步骤"] = 7 + 总章数  # 基础步骤 + 每章生成

        # ====== Step 1: 创建小说 ======
        self._更新状态("创建小说结构")
        创建结果 = self.管理器.创建小说(
            self.小说名, 主题名=主题名, 风格基调=风格基调,
            叙事视角=叙事视角, 总章数=总章数, 卷数=卷数,
        )
        if not 创建结果.get("成功"):
            return self._失败("小说创建失败", 创建结果.get("错误", ""))

        # ====== Step 2: 生成世界观设定 ======
        self._更新状态("AI自动生成世界观设定")
        设定结果 = self._生成世界观设定(主题名, 风格基调, 创作说明, 作者设定)
        if not 设定结果.get("成功"):
            return self._失败("设定生成失败", 设定结果.get("错误", ""))

        # ====== Step 3: 生成主要人物 ======
        self._更新状态("AI自动生成主要人物")
        人物结果 = self._生成主要人物(主题名, 风格基调, 作者设定)
        if not 人物结果.get("成功"):
            return self._失败("人物生成失败", 人物结果.get("错误", ""))

        # ====== Step 4: 生成章节细纲 ======
        self._更新状态("AI自动生成章节细纲")
        细纲结果 = self._生成章节细纲(总章数, 创作说明, 作者设定)
        if not 细纲结果.get("成功"):
            return self._失败("细纲生成失败", 细纲结果.get("错误", ""))

        # ====== Step 5-? : 逐章生成内容 ======
        成功章数 = 0
        失败章号 = []
        for 章号 in range(1, 总章数 + 1):
            self._更新状态(f"AI生成第{章号}章内容")
            章结果 = self._生成单章(章号)
            if 章结果.get("成功"):
                成功章数 += 1
            else:
                失败章号.append(章号)

        if 成功章数 == 0:
            return self._失败("章节生成全部失败", "无法生成任何章节内容")

        # ====== Step ?+1: 执行优化 ======
        self._更新状态("AI自动执行内容优化")
        优化结果 = self._执行优化(总章数)

        # ====== Step ?+2: 提交审核 ======
        if 自动提交审核:
            self._更新状态("自动提交审核")
            审核结果 = self._提交全部审核(总章数)
        else:
            审核结果 = {"成功": True, "说明": "跳过自动审核"}

        # ====== 完成 ======
        总耗时 = time.time() - 全局开始
        self.状态["进度"] = 100
        self.状态["阶段"] = "已完成"
        self.状态["结束时间"] = datetime.now().isoformat()

        self.log.log("一键生成完成",
                     详情=f"生成{成功章数}章, 耗时{总耗时:.0f}秒")

        return {
            "成功": True,
            "小说名": self.小说名,
            "主题": 主题名,
            "风格": 风格基调,
            "总章数": 总章数,
            "成功生成": 成功章数,
            "失败章节": 失败章号,
            "设定生成": 设定结果.get("成功"),
            "人物生成": 人物结果.get("成功"),
            "细纲生成": 细纲结果.get("成功"),
            "优化执行": 优化结果.get("成功"),
            "审核提交": 审核结果.get("成功"),
            "总耗时": f"{总耗时:.0f}秒",
            "时间": datetime.now().isoformat(),
        }

    def _生成世界观设定(self, 主题: str, 风格: str,
                        创作说明: str, 作者设定: str) -> Dict:
        """AI生成世界观设定"""
        提示 = f"""为新小说生成完整的世界观设定：

小说名: {self.小说名}
主题: {主题 or '未指定'}
风格基调: {风格}
{'作者说明: ' + 创作说明 if 创作说明 else ''}
{'作者提供的设定参考: ' + 作者设定 if 作者设定 else ''}

请以JSON格式返回完整的世界观设定，包含以下部分：
{{
  "世界背景": "世界的整体描述",
  "时代背景": "时代设定说明",
  "核心规则": ["规则1", "规则2"],
  "能力体系": "力量体系说明",
  "主要势力": ["势力1说明", "势力2说明"],
  "关键地点": ["地点1说明", "地点2说明"]
}}"""

        result = self.llm.generate_json(提示, timeout=120)
        if "错误" in result:
            return {"成功": False, "错误": result["错误"]}

        lore = LorebookEngine(self.小说名)
        lore.加载全部()
        世界观 = lore.获取("世界观设定")
        if 世界观:
            世界观["时代背景"] = result.get("世界背景", "")
            世界观["核心规则"] = result.get("核心规则", [])
            世界观["能力体系"] = {"体系": result.get("能力体系", "")}
            lore.保存全部()
        return {"成功": True, **result}

    def _生成主要人物(self, 主题: str, 风格: str, 作者设定: str) -> Dict:
        """AI生成主要人物"""
        提示 = f"""为小说生成主要人物设定：

小说名: {self.小说名}
主题: {主题 or '未指定'}
风格: {风格}
{'作者设定参考: ' + 作者设定 if 作者设定 else ''}

请以JSON格式返回2-4个主要人物的详细设定：
{{
  "人物列表": [
    {{
      "姓名": "",
      "定位": "主角/重要配角/反派",
      "年龄": "",
      "性别": "",
      "外貌": "",
      "性格": "",
      "背景": "",
      "能力": "",
      "目标": "",
      "成长方向": ""
    }}
  ]
}}"""

        result = self.llm.generate_json(提示, timeout=120)
        if "错误" in result:
            return {"成功": False, "错误": result["错误"]}

        人物列表 = result.get("人物列表", [])
        lore = LorebookEngine(self.小说名)
        lore.加载全部()
        人物库 = lore.获取("人物库")
        for 人物 in 人物列表:
            name = 人物.get("姓名", "未命名")
            if name not in 人物库:
                人物库[name] = {
                    "定位": 人物.get("定位", ""),
                    "年龄": 人物.get("年龄", ""),
                    "性别": 人物.get("性别", ""),
                    "外貌": 人物.get("外貌", ""),
                    "性格": 人物.get("性格", ""),
                    "背景": 人物.get("背景", ""),
                    "能力": 人物.get("能力", ""),
                    "目标": 人物.get("目标", ""),
                    "成长方向": 人物.get("成长方向", ""),
                    "状态": "活跃",
                    "出场章节": 1,
                }
        lore.保存全部()
        return {"成功": True, "人物数": len(人物列表)}

    def _生成章节细纲(self, 总章数: int, 创作说明: str, 作者设定: str) -> Dict:
        """AI生成全本细纲"""
        提示 = f"""为小说生成共{总章数}章的完整细纲：

小说名: {self.小说名}
{'创作说明: ' + 创作说明 if 创作说明 else ''}

请以JSON格式生成每章的核心事件：
{{
  "细纲列表": [
    {{
      "章号": 1,
      "标题": "",
      "核心事件": "本章核心事件描述（50字以内）",
      "目标": "本章要达到的创作目标"
    }}
  ]
}}

注意: 必须生成从第1章到第{总章数}章的全部细纲。"""

        result = self.llm.generate_json(提示, timeout=180)
        if "错误" in result:
            return {"成功": False, "错误": result["错误"]}

        细纲列表 = result.get("细纲列表", [])
        细纲管理器 = OutlineManager(self.小说名)
        for 细纲 in 细纲列表:
            章号 = 细纲.get("章号", 0)
            if 章号 > 0:
                细纲管理器.create_or_update(章号, {
                    "标题": 细纲.get("标题", f"第{章号}章"),
                    "核心事件": 细纲.get("核心事件", ""),
                    "目标": 细纲.get("目标", ""),
                })
        return {"成功": True, "细纲数": len(细纲列表)}

    def _生成单章(self, 章号: int) -> Dict:
        """生成单章内容"""
        细纲管理器 = OutlineManager(self.小说名)
        细纲 = 细纲管理器.get_chapter(章号) or {}
        核心事件 = 细纲.get("核心事件", 细纲.get("事件", f"第{章号}章剧情"))

        lore = LorebookEngine(self.小说名)
        lore.加载全部()
        设定摘要 = lore.生成摘要(max_chars=1500)

        配置 = self.config.get_all(章号)
        风格 = 配置.get("创作风格", {})
        目标字数 = 配置.get("小说", {}).get("单章目标字数", 3200)

        提示 = f"""请生成小说的第{章号}章内容。

小说名: {self.小说名}
本章核心事件: {核心事件}
创作风格: {json.dumps(风格, ensure_ascii=False)}
世界观设定: {设定摘要}
目标字数: {目标字数}字

请直接输出完整的章节内容，以"## 第{章号}章 标题"开头。"""

        内容 = self.llm.generate(提示, timeout=240)

        if not 内容 or 内容.startswith("[生成失败"):
            return {"成功": False, "错误": "生成失败"}

        章节路径 = self.小说目录 / "产出" / "章节" / f"第{章号:03d}章.md"
        章节路径.parent.mkdir(parents=True, exist_ok=True)
        章节路径.write_text(内容, encoding="utf-8")
        return {"成功": True, "章号": 章号}

    def _执行优化(self, 总章数: int) -> Dict:
        """执行全本自动优化"""
        try:
            from ..优化系统.优化引擎 import OptimizationEngine
            引擎 = OptimizationEngine(self.小说名)
            成功数 = 0
            for 章号 in range(1, 总章数 + 1):
                result = 引擎.执行单章优化(章号, 自动触发=True)
                if result.get("成功"):
                    成功数 += 1
            return {"成功": True, "优化章数": 成功数}
        except Exception as e:
            return {"成功": False, "错误": str(e)}

    def _提交全部审核(self, 总章数: int) -> Dict:
        """提交全部章节到审核"""
        审核器 = AuditManager(self.小说名)
        成功数 = 0
        for 章号 in range(1, 总章数 + 1):
            try:
                审核器.提交审核(章号, f"第{章号}章", "一键生成自动提交")
                成功数 += 1
            except Exception:
                pass
        return {"成功": True, "提交审核数": 成功数}

    def _失败(self, 阶段: str, 错误: str) -> Dict:
        self.状态["阶段"] = f"失败({阶段})"
        self.状态["错误"] = 错误
        self.状态["结束时间"] = datetime.now().isoformat()
        self.log.log("一键生成失败",
                     详情=f"{阶段}: {错误}")
        return {
            "成功": False,
            "阶段": 阶段,
            "错误": 错误,
            "状态": dict(self.状态),
        }

    def 获取状态(self) -> Dict:
        """获取当前管线状态"""
        return dict(self.状态)

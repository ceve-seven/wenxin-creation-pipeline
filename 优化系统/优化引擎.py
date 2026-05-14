"""
优化引擎 — 自动化内容优化系统核心（多因素决策升级版）

优化流程:
  触发 → 多因素决策评估 → 多维评价 → 建议生成
       → 合并作者建议 → 排序 → 执行 → 报告

多因素决策:
  综合6大因素计算优化优先级：
  1. 内容质量评估（30%）- 评价引擎量化评分
  2. 风格一致性（20%）- 与创作风格配置的匹配程度
  3. 作者偏好（15%）- 作者手动提交的优化建议优先级
  4. 叙事节奏（15%）- 冲突密度、钩子推进频率
  5. 设定一致性（10%）- 与世界观设定的吻合程度
  6. 合规安全性（10%）- 内容合规检查结果
"""

import json
import re
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

from ..核心引擎.配置加载器 import ConfigLoader, PROJECT_ROOT
from ..核心引擎.设定集引擎 import LorebookEngine
from ..核心引擎.LLM客户端 import LLMClient
from ..核心引擎.生产日志 import ProductionLog
from ..核心引擎.细纲管理器 import OutlineManager
from ..配置管理.小说配置管理器 import 小说配置管理器
from . import 优化提示词 as prompt_templates
from .优化建议提交 import 优化建议管理器
from .优化报告 import DiffGenerator, ReportFormatter, OptimizationStatistics


class OptimizationEngine:
    """优化引擎 — 自动化内容优化核心"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.小说配置管理器 = 小说配置管理器(小说名)
        self.lorebook = LorebookEngine(小说名)
        self.lorebook.加载全部()
        self.outline = OutlineManager(小说名)
        self.log = ProductionLog(小说名)
        self.建议管理器 = 优化建议管理器(小说名)

        self.章节目录 = self.小说目录 / "产出" / "章节"
        self.优化目录 = self.小说目录 / "产出" / "优化章节"
        self.优化目录.mkdir(parents=True, exist_ok=True)
        self.报告目录 = self.小说目录 / "产出" / "优化报告"
        self.报告目录.mkdir(parents=True, exist_ok=True)
        self.记录目录 = self.小说目录 / "产出" / "优化记录"
        self.记录目录.mkdir(parents=True, exist_ok=True)

        self.优化记录路径 = self.记录目录 / "优化记录.json"
        self._优化记录 = self._load_优化记录()

        self.合集计数路径 = self.记录目录 / "合集计数.json"
        self._合集计数 = self._load_合集计数()

        # 使用小说级独立优化配置（优先），回退到全局配置
        self._小说优化配置 = self.小说配置管理器.获取优化配置()
        优化配置 = self._小说优化配置 if self._小说优化配置.get("启用", True) else self.config.get("优化系统") or {}
        self.llm_eval = LLMClient(
            模型=self.config.get("生成参数.模型", default="deepseek-chat"),
            温度=0.3, 最大token=3000, top_p=0.9,
        )

    def _获取优化配置(self) -> Dict:
        """获取当前小说级优化配置（优先），回退到全局配置"""
        小说配置 = self.小说配置管理器.获取优化配置()
        if 小说配置 and 小说配置.get("启用", True):
            return 小说配置
        return self.config.get("优化系统") or {}

    def _获取评价维度(self, 优化类型: str = "单章优化") -> List[Dict]:
        """获取当前小说的评价维度配置"""
        配置 = self._获取优化配置()
        子配置 = 配置.get(优化类型, {})
        return 子配置.get("评价维度", [])

    # ====== 数据加载 ======

    def _load_优化记录(self) -> list:
        if self.优化记录路径.exists():
            try:
                with open(self.优化记录路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save_优化记录(self):
        self.优化记录路径.parent.mkdir(parents=True, exist_ok=True)
        with open(self.优化记录路径, "w", encoding="utf-8") as f:
            json.dump(self._优化记录, f, ensure_ascii=False, indent=2)

    def _load_合集计数(self) -> Dict:
        if self.合集计数路径.exists():
            try:
                with open(self.合集计数路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {"当前已优化章节数": 0, "上次合集优化终点": 0, "合集优化次数": 0}

    def _save_合集计数(self):
        self.合集计数路径.parent.mkdir(parents=True, exist_ok=True)
        with open(self.合集计数路径, "w", encoding="utf-8") as f:
            json.dump(self._合集计数, f, ensure_ascii=False, indent=2)

    def _load_章节内容(self, 章号: int) -> Optional[str]:
        for d in [self.优化目录, self.章节目录]:
            path = d / f"第{章号:03d}章.md"
            if path.exists():
                return path.read_text(encoding="utf-8")
        return None

    def _get_章节标题(self, 内容: str) -> str:
        for line in 内容.strip().split("\n"):
            stripped = line.strip()
            if stripped.startswith("## "):
                return stripped.replace("## ", "").strip()
            if stripped.startswith("# ") and not stripped.startswith("## "):
                return stripped.replace("# ", "").strip()
        return ""

    def _count_chars(self, text: str) -> int:
        lines = text.strip().split("\n")
        content = "\n".join(lines[1:]) if len(lines) > 1 else text
        cn = re.findall(r'[\u4e00-\u9fff]', content)
        return len(cn)

    def _load_参考文件(self) -> Dict[str, str]:
        参考 = {}
        配置 = self.config.get_all()
        参考["小说配置摘要"] = json.dumps({
            "基调": 配置.get("创作风格", {}).get("基调", 配置.get("写作风格", {}).get("基调", "")),
            "目标字数": 配置.get("小说", {}).get("单章目标字数", 3200),
            "总章数": 配置.get("小说", {}).get("总章数", 0),
        }, ensure_ascii=False)

        self.lorebook.加载全部()
        参考["设定集摘要"] = self.lorebook.生成摘要(max_chars=3000)

        档案路径 = self.小说目录 / "小说档案.md"
        if 档案路径.exists():
            参考["小说档案摘要"] = 档案路径.read_text(encoding="utf-8")[:2000]
        else:
            参考["小说档案摘要"] = "（无小说档案文件）"

        审核路径 = self.小说目录 / "发表前审核清单.md"
        if 审核路径.exists():
            参考["审核标准摘要"] = 审核路径.read_text(encoding="utf-8")[:2000]
        else:
            参考["审核标准摘要"] = "（无审核标准文件）"

        return 参考

    # ====== 多因素决策 ======

    def 计算多因素优先级(self, 章号: int) -> Dict[str, Any]:
        """计算多因素优化优先级得分

        综合6大因素，返回是否应该对本章节执行优化
        使用小说级独立优化配置（优先），回退到全局配置
        """
        优化配置 = self._获取优化配置()
        多因素配置 = 优化配置.get("多因素决策", {})
        因素列表 = 多因素配置.get("因素列表", [])

        因素得分 = {}
        for 因素 in 因素列表:
            名称 = 因素["名称"]
            因素得分[名称] = 5.0  # 默认中等分

        内容 = self._load_章节内容(章号)
        if not 内容:
            return {"优先级": 0, "应优化": False, "原因": "章节不存在"}

        # 1. 内容质量评估 — 检查是否已有评分记录
        已有优化 = [r for r in self._优化记录 if r.get("章号") == 章号]
        if 已有优化:
            因素得分["内容质量评估"] = 已有优化[-1].get("总分", 5.0)
        else:
            因素得分["内容质量评估"] = 6.5  # 未优化过的优先处理

        # 2. 风格一致性 — 检查禁用词使用
        创作风格 = self.config.get("创作风格", default={}) or self.config.get("写作风格", default={})
        禁用词 = 创作风格.get("禁用词", [])
        if 禁用词:
            禁用命中 = sum(1 for w in 禁用词 if w in 内容)
            因素得分["风格一致性"] = max(1.0, 10.0 - 禁用命中 * 1.5)

        # 3. 作者偏好 — 检查是否有作者提交的优化建议
        作者建议 = self.建议管理器.获取章节建议(章号)
        待处理建议 = [s for s in 作者建议 if s.get("状态") == "待处理"]
        if 待处理建议:
            因素得分["读者偏好分析"] = 8.0  # 有作者建议优先

        # 4. 叙事节奏 — 检查钩子推进情况
        self.lorebook.加载全部()
        活跃钩子 = self.lorebook.获取活跃钩子()
        睡眠钩子 = self.lorebook.获取沉睡钩子()
        if 睡眠钩子:
            因素得分["叙事节奏"] = 7.0  # 有沉睡钩子需要推进

        # 5. 设定一致性
        # 6. 合规安全性（默认中等）

        # 计算加权总分
        加权总分 = 0
        总权重 = 0
        for 因素 in 因素列表:
            权重 = 因素.get("权重", 0.1)
            得分 = 因素得分.get(因素["名称"], 5.0)
            加权总分 += 得分 * 权重
            总权重 += 权重

        最终分 = 加权总分 / 总权重 if 总权重 > 0 else 5.0

        # 判断是否应优化：低于阈值或已有作者建议
        应优化 = 最终分 < 7.0 or len(待处理建议) > 0

        return {
            "优先级": round(最终分, 2),
            "应优化": 应优化,
            "因素得分": 因素得分,
            "原因": f"多因素评估得分{最终分:.2f}/10，{'建议优化' if 应优化 else '当前质量良好无需优化'}",
        }

    # ====== 触发机制 ======

    def 检查触发(self, 章号: int) -> Dict[str, bool]:
        """检查当前章号是否满足触发条件（使用小说级独立配置）"""
        结果 = {"单章优化": False, "合集优化": False, "原因": ""}

        优化配置 = self._获取优化配置()
        if not 优化配置.get("启用", True):
            结果["原因"] = "优化系统已禁用"
            return 结果

        # 多因素决策
        多因素 = self.计算多因素优先级(章号)
        if not 多因素.get("应优化", False):
            结果["原因"] = 多因素.get("原因", "多因素评估不推荐")
            return 结果

        # 检查单章触发（使用小说级配置）
        单章配置 = 优化配置.get("单章优化", {})
        if 单章配置.get("启用", True):
            已有记录 = [r for r in self._优化记录 if r.get("章号") == 章号 and r.get("类型") == "单章"]
            if not 已有记录:
                结果["单章优化"] = True

        # 检查合集触发（使用小说级配置）
        合集配置 = 优化配置.get("合集优化", {})
        if 合集配置.get("启用", True):
            间隔 = 合集配置.get("触发间隔章数", 10)
            if 章号 % 间隔 == 0 and 章号 > self._合集计数.get("上次合集优化终点", 0):
                结果["合集优化"] = True

        if not 结果["单章优化"] and not 结果["合集优化"]:
            结果["原因"] = "无触发条件满足"

        return 结果

    # ====== 单章优化流程 ======

    def 执行单章优化(self, 章号: int, 自动触发: bool = True) -> Dict[str, Any]:
        """执行完整的单章优化流程"""
        print(f"\n{'='*60}")
        print(f"  开始单章优化: 第{章号:03d}章")
        print(f"{'='*60}")

        内容 = self._load_章节内容(章号)
        if not 内容:
            return {"章号": 章号, "成功": False, "错误": "章节文件不存在"}

        标题 = self._get_章节标题(内容)
        字数 = self._count_chars(内容)
        print(f"  📖 加载章节: {标题} ({字数}字)")

        优化配置 = self._获取优化配置()
        单章配置 = 优化配置.get("单章优化", {})
        评价维度 = self._获取评价维度("单章优化")
        写作风格 = self.config.get("创作风格", 章号) or self.config.get("写作风格", 章号) or {}
        小说配置 = self.config.get("小说", 章号) or {}
        目标字数 = 小说配置.get("单章目标字数", 3200)

        参考文件 = self._load_参考文件()
        print(f"  📚 加载参考文件完成")

        # 获取作者建议（如果存在）
        作者建议 = self.建议管理器.获取章节建议(章号)
        待处理作者建议 = [s for s in 作者建议 if s.get("状态") == "待处理"]
        if 待处理作者建议:
            print(f"  📝 发现 {len(待处理作者建议)} 条作者提交的优化建议")

        # 调用LLM评价
        print(f"  🤖 调用AI进行多维度评价...")
        评价指令 = prompt_templates.组装单章评价指令(
            章号=章号, 标题=标题, 正文=内容,
            字数=字数, 目标字数=目标字数,
            评价维度=评价维度, **参考文件, 写作风格=写作风格,
        )
        评价结果 = self.llm_eval.generate_json(评价指令, timeout=180)
        if "错误" in 评价结果:
            print(f"  ❌ 评价失败: {评价结果['错误']}")
            return {"章号": 章号, "成功": False, "错误": 评价结果["错误"]}

        加权总分 = 评价结果.get("加权总分", 5.0)
        各维度分 = 评价结果.get("各维度分", {})
        优化建议列表 = 评价结果.get("优化建议", [])
        print(f"  📊 评价完成: 总分 {加权总分:.2f}/10, {len(优化建议列表)}条优化建议")

        # 合并作者建议
        综合建议列表 = list(优化建议列表)
        for 建议 in 待处理作者建议:
            综合建议列表.append({
                "修改方向": "调整",
                "具体位置": 建议.get("具体位置", "全文"),
                "建议内容": 建议.get("问题描述", ""),
                "修改理由": f"作者提交的优化建议（优先级:{建议.get('优先级','中')}）",
                "预期效果": 建议.get("期望效果", ""),
                "复杂程度": "中等",
                "优先级": 建议.get("优先级", "中"),
                "来源": "作者提交",
            })

        # 按优先级排序
        优先级排序 = {"高": 0, "中": 1, "低": 2}
        综合建议列表.sort(key=lambda x: 优先级排序.get(x.get("优先级", "中"), 9))

        # 分类建议
        简单建议 = [s for s in 综合建议列表 if s.get("复杂程度", "中等") == "简单"]
        中等建议 = [s for s in 综合建议列表 if s.get("复杂程度", "中等") == "中等"]
        复杂建议 = [s for s in 综合建议列表 if s.get("复杂程度", "中等") == "复杂"]
        作者建议项 = [s for s in 综合建议列表 if s.get("来源") == "作者提交"]

        print(f"     - 简单建议: {len(简单建议)}条")
        print(f"     - 中等建议: {len(中等建议)}条")
        print(f"     - 复杂建议: {len(复杂建议)}条（标记待确认）")
        if 作者建议项:
            print(f"     - 作者提交: {len(作者建议项)}条")

        # 执行自动修改
        已应用修改 = []
        待确认修改 = []
        优化后内容 = 内容

        if 自动触发 and 单章配置.get("自动应用简单修改", False):
            可执行建议 = 简单建议 + 中等建议
            if 可执行建议:
                print(f"  🔧 自动应用 {len(可执行建议)}条优化建议...")
                优化后内容 = self._执行自动修改(章号, 内容, 可执行建议, 写作风格, 参考文件)
                if 优化后内容 != 内容:
                    print(f"  ✅ 自动修改完成")
                else:
                    print(f"  ⚠️ 自动修改未产生变化")
                    优化后内容 = 内容
            else:
                print(f"  ℹ️ 无可自动应用的优化建议")

        for s in 复杂建议:
            待确认修改.append({
                "建议内容": s.get("建议内容", ""),
                "修改方向": s.get("修改方向", ""),
                "具体位置": s.get("具体位置", ""),
                "修改理由": s.get("修改理由", ""),
                "待确认原因": "复杂修改或作者建议，需作者人工判断",
            })

        # 标记作者建议为已处理
        for 建议 in 待处理作者建议:
            self.建议管理器.采纳建议(建议["建议ID"], "已纳入优化管线")

        # 保存优化版本
        有修改 = 优化后内容 != 内容
        if 有修改:
            原版备份路径 = self.优化目录 / f"第{章号:03d}章.原版.{datetime.now().strftime('%Y%m%d%H%M%S')}.md"
            shutil.copy2(str(self.章节目录 / f"第{章号:03d}章.md"), str(原版备份路径))
            优化版路径 = self.优化目录 / f"第{章号:03d}章.md"
            优化版路径.write_text(优化后内容, encoding="utf-8")
            print(f"  💾 优化版已保存")

        # 生成报告
        报告 = self._生成单章优化报告(
            章号=章号, 标题=标题,
            原字数=字数, 新字数=self._count_chars(优化后内容) if 有修改 else 字数,
            评价结果=评价结果, 已应用修改=已应用修改,
            待确认修改=待确认修改, 有修改=有修改,
            作者建议=作者建议项,
        )
        报告路径 = self.报告目录 / f"第{章号:03d}章_优化报告.md"
        报告路径.write_text(报告, encoding="utf-8")

        # 记录历史
        优化记录 = {
            "类型": "单章", "章号": 章号, "标题": 标题,
            "原字数": 字数, "优化后字数": self._count_chars(优化后内容) if 有修改 else 字数,
            "总分": 加权总分, "各维度分": 各维度分,
            "优化建议总数": len(综合建议列表),
            "自动应用数": len(已应用修改), "待确认数": len(待确认修改),
            "作者建议数": len(作者建议项),
            "有内容修改": 有修改, "触发方式": "自动" if 自动触发 else "手动",
            "时间": datetime.now().isoformat(),
        }
        self._优化记录.append(优化记录)
        self._save_优化记录()

        self.log.log("单章优化", 章节=章号,
                     详情=f"总分:{加权总分:.2f}, 建议:{len(综合建议列表)}条, 作者建议:{len(作者建议项)}条")

        print(f"{'='*60}")
        print(f"  单章优化完成: 第{章号:03d}章 ✅")
        print(f"{'='*60}")

        return {
            "章号": 章号, "成功": True, "标题": 标题,
            "总分": 加权总分, "各维度分": 各维度分,
            "优化建议": 综合建议列表, "已应用修改": 已应用修改,
            "待确认修改": 待确认修改, "作者建议": 作者建议项,
            "有内容修改": 有修改, "报告路径": str(报告路径),
            "时间": datetime.now().isoformat(),
        }

    def _执行自动修改(self, 章号: int, 原内容: str, 建议列表: List[Dict],
                     写作风格: Dict, 参考文件: Dict) -> str:
        if not 建议列表:
            return 原内容

        指令 = prompt_templates.组装优化执行指令(
            章号=章号, 原内容=原内容, 优化建议列表=建议列表,
            写作风格=写作风格, 设定集摘要=参考文件.get("设定集摘要", ""),
            小说配置摘要=参考文件.get("小说配置摘要", ""),
        )

        结果 = self.llm_eval.generate(指令, timeout=300)
        if not 结果 or 结果.startswith("[生成失败"):
            print(f"  ⚠️ 自动修改调用失败，跳过自动修改")
            return 原内容

        分隔标记 = "\n---\n## 修改说明"
        if 分隔标记 in 结果:
            return 结果.split(分隔标记)[0].strip()
        return 结果

    def _生成单章优化报告(self, **kwargs) -> str:
        """生成单章优化报告"""
        章号 = kwargs["章号"]
        标题 = kwargs["标题"]
        总分 = kwargs["评价结果"].get("加权总分", 5.0)
        各维度分 = kwargs["评价结果"].get("各维度分", {})
        维度评语 = kwargs["评价结果"].get("维度评语", {})
        总体评价 = kwargs["评价结果"].get("总体评价", "")
        核心优势 = kwargs["评价结果"].get("核心优势", [])
        核心问题 = kwargs["评价结果"].get("核心问题", [])

        if 总分 >= 8.5: 星级 = "⭐⭐⭐⭐⭐ 卓越"
        elif 总分 >= 7.5: 星级 = "⭐⭐⭐⭐ 优秀"
        elif 总分 >= 6.5: 星级 = "⭐⭐⭐ 良好"
        elif 总分 >= 5.0: 星级 = "⭐⭐ 合格"
        else: 星级 = "⭐ 需修编"

        原字数 = kwargs["原字数"]
        新字数 = kwargs["新字数"]
        有修改 = kwargs["有修改"]
        待确认修改 = kwargs.get("待确认修改", [])

        lines = [
            f"# 优化报告 · 第{章号:03d}章《{标题}》",
            f"",
            f"**加权总分：{总分:.2f}/10 | {星级}**",
            f"**字数：{原字数}字 → {新字数}字**" if 有修改 else f"**字数：{原字数}字（未修改）**",
            f"**优化模式：{'自动+待确认标记' if 有修改 else '评价仅建议'}**",
            f"**作者建议：{kwargs.get('作者建议', [])} 条**",
            f"",
            f"---",
            f"## 总体评价",
            f"{总体评价}",
            f"",
            f"## 各维度评分",
            f"| 维度 | 分数 | 评价 |",
            f"|------|:----:|:----:|",
        ]
        for 维度名 in ["语言表达", "情节合理性", "人物塑造", "场景描写",
                        "对话自然度", "悬念节奏", "设定一致性", "合规安全性"]:
            分 = 各维度分.get(维度名, "")
            评 = 维度评语.get(维度名, {})
            评价文本 = 评.get("评价", "")[:80] if isinstance(评, dict) else ""
            lines.append(f"| {维度名} | {分} | {评价文本} |")

        lines += ["", "## 核心优势", ""]
        for 优 in 核心优势:
            content = 优.get("内容", 优) if isinstance(优, dict) else 优
            lines.append(f"- ✅ {content}")

        lines += ["", "## 核心问题", ""]
        for 问 in 核心问题:
            content = 问.get("内容", 问) if isinstance(问, dict) else 问
            severity = 问.get("严重程度", "") if isinstance(问, dict) else ""
            icon = {"高": "🔴", "中": "🟡", "低": "🟢"}.get(severity, "⚠️")
            lines.append(f"- {icon} {content}")

        lines += ["", "## 优化建议详情", ""]
        优化建议 = kwargs["评价结果"].get("优化建议", kwargs.get("优化建议", []))
        for i, s in enumerate(优化建议):
            方向 = s.get("修改方向", "调整")
            位置 = s.get("具体位置", "")
            建议内容 = s.get("建议内容", "")
            理由 = s.get("修改理由", "")
            复杂度 = s.get("复杂程度", "中等")
            优先级 = s.get("优先级", "中")
            来源标记 = " (作者提交)" if s.get("来源") == "作者提交" else ""
            lines.append(f"### 建议{i+1}: {方向} — {位置}{来源标记}")
            lines.append(f"- **建议内容**：{建议内容}")
            lines.append(f"- **修改理由**：{理由}")
            lines.append(f"- **复杂程度**：{复杂度} | **优先级**：{优先级}")

        if 待确认修改:
            lines += ["", "## ⏳ 待确认修改（需作者人工判断）", ""]
            for m in 待确认修改:
                lines.append(f"- **{m.get('修改方向', '')}** {m.get('具体位置', '')}")
                lines.append(f"  - 建议：{m.get('建议内容', '')}")
                lines.append(f"  - ⚠️ {m.get('待确认原因', '需人工判断')}")

        lines += ["", "---", f"*优化时间：{datetime.now().isoformat()}*"]

        return "\n".join(lines)

    # ====== 合集优化 ======

    def 执行合集优化(self, 起点章: int, 终点章: int, 自动触发: bool = True) -> Dict[str, Any]:
        """执行合集级优化"""
        print(f"\n{'='*60}")
        print(f"  开始合集优化: 第{起点章:03d}章 → 第{终点章:03d}章")
        print(f"{'='*60}")

        章节数 = 终点章 - 起点章 + 1
        每章统计 = {}
        合集内容摘要 = ""

        for ch in range(起点章, 终点章 + 1):
            内容 = self._load_章节内容(ch)
            if 内容:
                标题 = self._get_章节标题(内容)
                字数 = self._count_chars(内容)
                每章统计[ch] = {"标题": 标题, "字数": 字数}
                合集内容摘要 += f"\n### 第{ch:03d}章《{标题}》（{字数}字）\n"
                合集内容摘要 += 内容[:300] + "\n"

        print(f"  📖 收集了 {len(每章统计)} 章的内容")

        合集配置 = self._获取优化配置().get("合集优化", {})
        评价维度 = self._获取评价维度("合集优化")
        参考文件 = self._load_参考文件()

        # 获取已有优化记录
        单章优化摘要 = ""
        单章优化记录 = [r for r in self._优化记录
                       if r.get("类型") == "单章"
                       and 起点章 <= r.get("章号", 0) <= 终点章]
        if 单章优化记录:
            单章优化摘要 = "\n".join(
                f"  第{r['章号']}章: 总分{r.get('总分', 'N/A')}, {r.get('优化建议总数', 0)}条建议"
                for r in 单章优化记录
            )

        print(f"  🤖 调用AI进行合集评价...")
        合集指令 = prompt_templates.组装合集评价指令(
            起点章=起点章, 终点章=终点章, 章节数=章节数,
            每章统计=每章统计, 合集内容摘要=合集内容摘要,
            评价维度=评价维度, 单章优化摘要=单章优化摘要,
            设定集摘要=参考文件.get("设定集摘要", ""),
            小说配置摘要=参考文件.get("小说配置摘要", ""),
            小说档案摘要=参考文件.get("小说档案摘要", ""),
        )
        合集结果 = self.llm_eval.generate_json(合集指令, timeout=240)
        if "错误" in 合集结果:
            return {"起点章": 起点章, "终点章": 终点章, "成功": False, "错误": 合集结果["错误"]}

        加权总分 = 合集结果.get("加权总分", 5.0)
        print(f"  📊 合集评价完成: 总分 {加权总分:.2f}/10")

        # 冲突检测
        冲突检测结果 = []
        if 合集配置.get("冲突检测", True) and 单章优化记录:
            print(f"  🔍 检测优化建议冲突...")
            单章优化建议列表 = []
            for ch in range(起点章, 终点章 + 1):
                ch_result = next(
                    (r.get("优化建议", []) for r in [self._load_章节优化结果(ch)] if r), []
                )
                if ch_result:
                    单章优化建议列表.append({"章号": ch, "优化建议": ch_result})

            if 单章优化建议列表:
                冲突指令 = prompt_templates.组装冲突检测指令(单章优化建议列表, (起点章, 终点章))
                冲突结果 = self.llm_eval.generate_json(冲突指令, timeout=120)
                if "错误" not in 冲突结果:
                    冲突检测结果 = 冲突结果.get("冲突列表", [])

        # 生成报告
        报告 = self._生成合集优化报告(
            起点章, 终点章, 章节数, 每章统计, 合集结果, 冲突检测结果, 单章优化记录)
        报告路径 = self.报告目录 / f"第{起点章:03d}-{终点章:03d}章_合集优化报告.md"
        报告路径.write_text(报告, encoding="utf-8")

        # 记录
        合集记录 = {
            "类型": "合集", "起点章": 起点章, "终点章": 终点章, "章节数": 章节数,
            "总分": 加权总分, "冲突检测数": len(冲突检测结果),
            "触发方式": "自动" if 自动触发 else "手动",
            "时间": datetime.now().isoformat(),
        }
        self._优化记录.append(合集记录)
        self._save_优化记录()

        self._合集计数["当前已优化章节数"] = 终点章
        self._合集计数["上次合集优化终点"] = 终点章
        self._合集计数["合集优化次数"] = self._合集计数.get("合集优化次数", 0) + 1
        self._save_合集计数()

        print(f"  合集优化完成: 第{起点章:03d}-{终点章:03d}章 ✅")
        return {
            "起点章": 起点章, "终点章": 终点章, "成功": True, "章节数": 章节数,
            "总分": 加权总分, "整体评价": 合集结果.get("总体评价", ""),
            "冲突检测": 冲突检测结果,
            "关键优化方向": 合集结果.get("关键优化方向", []),
            "下一阶段预警": 合集结果.get("下一阶段预警", []),
            "报告路径": str(报告路径),
        }

    def _load_章节优化结果(self, 章号: int) -> Optional[Dict]:
        for r in reversed(self._优化记录):
            if r.get("类型") == "单章" and r.get("章号") == 章号:
                return r
        return None

    def _生成合集优化报告(self, 起点章, 终点章, 章节数, 每章统计, 合集结果, 冲突检测结果, 单章优化记录) -> str:
        总分 = 合集结果.get("加权总分", 5.0)
        各维度分 = 合集结果.get("各维度分", {})
        总体评价 = 合集结果.get("总体评价", "")
        整体优势 = 合集结果.get("整体优势", [])
        突出问题 = 合集结果.get("突出问题", [])
        关键方向 = 合集结果.get("关键优化方向", [])
        预警 = 合集结果.get("下一阶段预警", [])

        lines = [
            f"# 合集优化报告 · 第{起点章:03d}-{终点章:03d}章",
            f"**总分：{总分:.2f}/10 | 共{章节数}章**",
            f"",
            f"## 总体评价",
            f"{总体评价}",
            f"## 各维度评分",
            f"| 维度 | 分数 |",
            f"|------|:----:|",
        ]
        for 维度名 in ["整体叙事结构", "人物发展连贯性", "情节逻辑一致性",
                        "风格统一性", "节奏控制", "世界观一致性", "读者体验"]:
            lines.append(f"| {维度名} | {各维度分.get(维度名, '')} |")

        lines += ["", "## 整体优势", ""]
        for 优 in 整体优势:
            lines.append(f"- ✅ {优}")

        lines += ["", "## 突出问题", ""]
        for 问 in 突出问题:
            lines.append(f"- ⚠️ {问}")

        if 冲突检测结果:
            lines += ["", "## 🔄 优化建议冲突检测", ""]
            for i, 冲突 in enumerate(冲突检测结果):
                lines.append(f"### 冲突{i+1}: {冲突.get('冲突描述', '')}")
                lines.append(f"- **严重程度**: {冲突.get('严重程度', '')}")
                lines.append(f"- **建议方案**: {冲突.get('建议方案', '')}")

        if 关键方向:
            lines += ["", "## 🎯 关键优化方向", ""]
            for i, 方向 in enumerate(关键方向):
                lines.append(f"### {方向.get('方向', f'方向{i+1}')}")
                lines.append(f"- **重要程度**: {方向.get('重要程度', '')}")
                lines.append(f"- **具体建议**: {方向.get('具体建议', '')}")

        if 单章优化记录:
            lines += ["", "## 📋 单章优化记录汇总", ""]
            for r in sorted(单章优化记录, key=lambda x: x.get("章号", 0)):
                lines.append(f"| 第{r.get('章号','?')}章 | {r.get('总分','N/A')} | {'✅' if r.get('有内容修改') else '❌'} |")

        if 预警:
            lines += ["", "## ⚠️ 下一阶段创作预警", ""]
            for w in 预警:
                lines.append(f"- 🔴 {w}")

        return "\n".join(lines)

    # ====== 批量入口 ======

    def 运行优化管线(self, 章号: int) -> Dict[str, Any]:
        """运行完整的优化管线（多因素决策 -> 单章 -> 合集）"""
        触发 = self.检查触发(章号)
        结果 = {"单章": None, "合集": None, "多因素评估": self.计算多因素优先级(章号)}

        if 触发.get("单章优化"):
            结果["单章"] = self.执行单章优化(章号)

        if 触发.get("合集优化"):
            合集起点 = max(1, 章号 - 9)
            结果["合集"] = self.执行合集优化(合集起点, 章号)

        return 结果

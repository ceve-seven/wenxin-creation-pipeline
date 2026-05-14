"""
进度跟踪系统 — 实时监控章/卷/全书创作进度

功能:
  1. 当前章节完成进度（目标字数 vs 实际字数）
  2. 当前卷完成进度（基于该卷所有章节）
  3. 整部小说完成进度（基于所有卷和章节）
  4. 实时更新进度指标
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..核心引擎.配置加载器 import PROJECT_ROOT, ConfigLoader
from ..核心引擎.工具函数 import 计算中文字数


def 获取章节字数(文件路径: Path) -> int:
    """获取章节文件的中文字数"""
    if not 文件路径.exists():
        return 0
    try:
        内容 = 文件路径.read_text(encoding="utf-8")
        return 计算中文字数(内容)
    except Exception:
        return 0


class 进度跟踪器:
    """进度跟踪器 — 实时监控小说创作进度"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.config = ConfigLoader(小说名)
        self.章节目录 = self.小说目录 / "产出" / "章节"
        self.优化目录 = self.小说目录 / "产出" / "优化章节"

    def 获取章节进度(self, 章号: int) -> Dict:
        """获取指定章节的进度

        返回: {
            "章号": int,
            "标题": str,
            "目标字数": int,
            "实际字数": int,
            "进度百分比": float,
            "状态": str (未生成/已生成/已优化/已审核)
        }
        """
        配置 = self.config.get_all(章号)
        目标字数 = 配置.get("小说", {}).get("单章目标字数", 3200)
        最少字数 = 配置.get("小说", {}).get("单章最少字数", 2880)
        最多字数 = 配置.get("小说", {}).get("单章最多字数", 3520)

        章节文件 = self.章节目录 / f"第{章号:03d}章.md"
        优化文件 = self.优化目录 / f"第{章号:03d}章.md"

        实际字数 = 0
        标题 = f"第{章号}章"
        状态 = "未生成"
        有源码 = False

        if 章节文件.exists():
            实际字数 = 获取章节字数(章节文件)
            有源码 = True
            标题行 = self._提取标题(章节文件)
            if 标题行:
                标题 = 标题行
            状态 = "已生成"

        if 优化文件.exists():
            状态 = "已优化"

        # 检查审核状态
        审核记录路径 = self.小说目录 / "产出" / "审核记录" / "审核记录.json"
        if 审核记录路径.exists() and 有源码:
            try:
                with open(审核记录路径, "r", encoding="utf-8") as f:
                    记录 = json.load(f)
                for r in reversed(记录):
                    if r.get("章号") == 章号 and r.get("状态") == "已通过":
                        状态 = "已审核"
                        break
            except (json.JSONDecodeError, IOError):
                pass

        进度 = min(100.0, (实际字数 / max(目标字数, 1)) * 100) if 有源码 else 0.0

        return {
            "章号": 章号,
            "标题": 标题,
            "目标字数": 目标字数,
            "最少字数": 最少字数,
            "最多字数": 最多字数,
            "实际字数": 实际字数,
            "进度百分比": round(进度, 1),
            "状态": 状态,
            "字数达标": 最少字数 <= 实际字数 <= 最多字数 if 有源码 else False,
        }

    def 获取卷进度(self, 卷号: int = None) -> Dict:
        """获取整卷的进度

        返回: {
            "卷号": int,
            "总章数": int,
            "已生成章数": int,
            "已优化章数": int,
            "已审核章数": int,
            "本卷目标字数": int,
            "本卷实际字数": int,
            "进度百分比": float,
        }
        """
        配置 = self.config.get_all()
        小说配置 = 配置.get("小说", {})
        总章数 = 小说配置.get("总章数", 0)
        总卷数 = 小说配置.get("卷数", 1)
        当前卷号 = 卷号 or 小说配置.get("当前卷号", 1)
        单章目标 = 小说配置.get("单章目标字数", 3200)

        每卷章数 = max(1, 总章数 // max(总卷数, 1))
        起始章 = (当前卷号 - 1) * 每卷章数 + 1
        结束章 = min(当前卷号 * 每卷章数, 总章数)

        已生成 = 0
        已优化 = 0
        已审核 = 0
        总字数 = 0

        for 章号 in range(起始章, 结束章 + 1):
            进度 = self.获取章节进度(章号)
            if 进度["实际字数"] > 0:
                已生成 += 1
                总字数 += 进度["实际字数"]
            if 进度["状态"] == "已优化":
                已优化 += 1
            if 进度["状态"] == "已审核":
                已审核 += 1

        目标字数 = 每卷章数 * 单章目标
        进度百分比 = min(100.0, (总字数 / max(目标字数, 1)) * 100)

        return {
            "卷号": 当前卷号,
            "总卷数": 总卷数,
            "起始章": 起始章,
            "结束章": 结束章,
            "总章数": 结束章 - 起始章 + 1,
            "已生成章数": 已生成,
            "已优化章数": 已优化,
            "已审核章数": 已审核,
            "本卷目标字数": 目标字数,
            "本卷实际字数": 总字数,
            "进度百分比": round(进度百分比, 1),
        }

    def 获取全书进度(self) -> Dict:
        """获取整部小说的完成进度

        返回: {
            "小说名": str,
            "总章数": int,
            "总卷数": int,
            "总目标字数": int,
            "总实际字数": int,
            "已生成章数": int,
            "已优化章数": int,
            "已审核章数": int,
            "完成百分比": float,
            "各卷进度": [卷进度, ...],
            "状态": str
        }
        """
        配置 = self.config.get_all()
        小说配置 = 配置.get("小说", {})
        总章数 = 小说配置.get("总章数", 0)
        总卷数 = 小说配置.get("卷数", 1)
        总目标字数 = 小说配置.get("总字数目标", 0)
        单章目标 = 小说配置.get("单章目标字数", 3200)

        已生成 = 0
        已优化 = 0
        已审核 = 0
        总字数 = 0
        各卷进度 = []

        for 卷号 in range(1, 总卷数 + 1):
            卷进度 = self.获取卷进度(卷号)
            各卷进度.append(卷进度)
            已生成 += 卷进度["已生成章数"]
            已优化 += 卷进度["已优化章数"]
            已审核 += 卷进度["已审核章数"]
            总字数 += 卷进度["本卷实际字数"]

        # 计算全书完成百分比
        if 总目标字数 > 0:
            完成百分比 = min(100.0, (总字数 / 总目标字数) * 100)
        else:
            完成百分比 = min(100.0, (已生成 / max(总章数, 1)) * 100)

        return {
            "小说名": self.小说名,
            "总章数": 总章数,
            "总卷数": 总卷数,
            "总目标字数": 总目标字数,
            "总实际字数": 总字数,
            "已生成章数": 已生成,
            "已优化章数": 已优化,
            "已审核章数": 已审核,
            "完成百分比": round(完成百分比, 1),
            "各卷进度": 各卷进度,
            "状态": "已完成" if 完成百分比 >= 100 else "创作中",
        }

    def 获取最近章节(self, n: int = 5) -> List[Dict]:
        """获取最近N章的进度"""
        配置 = self.config.get_all()
        总章数 = 配置.get("小说", {}).get("总章数", 0)
        结果 = []
        for 章号 in range(max(1, 总章数 - n + 1), 总章数 + 1):
            结果.append(self.获取章节进度(章号))
        return 结果

    def _提取标题(self, 文件路径: Path) -> str:
        """从章节文件提取标题"""
        try:
            内容 = 文件路径.read_text(encoding="utf-8")
            for line in 内容.strip().split("\n"):
                line = line.strip()
                if line.startswith("## "):
                    return line.replace("## ", "").strip()
                if line.startswith("# ") and not line.startswith("## "):
                    return line.replace("# ", "").strip()
        except Exception:
            pass
        return ""

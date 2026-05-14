"""
版本控制 — 章节版本管理与状态标记

功能:
  1. 版本管理：原版 -> 优化版 -> 审核版 -> 发布版
  2. 版本状态标记与追踪
  3. 版本回滚
  4. 版本差异对比
  5. 版本身份校验
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from ..核心引擎.配置加载器 import PROJECT_ROOT


# 版本阶段定义
版本阶段 = ["原始版本", "优化版本", "审核版本", "发布版本"]


class VersionController:
    """版本控制器 — 章节版本管理"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.产出目录 = self.小说目录 / "产出"
        self.版本目录 = self.产出目录 / "版本历史"
        self.版本目录.mkdir(parents=True, exist_ok=True)
        self.版本索引路径 = self.版本目录 / "版本索引.json"
        self._版本索引 = self._加载版本索引()

    def _加载版本索引(self) -> Dict:
        if self.版本索引路径.exists():
            try:
                with open(self.版本索引路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}

    def _保存版本索引(self):
        with open(self.版本索引路径, "w", encoding="utf-8") as f:
            json.dump(self._版本索引, f, ensure_ascii=False, indent=2)

    def _计算哈希(self, 内容: str) -> str:
        return hashlib.md5(内容.encode("utf-8")).hexdigest()

    def 创建版本(self, 章号: int, 内容: str, 阶段: str = "原始版本") -> Dict[str, Any]:
        """创建新的版本记录"""
        if 阶段 not in 版本阶段:
            return {"成功": False, "错误": f"未知版本阶段: {阶段}"}

        版本哈希 = self._计算哈希(内容)
        版本号 = f"v{len(self._版本索引.get(str(章号), [])) + 1}"
        时间戳 = datetime.now().strftime("%Y%m%d_%H%M%S")
        版本文件名 = f"第{章号:03d}章_{阶段}_{时间戳}.md"
        版本文件路径 = self.版本目录 / 版本文件名

        # 保存版本文件
        版本文件路径.write_text(内容, encoding="utf-8")

        # 更新版本索引
        if str(章号) not in self._版本索引:
            self._版本索引[str(章号)] = []

        self._版本索引[str(章号)].append({
            "版本号": 版本号,
            "阶段": 阶段,
            "文件": 版本文件名,
            "哈希": 版本哈希,
            "字数": len(内容),
            "时间": datetime.now().isoformat(),
        })

        self._保存版本索引()
        return {
            "成功": True,
            "章号": 章号,
            "版本号": 版本号,
            "阶段": 阶段,
            "文件": str(版本文件路径),
        }

    def 获取版本列表(self, 章号: int) -> List[Dict]:
        """获取指定章节的所有版本"""
        return self._版本索引.get(str(章号), [])

    def 获取最新版本(self, 章号: int, 阶段: Optional[str] = None) -> Optional[Dict]:
        """获取指定章节的最新版本"""
        版本列表 = self._版本索引.get(str(章号), [])
        if 阶段:
            版本列表 = [v for v in 版本列表 if v.get("阶段") == 阶段]
        return 版本列表[-1] if 版本列表 else None

    def 回滚到版本(self, 章号: int, 版本号: str) -> Dict[str, Any]:
        """回滚到指定版本"""
        版本列表 = self._版本索引.get(str(章号), [])
        目标版本 = next((v for v in 版本列表 if v.get("版本号") == 版本号), None)

        if not 目标版本:
            return {"成功": False, "错误": f"版本 {版本号} 不存在"}

        版本文件 = self.版本目录 / 目标版本["文件"]
        if not 版本文件.exists():
            return {"成功": False, "错误": "版本文件不存在"}

        内容 = 版本文件.read_text(encoding="utf-8")

        # 写入到章节目录
        章节目录 = self.产出目录 / "章节"
        章节目录.mkdir(parents=True, exist_ok=True)
        (章节目录 / f"第{章号:03d}章.md").write_text(内容, encoding="utf-8")

        return {
            "成功": True,
            "章号": 章号,
            "版本号": 版本号,
            "内容": 内容[:200],
        }

    def 对比版本差异(self, 章号: int, 版本A: str, 版本B: str) -> Dict[str, Any]:
        """对比两个版本的差异"""
        import difflib

        def _加载版本内容(章号, 版本号):
            版本列表 = self._版本索引.get(str(章号), [])
            版本 = next((v for v in 版本列表 if v.get("版本号") == 版本号), None)
            if 版本:
                文件 = self.版本目录 / 版本["文件"]
                if 文件.exists():
                    return 文件.read_text(encoding="utf-8")
            return None

        内容A = _加载版本内容(章号, 版本A)
        内容B = _加载版本内容(章号, 版本B)

        if not 内容A or not 内容B:
            return {"成功": False, "错误": "版本文件不存在"}

        # 生成差异
        行A = 内容A.splitlines()
        行B = 内容B.splitlines()
        diff = list(difflib.unified_diff(行A, 行B, fromfile=版本A, tofile=版本B))

        return {
            "成功": True,
            "章号": 章号,
            "版本A": 版本A,
            "版本B": 版本B,
            "差异行数": len(diff),
            "差异内容": "\n".join(diff[:100]),
        }

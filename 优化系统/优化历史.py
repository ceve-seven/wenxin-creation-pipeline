"""
优化历史记录 — 多维检索、版本对比与统计分析

功能:
1. 多维检索（按章节、时间、优化类型、修改状态）
2. 版本对比（原版vs优化版差异显示）
3. 优化数据统计分析
4. 导出功能
"""

import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

from .优化报告 import DiffGenerator, OptimizationStatistics
from ..核心引擎.配置加载器 import PROJECT_ROOT


class HistoryQuery:
    """优化历史记录查询器"""

    def __init__(self, 记录目录: Path, 章节目录: Path, 优化目录: Path):
        self.记录目录 = 记录目录
        self.章节目录 = 章节目录
        self.优化目录 = 优化目录

        self.优化记录路径 = 记录目录 / "优化记录.json"
        self._优化记录 = self._load_优化记录()

    def _load_优化记录(self) -> list:
        if self.优化记录路径.exists():
            try:
                with open(self.优化记录路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def reload(self):
        self._优化记录 = self._load_优化记录()

    def 按章节检索(self, 章号: int) -> List[Dict]:
        return [r for r in self._优化记录 if r.get("章号") == 章号]

    def 按类型检索(self, 类型: str) -> List[Dict]:
        return [r for r in self._优化记录 if r.get("类型") == 类型]

    def 按时间范围检索(self, 起始: datetime, 结束: datetime) -> List[Dict]:
        result = []
        for r in self._优化记录:
            try:
                record_time = datetime.fromisoformat(r["时间"])
                if 起始 <= record_time <= 结束:
                    result.append(r)
            except (ValueError, KeyError):
                continue
        return result

    def 按修改状态检索(self, 已修改: bool = True) -> List[Dict]:
        return [r for r in self._优化记录 if r.get("类型") == "单章" and r.get("有内容修改") == 已修改]

    def 复合检索(self, **kwargs) -> List[Dict]:
        结果 = self._优化记录.copy()
        if "章号" in kwargs and kwargs["章号"] is not None:
            结果 = [r for r in 结果 if r.get("章号") == kwargs["章号"]]
        if "类型" in kwargs and kwargs["类型"]:
            结果 = [r for r in 结果 if r.get("类型") == kwargs["类型"]]
        if "起始时间" in kwargs and kwargs["起始时间"]:
            结果 = [r for r in 结果 if datetime.fromisoformat(r.get("时间", "2000-01-01")) >= kwargs["起始时间"]]
        if "结束时间" in kwargs and kwargs["结束时间"]:
            结果 = [r for r in 结果 if datetime.fromisoformat(r.get("时间", "2000-01-01")) <= kwargs["结束时间"]]
        if "已修改" in kwargs and kwargs["已修改"] is not None:
            结果 = [r for r in 结果 if r.get("有内容修改") == kwargs["已修改"]]
        if "最低分" in kwargs:
            结果 = [r for r in 结果 if isinstance(r.get("总分"), (int, float)) and r["总分"] >= kwargs["最低分"]]
        if "关键词" in kwargs and kwargs["关键词"]:
            kw = kwargs["关键词"]
            结果 = [r for r in 结果 if kw in str(r.get("标题", "")) or kw in str(r.get("详情", ""))]
        return 结果

    def 获取版本内容(self, 章号: int, 版本: str = "最新") -> Optional[Tuple[str, str]]:
        if 版本 == "原版":
            path = self.章节目录 / f"第{章号:03d}章.md"
            if path.exists():
                return (path.read_text(encoding="utf-8"), "原版")
        elif 版本 == "优化版":
            path = self.优化目录 / f"第{章号:03d}章.md"
            if path.exists():
                return (path.read_text(encoding="utf-8"), "优化版")
        elif 版本 == "最新":
            opt_path = self.优化目录 / f"第{章号:03d}章.md"
            if opt_path.exists():
                return (opt_path.read_text(encoding="utf-8"), "优化版")
            orig_path = self.章节目录 / f"第{章号:03d}章.md"
            if orig_path.exists():
                return (orig_path.read_text(encoding="utf-8"), "原版")
        return None

    def 对比版本差异(self, 章号: int) -> Dict[str, Any]:
        原版 = self.获取版本内容(章号, "原版")
        优化版 = self.获取版本内容(章号, "优化版")
        if not 原版 and not 优化版:
            return {"章号": 章号, "错误": "章节文件不存在"}
        if not 原版:
            return {"章号": 章号, "错误": "原版文件不存在"}
        if not 优化版:
            return {"章号": 章号, "错误": "优化版文件不存在"}

        原内容, _ = 原版
        优内容, _ = 优化版
        差异列表 = DiffGenerator.生成行级差异(原内容, 优内容)
        差异统计 = DiffGenerator.生成差异统计(差异列表)

        return {
            "章号": 章号,
            "原版字数": len(原内容),
            "优化版字数": len(优内容),
            "差异行数": len([d for d in 差异列表 if d["类型"] != "不变"]),
            "差异统计": 差异统计,
            "差异列表": 差异列表,
            "markdown差异": DiffGenerator.格式化为markdown差异(差异列表),
        }

    def 获取所有历史版本(self, 章号: int) -> List[Dict]:
        版本列表 = []
        原版路径 = self.章节目录 / f"第{章号:03d}章.md"
        if 原版路径.exists():
            版本列表.append({"版本": "原版", "路径": str(原版路径), "时间": datetime.fromtimestamp(原版路径.stat().st_mtime).isoformat()})

        优化版路径 = self.优化目录 / f"第{章号:03d}章.md"
        if 优化版路径.exists():
            版本列表.append({"版本": "优化版", "路径": str(优化版路径), "时间": datetime.fromtimestamp(优化版路径.stat().st_mtime).isoformat()})

        if self.优化目录.exists():
            for f in sorted(self.优化目录.glob(f"第{章号:03d}章.*.md")):
                if "原版" in f.name:
                    m = re.search(r'原版\.(\d{14})', f.name)
                    time_str = m.group(1) if m else ""
                    try:
                        time = datetime.strptime(time_str, '%Y%m%d%H%M%S').isoformat() if time_str else ""
                    except ValueError:
                        time = ""
                    版本列表.append({"版本": "原版备份", "路径": str(f), "时间": time})

        return 版本列表

    def 获取汇总统计(self) -> Dict[str, Any]:
        return OptimizationStatistics.计算汇总统计(self._优化记录)

    def 获取趋势分析(self) -> Dict[str, Any]:
        return OptimizationStatistics.生成趋势分析(self._优化记录)

    def 导出检索结果(self, 检索结果: List[Dict], 格式: str = "json", 输出路径: Optional[Path] = None) -> str:
        if 格式 == "json":
            content = json.dumps(检索结果, ensure_ascii=False, indent=2)
        else:
            content = str(检索结果)
        if 输出路径:
            输出路径.parent.mkdir(parents=True, exist_ok=True)
            输出路径.write_text(content, encoding="utf-8")
        return content

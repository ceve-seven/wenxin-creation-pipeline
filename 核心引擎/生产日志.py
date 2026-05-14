"""
生产日志 — 记录每次操作，支持回溯和统计

增强特性:
  - 结构化日志记录
  - 多种查询方式（按章节、按操作类型、按时间范围）
  - 详细统计分析（含趋势分析）
  - 日志导出功能（JSON/Markdown格式）
  - 自动清理过期日志
  - 日志缓存机制
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple


class ProductionLog:
    """生产日志管理器"""

    def __init__(self, 小说名: str):
        from .配置加载器 import PROJECT_ROOT
        self.日志路径 = PROJECT_ROOT / "小说库" / 小说名 / "生产日志.json"
        self._data = None
        self._stats_cache = {}

    def _load(self) -> dict:
        if self._data is None:
            if self.日志路径.exists():
                try:
                    with open(self.日志路径, "r", encoding="utf-8") as f:
                        self._data = json.load(f)
                except (json.JSONDecodeError, Exception):
                    self._数据 = {"记录": [], "_meta": {"version": "3.0"}}
            else:
                self._data = {"记录": [], "_meta": {"version": "3.0"}}
        return self._data

    def _save(self):
        self.日志路径.parent.mkdir(parents=True, exist_ok=True)
        if "_meta" not in self._data:
            self._data["_meta"] = {}
        self._data["_meta"].update({
            "version": "3.0",
            "last_modified": datetime.now().isoformat(),
            "record_count": len(self._data.get("记录", [])),
        })
        with open(self.日志路径, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
        self._stats_cache.clear()

    def _generate_operation_id(self) -> str:
        now = datetime.now()
        return f"OP{now.strftime('%Y%m%d%H%M%S')}{len(self._data.get('记录', [])):03d}"

    def log(self, 操作: str, 章节: int = None, 详情: str = "", 状态: str = "成功",
            耗时: float = None, 字数: int = None, 额外信息: dict = None):
        """记录操作日志"""
        data = self._load()
        entry = {
            "时间": datetime.now().isoformat(),
            "操作": 操作,
            "状态": 状态,
            "操作ID": self._generate_operation_id(),
        }
        if 章节 is not None:
            entry["章节"] = 章节
        if 详情:
            entry["详情"] = 详情[:500]
        if 耗时 is not None:
            entry["耗时"] = round(耗时, 2)
        if 字数 is not None:
            entry["字数"] = 字数
        if 额外信息:
            entry["额外信息"] = {k: v[:100] if isinstance(v, str) else v
                                for k, v in 额外信息.items() if v is not None}

        data["记录"].append(entry)
        self._save()

    def 获取最近记录(self, n: int = 10) -> list:
        return self._load()["记录"][-n:]

    def 获取章节记录(self, 章节号: int) -> list:
        return [r for r in self._load()["记录"] if r.get("章节") == 章节号]

    def 获取操作记录(self, 操作类型: str) -> list:
        return [r for r in self._load()["记录"] if r.get("操作") == 操作类型]

    def 获取时间范围记录(self, 开始时间: datetime, 结束时间: datetime) -> list:
        result = []
        for r in self._load()["记录"]:
            try:
                record_time = datetime.fromisoformat(r["时间"])
                if 开始时间 <= record_time <= 结束时间:
                    result.append(r)
            except (ValueError, KeyError):
                continue
        return result

    def 获取失败记录(self) -> list:
        return [r for r in self._load()["记录"] if r.get("状态") == "失败"]

    def 获取统计(self) -> dict:
        if "full" in self._stats_cache:
            return self._stats_cache["full"]

        记录 = self._load()["记录"]
        if not 记录:
            return {"总操作": 0, "成功": 0, "失败": 0, "按操作": {}}

        成功 = sum(1 for r in 记录 if r.get("状态") == "成功")
        失败 = sum(1 for r in 记录 if r.get("状态") == "失败")
        警告 = sum(1 for r in 记录 if r.get("状态") == "警告")

        操作统计 = {}
        for r in 记录:
            op = r.get("操作", "未知")
            操作统计[op] = 操作统计.get(op, {"总数": 0, "成功": 0, "失败": 0})
            操作统计[op]["总数"] += 1
            if r.get("状态") == "成功":
                操作统计[op]["成功"] += 1
            elif r.get("状态") == "失败":
                操作统计[op]["失败"] += 1

        日期统计 = {}
        for r in 记录:
            date = r["时间"][:10]
            日期统计[date] = 日期统计.get(date, 0) + 1

        章节统计 = {}
        for r in 记录:
            ch = r.get("章节")
            if ch:
                章节统计[ch] = 章节统计.get(ch, 0) + 1

        耗时统计 = {}
        for r in 记录:
            op = r.get("操作", "未知")
            耗时 = r.get("耗时")
            if 耗时:
                耗时统计.setdefault(op, []).append(耗时)

        平均耗时 = {}
        for op, times in 耗时统计.items():
            if times:
                平均耗时[op] = {
                    "平均": round(sum(times) / len(times), 2),
                    "最大": round(max(times), 2),
                    "最小": round(min(times), 2),
                }

        总字数 = sum(r.get("字数", 0) for r in 记录)

        result = {
            "总操作": len(记录),
            "成功": 成功,
            "失败": 失败,
            "警告": 警告,
            "成功率": round(成功 / len(记录) * 100, 1) if 记录 else 0,
            "总字数": 总字数,
            "按操作": 操作统计,
            "按日期": 日期统计,
            "按章节": 章节统计,
            "平均耗时": 平均耗时,
            "最后更新": self._data.get("_meta", {}).get("last_modified"),
        }

        self._stats_cache["full"] = result
        return result

    def export_to_markdown(self, output_path: Optional[Path] = None) -> str:
        """导出日志为Markdown格式"""
        stats = self.获取统计()
        记录 = self._load()["记录"]

        lines = [
            "# 生产日志报告",
            "",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 概览",
            "",
            f"- 总操作数: {stats['总操作']}",
            f"- 成功: {stats['成功']} ({stats['成功率']}%)",
            f"- 失败: {stats['失败']}",
            f"- 警告: {stats['警告']}",
            f"- 总字数: {stats['总字数']:,}",
            "",
            "## 按操作类型统计",
            "",
        ]

        for op, op_stats in stats["按操作"].items():
            lines.append(f"### {op}")
            lines.append(f"- 总数: {op_stats['总数']}")
            lines.append(f"- 成功: {op_stats['成功']}")
            lines.append(f"- 失败: {op_stats['失败']}")
            lines.append("")

        if stats["平均耗时"]:
            lines.append("## 耗时统计")
            lines.append("")
            for op, times in stats["平均耗时"].items():
                lines.append(f"- **{op}**: 平均 {times['平均']}秒 (最小 {times['最小']}秒, 最大 {times['最大']}秒)")
            lines.append("")

        lines.append("## 最近操作记录")
        lines.append("")
        lines.append("| 时间 | 操作 | 章节 | 状态 | 详情 |")
        lines.append("|------|------|------|------|------|")

        for r in reversed(self.获取最近记录(20)):
            时间 = r["时间"][:19].replace("T", " ")
            操作 = r.get("操作", "")
            章节 = r.get("章节", "")
            状态 = r.get("状态", "")
            详情 = r.get("详情", "")[:30]
            lines.append(f"| {时间} | {操作} | {章节} | {状态} | {详情} |")

        md_content = "\n".join(lines)

        if output_path:
            output_path.write_text(md_content, encoding="utf-8")

        return md_content

    def clean_old_records(self, days_to_keep: int = 90) -> int:
        """清理指定天数之前的日志记录"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        data = self._load()
        original_count = len(data["记录"])

        data["记录"] = [
            r for r in data["记录"]
            if datetime.fromisoformat(r["时间"]) >= cutoff_date
        ]

        deleted_count = original_count - len(data["记录"])
        if deleted_count > 0:
            self._save()

        return deleted_count

    def clear_cache(self):
        """清理统计缓存"""
        self._stats_cache.clear()

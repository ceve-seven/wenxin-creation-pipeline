"""
优化报告 — 差异对比、报告格式化与统计分析
"""

import difflib
from typing import Dict, List, Any


class DiffGenerator:
    """差异对比生成器"""

    @staticmethod
    def 生成行级差异(原内容: str, 新内容: str) -> List[Dict[str, Any]]:
        原行 = 原内容.splitlines()
        新行 = 新内容.splitlines()
        matcher = difflib.SequenceMatcher(None, 原行, 新行)
        差异 = []
        原行号 = 0
        新行号 = 0
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(i1, i2):
                    差异.append({"类型": "不变", "原行": 原行[k], "新行": 原行[k], "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    原行号 += 1
                    新行号 += 1
            elif tag == "replace":
                for k in range(max(i2 - i1, j2 - j1)):
                    old_line = 原行[i1 + k] if i1 + k < i2 else ""
                    new_line = 新行[j1 + k] if j1 + k < j2 else ""
                    if old_line and new_line:
                        差异.append({"类型": "修改", "原行": old_line, "新行": new_line, "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    elif old_line:
                        差异.append({"类型": "删除", "原行": old_line, "新行": "", "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    elif new_line:
                        差异.append({"类型": "新增", "原行": "", "新行": new_line, "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    if old_line: 原行号 += 1
                    if new_line: 新行号 += 1
            elif tag == "delete":
                for k in range(i1, i2):
                    差异.append({"类型": "删除", "原行": 原行[k], "新行": "", "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    原行号 += 1
            elif tag == "insert":
                for k in range(j1, j2):
                    差异.append({"类型": "新增", "原行": "", "新行": 新行[k], "行号原": 原行号 + 1, "行号新": 新行号 + 1})
                    新行号 += 1
        return 差异

    @staticmethod
    def 生成差异统计(差异列表: List[Dict]) -> Dict[str, int]:
        统计 = {"新增": 0, "删除": 0, "修改": 0, "不变": 0}
        for d in 差异列表:
            if d["类型"] in 统计:
                统计[d["类型"]] += 1
        return 统计

    @staticmethod
    def 格式化为markdown差异(差异列表: List[Dict]) -> str:
        lines = []
        in_change = False
        for d in 差异列表:
            if d["类型"] == "不变":
                if in_change:
                    lines.append("```")
                    in_change = False
                lines.append(d["新行"])
            else:
                if not in_change:
                    lines.append(f"\n**修改区域（第{d['行号原']}行 → 第{d['行号新']}行）**")
                    lines.append("```diff")
                    in_change = True
                if d["类型"] == "新增":
                    lines.append(f"+ {d['新行']}")
                elif d["类型"] == "删除":
                    lines.append(f"- {d['原行']}")
                elif d["类型"] == "修改":
                    lines.append(f"- {d['原行']}")
                    lines.append(f"+ {d['新行']}")
        if in_change:
            lines.append("```")
        return "\n".join(lines)


class ReportFormatter:
    """报告格式化器"""

    @staticmethod
    def 生成概览报告(优化结果: Dict[str, Any]) -> str:
        if 优化结果.get("类型") == "合集":
            return ReportFormatter._格式化合集概览(优化结果)
        return ReportFormatter._格式化单章概览(优化结果)

    @staticmethod
    def _格式化单章概览(结果: Dict) -> str:
        章号 = 结果.get("章号", "?")
        总分 = 结果.get("总分", 0)
        建议数 = len(结果.get("优化建议", []))
        return f"# 优化概览 · 第{章号:03d}章\n\n**总分：{总分:.2f}/10**\n\n## 关键指标\n- 优化建议：{建议数}条"

    @staticmethod
    def _格式化合集概览(结果: Dict) -> str:
        return f"# 合集优化概览 · 第{结果.get('起点章','?')}章-第{结果.get('终点章','?')}章\n\n**总分：{结果.get('总分',0):.2f}/10**"


class OptimizationStatistics:
    """优化数据统计分析"""

    @staticmethod
    def 计算汇总统计(优化记录列表: List[Dict]) -> Dict[str, Any]:
        单章记录 = [r for r in 优化记录列表 if r.get("类型") == "单章"]
        合集记录 = [r for r in 优化记录列表 if r.get("类型") == "合集"]
        总优化次数 = len(单章记录)
        已优化章节 = len(set(r.get("章号") for r in 单章记录 if r.get("章号")))
        已修改章节 = sum(1 for r in 单章记录 if r.get("有内容修改"))
        总分列表 = [r.get("总分", 0) for r in 单章记录 if r.get("总分")]
        平均分 = sum(总分列表) / len(总分列表) if 总分列表 else 0
        总建议数 = sum(r.get("优化建议总数", 0) for r in 单章记录)
        总作者建议 = sum(r.get("作者建议数", 0) for r in 单章记录)
        return {
            "总优化次数": 总优化次数, "总合集次数": len(合集记录),
            "已优化章节数": 已优化章节, "已修改章节数": 已修改章节,
            "平均分": round(平均分, 2), "总优化建议数": 总建议数,
            "总作者建议数": 总作者建议,
            "修改覆盖率": f"{round(已修改章节 / 已优化章节 * 100, 1)}%" if 已优化章节 else "0%",
        }

    @staticmethod
    def 生成趋势分析(优化记录列表: List[Dict]) -> Dict[str, Any]:
        单章记录 = sorted([r for r in 优化记录列表 if r.get("类型") == "单章"], key=lambda x: x.get("章号", 0))
        分数趋势 = [{"章号": r.get("章号"), "总分": r.get("总分", 0)} for r in 单章记录]
        移动平均 = []
        for i in range(len(分数趋势)):
            start = max(0, i - 2)
            end = min(len(分数趋势), i + 3)
            scores = [分数趋势[j]["总分"] for j in range(start, end)]
            移动平均.append(round(sum(scores) / len(scores), 2))
        return {
            "分数趋势": 分数趋势, "移动平均": 移动平均,
            "最高分": max((r.get("总分", 0) for r in 单章记录), default=0),
            "最低分": min((r.get("总分", 0) for r in 单章记录), default=0),
        }

"""
发布质量控制 — 确保生成内容达到可发布级别

质量控制流程:
  1. 内容格式规范化（排版/标点/段落）
  2. 章节结构完整性检查
  3. 出版级格式标准校验
  4. 审核状态管理（待审核 -> 已通过 -> 可发布）
  5. 发布版本管理与输出
"""

import json
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from ..核心引擎.配置加载器 import PROJECT_ROOT, ConfigLoader


class PublishQualityController:
    """发布质量控制 — 确保内容达到可发布级别"""

    # 发布级别格式标准
    格式标准 = {
        "章节标题格式": r"^## 第\d+章 .+$",
        "段落最大字数": 200,
        "建议段落字数": (20, 80),
        "对话引号配对": True,
        "禁止连续空行": True,
        "禁止末尾空白": True,
        "标题后必须换行": True,
    }

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.产出目录 = self.小说目录 / "产出" / "章节"
        self.可发布目录 = self.小说目录 / "产出" / "可发布"
        self.可发布目录.mkdir(parents=True, exist_ok=True)

    def 规范化格式(self, 章节内容: str, 章号: int) -> Tuple[str, List[str]]:
        """规范化章节格式，确保符合发布标准

        返回: (规范化后的内容, 修改记录)
        """
        修改记录 = []
        lines = 章节内容.split("\n")

        # 1. 确保标题格式正确
        规范化后 = []
        for i, line in enumerate(lines):
            if i == 0 and not line.startswith("## "):
                # 尝试修复标题
                stripped = line.strip()
                if stripped.startswith("# "):
                    规范化后.append(f"## {stripped[2:].strip()}")
                    修改记录.append(f"第1行: 标题格式修正 # -> ##")
                elif stripped:
                    规范化后.append(f"## 第{章号}章 {stripped}")
                    修改记录.append(f"第1行: 添加标题前缀")
                else:
                    规范化后.append(line)
            else:
                规范化后.append(line)

        # 2. 修复段落间距（段落间保留一个空行）
        内容 = "\n".join(规范化后)
        内容 = re.sub(r'\n{3,}', '\n\n', 内容)  # 多个空行 -> 一个空行

        # 3. 移除行尾空白
        内容 = re.sub(r'[ \t]+\n', '\n', 内容)

        # 4. 确保文件末尾有换行
        内容 = 内容.rstrip('\n') + '\n'

        if 修改记录:
            return 内容, 修改记录
        return 章节内容, ["格式无需修改"]

    def 检查出版标准(self, 章节内容: str) -> Dict[str, Any]:
        """检查是否符合出版级标准"""
        结果 = {}
        lines = 章节内容.split("\n")

        # 检查标题格式
        标题匹配 = re.match(r'^## 第\d+章 .+$', lines[0].strip()) if lines else None
        结果["标题格式"] = {"通过": bool(标题匹配), "当前": lines[0][:50] if lines else "空"}

        # 检查段落长度
        段落 = [l.strip() for l in lines if l.strip()]
        超标段落 = [i for i, p in enumerate(段落) if len(p) > self.格式标准["段落最大字数"]]
        结果["段落长度"] = {"通过": len(超标段落) == 0, "超标数": len(超标段落)}

        # 检查对话引号
        对话行 = [l for l in 段落 if '"' in l]
        引号不配对 = sum(1 for l in 对话行 if l.count('"') % 2 != 0)
        结果["引号配对"] = {"通过": 引号不配对 == 0, "不配对行数": 引号不配对}

        # 检查连续空行
        空行序列 = re.findall(r'\n{3,}', 章节内容)
        结果["连续空行"] = {"通过": len(空行序列) == 0, "出现次数": len(空行序列)}

        # 检查末尾
        结果["末尾换行"] = {"通过": 章节内容.endswith("\n")}

        # 综合判断
        所有检查 = [v.get("通过", False) for v in 结果.values()]
        全部通过 = all(所有检查)

        return {
            "通过": 全部通过,
            "检查结果": 结果,
            "通过项": sum(所有检查),
            "总项数": len(所有检查),
        }

    def 输出可发布版本(self, 章号: int) -> Dict[str, Any]:
        """生成可发布版本的章节文件"""
        源文件 = self.产出目录 / f"第{章号:03d}章.md"
        if not 源文件.exists():
            return {"成功": False, "错误": f"源文件不存在: {源文件}"}

        内容 = 源文件.read_text(encoding="utf-8")

        # 规范化格式
        规范化内容, 修改记录 = self.规范化格式(内容, 章号)

        # 检查出版标准
        检查结果 = self.检查出版标准(规范化内容)

        # 输出到可发布目录
        输出文件 = self.可发布目录 / f"第{章号:03d}章_可发布.md"
        输出文件.write_text(规范化内容, encoding="utf-8")

        return {
            "成功": True,
            "章号": 章号,
            "源文件": str(源文件),
            "输出文件": str(输出文件),
            "修改记录": 修改记录,
            "格式检查": 检查结果,
            "字数": len(规范化内容),
        }

    def 批量输出可发布版本(self, 起始章: int, 结束章: int) -> List[Dict]:
        """批量生成可发布版本"""
        结果 = []
        for 章号 in range(起始章, 结束章 + 1):
            r = self.输出可发布版本(章号)
            结果.append(r)
        return 结果

    def 获取待审核章节(self) -> List[int]:
        """获取已生成但尚未输出可发布版本的章节"""
        已生成 = sorted([
            int(re.search(r'第(\d+)章', f.name).group(1))
            for f in self.产出目录.glob("第*章.md")
            if re.search(r'第(\d+)章', f.name)
        ])
        已发布 = set()
        if self.可发布目录.exists():
            for f in self.可发布目录.glob("第*章_可发布.md"):
                m = re.search(r'第(\d+)章', f.name)
                if m:
                    已发布.add(int(m.group(1)))
        return [ch for ch in 已生成 if ch not in 已发布]

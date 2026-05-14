"""
文件管理 — 小说文件的导航与打开

功能:
  1. 一键打开章节Markdown文件（默认Notepad++）
  2. 章节文件导航（上一章/下一章/指定章）
  3. 列出所有章节文件及其状态
"""

import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..核心引擎.配置加载器 import PROJECT_ROOT


class 文件管理器:
    """小说文件管理器 — 打开/导航/列出章节文件"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.章节目录 = self.小说目录 / "产出" / "章节"
        self.优化目录 = self.小说目录 / "产出" / "优化章节"
        self.发布目录 = self.小说目录 / "产出" / "发布版本"

    def 打开文件(self, 文件路径: Path) -> bool:
        """用默认编辑器打开文件，优先使用Notepad++"""
        if not 文件路径.exists():
            return False

        # 尝试Notepad++
        npp_paths = [
            r"C:\Program Files\Notepad++\notepad++.exe",
            r"C:\Program Files (x86)\Notepad++\notepad++.exe",
        ]
        for npp in npp_paths:
            if Path(npp).exists():
                try:
                    subprocess.Popen([npp, "-multiInst", "-notabbar",
                                      str(文件路径.resolve())],
                                     shell=True)
                    return True
                except Exception:
                    pass
                break

        # 回退到系统默认打开方式
        try:
            os.startfile(str(文件路径.resolve()))
            return True
        except Exception:
            return False

    def 打开章节(self, 章号: int, 优化版: bool = False) -> bool:
        """打开指定章节的Markdown文件"""
        目录 = self.优化目录 if 优化版 else self.章节目录
        文件 = 目录 / f"第{章号:03d}章.md"
        return self.打开文件(文件)

    def 获取章节文件列表(self) -> List[Dict]:
        """获取所有章节文件列表及其状态"""
        所有章节 = {}

        # 扫描原始章节
        if self.章节目录.exists():
            for f in sorted(self.章节目录.glob("第*.md")):
                章号 = self._从文件名提取章号(f.name)
                if 章号:
                    所有章节[章号] = {"章号": 章号, "原始": str(f.resolve()), "优化": "", "发布": ""}

        # 扫描优化版
        if self.优化目录.exists():
            for f in sorted(self.优化目录.glob("第*.md")):
                章号 = self._从文件名提取章号(f.name)
                if 章号 and 章号 in 所有章节:
                    所有章节[章号]["优化"] = str(f.resolve())
                elif 章号:
                    所有章节[章号] = {"章号": 章号, "原始": "", "优化": str(f.resolve()), "发布": ""}

        # 扫描发布版
        if self.发布目录.exists():
            for f in sorted(self.发布目录.glob("第*.md")):
                章号 = self._从文件名提取章号(f.name)
                if 章号 and 章号 in 所有章节:
                    所有章节[章号]["发布"] = str(f.resolve())

        return [所有章节[k] for k in sorted(所有章节.keys())]

    def 获取章节文件路径(self, 章号: int, 优先版本: str = "原始") -> Optional[Path]:
        """获取章节文件的路径，按版本优先级返回

        参数:
            章号: 章节号
            优先版本: "原始" / "优化" / "发布"
        """
        目录映射 = {
            "原始": self.章节目录,
            "优化": self.优化目录,
            "发布": self.发布目录,
        }
        目录 = 目录映射.get(优先版本, self.章节目录)
        文件 = 目录 / f"第{章号:03d}章.md"
        if 文件.exists():
            return 文件

        # 回退到其他版本
        for 版本 in ["原始", "优化", "发布"]:
            目录 = 目录映射[版本]
            文件 = 目录 / f"第{章号:03d}章.md"
            if 文件.exists():
                return 文件
        return None

    def 打开上下文菜单(self) -> Dict:
        """获取文件管理的上下文信息"""
        列表 = self.获取章节文件列表()
        原始数 = sum(1 for f in 列表 if f.get("原始"))
        优化数 = sum(1 for f in 列表 if f.get("优化"))
        发布数 = sum(1 for f in 列表 if f.get("发布"))
        return {
            "总章节文件数": len(列表),
            "原始版本": 原始数,
            "优化版本": 优化数,
            "发布版本": 发布数,
        }

    @staticmethod
    def _从文件名提取章号(文件名: str) -> Optional[int]:
        """从文件名提取章号，如 '第001章.md' -> 1"""
        import re
        m = re.search(r'第(\d+)章', 文件名)
        if m:
            return int(m.group(1))
        return None

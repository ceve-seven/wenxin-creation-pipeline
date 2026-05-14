"""
配置历史管理器 — 配置的版本历史追踪、差异对比、回滚

功能:
  1. 自动记录每次配置变更的版本快照
  2. 版本间差异对比（逐字段变化）
  3. 回滚到指定历史版本
  4. 版本历史查询与汇总
"""

import json
import copy
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

from ..核心引擎.配置加载器 import PROJECT_ROOT


class 配置历史管理器:
    """配置历史管理器 — 追踪配置变更、版本管理、回滚"""

    def __init__(self, 小说名: str, 配置类型: str):
        self.小说名 = 小说名
        self.配置类型 = 配置类型
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.历史目录 = self.小说目录 / "配置" / "配置历史"
        self.历史目录.mkdir(parents=True, exist_ok=True)
        self.索引路径 = self.历史目录 / f"{配置类型}_历史索引.json"
        self._索引 = self._加载索引()

    def _加载索引(self) -> Dict:
        if self.索引路径.exists():
            try:
                with open(self.索引路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {"版本列表": [], "当前版本": 0}

    def _保存索引(self):
        with open(self.索引路径, "w", encoding="utf-8") as f:
            json.dump(self._索引, f, ensure_ascii=False, indent=2)

    def 记录版本(self, 配置数据: Dict, 变更说明: str,
                 变更人: str = "作者") -> Dict:
        """记录一个新版本

        参数:
            配置数据: 完整的配置快照
            变更说明: 本次变更的描述
            变更人: 变更操作人

        返回: 版本记录
        """
        当前版本 = self._索引.get("当前版本", 0)
        新版本号 = 当前版本 + 1
        时间戳 = datetime.now().strftime("%Y%m%d_%H%M%S")
        文件名 = f"{self.配置类型}_v{新版本号}_{时间戳}.json"
        文件路径 = self.历史目录 / 文件名

        版本数据 = {
            "_meta": {
                "版本号": 新版本号,
                "配置类型": self.配置类型,
                "小说名": self.小说名,
                "创建时间": datetime.now().isoformat(),
                "变更说明": 变更说明,
                "变更人": 变更人,
            },
            "配置": 配置数据,
        }

        with open(文件路径, "w", encoding="utf-8") as f:
            json.dump(版本数据, f, ensure_ascii=False, indent=2)

        版本记录 = {
            "版本号": 新版本号,
            "文件名": 文件名,
            "文件路径": str(文件路径),
            "创建时间": datetime.now().isoformat(),
            "变更说明": 变更说明,
            "变更人": 变更人,
        }

        self._索引["版本列表"].append(版本记录)
        self._索引["当前版本"] = 新版本号
        self._保存索引()

        return 版本记录

    def 获取版本列表(self) -> List[Dict]:
        """获取所有版本记录"""
        return list(self._索引.get("版本列表", []))

    def 获取版本详情(self, 版本号: int) -> Optional[Dict]:
        """获取指定版本的完整配置数据"""
        for 版本 in self._索引.get("版本列表", []):
            if 版本.get("版本号") == 版本号:
                路径 = Path(版本["文件路径"])
                if 路径.exists():
                    try:
                        with open(路径, "r", encoding="utf-8") as f:
                            return json.load(f)
                    except (json.JSONDecodeError, IOError):
                        pass
                break
        return None

    def 对比版本(self, 版本号A: int, 版本号B: int) -> Dict:
        """对比两个版本的差异

        返回: {
            "A版本": 版本号A,
            "B版本": 版本号B,
            "A时间": "...",
            "B时间": "...",
            "差异": [
                {"路径": "...", "A值": ..., "B值": ..., "变更类型": "新增/删除/修改"},
            ],
            "统计": {"新增": N, "删除": N, "修改": N},
        }
        """
        数据A = self.获取版本详情(版本号A)
        数据B = self.获取版本详情(版本号B)

        if not 数据A or not 数据B:
            return {"错误": "版本不存在", "A版本": 版本号A, "B版本": 版本号B}

        配置A = 数据A.get("配置", {})
        配置B = 数据B.get("配置", {})

        元信息A = 数据A.get("_meta", {})
        元信息B = 数据B.get("_meta", {})

        差异列表 = []
        统计 = {"新增": 0, "删除": 0, "修改": 0}

        def _递归对比(前缀: str, a: Any, b: Any):
            nonlocal 统计
            if isinstance(a, dict) and isinstance(b, dict):
                所有键 = set(list(a.keys()) + list(b.keys()))
                for 键 in sorted(所有键):
                    if 键.startswith("_"):
                        continue
                    子路径 = f"{前缀}.{键}" if 前缀 else 键
                    if 键 not in a:
                        差异列表.append({
                            "路径": 子路径, "变更类型": "新增",
                            "A值": None, "B值": b[键],
                        })
                        统计["新增"] += 1
                    elif 键 not in b:
                        差异列表.append({
                            "路径": 子路径, "变更类型": "删除",
                            "A值": a[键], "B值": None,
                        })
                        统计["删除"] += 1
                    else:
                        _递归对比(子路径, a[键], b[键])
            elif isinstance(a, list) and isinstance(b, list):
                if a != b:
                    差异列表.append({
                        "路径": 前缀, "变更类型": "修改",
                        "A值": a, "B值": b,
                    })
                    统计["修改"] += 1
            else:
                if a != b:
                    差异列表.append({
                        "路径": 前缀, "变更类型": "修改",
                        "A值": a, "B值": b,
                    })
                    统计["修改"] += 1

        _递归对比("", 配置A, 配置B)

        return {
            "A版本": 版本号A,
            "B版本": 版本号B,
            "A时间": 元信息A.get("创建时间", ""),
            "B时间": 元信息B.get("创建时间", ""),
            "变更说明A": 元信息A.get("变更说明", ""),
            "变更说明B": 元信息B.get("变更说明", ""),
            "差异": 差异列表,
            "统计": 统计,
        }

    def 回滚到版本(self, 目标版本号: int, 变更人: str = "作者") -> Tuple[bool, str, Optional[Dict]]:
        """回滚到指定版本

        回滚逻辑: 读取目标版本的配置快照，作为新的版本保存（不会删除中间版本）

        返回: (成功, 消息, 新版本记录)
        """
        目标数据 = self.获取版本详情(目标版本号)
        if not 目标数据:
            return False, f"版本 {目标版本号} 不存在", None

        目标配置 = 目标数据.get("配置", {})
        元信息 = 目标数据.get("_meta", {})
        变更说明 = f"回滚到 v{目标版本号} ({元信息.get('变更说明', '')})"

        新版本 = self.记录版本(目标配置, 变更说明, 变更人)
        return True, f"已回滚到版本 v{目标版本号}，生成新版本 v{新版本['版本号']}", 新版本

    def 获取版本统计(self) -> Dict:
        """获取版本统计信息"""
        版本列表 = self._索引.get("版本列表", [])
        if not 版本列表:
            return {"总版本数": 0, "当前版本": 0}

        版本号列表 = [v["版本号"] for v in 版本列表]
        时间列表 = [v["创建时间"] for v in 版本列表]
        变更人列表 = list(set(v.get("变更人", "未知") for v in 版本列表))

        首次 = 版本列表[0]
        最近 = 版本列表[-1]

        return {
            "总版本数": len(版本列表),
            "当前版本": self._索引.get("当前版本", 0),
            "版本范围": f"v{min(版本号列表)} ~ v{max(版本号列表)}",
            "首次创建": 首次.get("创建时间", ""),
            "最近修改": 最近.get("创建时间", ""),
            "最近变更": 最近.get("变更说明", ""),
            "变更人列表": 变更人列表,
        }

    def 清理旧版本(self, 保留最近N个: int = 20) -> int:
        """清理旧版本，只保留最近N个版本"""
        版本列表 = self._索引.get("版本列表", [])
        if len(版本列表) <= 保留最近N个:
            return 0

        待删除 = 版本列表[:-保留最近N个]
        保留 = 版本列表[-保留最近N个:]

        for 版本 in 待删除:
            路径 = Path(版本["文件路径"])
            if 路径.exists():
                路径.unlink()

        self._索引["版本列表"] = 保留
        self._保存索引()
        return len(待删除)

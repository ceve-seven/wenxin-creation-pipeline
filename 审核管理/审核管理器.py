"""
审核管理器 — 人工审核确认机制与审核状态管理

核心功能:
  1. 严格的审核流程（待审核 -> 审核中 -> 已通过/已驳回）
  2. 审核状态标记与追踪
  3. 审核历史记录
  4. 自动发布控制（只有通过审核的内容才能输出）
  5. 审核统计与报告
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from ..核心引擎.配置加载器 import PROJECT_ROOT
from ..配置管理.小说配置管理器 import 小说配置管理器


# 审核状态定义
审核状态 = {
    "待审核": "内容已生成，等待审核",
    "审核中": "正在人工审核",
    "已通过": "审核通过，可以发布",
    "已驳回": "审核未通过，需要修改",
    "部分采纳": "部分修改被采纳",
}


class AuditManager:
    """审核管理器 — 人工审核确认机制

    使用小说级独立审核配置（敏感词库、红线规则、审核标准等）
    """

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.审核记录目录 = self.小说目录 / "产出" / "审核记录"
        self.审核记录目录.mkdir(parents=True, exist_ok=True)
        self.审核记录路径 = self.审核记录目录 / "审核记录.json"
        self._审核记录 = self._加载审核记录()
        self.小说配置管理器 = 小说配置管理器(小说名)

    def _获取审核配置(self) -> Dict:
        """获取当前小说级审核配置（优先），回退到全局默认"""
        小说配置 = self.小说配置管理器.获取审核配置()
        if 小说配置 and 小说配置.get("启用", True):
            return 小说配置
        from ..配置管理.小说配置管理器 import 默认审核配置
        import copy
        return copy.deepcopy(默认审核配置)

    def _加载审核记录(self) -> list:
        if self.审核记录路径.exists():
            try:
                with open(self.审核记录路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _保存审核记录(self):
        with open(self.审核记录路径, "w", encoding="utf-8") as f:
            json.dump(self._审核记录, f, ensure_ascii=False, indent=2)

    def _生成审核ID(self) -> str:
        return f"RV{datetime.now().strftime('%Y%m%d%H%M%S')}{len(self._审核记录)+1:03d}"

    def 提交审核(self, 章号: int, 标题: str = "", 备注: str = "") -> Dict[str, Any]:
        """提交章节进行审核"""
        审核ID = self._生成审核ID()
        任务 = {
            "审核ID": 审核ID,
            "章号": 章号,
            "标题": 标题,
            "状态": "待审核",
            "当前环节": "作者初审",
            "备注": 备注,
            "审核历史": [],
            "创建时间": datetime.now().isoformat(),
            "更新时间": datetime.now().isoformat(),
        }
        self._审核记录.append(任务)
        self._保存审核记录()
        return 任务

    def 执行审核(self, 审核ID: str, 操作: str, 审核意见: str = "") -> Dict[str, Any]:
        """执行审核操作

        参数:
            审核ID: 审核任务ID
            操作: "通过" / "驳回" / "部分采纳"
            审核意见: 审核意见文本
        """
        任务 = self._查找任务(审核ID)
        if not 任务:
            return {"成功": False, "错误": "审核任务不存在"}

        if 操作 not in ["通过", "驳回", "部分采纳"]:
            return {"成功": False, "错误": f"未知操作: {操作}"}

        审核记录 = {
            "操作": 操作,
            "审核人": "作者",
            "审核意见": 审核意见,
            "时间": datetime.now().isoformat(),
        }

        if 操作 == "通过":
            任务["状态"] = "已通过"
            任务["当前环节"] = "终审确认"
        elif 操作 == "驳回":
            任务["状态"] = "已驳回"
            任务["驳回原因"] = 审核意见
        elif 操作 == "部分采纳":
            任务["状态"] = "部分采纳"

        任务["审核历史"].append(审核记录)
        任务["更新时间"] = datetime.now().isoformat()
        self._保存审核记录()
        return {"成功": True, "审核任务": 任务}

    def _查找任务(self, 审核ID: str) -> Optional[Dict]:
        for 任务 in self._审核记录:
            if 任务.get("审核ID") == 审核ID:
                return 任务
        return None

    def 检查审核状态(self, 章号: int) -> Optional[str]:
        """检查指定章节的审核状态

        返回: "待审核" / "已通过" / "已驳回" / None（未提交审核）
        """
        任务 = self._查找章节任务(章号)
        return 任务.get("状态") if 任务 else None

    def _查找章节任务(self, 章号: int) -> Optional[Dict]:
        for 任务 in reversed(self._审核记录):
            if 任务.get("章号") == 章号:
                return 任务
        return None

    def 是否可以发布(self, 章号: int) -> bool:
        """判断章节是否可以发布（必须已通过审核）"""
        状态 = self.检查审核状态(章号)
        return 状态 == "已通过"

    def 获取待审核章节(self) -> List[Dict]:
        """获取所有待审核的任务"""
        return [t for t in self._审核记录 if t.get("状态") == "待审核"]

    def 获取已通过审核(self) -> List[Dict]:
        """获取已通过的审核"""
        return [t for t in self._审核记录 if t.get("状态") == "已通过"]

    def 获取章节审核历史(self, 章号: int) -> List[Dict]:
        """获取指定章节的完整审核历史"""
        return [t for t in self._审核记录 if t.get("章号") == 章号]

    def 重新提交审核(self, 章号: int, 标题: str = "", 备注: str = "") -> Dict[str, Any]:
        """驳回后修改完毕，重新提交审核

        流程: 查找该章节最近的已驳回任务 → 创建新任务承接历史
        """
        历史任务 = self._查找章节任务(章号)
        if 历史任务 and 历史任务.get("状态") not in ("已驳回", "部分采纳"):
            return {"成功": False, "错误": f"章节状态为'{历史任务.get('状态')}'，不允许重新提交"}

        新任务 = self.提交审核(章号, 标题, 备注)
        新任务["关联前次审核ID"] = 历史任务.get("审核ID") if 历史任务 else None
        新任务["重新提交次数"] = (历史任务.get("重新提交次数", 0) or 0) + 1 if 历史任务 else 1
        # 更新记录
        for i, t in enumerate(self._审核记录):
            if t.get("审核ID") == 新任务["审核ID"]:
                self._审核记录[i] = 新任务
                break
        self._保存审核记录()
        return {"成功": True, "审核任务": 新任务}

    def 获取审核统计(self) -> Dict[str, Any]:
        """获取审核统计信息"""
        总数 = len(self._审核记录)
        待审核 = len([t for t in self._审核记录 if t.get("状态") == "待审核"])
        已通过 = len([t for t in self._审核记录 if t.get("状态") == "已通过"])
        已驳回 = len([t for t in self._审核记录 if t.get("状态") == "已驳回"])
        部分采纳 = len([t for t in self._审核记录 if t.get("状态") == "部分采纳"])

        # 统计驳回次数分布
        驳回次数统计 = {}
        for t in self._审核记录:
            if t.get("状态") in ("已驳回",):
                章 = t.get("章号")
                驳回次数统计[str(章)] = 驳回次数统计.get(str(章), 0) + 1

        多次驳回 = {k: v for k, v in 驳回次数统计.items() if v >= 3}

        return {
            "总审核任务": 总数,
            "待审核": 待审核,
            "已通过": 已通过,
            "已驳回": 已驳回,
            "部分采纳": 部分采纳,
            "通过率": f"{round(已通过 / max(总数, 1) * 100, 1)}%",
            "多次驳回章节": 多次驳回,
        }

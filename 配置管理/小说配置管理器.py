"""
小说配置管理器 — 精细化的小说级优化配置与审核配置管理

核心功能:
  1. 每本小说独立的优化配置（格式处理、优化参数、评价维度等）
  2. 每本小说独立的审核配置（审核标准、敏感词库、红线规则等）
  3. 完整的CRUD操作（增删改查）
  4. 批量操作（批量设置章节/合集参数）
  5. 配置与小说正确关联
  6. 自动版本历史记录
"""

import json
import copy
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

from ..核心引擎.配置加载器 import PROJECT_ROOT
from .配置历史 import 配置历史管理器


# ====== 默认优化配置模板 ======

默认优化配置 = {
    "_meta": {
        "配置类型": "优化配置",
        "版本": "3.0",
        "说明": "小说级优化配置，覆盖全局默认值",
    },
    "启用": True,
    "自动触发": True,
    "手动触发": True,
    "触发时机": "生成后",
    "多因素决策": {
        "启用": True,
        "因素列表": [
            {"名称": "内容质量评估", "权重": 0.30, "描述": "基于评价引擎的量化评分"},
            {"名称": "风格一致性", "权重": 0.20, "描述": "与创作风格配置的匹配程度"},
            {"名称": "读者偏好分析", "权重": 0.15, "描述": "基于历史评价数据的偏好推断"},
            {"名称": "叙事节奏", "权重": 0.15, "描述": "冲突密度、钩子推进频率等节奏指标"},
            {"名称": "设定一致性", "权重": 0.10, "描述": "与世界观设定的吻合程度"},
            {"名称": "合规安全性", "权重": 0.10, "描述": "内容合规与红线检查"},
        ],
    },
    "单章优化": {
        "启用": True,
        "自动应用简单修改": True,
        "简单修改阈值": 0.8,
        "复杂修改标记待确认": True,
        "评价维度": [
            {"名称": "语言表达", "权重": 2.0, "描述": "用词准确性、句式多样性、修辞效果"},
            {"名称": "情节合理性", "权重": 2.5, "描述": "因果逻辑、事件推进、冲突设计"},
            {"名称": "人物塑造", "权重": 2.0, "描述": "性格一致性、行为动机、成长弧线"},
            {"名称": "场景描写", "权重": 1.5, "描述": "画面感、氛围营造、感官细节"},
            {"名称": "对话自然度", "权重": 1.0, "描述": "对话推动剧情、反映角色性格"},
            {"名称": "悬念节奏", "权重": 1.5, "描述": "章尾钩子、中段悬念密度、透气节奏"},
            {"名称": "设定一致性", "权重": 1.5, "描述": "世界观适配、术语转译、设定不冲突"},
            {"名称": "合规安全性", "权重": 1.0, "描述": "禁用词规避、内容合规、审核标准符合"},
        ],
    },
    "合集优化": {
        "启用": True,
        "触发间隔章数": 10,
        "冲突检测": True,
        "自动生成报告": True,
        "评价维度": [
            {"名称": "整体叙事结构", "权重": 3.0, "描述": "章节安排合理性、起承转合完整性"},
            {"名称": "人物发展连贯性", "权重": 2.5, "描述": "性格一致性保持、成长弧线合理性"},
            {"名称": "情节逻辑一致性", "权重": 2.5, "描述": "因果关系清晰、伏笔回收及时"},
            {"名称": "风格统一性", "权重": 2.0, "描述": "语言风格一致、叙事视角稳定"},
            {"名称": "节奏控制", "权重": 2.0, "描述": "冲突密度合理、紧张与舒缓交替"},
            {"名称": "世界观一致性", "权重": 1.5, "描述": "设定不自相矛盾、力量体系稳定"},
            {"名称": "读者体验", "权重": 1.5, "描述": "阅读门槛适中、情绪共鸣强度"},
        ],
    },
    "修改痕迹": {
        "保留原始版本": True,
        "差异记录格式": "json",
        "差异高亮标记": ["新增", "删除", "修改", "待确认"],
        "记录元数据": ["时间戳", "操作人", "修改依据", "关联参考文件"],
    },
}

# ====== 默认审核配置模板 ======

默认审核配置 = {
    "_meta": {
        "配置类型": "审核配置",
        "版本": "3.0",
        "说明": "小说级审核配置，覆盖全局默认值",
    },
    "启用": True,
    "审核流程": ["待审核", "审核中", "已通过", "已驳回", "部分采纳"],
    "审核节点": ["系统自动审核", "作者初审", "终审确认"],
    "记录审核意见": True,
    "强制审核通过率": 0.7,
    "自动审核": {
        "启用": True,
        "审核标准": ["内容合规性", "设定一致性", "逻辑合理性", "格式正确性", "完整性"],
        "敏感词库": [
            "法轮", "六四", "天安门",
        ],
        "红线规则": [
            r"(?:性[行交]|肉[欲体]|[露裸][体乳]|[淫荡]|[叫床])",
            r"(?:吸[毒粉]|贩[毒]|制[毒])",
            r"(?:碎[尸]|凌[迟]|虐[杀]|分[尸])",
        ],
        "红线规则描述": ["色情内容", "毒品内容", "暴力血腥"],
    },
    "人工审核": {
        "启用": True,
        "审核人": "作者",
        "需要复核": False,
        "驳回上限次数": 5,
        "驳回升级阈值": 3,
        "超过阈值自动通知": True,
    },
    "发布控制": {
        "需要人工审核确认": True,
        "自动发布": False,
        "发布平台": "",
    },
}


class 小说配置管理器:
    """小说级优化与审核配置管理器

    管理每本小说的专属优化配置和审核配置，
    支持CRUD、批量操作、自动版本历史。
    """

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.配置目录 = self.小说目录 / "配置"
        self.配置目录.mkdir(parents=True, exist_ok=True)

        self.优化配置路径 = self.配置目录 / "优化配置.json"
        self.审核配置路径 = self.配置目录 / "审核配置.json"

        self.优化历史 = 配置历史管理器(小说名, "优化配置")
        self.审核历史 = 配置历史管理器(小说名, "审核配置")

        self._优化配置 = None
        self._审核配置 = None

    # ====== 优化配置 CRUD ======

    def 获取优化配置(self, 刷新: bool = False) -> Dict:
        """获取当前小说的优化配置"""
        if self._优化配置 is None or 刷新:
            if self.优化配置路径.exists():
                try:
                    with open(self.优化配置路径, "r", encoding="utf-8") as f:
                        self._优化配置 = json.load(f)
                except (json.JSONDecodeError, IOError) as e:
                    self._优化配置 = copy.deepcopy(默认优化配置)
            else:
                self._优化配置 = copy.deepcopy(默认优化配置)
        return copy.deepcopy(self._优化配置)

    def 更新优化配置(self, 更新数据: Dict, 变更说明: str = "",
                     变更人: str = "作者") -> Dict:
        """更新优化配置（合并式更新）

        参数:
            更新数据: 要更新的配置项（支持嵌套字典合并）
            变更说明: 本次变更的描述
            变更人: 变更操作人

        返回: 操作结果
        """
        当前配置 = self.获取优化配置()

        if not 变更说明:
            变更说明 = f"更新优化配置: {', '.join(list(更新数据.keys())[:3])}"

        # 记录历史（变更前的快照）
        self.优化历史.记录版本(当前配置, f"变更前: {变更说明}", 变更人)

        # 合并更新
        from ..核心引擎.配置加载器 import 深合并配置
        新配置, _ = 深合并配置(当前配置, 更新数据)
        新配置["_meta"]["last_modified"] = datetime.now().isoformat()

        with open(self.优化配置路径, "w", encoding="utf-8") as f:
            json.dump(新配置, f, ensure_ascii=False, indent=2)

        self._优化配置 = 新配置

        # 记录历史（变更后的快照）
        self.优化历史.记录版本(新配置, 变更说明, 变更人)

        return {
            "成功": True,
            "配置类型": "优化配置",
            "小说名": self.小说名,
            "变更说明": 变更说明,
        }

    def 设置优化配置项(self, 配置路径: str, 值: Any,
                       变更说明: str = "") -> Dict:
        """设置单个优化配置项（支持点路径）

        参数:
            配置路径: 如 "单章优化.自动应用简单修改"
            值: 要设置的值
            变更说明: 可选，自动生成描述

        返回: 操作结果
        """
        当前配置 = self.获取优化配置()
        路径段 = 配置路径.split(".")

        if not 变更说明:
            变更说明 = f"设置 {配置路径} = {str(值)[:50]}"

        # 记录历史
        self.优化历史.记录版本(当前配置, f"变更前: {变更说明}", "系统")

        # 遍历设置
        节点 = 当前配置
        for i, 段 in enumerate(路径段):
            if i == len(路径段) - 1:
                节点[段] = 值
            else:
                if 段 not in 节点 or not isinstance(节点[段], dict):
                    节点[段] = {}
                节点 = 节点[段]

        当前配置["_meta"]["last_modified"] = datetime.now().isoformat()

        with open(self.优化配置路径, "w", encoding="utf-8") as f:
            json.dump(当前配置, f, ensure_ascii=False, indent=2)

        self._优化配置 = 当前配置
        self.优化历史.记录版本(当前配置, 变更说明, "作者")

        return {
            "成功": True,
            "配置路径": 配置路径,
            "新值": 值,
            "变更说明": 变更说明,
        }

    def 重置优化配置(self) -> Dict:
        """重置优化配置为默认值（先记录历史再重置）"""
        当前配置 = self.获取优化配置()
        self.优化历史.记录版本(当前配置, "重置为默认配置", "作者")

        self._优化配置 = copy.deepcopy(默认优化配置)
        self._优化配置["_meta"]["last_modified"] = datetime.now().isoformat()
        self._优化配置["_meta"]["reset_at"] = datetime.now().isoformat()

        with open(self.优化配置路径, "w", encoding="utf-8") as f:
            json.dump(self._优化配置, f, ensure_ascii=False, indent=2)

        self.优化历史.记录版本(self._优化配置, "已重置为默认配置", "作者")

        return {"成功": True, "操作": "重置优化配置为默认值", "小说名": self.小说名}

    # ====== 审核配置 CRUD ======

    def 获取审核配置(self, 刷新: bool = False) -> Dict:
        """获取当前小说的审核配置"""
        if self._审核配置 is None or 刷新:
            if self.审核配置路径.exists():
                try:
                    with open(self.审核配置路径, "r", encoding="utf-8") as f:
                        self._审核配置 = json.load(f)
                except (json.JSONDecodeError, IOError):
                    self._审核配置 = copy.deepcopy(默认审核配置)
            else:
                self._审核配置 = copy.deepcopy(默认审核配置)
        return copy.deepcopy(self._审核配置)

    def 更新审核配置(self, 更新数据: Dict, 变更说明: str = "",
                     变更人: str = "作者") -> Dict:
        """更新审核配置（合并式更新）"""
        当前配置 = self.获取审核配置()

        if not 变更说明:
            变更说明 = f"更新审核配置: {', '.join(list(更新数据.keys())[:3])}"

        self.审核历史.记录版本(当前配置, f"变更前: {变更说明}", 变更人)

        from ..核心引擎.配置加载器 import 深合并配置
        新配置, _ = 深合并配置(当前配置, 更新数据)
        新配置["_meta"]["last_modified"] = datetime.now().isoformat()

        with open(self.审核配置路径, "w", encoding="utf-8") as f:
            json.dump(新配置, f, ensure_ascii=False, indent=2)

        self._审核配置 = 新配置
        self.审核历史.记录版本(新配置, 变更说明, 变更人)

        return {
            "成功": True,
            "配置类型": "审核配置",
            "小说名": self.小说名,
            "变更说明": 变更说明,
        }

    def 设置审核配置项(self, 配置路径: str, 值: Any,
                       变更说明: str = "") -> Dict:
        """设置单个审核配置项"""
        当前配置 = self.获取审核配置()
        路径段 = 配置路径.split(".")

        if not 变更说明:
            变更说明 = f"设置 {配置路径} = {str(值)[:50]}"

        self.审核历史.记录版本(当前配置, f"变更前: {变更说明}", "系统")

        节点 = 当前配置
        for i, 段 in enumerate(路径段):
            if i == len(路径段) - 1:
                节点[段] = 值
            else:
                if 段 not in 节点 or not isinstance(节点[段], dict):
                    节点[段] = {}
                节点 = 节点[段]

        当前配置["_meta"]["last_modified"] = datetime.now().isoformat()

        with open(self.审核配置路径, "w", encoding="utf-8") as f:
            json.dump(当前配置, f, ensure_ascii=False, indent=2)

        self._审核配置 = 当前配置
        self.审核历史.记录版本(当前配置, 变更说明, "作者")

        return {
            "成功": True,
            "配置路径": 配置路径,
            "新值": 值,
            "变更说明": 变更说明,
        }

    def 重置审核配置(self) -> Dict:
        """重置审核配置为默认值"""
        当前配置 = self.获取审核配置()
        self.审核历史.记录版本(当前配置, "重置为默认配置", "作者")

        self._审核配置 = copy.deepcopy(默认审核配置)
        self._审核配置["_meta"]["last_modified"] = datetime.now().isoformat()
        self._审核配置["_meta"]["reset_at"] = datetime.now().isoformat()

        with open(self.审核配置路径, "w", encoding="utf-8") as f:
            json.dump(self._审核配置, f, ensure_ascii=False, indent=2)

        self.审核历史.记录版本(self._审核配置, "已重置为默认配置", "作者")

        return {"成功": True, "操作": "重置审核配置为默认值", "小说名": self.小说名}

    # ====== 敏感词库管理 ======

    def 获取敏感词库(self) -> List[str]:
        """获取当前小说的敏感词库"""
        审核配置 = self.获取审核配置()
        return list(审核配置.get("自动审核", {}).get("敏感词库", []))

    def 添加敏感词(self, 词: str) -> Dict:
        """向当前小说的敏感词库添加一个词"""
        审核配置 = self.获取审核配置()
        词库 = 审核配置.get("自动审核", {}).get("敏感词库", [])
        if 词 in 词库:
            return {"成功": False, "错误": f"敏感词 '{词}' 已存在"}

        词库.append(词)
        return self.设置审核配置项(
            "自动审核.敏感词库", 词库,
            f"添加敏感词: {词}",
        )

    def 批量添加敏感词(self, 词列表: List[str]) -> Dict:
        """批量添加敏感词"""
        审核配置 = self.获取审核配置()
        词库 = 审核配置.get("自动审核", {}).get("敏感词库", [])
        已添加 = []
        已存在 = []

        for 词 in 词列表:
            if 词 in 词库:
                已存在.append(词)
            else:
                词库.append(词)
                已添加.append(词)

        if not 已添加:
            return {"成功": False, "错误": f"所有敏感词已存在，无新增", "已存在": 已存在}

        return self.设置审核配置项(
            "自动审核.敏感词库", 词库,
            f"批量添加 {len(已添加)} 个敏感词: {', '.join(已添加[:5])}",
        )

    def 删除敏感词(self, 词: str) -> Dict:
        """从敏感词库删除一个词"""
        审核配置 = self.获取审核配置()
        词库 = 审核配置.get("自动审核", {}).get("敏感词库", [])
        if 词 not in 词库:
            return {"成功": False, "错误": f"敏感词 '{词}' 不存在"}

        词库.remove(词)
        return self.设置审核配置项(
            "自动审核.敏感词库", 词库,
            f"删除敏感词: {词}",
        )

    # ====== 红线规则管理 ======

    def 获取红线规则(self) -> List[Dict]:
        """获取当前小说的红线规则"""
        审核配置 = self.获取审核配置()
        规则描述 = 审核配置.get("自动审核", {}).get("红线规则描述", [])
        规则 = 审核配置.get("自动审核", {}).get("红线规则", [])
        return [
            {"正则": 规则[i] if i < len(规则) else "", "描述": 规则描述[i] if i < len(规则描述) else ""}
            for i in range(max(len(规则), len(规则描述)))
        ]

    def 添加红线规则(self, 正则: str, 描述: str) -> Dict:
        """添加一条红线规则"""
        审核配置 = self.获取审核配置()
        规则列表 = 审核配置.get("自动审核", {}).get("红线规则", [])
        描述列表 = 审核配置.get("自动审核", {}).get("红线规则描述", [])

        规则列表.append(正则)
        描述列表.append(描述)

        self.设置审核配置项("自动审核.红线规则", 规则列表, f"添加红线规则: {描述}")
        self.设置审核配置项("自动审核.红线规则描述", 描述列表)
        return {"成功": True, "正则": 正则, "描述": 描述}

    # ====== 批量操作 ======

    def 批量设置优化选项(self, 设置项: Dict[str, Any]) -> List[Dict]:
        """批量设置优化配置的多个项

        参数:
            设置项: { "单章优化.启用": True, "合集优化.触发间隔章数": 15, ... }

        返回: 每项设置的结果列表
        """
        结果 = []
        for 路径, 值 in 设置项.items():
            try:
                r = self.设置优化配置项(路径, 值)
                结果.append(r)
            except Exception as e:
                结果.append({"成功": False, "配置路径": 路径, "错误": str(e)})
        return 结果

    def 批量设置审核选项(self, 设置项: Dict[str, Any]) -> List[Dict]:
        """批量设置审核配置的多个项"""
        结果 = []
        for 路径, 值 in 设置项.items():
            try:
                r = self.设置审核配置项(路径, 值)
                结果.append(r)
            except Exception as e:
                结果.append({"成功": False, "配置路径": 路径, "错误": str(e)})
        return 结果

    def 复制配置到(self, 目标小说名: str, 配置类型: str = "全部") -> Dict:
        """将当前小说的配置复制到另一本小说

        参数:
            目标小说名: 目标小说名称
            配置类型: "优化配置" / "审核配置" / "全部"

        返回: 复制结果
        """
        目标目录 = PROJECT_ROOT / "小说库" / 目标小说名
        if not 目标目录.exists():
            return {"成功": False, "错误": f"目标小说 '{目标小说名}' 不存在"}

        目标配置目录 = 目标目录 / "配置"
        目标配置目录.mkdir(parents=True, exist_ok=True)

        结果 = {"成功": True, "复制项": []}

        if 配置类型 in ("优化配置", "全部"):
            源 = self.优化配置路径
            目标 = 目标配置目录 / "优化配置.json"
            if 源.exists():
                import shutil
                shutil.copy2(str(源), str(目标))
                结果["复制项"].append("优化配置")

        if 配置类型 in ("审核配置", "全部"):
            源 = self.审核配置路径
            目标 = 目标配置目录 / "审核配置.json"
            if 源.exists():
                import shutil
                shutil.copy2(str(源), str(目标))
                结果["复制项"].append("审核配置")

        结果["消息"] = f"已将 '{self.小说名}' 的 {', '.join(结果['复制项'])} 复制到 '{目标小说名}'"
        return 结果

    # ====== 配置历史/版本管理 ======

    def 获取优化配置版本历史(self) -> List[Dict]:
        """获取优化配置的版本历史"""
        return self.优化历史.获取版本列表()

    def 获取审核配置版本历史(self) -> List[Dict]:
        """获取审核配置的版本历史"""
        return self.审核历史.获取版本列表()

    def 对比优化配置版本(self, 版本A: int, 版本B: int) -> Dict:
        """对比两个优化配置版本的差异"""
        return self.优化历史.对比版本(版本A, 版本B)

    def 对比审核配置版本(self, 版本A: int, 版本B: int) -> Dict:
        """对比两个审核配置版本的差异"""
        return self.审核历史.对比版本(版本A, 版本B)

    def 回滚优化配置(self, 目标版本号: int, 变更人: str = "作者") -> Dict:
        """回滚优化配置到指定版本"""
        成功, 消息, 新版本 = self.优化历史.回滚到版本(目标版本号, 变更人)
        if 成功:
            # 将历史版本的配置写回主文件
            历史数据 = self.优化历史.获取版本详情(目标版本号)
            if 历史数据:
                with open(self.优化配置路径, "w", encoding="utf-8") as f:
                    json.dump(历史数据["配置"], f, ensure_ascii=False, indent=2)
                self._优化配置 = 历史数据["配置"]
            return {"成功": True, "消息": 消息, "版本号": 新版本["版本号"] if 新版本 else None}
        return {"成功": False, "错误": 消息}

    def 回滚审核配置(self, 目标版本号: int, 变更人: str = "作者") -> Dict:
        """回滚审核配置到指定版本"""
        成功, 消息, 新版本 = self.审核历史.回滚到版本(目标版本号, 变更人)
        if 成功:
            历史数据 = self.审核历史.获取版本详情(目标版本号)
            if 历史数据:
                with open(self.审核配置路径, "w", encoding="utf-8") as f:
                    json.dump(历史数据["配置"], f, ensure_ascii=False, indent=2)
                self._审核配置 = 历史数据["配置"]
            return {"成功": True, "消息": 消息, "版本号": 新版本["版本号"] if 新版本 else None}
        return {"成功": False, "错误": 消息}

    # ====== 配置导入/导出 ======

    def 导出优化配置(self) -> Dict:
        """导出优化配置（纯配置，不含_meta）"""
        配置 = self.获取优化配置()
        纯配置 = {k: v for k, v in 配置.items() if not k.startswith("_")}
        return {"小说名": self.小说名, "配置类型": "优化配置", "配置": 纯配置}

    def 导出审核配置(self) -> Dict:
        """导出审核配置（纯配置，不含_meta）"""
        配置 = self.获取审核配置()
        纯配置 = {k: v for k, v in 配置.items() if not k.startswith("_")}
        return {"小说名": self.小说名, "配置类型": "审核配置", "配置": 纯配置}

    def 导入配置(self, 导入数据: Dict, 覆盖: bool = True) -> Dict:
        """从字典导入配置

        参数:
            导入数据: {"配置类型": "优化配置"/"审核配置", "配置": {...}}
            覆盖: 是否覆盖现有配置（False时合并）

        返回: 导入结果
        """
        配置类型 = 导入数据.get("配置类型", "")
        配置数据 = 导入数据.get("配置", {})

        if not 配置数据:
            return {"成功": False, "错误": "导入数据中无配置内容"}

        if 配置类型 == "优化配置":
            if 覆盖:
                self._优化配置 = {"_meta": dict(默认优化配置["_meta"])}
                self._优化配置.update(配置数据)
                self.更新优化配置(配置数据, f"导入配置（{'覆盖' if 覆盖 else '合并'}）")
            else:
                self.更新优化配置(配置数据, f"导入配置（{'覆盖' if 覆盖 else '合并'}）")
            return {"成功": True, "配置类型": "优化配置"}

        elif 配置类型 == "审核配置":
            if 覆盖:
                self._审核配置 = {"_meta": dict(默认审核配置["_meta"])}
                self._审核配置.update(配置数据)
                self.更新审核配置(配置数据, f"导入配置（{'覆盖' if 覆盖 else '合并'}）")
            else:
                self.更新审核配置(配置数据, f"导入配置（{'覆盖' if 覆盖 else '合并'}）")
            return {"成功": True, "配置类型": "审核配置"}

        return {"成功": False, "错误": f"未知配置类型: {配置类型}"}

    # ====== 配置校验 ======

    def 验证优化配置(self) -> List[str]:
        """验证优化配置的完整性"""
        警告 = []
        配置 = self.获取优化配置()

        必要字段 = ["启用", "自动触发", "手动触发", "单章优化", "合集优化", "多因素决策"]
        for 字段 in 必要字段:
            if 字段 not in 配置:
                警告.append(f"缺少必要字段: {字段}")

        单章 = 配置.get("单章优化", {})
        if not 单章.get("评价维度"):
            警告.append("单章优化缺少评价维度")

        合集 = 配置.get("合集优化", {})
        if not 合集.get("评价维度"):
            警告.append("合集优化缺少评价维度")

        多因素 = 配置.get("多因素决策", {})
        因素 = 多因素.get("因素列表", [])
        if 因素:
            总权重 = sum(f.get("权重", 0) for f in 因素)
            if abs(总权重 - 1.0) > 0.01:
                警告.append(f"多因素决策权重之和为 {总权重:.2f}，应为 1.0")

        return 警告

    def 验证审核配置(self) -> List[str]:
        """验证审核配置的完整性"""
        警告 = []
        配置 = self.获取审核配置()

        必要字段 = ["启用", "审核流程", "自动审核", "人工审核", "发布控制"]
        for 字段 in 必要字段:
            if 字段 not in 配置:
                警告.append(f"缺少必要字段: {字段}")

        自动 = 配置.get("自动审核", {})
        if not 自动.get("审核标准"):
            警告.append("自动审核缺少审核标准")

        人工 = 配置.get("人工审核", {})
        上限 = 人工.get("驳回上限次数", 0)
        阈值 = 人工.get("驳回升级阈值", 0)
        if 阈值 > 上限:
            警告.append(f"驳回升级阈值({阈值})大于驳回上限({上限})")

        return 警告

"""
设定集引擎 — 小说世界设定集管理核心

管理六个文件：
  人物库.json / 时间线.json / 世界观设定.json
  剧情线程.json / 地点势力.json / 物品装备.json

增强特性:
  - 角色关系图谱（自动提取与检索）
  - 情节发展建议（基于剧情线程和钩子状态推荐下一章方向）
  - 系列世界观扩展（多部曲系列支持）
  - 设定集版本对比（备份与差异分析）
  - 伏笔表 + 伏笔池（未回收/已回收）
  - 章节记录统一追加
  - 摘要生成（含伏笔提醒）
  - 数据验证和完整性检查
"""

import json
import os
import re
import logging
from pathlib import Path
from datetime import datetime
from copy import deepcopy
from typing import Dict, Any, Optional, List, Set, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 设定集文件定义
设定集文件定义 = {
    "人物库": {"file": "人物库.json", "策划创建": True, "每章更新": True},
    "时间线": {"file": "时间线.json", "策划创建": True, "每章更新": True},
    "世界观设定": {"file": "世界观设定.json", "策划创建": True, "每章更新": False},
    "剧情线程": {"file": "剧情线程.json", "策划创建": True, "每章更新": True},
    "地点势力": {"file": "地点势力.json", "策划创建": True, "每章更新": False},
    "物品装备": {"file": "物品装备.json", "策划创建": True, "每章更新": True},
}

# 关系类型定义
关系类型列表 = [
    "师徒", "父子", "母子", "兄弟", "姐妹", "情侣", "夫妻",
    "盟友", "敌对", "主仆", "师生", "同门", "战友", "宿敌",
    "暗恋", "崇拜", "恐惧", "利用", "合作", "竞争",
]

默认设定集模板 = {
    "人物库": {
        "_meta": {"version": "3.0", "last_modified": None, "record_count": 0},
        "_说明": "角色实时状态，包含关系图谱。",
    },
    "时间线": {
        "_meta": {"version": "3.0", "last_modified": None, "record_count": 0},
        "_说明": "每章摘要 + 伏笔表",
        "章节记录": [],
        "伏笔表": [],
    },
    "世界观设定": {
        "_meta": {"version": "3.0", "last_modified": None},
        "_说明": "一次定稿，写作期极少修改",
        "时代背景": "", "核心规则": [], "能力体系": {}, "社会结构": "",
        "系列扩展": {
            "系列名称": "",
            "部数": 1,
            "当前部": 1,
            "跨部引用": [],
            "系列时间线": [],
        },
    },
    "剧情线程": {
        "_meta": {"version": "3.0", "last_modified": None, "active_hooks": 0},
        "_说明": "主线/支线进度追踪",
        "主线": {"描述": "", "当前进度": "", "已推进章节": []},
        "支线": {},
        "钩子注册表": [],
    },
    "地点势力": {
        "_meta": {"version": "3.0", "last_modified": None, "location_count": 0},
        "_说明": "关键地点和势力",
        "主要地点": {}, "势力关系": {},
    },
    "物品装备": {
        "_meta": {"version": "3.0", "last_modified": None, "item_count": 0},
        "_说明": "重要物品和装备",
        "物品": {}, "装备": {},
    },
}


def _深合并(base: dict, override: dict) -> dict:
    """递归深度合并两个字典"""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _深合并(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def _深对比(旧数据: dict, 新数据: dict, 路径: str = "") -> Dict[str, dict]:
    """递归对比两个字典的差异

    返回: {"新增": {...}, "删除": {...}, "修改": {...}}
    """
    差异 = {"新增": {}, "删除": {}, "修改": {}}
    所有键 = set(list(旧数据.keys()) + list(新数据.keys()))

    for 键 in 所有键:
        当前路径 = f"{路径}.{键}" if 路径 else 键
        if 键 not in 旧数据:
            差异["新增"][当前路径] = 新数据[键]
        elif 键 not in 新数据:
            差异["删除"][当前路径] = 旧数据[键]
        elif isinstance(旧数据[键], dict) and isinstance(新数据[键], dict):
            子差异 = _深对比(旧数据[键], 新数据[键], 当前路径)
            for 类型 in ["新增", "删除", "修改"]:
                if 子差异[类型]:
                    差异[类型].update(子差异[类型])
        elif 旧数据[键] != 新数据[键]:
            差异["修改"][当前路径] = {"旧值": 旧数据[键], "新值": 新数据[键]}

    return 差异


def _是有效角色名(名称: Any) -> bool:
    """判断是否为有效的角色名称"""
    if not isinstance(名称, str):
        return False
    if 名称.startswith("_") or 名称.startswith("★"):
        return False
    return True


class LorebookEngine:
    """世界设定集管理器"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.设定集目录 = PROJECT_ROOT / "小说库" / 小说名 / "设定集"
        self.备份目录 = self.设定集目录 / "版本备份"
        self.数据 = {}
        self._索引 = {}
        self._关系图谱 = {}
        self._验证错误 = []

    @property
    def validation_errors(self) -> List[str]:
        return self._验证错误

    def _构建索引(self):
        """构建快速查询索引"""
        self._索引 = {}

        人物库 = self.数据.get("人物库", {})
        self._索引["人物"] = {
            "活跃角色": [k for k in 人物库.keys()
                        if _是有效角色名(k)
                        and isinstance(人物库.get(k), dict)
                        and 人物库[k].get("当前状态") != "死亡"],
            "所有角色": [k for k in 人物库.keys()
                        if _是有效角色名(k)
                        and isinstance(人物库.get(k), dict)],
        }

        时间线 = self.数据.get("时间线", {})
        伏笔表 = 时间线.get("伏笔表", [])
        兼容池 = 时间线.get("伏笔池", {})
        if isinstance(兼容池, dict):
            伏笔表 += 兼容池.get("未回收", [])
        self._索引["伏笔"] = {
            "未回收": [v for v in 伏笔表 if isinstance(v, dict) and v.get("状态") == "未回收"],
            "已回收": [v for v in 伏笔表 if isinstance(v, dict) and v.get("状态") == "已回收"],
            "按章索引": {v.get("埋设章"): v for v in 伏笔表 if isinstance(v, dict) and v.get("埋设章")},
        }

        剧情线程 = self.数据.get("剧情线程", {})
        钩子注册表 = 剧情线程.get("钩子注册表", 剧情线程.get("钩子", []))
        if isinstance(钩子注册表, list):
            self._索引["钩子"] = {
                "活跃": [h for h in 钩子注册表 if isinstance(h, dict) and h.get("状态") == "活跃"],
                "沉睡": [h for h in 钩子注册表 if isinstance(h, dict) and h.get("状态") == "沉睡"],
                "已解决": [h for h in 钩子注册表 if isinstance(h, dict) and h.get("状态") == "已解决"],
                "按ID索引": {h.get("id"): h for h in 钩子注册表 if isinstance(h, dict) and h.get("id")},
            }

        self._构建关系图谱()

    def _构建关系图谱(self):
        """从人物库自动构建角色关系图谱"""
        人物库 = self.数据.get("人物库", {})
        self._关系图谱 = {}

        for 角色名, 信息 in 人物库.items():
            if not _是有效角色名(角色名) or not isinstance(信息, dict):
                continue

            角色关系 = {}

            # 1. 从明确的关系字段提取
            for 关系字段 in ["关系", "人际关系", "关联角色", "社交网络", "关系网络"]:
                if 关系字段 in 信息:
                    关系数据 = 信息[关系字段]
                    if isinstance(关系数据, dict):
                        for 目标角色, 关系描述 in 关系数据.items():
                            if _是有效角色名(目标角色) and 目标角色 in 人物库:
                                if 目标角色 not in 角色关系:
                                    if isinstance(关系描述, str):
                                        角色关系[目标角色] = {"关系": [关系描述]}
                                    elif isinstance(关系描述, dict):
                                        角色关系[目标角色] = 关系描述
                    elif isinstance(关系数据, list):
                        for 项 in 关系数据:
                            if isinstance(项, dict) and "角色" in 项:
                                目标 = 项["角色"]
                                if _是有效角色名(目标) and 目标 in 人物库 and 目标 not in 角色关系:
                                    角色关系[目标] = 项

            # 2. 从★剧情定位节的阵营推断关系
            for 节名, 节内容 in 信息.items():
                if isinstance(节内容, dict) and "阵营" in 节内容:
                    阵营 = 节内容["阵营"]
                    for 其他角色名, 其他角色信息 in 人物库.items():
                        if not _是有效角色名(其他角色名) or 其他角色名 == 角色名:
                            continue
                        if isinstance(其他角色信息, dict):
                            for 其他节名, 其他节内容 in 其他角色信息.items():
                                if isinstance(其他节内容, dict) and 其他节内容.get("阵营") == 阵营:
                                    if 其他角色名 not in 角色关系:
                                        角色关系[其他角色名] = {"关系": ["同阵营"], "阵营": 阵营}

            # 3. 从★基础属性节或★剧情定位节提取身份关系
            身份 = 信息.get("身份", "")
            for 关键词 in ["师父", "徒弟", "父亲", "母亲", "兄弟", "姐妹", "恋人", "爱人"]:
                if 关键词 in 身份:
                    for 其他角色名, 其他角色信息 in 人物库.items():
                        if not _是有效角色名(其他角色名) or 其他角色名 == 角色名:
                            continue
                        if isinstance(其他角色信息, dict):
                            其他身份 = 其他角色信息.get("身份", "")
                            for 其他节 in 其他角色信息.values():
                                if isinstance(其他节, dict) and "身份" in 其他节:
                                    其他身份 += str(其他节["身份"])
                            if 角色名 in 其他身份 or 关键词 in 其他身份:
                                if 其他角色名 not in 角色关系:
                                    角色关系[其他角色名] = {"关系": [关键词], "推断": True}

            if 角色关系:
                self._关系图谱[角色名] = 角色关系

    def _生成关系摘要(self, 角色名: str, 最大关系数: int = 5) -> str:
        """生成单个角色的关系摘要"""
        关系 = self._关系图谱.get(角色名, {})
        if not 关系:
            return ""
        行 = []
        排序关系 = sorted(关系.items(), key=lambda x: len(x[1].get("关系", [])), reverse=True)
        for 目标, 详情 in 排序关系[:最大关系数]:
            关系词 = "、".join(详情.get("关系", []))
            推断标记 = "（推断）" if 详情.get("推断") else ""
            行.append(f"  - {目标}: {关系词}{推断标记}")
        return "\n".join(行)

    def _验证数据完整性(self):
        """验证设定集数据完整性"""
        self._验证错误 = []

        人物库 = self.数据.get("人物库", {})
        for 角色名, 信息 in 人物库.items():
            if not _是有效角色名(角色名) or not isinstance(信息, dict):
                continue
            if "当前状态" not in 信息:
                has_section = any(k.startswith("★") for k in 信息.keys())
                if has_section:
                    found = any(
                        isinstance(v, dict) and "当前状态" in v
                        for v in 信息.values()
                    )
                    if not found:
                        self._验证错误.append(f"人物库: {角色名} 缺少当前状态字段")

        时间线 = self.数据.get("时间线", {})
        if "章节记录" not in 时间线:
            self._验证错误.append("时间线: 缺少章节记录字段")
        if "伏笔表" not in 时间线:
            self._验证错误.append("时间线: 缺少伏笔表字段")

        剧情线程 = self.数据.get("剧情线程", {})
        if "主线" not in 剧情线程:
            self._验证错误.append("剧情线程: 缺少主线字段")

    def _更新元数据(self):
        """更新各设定集的元数据统计"""
        now = datetime.now().isoformat()

        人物库 = self.数据.get("人物库", {})
        角色数 = sum(1 for k in 人物库.keys() if _是有效角色名(k) and isinstance(人物库.get(k), dict))
        人物库["_meta"] = 人物库.get("_meta", {})
        人物库["_meta"].update({"version": "3.0", "last_modified": now, "record_count": 角色数})

        时间线 = self.数据.get("时间线", {})
        章节数 = len(时间线.get("章节记录", []))
        伏笔数 = len(时间线.get("伏笔表", []))
        时间线["_meta"] = 时间线.get("_meta", {})
        时间线["_meta"].update({"version": "3.0", "last_modified": now, "record_count": 章节数, "伏笔_count": 伏笔数})

        剧情线程 = self.数据.get("剧情线程", {})
        钩子注册表 = 剧情线程.get("钩子注册表", [])
        活跃钩子数 = sum(1 for h in 钩子注册表 if isinstance(h, dict) and h.get("状态") == "活跃")
        剧情线程["_meta"] = 剧情线程.get("_meta", {})
        剧情线程["_meta"].update({"version": "3.0", "last_modified": now, "active_hooks": 活跃钩子数})

        地点势力 = self.数据.get("地点势力", {})
        地点数 = len(地点势力.get("主要地点", {}))
        地点势力["_meta"] = 地点势力.get("_meta", {})
        地点势力["_meta"].update({"version": "3.0", "last_modified": now, "location_count": 地点数})

        物品装备 = self.数据.get("物品装备", {})
        物品数 = len(物品装备.get("物品", {})) + len(物品装备.get("装备", {}))
        物品装备["_meta"] = 物品装备.get("_meta", {})
        物品装备["_meta"].update({"version": "3.0", "last_modified": now, "item_count": 物品数})

    # ====== 文件操作 ======

    def 加载全部(self, 验证: bool = True) -> "LorebookEngine":
        """加载所有设定集文件到内存"""
        for 名称, info in 设定集文件定义.items():
            path = self.设定集目录 / info["file"]
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        self.数据[名称] = json.load(f)
                except (json.JSONDecodeError, IOError) as e:
                    logger.error(f"加载设定集 {名称} 失败: {e}")
                    self.数据[名称] = deepcopy(默认设定集模板.get(名称, {}))
            else:
                self.数据[名称] = deepcopy(默认设定集模板.get(名称, {}))

        self._更新元数据()
        self._构建索引()
        if 验证:
            self._验证数据完整性()
        return self

    def 保存全部(self):
        """将所有设定集写回文件"""
        try:
            self.设定集目录.mkdir(parents=True, exist_ok=True)
            for 名称, info in 设定集文件定义.items():
                if 名称 in self.数据:
                    path = self.设定集目录 / info["file"]
                    try:
                        self._更新元数据()
                        with open(path, "w", encoding="utf-8") as f:
                            json.dump(self.数据[名称], f, ensure_ascii=False, indent=2)
                    except IOError as e:
                        logger.error(f"保存设定集 {名称} 失败: {e}")
        except OSError as e:
            logger.error(f"创建设定集目录失败: {e}")

    def 获取(self, 名称: str) -> dict:
        return self.数据.get(名称, {})

    def 更新(self, 名称: str, 更新数据: dict):
        """递归更新指定设定集（不自动保存）"""
        if 名称 in self.数据:
            self.数据[名称] = _深合并(self.数据[名称], 更新数据)
        else:
            self.数据[名称] = deepcopy(更新数据)

    # ====== 索引查询 ======

    def 获取活跃角色(self) -> List[str]:
        return self._索引.get("人物", {}).get("活跃角色", [])

    def 获取所有角色(self) -> List[str]:
        return self._索引.get("人物", {}).get("所有角色", [])

    def 获取角色信息(self, 角色名: str) -> Optional[Dict]:
        人物库 = self.数据.get("人物库", {})
        return 人物库.get(角色名)

    def 更新角色信息(self, 角色名: str, 新信息: dict) -> bool:
        """更新单个角色的信息（深度合并），自动保存"""
        人物库 = self.数据.get("人物库", {})
        if 角色名 not in 人物库:
            logger.warning(f"更新角色失败: '{角色名}' 不存在")
            return False
        if isinstance(人物库[角色名], dict) and isinstance(新信息, dict):
            人物库[角色名] = _深合并(人物库[角色名], 新信息)
        else:
            人物库[角色名] = deepcopy(新信息)
        self._更新元数据()
        self._构建索引()
        logger.info(f"角色已更新: {角色名}, 字段: {list(新信息.keys())}")
        return True

    def 重命名角色(self, 旧名: str, 新名: str) -> bool:
        """重命名角色并自动更新所有关联引用"""
        人物库 = self.数据.get("人物库", {})
        if 旧名 not in 人物库:
            logger.warning(f"重命名失败: '{旧名}' 不存在")
            return False
        if 新名 in 人物库:
            logger.warning(f"重命名失败: '{新名}' 已存在")
            return False
        人物库[新名] = 人物库.pop(旧名)
        人物库[新名]["曾用名"] = 人物库[新名].get("曾用名", 旧名)
        for 角色名, 信息 in 人物库.items():
            if not isinstance(信息, dict):
                continue
            for 关系字段 in ["关系", "人际关系", "关联角色", "社交网络", "关系网络"]:
                if 关系字段 in 信息 and isinstance(信息[关系字段], dict):
                    if 旧名 in 信息[关系字段]:
                        信息[关系字段][新名] = 信息[关系字段].pop(旧名)
        self._构建关系图谱()
        self._更新元数据()
        self._构建索引()
        logger.info(f"角色已重命名: {旧名} → {新名}")
        return True

    def 删除角色(self, 角色名: str) -> bool:
        """删除角色并从关系网络中清理"""
        人物库 = self.数据.get("人物库", {})
        if 角色名 not in 人物库:
            logger.warning(f"删除失败: '{角色名}' 不存在")
            return False
        del 人物库[角色名]
        for 角色名_other, 信息 in 人物库.items():
            if not isinstance(信息, dict):
                continue
            for 关系字段 in ["关系", "人际关系", "关联角色", "社交网络", "关系网络"]:
                if 关系字段 in 信息 and isinstance(信息[关系字段], dict):
                    信息[关系字段].pop(角色名, None)
        self._构建关系图谱()
        self._更新元数据()
        self._构建索引()
        logger.info(f"角色已删除: {角色名}")
        return True

    def 获取未回收伏笔(self, 当前章号: int = None) -> list:
        未回收 = self._索引.get("伏笔", {}).get("未回收", [])
        if 当前章号 is not None:
            未回收.sort(key=lambda v: abs(v.get("预期回收章", 9999) - 当前章号))
        return 未回收

    def 获取活跃钩子(self) -> list:
        return self._索引.get("钩子", {}).get("活跃", [])

    def 获取沉睡钩子(self) -> list:
        return self._索引.get("钩子", {}).get("沉睡", [])

    def 获取钩子按ID(self, 钩子ID: str) -> Optional[dict]:
        return self._索引.get("钩子", {}).get("按ID索引", {}).get(钩子ID)

    def 获取最近章节记录(self, n: int = 5) -> list:
        时间线 = self.数据.get("时间线", {})
        章节记录 = 时间线.get("章节记录", [])
        if isinstance(章节记录, dict):
            记录列表 = sorted(章节记录.values(), key=lambda x: x.get("章号", 0))
        else:
            记录列表 = 章节记录 or []
        return 记录列表[-n:]

    # ====== 伏笔系统 ======

    def 追加伏笔(self, 描述: str, 埋设章: int, 预期回收章: int):
        时间线 = self.数据.setdefault("时间线", {"章节记录": [], "伏笔表": []})
        伏笔表 = 时间线.setdefault("伏笔表", [])
        伏笔表.append({
            "描述": 描述,
            "埋设章": 埋设章,
            "预期回收章": 预期回收章,
            "状态": "未回收",
            "创建时间": datetime.now().isoformat(),
        })
        self._构建索引()

    def 回收伏笔(self, 关键词: str, 回收章: int) -> bool:
        时间线 = self.数据.get("时间线", {})
        for v in 时间线.get("伏笔表", []):
            if 关键词 in v.get("描述", "") and v.get("状态") == "未回收":
                v["状态"] = "已回收"
                v["回收章"] = 回收章
                v["回收时间"] = datetime.now().isoformat()
                self._构建索引()
                return True
        return False

    def 批量回收伏笔(self, 回收列表: List[Tuple[str, int]]) -> int:
        成功数 = 0
        for 关键词, 回收章 in 回收列表:
            if self.回收伏笔(关键词, 回收章):
                成功数 += 1
        return 成功数

    # ====== 钩子系统 ======

    def 添加钩子(self, 名称: str, 描述: str, 首次出现章: int) -> str:
        剧情线程 = self.数据.get("剧情线程", {})
        钩子注册表 = 剧情线程.setdefault("钩子注册表", [])
        钩子ID = f"H{len(钩子注册表) + 1:03d}"
        钩子注册表.append({
            "id": 钩子ID, "名称": 名称, "描述": 描述,
            "状态": "活跃", "首次出现章": 首次出现章,
            "上次推进章": 首次出现章,
            "关键词": 名称[:4] if len(名称) >= 4 else 名称,
            "创建时间": datetime.now().isoformat(),
        })
        self._构建索引()
        return 钩子ID

    def 推进钩子(self, 钩子ID: str, 章号: int, 进展描述: str = ""):
        钩子 = self.获取钩子按ID(钩子ID)
        if 钩子:
            钩子["上次推进章"] = 章号
            钩子["状态"] = "活跃"
            if 进展描述:
                钩子["进展"] = 钩子.get("进展", "") + f"|第{章号}章: {进展描述}"
            self._构建索引()

    def 完成钩子(self, 钩子ID: str, 章号: int):
        钩子 = self.获取钩子按ID(钩子ID)
        if 钩子:
            钩子["状态"] = "已解决"
            钩子["解决章"] = 章号
            self._构建索引()

    def 冻结钩子(self, 钩子ID: str):
        钩子 = self.获取钩子按ID(钩子ID)
        if 钩子:
            钩子["状态"] = "沉睡"
            self._构建索引()

    def 激活钩子(self, 钩子ID: str, 章号: int):
        钩子 = self.获取钩子按ID(钩子ID)
        if 钩子:
            钩子["状态"] = "活跃"
            钩子["上次推进章"] = 章号
            self._构建索引()

    # ====== 章节记录统一追加 ======

    def 追加章节记录(self, 章号: int, 标题: str, 摘要: str,
                     角色变化: dict = None, 新物品: dict = None,
                     伏笔: list = None):
        时间线 = self.数据.setdefault("时间线", {"章节记录": [], "伏笔表": []})
        章节记录 = 时间线.setdefault("章节记录", [])
        if isinstance(章节记录, dict):
            时间线["章节记录"] = list(章节记录.values()) + [{
                "章号": 章号, "标题": 标题, "摘要": 摘要,
                "时间": datetime.now().isoformat(),
            }]
        else:
            existing_idx = next(
                (i for i, rec in enumerate(章节记录) if rec.get("章号") == 章号),
                None
            )
            if existing_idx is not None:
                章节记录[existing_idx].update({"标题": 标题, "摘要": 摘要,
                                              "时间": datetime.now().isoformat()})
            else:
                章节记录.append({"章号": 章号, "标题": 标题, "摘要": 摘要,
                               "时间": datetime.now().isoformat()})

        if 伏笔:
            时间线.setdefault("伏笔表", []).extend(伏笔)

        if 角色变化:
            人物 = self.数据.setdefault("人物库", {})
            for 角色名, 变化 in 角色变化.items():
                if 角色名 in 人物:
                    人物[角色名].update(变化)
                else:
                    人物[角色名] = deepcopy(变化)

        if 新物品:
            物品 = self.数据.setdefault("物品装备", {"物品": {}, "装备": {}})
            for 物品名, 信息 in 新物品.items():
                物品["物品"][物品名] = 信息

        self._构建索引()

    # ====== 摘要生成 ======

    def 生成摘要(self, 当前章号: int = None, max_chars: int = 3000) -> str:
        段 = []

        世界观 = self.数据.get("世界观设定", {})
        if 世界观:
            时代 = 世界观.get("时代背景", "")
            if isinstance(时代, dict):
                时代 = "、".join(f"{k}:{v}" for k, v in 时代.items() if v)
            摘 = f"【世界观】{时代}"
            rules = 世界观.get("核心规则", [])
            if rules:
                摘 += "\n核心规则：\n" + "\n".join(f"- {r}" for r in rules[:5])
            段.append(摘)

        人物 = self.数据.get("人物库", {})
        人物行 = []
        for 角色名, 信息 in 人物.items():
            if not _是有效角色名(角色名) or not isinstance(信息, dict):
                continue
            line = f"- {角色名}"
            状态 = 信息.get("当前状态", "")
            身份 = 信息.get("身份", "")
            动机 = 信息.get("核心欲望", 信息.get("核心动机", ""))
            if 状态:
                line += f" [{状态}]"
            if 身份:
                line += f"：{身份}"
            if 动机:
                line += f"，动机：{动机}"
            人物行.append(line)
        if 人物行:
            段.append("【人物现状】\n" + "\n".join(人物行))

        段.append("【角色关系摘要】")
        关系行 = []
        for 角色名 in list(self._关系图谱.keys())[:5]:
            r = self._生成关系摘要(角色名, 3)
            if r:
                关系行.append(f"**{角色名}**:\n{r}")
        if 关系行:
            段.append("\n".join(关系行))

        线程 = self.数据.get("剧情线程", {})
        线程行 = []
        for 线程名, 信息 in 线程.items():
            if 线程名.startswith("_") or not isinstance(信息, dict):
                continue
            进度 = 信息.get("当前进度", "")
            if 进度:
                线程行.append(f"- {线程名}：{进度}")
        if 线程行:
            段.append("【剧情线程】\n" + "\n".join(线程行))

        时间线 = self.数据.get("时间线", {})
        章节记录 = 时间线.get("章节记录", [])
        if isinstance(章节记录, dict):
            记录列表 = sorted(章节记录.values(), key=lambda x: x.get("章号", 0))
        else:
            记录列表 = 章节记录 or []
        if 记录列表:
            最近 = 记录列表[-5:]
            时间行 = [f"  第{r.get('章号','?')}章 {'- ' + r.get('标题','') if r.get('标题') else ''}：{r.get('摘要','')[:60]}"
                     for r in 最近]
            段.append("【近期剧情回顾】\n" + "\n".join(时间行))

        未回收 = self.获取未回收伏笔(当前章号)
        if 未回收:
            伏笔行 = [f"  ⏳ 伏笔(第{v.get('埋设章','?')}章→预计第{v.get('预期回收章','?')}章)：{v.get('描述','')[:40]}"
                     for v in 未回收[:5]]
            段.append("【待回收伏笔】\n" + "\n".join(伏笔行))

        活跃钩子 = self.获取活跃钩子()
        if 活跃钩子:
            钩子行 = [f"  🪝 {h.get('id','?')} {h.get('名称','')[:20]} (第{h.get('上次推进章','?')}章)"
                     for h in 活跃钩子[:5]]
            段.append("【活跃悬念线】\n" + "\n".join(钩子行))

        摘要 = "\n\n".join(段)
        if len(摘要) > max_chars:
            摘要 = 摘要[:max_chars] + "..."
        return 摘要

    # ====== 角色关系图谱 ======

    def 获取关系图谱(self) -> Dict[str, Dict]:
        """获取完整的角色关系图谱"""
        return self._关系图谱

    def 获取角色关系(self, 角色名: str) -> Dict:
        """获取指定角色的所有关系"""
        return self._关系图谱.get(角色名, {})

    def 获取两个角色关系(self, 角色A: str, 角色B: str) -> Dict:
        """获取两个角色之间的关系（双向查询）"""
        关系 = {}
        A到B = self._关系图谱.get(角色A, {}).get(角色B, {})
        B到A = self._关系图谱.get(角色B, {}).get(角色A, {})
        if A到B:
            关系["A到B"] = A到B
        if B到A:
            关系["B到A"] = B到A
        return 关系

    def 添加关系(self, 源角色: str, 目标角色: str, 关系类型: str, 描述: str = ""):
        """手动添加两个角色之间的关系"""
        if 源角色 not in self._关系图谱:
            self._关系图谱[源角色] = {}
        if 目标角色 not in self._关系图谱.get(源角色, {}):
            self._关系图谱[源角色][目标角色] = {"关系": [关系类型], "手动添加": True}
        else:
            if 关系类型 not in self._关系图谱[源角色][目标角色].get("关系", []):
                self._关系图谱[源角色][目标角色].setdefault("关系", []).append(关系类型)
        if 描述:
            self._关系图谱[源角色][目标角色]["描述"] = 描述

    def 搜索关系网络(self, 角色名: str, 深度: int = 2) -> Dict[str, List[str]]:
        """广度优先搜索角色关系网络

        返回: {角色: [路径角色1, 路径角色2, ...]}
        """
        from collections import deque

        结果 = {}
        已访问 = {角色名}
        队列 = deque([(角色名, [])])

        while 队列 and 深度 > 0:
            当前, 路径 = 队列.popleft()
            邻居 = self._关系图谱.get(当前, {})
            for 邻居名 in 邻居:
                if 邻居名 not in 已访问:
                    新路径 = 路径 + [邻居名]
                    结果[邻居名] = 新路径
                    已访问.add(邻居名)
                    队列.append((邻居名, 新路径))
            深度 -= 1

        return 结果

    # ====== 情节发展建议 ======

    def 获取情节建议(self, 当前章号: int, 最大建议数: int = 5) -> List[Dict[str, Any]]:
        """基于剧情线程和钩子状态推荐下一章的发展方向

        分析维度:
        - 搁置最久的活跃钩子
        - 即将到期的伏笔
        - 主线推进需求
        - 支线平衡
        - 角色关系冲突

        返回: [{"类型": "...", "建议": "...", "紧急程度": "高/中/低", "涉及元素": [...]}, ...]
        """
        建议列表 = []

        # 1. 搁置最久的活跃钩子
        活跃钩子 = self.获取活跃钩子()
        沉睡钩子 = self.获取沉睡钩子()
        for h in sorted(活跃钩子 + 沉睡钩子,
                        key=lambda x: x.get("上次推进章", 0)):
            if len(建议列表) >= 最大建议数:
                break
            搁置章数 = 当前章号 - h.get("上次推进章", h.get("首次出现章", 1))
            if 搁置章数 > 5:
                建议列表.append({
                    "类型": "推进钩子",
                    "建议": f"推进钩子 '{h.get('名称','')}' - 已搁置{搁置章数}章未推进",
                    "紧急程度": "高" if 搁置章数 > 10 else "中",
                    "涉及元素": [h.get("id", ""), h.get("名称", "")],
                })

        # 2. 即将到期的伏笔
        未回收伏笔 = self.获取未回收伏笔(当前章号)
        for v in 未回收伏笔:
            if len(建议列表) >= 最大建议数:
                break
            到期距离 = v.get("预期回收章", 9999) - 当前章号
            if 0 <= 到期距离 <= 3:
                建议列表.append({
                    "类型": "回收伏笔",
                    "建议": f"回收伏笔: {v.get('描述','')[:60]} （预期第{v.get('预期回收章','?')}章）",
                    "紧急程度": "高" if 到期距离 <= 1 else "中",
                    "涉及元素": [v.get("描述", "")[:30]],
                })

        # 3. 主线推进检查
        剧情线程 = self.数据.get("剧情线程", {})
        主线 = 剧情线程.get("主线", {})
        已推进 = 主线.get("已推进章节", [])
        if not 已推进 or 已推进[-1] < 当前章号 - 3:
            建议列表.append({
                "类型": "推进主线",
                "建议": f"主线进度未更新，建议在第{当前章号}章推进主线: {主线.get('描述','')[:60]}",
                "紧急程度": "高",
                "涉及元素": ["主线"],
            })

        # 4. 支线平衡
        支线 = 剧情线程.get("支线", {})
        for 支线名, 支线信息 in 支线.items():
            if isinstance(支线信息, dict):
                支线进度 = 支线信息.get("当前进度", "")
                支线已推进 = 支线信息.get("已推进章节", [])
                if 支线进度 and (not 支线已推进 or 支线已推进[-1] < 当前章号 - 8):
                    if len(建议列表) < 最大建议数:
                        建议列表.append({
                            "类型": "平衡支线",
                            "建议": f"支线 '{支线名}' 已{当前章号 - (支线已推进[-1] if 支线已推进 else 0)}章未推进",
                            "紧急程度": "低",
                            "涉及元素": [支线名],
                        })

        # 5. 角色关系冲突检测
        for 角色, 关系 in self._关系图谱.items():
            if len(建议列表) >= 最大建议数:
                break
            for 目标, 详情 in 关系.items():
                关系词 = 详情.get("关系", [])
                if "敌对" in 关系词 or "宿敌" in 关系词:
                    建议列表.append({
                        "类型": "角色冲突",
                        "建议": f"触发 '{角色}' 与 '{目标}' 的敌对关系发展",
                        "紧急程度": "中",
                        "涉及元素": [角色, 目标],
                    })
                    break

        return 建议列表[:最大建议数]

    def 获取情节建议文本(self, 当前章号: int, 最大建议数: int = 5) -> str:
        """获取格式化的情节建议文本"""
        建议列表 = self.获取情节建议(当前章号, 最大建议数)
        if not 建议列表:
            return "【当前无特别推荐的发展方向】"

        行 = ["【情节发展建议】"]
        for 建议 in 建议列表:
            图标 = {"高": "🔴", "中": "🟡", "低": "🟢"}.get(建议.get("紧急程度", ""), "⚪")
            行.append(f"{图标} [{建议.get('类型','')}] {建议.get('建议','')}")

        return "\n".join(行)

    # ====== 系列世界观扩展 ======

    def 配置系列信息(self, 系列名称: str, 当前部: int = 1, 总部数: int = 1):
        """配置所属系列信息"""
        世界观 = self.数据.setdefault("世界观设定", {})
        扩展 = 世界观.setdefault("系列扩展", {})
        扩展["系列名称"] = 系列名称
        扩展["当前部"] = 当前部
        扩展["部数"] = 总部数

    def 获取系列信息(self) -> Dict:
        """获取系列信息"""
        世界观 = self.数据.get("世界观设定", {})
        return 世界观.get("系列扩展", {})

    def 添加跨部引用(self, 引用部: int, 引用内容: str, 引用类型: str = "设定"):
        """添加跨部引用"""
        世界观 = self.数据.setdefault("世界观设定", {})
        扩展 = 世界观.setdefault("系列扩展", {})
        引用列表 = 扩展.setdefault("跨部引用", [])
        引用列表.append({
            "引用部": 引用部,
            "内容": 引用内容,
            "类型": 引用类型,
            "时间": datetime.now().isoformat(),
        })

    def 获取系列时间线(self) -> List[Dict]:
        """获取系列时间线"""
        世界观 = self.数据.get("世界观设定", {})
        扩展 = 世界观.get("系列扩展", {})
        return 扩展.get("系列时间线", [])

    def 检查系列一致性(self) -> List[str]:
        """检查系列设定的一致性"""
        问题 = []
        世界观 = self.数据.get("世界观设定", {})
        扩展 = 世界观.get("系列扩展", {})

        if not 扩展.get("系列名称"):
            问题.append("未配置系列名称")

        if 扩展.get("部数", 1) > 1:
            跨部引用 = 扩展.get("跨部引用", [])
            if not 跨部引用:
                问题.append(f"多部曲系列({扩展.get('部数')}部)但无跨部引用记录")

        return 问题

    # ====== 版本对比 ======

    def 创建版本备份(self, 版本标签: str = "") -> str:
        """创建当前设定集的版本备份"""
        self.备份目录.mkdir(parents=True, exist_ok=True)
        时间戳 = datetime.now().strftime("%Y%m%d_%H%M%S")
        备份名 = f"设定集备份_{时间戳}"
        if 版本标签:
            备份名 += f"_{版本标签}"
        备份路径 = self.备份目录 / 备份名
        备份路径.mkdir(exist_ok=True)

        for 名称, info in 设定集文件定义.items():
            if 名称 in self.数据:
                import shutil
                源路径 = self.设定集目录 / info["file"]
                if 源路径.exists():
                    shutil.copy2(str(源路径), str(备份路径 / info["file"]))

        return str(备份路径)

    def 获取备份版本列表(self) -> List[Dict]:
        """获取所有备份版本列表"""
        if not self.备份目录.exists():
            return []
        版本列表 = []
        for 备份 in sorted(self.备份目录.iterdir()):
            if 备份.is_dir():
                设定集文件 = list(备份.glob("*.json"))
                版本列表.append({
                    "名称": 备份.name,
                    "路径": str(备份),
                    "文件数": len(设定集文件),
                    "时间": datetime.fromtimestamp(备份.stat().st_mtime).isoformat(),
                })
        return 版本列表

    def 对比版本(self, 备份路径: str) -> Dict[str, dict]:
        """将当前设定集与指定备份版本进行对比"""
        备份目录 = Path(备份路径)
        if not 备份目录.exists():
            return {"错误": f"备份路径不存在: {备份路径}"}

        全部差异 = {}
        for 名称, info in 设定集文件定义.items():
            备份文件路径 = 备份目录 / info["file"]
            当前数据 = self.数据.get(名称, {})
            if 备份文件路径.exists():
                try:
                    with open(备份文件路径, "r", encoding="utf-8") as f:
                        备份数据 = json.load(f)
                except (json.JSONDecodeError, IOError):
                    全部差异[名称] = {"错误": "备份文件无法读取"}
                    continue
                差异 = _深对比(备份数据, 当前数据)
                差异["_元数据过滤"] = "已过滤_meta字段"
                if "修改" in 差异:
                    差异["修改"] = {k: v for k, v in 差异["修改"].items() if not k.startswith("_meta")}
                全部差异[名称] = 差异
            else:
                全部差异[名称] = {"新文件": True, "说明": "备份中不存在此设定集文件"}

        return 全部差异

    def __repr__(self):
        return f"<LorebookEngine: {self.小说名} ({len(self.数据)}个文件, {len(self._关系图谱)}个角色关系)>"

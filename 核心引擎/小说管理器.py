"""
小说管理器 — 多本小说的统一管理

核心功能:
  1. 创建新小说（自动生成目录结构和默认配置）
  2. 删除小说
  3. 获取所有小说列表
  4. 获取小说概况（主题/风格/进度/章节数）
  5. 克隆小说配置
"""

import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

from .配置加载器 import PROJECT_ROOT, DEFAULT_CONFIG, CONFIG_VERSION


class 小说管理器:
    """小说管理器 — 多本小说的创建、删除、查询、系列管理"""

    def __init__(self):
        self.小说库目录 = PROJECT_ROOT / "小说库"
        self.系列索引路径 = PROJECT_ROOT / "小说库" / "系列索引.json"
        self._系列索引 = self._加载系列索引()

    def _加载系列索引(self) -> Dict:
        if self.系列索引路径.exists():
            try:
                with open(self.系列索引路径, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {"系列列表": []}

    def _保存系列索引(self):
        self.系列索引路径.parent.mkdir(parents=True, exist_ok=True)
        with open(self.系列索引路径, "w", encoding="utf-8") as f:
            json.dump(self._系列索引, f, ensure_ascii=False, indent=2)

    def 获取系列列表(self) -> List[Dict]:
        """获取所有系列"""
        return list(self._系列索引.get("系列列表", []))

    def 创建系列(self, 系列名: str, 描述: str = "") -> Dict:
        """创建一个新系列"""
        系列列表 = self._系列索引.get("系列列表", [])
        if any(s.get("系列名") == 系列名 for s in 系列列表):
            return {"成功": False, "错误": f"系列 '{系列名}' 已存在"}

        新系列 = {
            "系列名": 系列名,
            "描述": 描述,
            "创建时间": datetime.now().isoformat(),
            "小说列表": [],
            "部数": 0,
        }
        系列列表.append(新系列)
        self._系列索引["系列列表"] = 系列列表
        self._保存系列索引()
        return {"成功": True, "系列": 新系列}

    def 添加小说到系列(self, 小说名: str, 系列名: str,
                        系列排序: int = None) -> Dict:
        """将小说添加到指定系列"""
        系列列表 = self._系列索引.get("系列列表", [])
        for 系列 in 系列列表:
            if 系列.get("系列名") == 系列名:
                小说列表 = 系列.get("小说列表", [])
                if any(n.get("小说名") == 小说名 for n in 小说列表):
                    return {"成功": False, "错误": f"小说 '{小说名}' 已在系列中"}
                排序 = 系列排序 or (len(小说列表) + 1)
                小说列表.append({
                    "小说名": 小说名, "系列排序": 排序,
                    "添加时间": datetime.now().isoformat(),
                })
                小说列表.sort(key=lambda x: x.get("系列排序", 999))
                系列["小说列表"] = 小说列表
                系列["部数"] = len(小说列表)
                self._保存系列索引()
                return {"成功": True, "系列": 系列}

        return {"成功": False, "错误": f"系列 '{系列名}' 不存在"}

    def 获取系列详情(self, 系列名: str) -> Optional[Dict]:
        """获取系列的详细信息"""
        for 系列 in self._系列索引.get("系列列表", []):
            if 系列.get("系列名") == 系列名:
                return 系列
        return None

    def 获取小说列表(self) -> List[str]:
        """获取所有小说名称列表

        排除: __pycache__, __temp__ 等系统目录
        """
        if not self.小说库目录.exists():
            return []
        排除项 = {"__pycache__", "__temp__", "__template__", "模板"}
        return sorted([
            d.name for d in self.小说库目录.iterdir()
            if d.is_dir() and d.name not in 排除项 and not d.name.startswith(".")
        ])

    def 创建小说(
        self,
        小说名: str,
        主题名: str = "",
        风格基调: str = "爽文",
        叙事视角: str = "第三人称有限视角",
        总章数: int = 1200,
        总字数目标: int = 3500000,
        卷数: int = 10,
        覆盖配置: Optional[Dict] = None,
    ) -> Dict:
        """创建一本新小说（自动生成完整目录结构和默认配置）

        参数:
            小说名: 小说名称
            主题名: 可选，绑定的主题名称
            风格基调: 创作风格基调，默认"爽文"
            叙事视角: 叙事视角，默认"第三人称有限视角"
            总章数: 总章数，默认1200
            总字数目标: 总字数目标，默认3500000
            卷数: 卷数，默认10
            覆盖配置: 可选，额外的配置覆盖项

        返回: 创建结果
        """
        if not 小说名:
            return {"成功": False, "错误": "小说名不能为空"}

        小说目录 = self.小说库目录 / 小说名
        if 小说目录.exists():
            return {"成功": False, "错误": f"小说 '{小说名}' 已存在"}

        产出目录 = 小说目录 / "产出"
        子目录 = [
            产出目录 / "章节",
            产出目录 / "优化章节",
            产出目录 / "优化报告",
            产出目录 / "优化记录",
            产出目录 / "审核记录",
            产出目录 / "版本历史",
            小说目录 / "设定集",
            小说目录 / "细纲",
            小说目录 / "参考",
        ]

        for 目录 in 子目录:
            目录.mkdir(parents=True, exist_ok=True)

        配置数据 = {
            "_meta": {
                "version": CONFIG_VERSION,
                "created": datetime.now().isoformat(),
                "source": "小说管理器",
                "配置说明": f"文心创世 · {小说名} 小说配置",
            },
            "小说": {
                "单章目标字数": 3200,
                "单章最少字数": 2880,
                "单章最多字数": 3520,
                "第一章目标字数": 3200,
                "总章数": 总章数,
                "总字数目标": 总字数目标,
                "字数容差百分比": 10,
                "卷数": 卷数,
                "当前卷号": 1,
                "状态": "planning",
                "系列": {
                    "所属系列": "",
                    "系列排序": 1,
                    "系列总数量": 1,
                    "系列世界观": "",
                },
            },
            "创作风格": {
                "基调": 风格基调,
                "叙事视角": 叙事视角,
                "叙事风格": dict(DEFAULT_CONFIG.get("创作风格", {}).get("叙事风格", {})),
                "节奏控制": dict(DEFAULT_CONFIG.get("创作风格", {}).get("节奏控制", {})),
                "禁用词": [],
                "偏好词": [],
                "风格参考": {
                    "参考作家": [],
                    "参考作品": [],
                    "风格标签": [],
                },
            },
            "生成参数": dict(DEFAULT_CONFIG.get("生成参数", {})),
            "质检规则": dict(DEFAULT_CONFIG.get("质检规则", {})),
            "评价规则": dict(DEFAULT_CONFIG.get("评价规则", {})),
            "设定集自动同步": dict(DEFAULT_CONFIG.get("设定集自动同步", {})),
            "优化系统": dict(DEFAULT_CONFIG.get("优化系统", {})),
            "审核规则": dict(DEFAULT_CONFIG.get("审核规则", {})),
            "管道参数": dict(DEFAULT_CONFIG.get("管道参数", {})),
            "主题设置": {
                "当前主题": 主题名,
                "自动推荐主题": False,
                "主题轮换间隔章数": 50,
            },
            "世界观扩展": dict(DEFAULT_CONFIG.get("世界观扩展", {})),
            "内容审核": dict(DEFAULT_CONFIG.get("内容审核", {})),
            "量化指标": dict(DEFAULT_CONFIG.get("量化指标", {})),
            "发布设置": dict(DEFAULT_CONFIG.get("发布设置", {})),
        }

        if 覆盖配置:
            from .配置加载器 import 深合并配置
            配置数据, _ = 深合并配置(配置数据, 覆盖配置)

        配置路径 = 小说目录 / f"{小说名}_小说配置.json"
        with open(配置路径, "w", encoding="utf-8") as f:
            json.dump(配置数据, f, ensure_ascii=False, indent=2)

        日志内容 = {
            "_meta": {
                "version": CONFIG_VERSION,
                "created": datetime.now().isoformat(),
                "小说名": 小说名,
            },
            "记录": [
                {
                    "时间": datetime.now().isoformat(),
                    "操作": "创建小说",
                    "详情": f"创建小说 '{小说名}'，风格: {风格基调}，主题: {主题名 or '未设置'}",
                }
            ],
        }
        日志路径 = 小说目录 / "生产日志.json"
        with open(日志路径, "w", encoding="utf-8") as f:
            json.dump(日志内容, f, ensure_ascii=False, indent=2)

        self._创建默认设定集(小说目录 / "设定集")

        return {
            "成功": True,
            "小说名": 小说名,
            "目录": str(小说目录),
            "主题": 主题名 or "未设置",
            "风格": 风格基调,
            "总章数": 总章数,
            "配置路径": str(配置路径),
        }

    def _创建默认设定集(self, 设定集目录: Path):
        """为新小说创建默认设定集文件"""
        默认设定 = {
            "人物库": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None, "record_count": 0},
                "_说明": "角色实时状态，包含关系图谱。",
            },
            "时间线": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None, "record_count": 0},
                "_说明": "每章摘要 + 伏笔表",
                "章节记录": [],
                "伏笔表": [],
            },
            "世界观设定": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None},
                "_说明": "一次定稿，写作期极少修改",
                "时代背景": "", "核心规则": [], "能力体系": {},
                "社会结构": "", "系列扩展": {
                    "系列名称": "", "部数": 1, "当前部": 1,
                    "跨部引用": [], "系列时间线": [],
                },
            },
            "剧情线程": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None, "active_hooks": 0},
                "_说明": "主线/支线进度追踪",
                "主线": {"描述": "", "当前进度": "", "已推进章节": []},
                "支线": {}, "钩子注册表": [],
            },
            "地点势力": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None, "location_count": 0},
                "_说明": "关键地点和势力",
                "主要地点": {}, "势力关系": {},
            },
            "物品装备": {
                "_meta": {"version": CONFIG_VERSION, "last_modified": None, "item_count": 0},
                "_说明": "重要物品和装备",
                "物品": {}, "装备": {},
            },
        }
        for 文件名, 数据 in 默认设定.items():
            路径 = 设定集目录 / f"{文件名}.json"
            with open(路径, "w", encoding="utf-8") as f:
                json.dump(数据, f, ensure_ascii=False, indent=2)

    def 删除小说(self, 小说名: str, 确认: bool = False) -> Dict:
        """删除一本小说及其所有数据

        参数:
            小说名: 小说名称
            确认: 确认删除，必须为True才能执行

        返回: 删除结果
        """
        小说目录 = self.小说库目录 / 小说名
        if not 小说目录.exists():
            return {"成功": False, "错误": f"小说 '{小说名}' 不存在"}

        if not 确认:
            return {
                "成功": False,
                "错误": "请确认删除操作（设置确认=True）",
                "警告": f"即将永久删除 '{小说名}' 及其所有数据",
            }

        try:
            shutil.rmtree(小说目录)
            return {
                "成功": True,
                "小说名": 小说名,
                "操作": "已删除",
            }
        except Exception as e:
            return {"成功": False, "错误": f"删除失败: {e}"}

    def 获取小说概况(self, 小说名: str) -> Dict:
        """获取一本小说的完整概况信息"""
        小说目录 = self.小说库目录 / 小说名
        if not 小说目录.exists():
            return {"成功": False, "错误": f"小说 '{小说名}' 不存在"}

        配置路径 = 小说目录 / f"{小说名}_小说配置.json"
        if not 配置路径.exists():
            配置路径 = 小说目录 / "小说配置.json"

        配置 = {}
        if 配置路径.exists():
            try:
                with open(配置路径, "r", encoding="utf-8") as f:
                    配置 = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass

        小说配置 = 配置.get("小说", {})
        创作风格 = 配置.get("创作风格", {})
        主题设置 = 配置.get("主题设置", {})
        生成参数 = 配置.get("生成参数", {})

        章节目录 = 小说目录 / "产出" / "章节"
        章节文件数 = len(list(章节目录.glob("*.md"))) if 章节目录.exists() else 0

        优化目录 = 小说目录 / "产出" / "优化章节"
        优化文件数 = len(list(优化目录.glob("*.md"))) if 优化目录.exists() else 0

        审核记录路径 = 小说目录 / "产出" / "审核记录" / "审核记录.json"
        审核统计 = {}
        if 审核记录路径.exists():
            try:
                with open(审核记录路径, "r", encoding="utf-8") as f:
                    审核数据 = json.load(f)
                已通过 = sum(1 for r in 审核数据 if r.get("状态") == "已通过")
                已驳回 = sum(1 for r in 审核数据 if r.get("状态") == "已驳回")
                待审核 = sum(1 for r in 审核数据 if r.get("状态") == "待审核")
                审核统计 = {
                    "总审核数": len(审核数据),
                    "已通过": 已通过,
                    "已驳回": 已驳回,
                    "待审核": 待审核,
                }
            except (json.JSONDecodeError, IOError):
                pass

        日志路径 = 小说目录 / "生产日志.json"
        最后操作 = ""
        if 日志路径.exists():
            try:
                with open(日志路径, "r", encoding="utf-8") as f:
                    日志 = json.load(f)
                记录 = 日志.get("记录", [])
                if 记录:
                    最后操作 = 记录[-1].get("详情", "")
            except (json.JSONDecodeError, IOError):
                pass

        return {
            "成功": True,
            "小说名": 小说名,
            "概况": {
                "主题": 主题设置.get("当前主题", ""),
                "风格基调": 创作风格.get("基调", ""),
                "叙事视角": 创作风格.get("叙事视角", ""),
                "总章数": 小说配置.get("总章数", 0),
                "当前卷号": 小说配置.get("当前卷号", 1),
                "总卷数": 小说配置.get("卷数", 1),
                "状态": 小说配置.get("状态", "unknown"),
                "目标字数": 小说配置.get("总字数目标", 0),
                "单章目标字数": 小说配置.get("单章目标字数", 0),
                "已生成章节": 章节文件数,
                "已优化章节": 优化文件数,
                "审核统计": 审核统计,
                "模型": 生成参数.get("模型", ""),
                "创建时间": 配置.get("_meta", {}).get("created", ""),
                "最后操作": 最后操作,
            },
            "设定集文件": [
                f.name for f in (小说目录 / "设定集").glob("*.json")
            ] if (小说目录 / "设定集").exists() else [],
        }

    def 获取所有小说概况(self) -> List[Dict]:
        """获取所有小说的概况列表"""
        小说列表 = self.获取小说列表()
        结果 = []
        for 小说名 in 小说列表:
            概况 = self.获取小说概况(小说名)
            if 概况.get("成功"):
                结果.append(概况.get("概况", {}))
        return 结果

    def 复制小说配置(self, 源小说名: str, 目标小说名: str,
                     复制设定集: bool = False) -> Dict:
        """将源小说的配置复制到目标小说

        参数:
            源小说名: 源小说名称
            目标小说名: 目标小说名称
            复制设定集: 是否同时复制设定集

        返回: 复制结果
        """
        源目录 = self.小说库目录 / 源小说名
        目标目录 = self.小说库目录 / 目标小说名
        if not 源目录.exists():
            return {"成功": False, "错误": f"源小说 '{源小说名}' 不存在"}
        if not 目标目录.exists():
            return {"成功": False, "错误": f"目标小说 '{目标小说名}' 不存在，请先创建"}

        源配置路径 = 源目录 / f"{源小说名}_小说配置.json"
        if not 源配置路径.exists():
            源配置路径 = 源目录 / "小说配置.json"
        if not 源配置路径.exists():
            return {"成功": False, "错误": f"源小说 '{源小说名}' 没有配置文件"}

        try:
            with open(源配置路径, "r", encoding="utf-8") as f:
                源配置 = json.load(f)

            源配置["_meta"] = {
                "version": CONFIG_VERSION,
                "source": f"从 '{源小说名}' 克隆",
                "cloned_from": 源小说名,
                "cloned_at": datetime.now().isoformat(),
            }
            源配置["小说"]["状态"] = "planning"
            源配置["主题设置"]["当前主题"] = ""

            目标配置路径 = 目标目录 / f"{目标小说名}_小说配置.json"
            with open(目标配置路径, "w", encoding="utf-8") as f:
                json.dump(源配置, f, ensure_ascii=False, indent=2)

            result = {"成功": True, "消息": f"已从 '{源小说名}' 复制配置到 '{目标小说名}'"}

            if 复制设定集:
                源设定集目录 = 源目录 / "设定集"
                目标设定集目录 = 目标目录 / "设定集"
                if 源设定集目录.exists():
                    shutil.copytree(源设定集目录, 目标设定集目录, dirs_exist_ok=True)
                    result["消息"] += "，设定集已一并复制"

            return result
        except Exception as e:
            return {"成功": False, "错误": f"复制失败: {e}"}

    def 小说是否存在(self, 小说名: str) -> bool:
        """检查小说是否存在"""
        return (self.小说库目录 / 小说名).exists()

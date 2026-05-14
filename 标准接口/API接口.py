"""
API接口 — 文心创世管道的标准化统一入口

提供标准化的API调用接口，支持任意AI工具或系统通过标准接口进行调用。
所有接口返回统一的JSON格式结果。
"""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..核心引擎.配置加载器 import ConfigLoader
from ..核心引擎.设定集引擎 import LorebookEngine
from ..核心引擎.LLM客户端 import LLMClient
from ..核心引擎.生产日志 import ProductionLog
from ..核心引擎.小说管理器 import 小说管理器
# 章节生成器尚未创建，需要时再导入
# from ..核心引擎.章节生成器 import ChapterGenerator

from ..扩展系统.主题库系统 import 主题管理器
from ..扩展系统.创作辅助模块 import WritingAssistant
from ..扩展系统.内容审核系统 import ContentReviewSystem
from ..扩展系统.发布质量控制 import PublishQualityController
from ..扩展系统.世界观扩展引擎 import WorldExpansionEngine

from ..审核管理.审核管理器 import AuditManager
from ..审核管理.审核不通过处理策略 import 审核不通过处理策略, 自动修复生成器
from ..审核管理.版本控制 import VersionController

from ..优化系统.优化引擎 import OptimizationEngine
from ..优化系统.优化建议提交 import 优化建议管理器

from ..配置管理.小说配置管理器 import 小说配置管理器

from ..扩展系统.一键生成管线 import 一键生成管线
from ..扩展系统.提示词优化器 import 提示词优化器, 创作顾问
from ..扩展系统.模型配置 import 模型管理器
from ..扩展系统.进度跟踪 import 进度跟踪器
from ..扩展系统.文件管理 import 文件管理器

from .输入输出规范 import 输出结果规范, 检查参数
from .错误处理 import PipelineError, 错误码定义


class PipelineAPI:
    """文心创世管道标准API接口"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.config = ConfigLoader(小说名)
        self.lorebook = LorebookEngine(小说名)
        self.log = ProductionLog(小说名)
        self.生成器 = None
        self.审核器 = AuditManager(小说名)
        self.版本控制 = VersionController(小说名)
        self.主题管理器 = 主题管理器(小说名=小说名)
        self.质量检查 = PublishQualityController(小说名)
        self.小说管理器 = 小说管理器()

    def _获取生成器(self):
        """获取章节生成器"""
        from ..核心引擎.章节生成器 import ChapterGenerator
        if self.生成器 is None:
            self.生成器 = ChapterGenerator(self.小说名)
        return self.生成器

    def 生成章节(self, 章号: int, 温度: Optional[float] = None,
                  最大字数: Optional[int] = None,
                  运行时覆盖: Optional[Dict] = None) -> Dict:
        """生成单章小说内容"""
        try:
            result = self._获取生成器().generate_单章(
                章号, 温度=温度, 最大字数=最大字数, 运行时覆盖=运行时覆盖)
            return 输出结果规范(True, result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 生成批量章节(self, 起始章: int, 结束章: int, 并行数: int = 3) -> Dict:
        """批量生成章节"""
        try:
            results = self._获取生成器().generate_批量(起始章, 结束章, 并行数)
            return 输出结果规范(True, {
                "总章节数": len(results),
                "成功数": sum(1 for r in results if r.get("成功")),
                "失败数": sum(1 for r in results if not r.get("成功")),
                "结果": results,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 提交审核(self, 章号: int, 标题: str = "", 备注: str = "") -> Dict:
        """提交章节进行人工审核"""
        try:
            task = self.审核器.提交审核(章号, 标题, 备注)
            return 输出结果规范(True, {
                "审核ID": task["审核ID"],
                "状态": task["状态"],
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行审核(self, 审核ID: str, 操作: str, 审核意见: str = "") -> Dict:
        """执行审核操作"""
        try:
            result = self.审核器.执行审核(审核ID, 操作, 审核意见)
            return 输出结果规范(result["成功"], result.get("审核任务"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 检查审核状态(self, 章号: int) -> Dict:
        """检查章节审核状态"""
        try:
            状态 = self.审核器.检查审核状态(章号)
            return 输出结果规范(True, {"章号": 章号, "审核状态": 状态})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 输出可发布版本(self, 章号: int) -> Dict:
        """生成可发布版本的章节（必须先通过审核）"""
        if not self.审核器.是否可以发布(章号):
            return 输出结果规范(False, 错误信息="章节未通过审核，禁止发布")
        try:
            result = self.质量检查.输出可发布版本(章号)
            return 输出结果规范(True, result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取设定集(self, 设定集名称: Optional[str] = None,
                    摘要模式: bool = False) -> Dict:
        """获取小说设定集数据"""
        try:
            self.lorebook.加载全部()
            if 摘要模式:
                data = self.lorebook.生成摘要()
            elif 设定集名称:
                data = self.lorebook.获取(设定集名称)
            else:
                data = {k: v for k, v in self.lorebook.数据.items()}
            return 输出结果规范(True, data)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取角色关系图谱(self) -> Dict:
        """获取角色关系图谱"""
        try:
            self.lorebook.加载全部()
            图谱 = self.lorebook.获取关系图谱()
            return 输出结果规范(True, 图谱)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取情节建议(self, 当前章号: int) -> Dict:
        """获取情节发展建议"""
        try:
            self.lorebook.加载全部()
            建议 = self.lorebook.获取情节建议(当前章号)
            return 输出结果规范(True, 建议)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 推荐主题(self, 分类: Optional[str] = None,
                 随机: bool = False,
                 偏好标签: Optional[List[str]] = None) -> Dict:
        """获取创作主题推荐"""
        try:
            if 随机:
                主题 = self.主题管理器.随机主题(分类)
                return 输出结果规范(True, {"主题": 主题})
            if 偏好标签:
                主题列表 = self.主题管理器.主题推荐(偏好标签)
            elif 分类:
                主题列表 = self.主题管理器.按分类检索(分类)
            else:
                主题列表 = self.主题管理器.获取分类列表()
            return 输出结果规范(True, {"主题列表": 主题列表})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行内容审核(self, 章节内容: str, 章号: int) -> Dict:
        """执行全流程内容审核"""
        try:
            审核系统 = ContentReviewSystem(self.小说名)
            result = 审核系统.全流程审核(章节内容, 章号)
            return 输出结果规范(True, result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取生产统计(self) -> Dict:
        """获取生产统计信息"""
        try:
            stats = self.log.获取统计()
            return 输出结果规范(True, stats)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取审核统计(self) -> Dict:
        """获取审核统计信息"""
        try:
            stats = self.审核器.获取审核统计()
            return 输出结果规范(True, stats)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 创建版本(self, 章号: int, 内容: str, 阶段: str = "原始版本") -> Dict:
        """创建版本记录"""
        try:
            result = self.版本控制.创建版本(章号, 内容, 阶段)
            return 输出结果规范(result["成功"], result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取版本历史(self, 章号: int) -> Dict:
        """获取章节版本历史"""
        try:
            版本列表 = self.版本控制.获取版本列表(章号)
            return 输出结果规范(True, 版本列表)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行世界观扩展(self, 扩展深度: str = "三部曲") -> Dict:
        """执行世界观扩展"""
        try:
            引擎 = WorldExpansionEngine(self.小说名)
            result = 引擎.扩展世界观(扩展深度)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 重新提交审核(self, 章号: int, 标题: str = "", 备注: str = "") -> Dict:
        """驳回后修改完毕，重新提交审核"""
        try:
            result = self.审核器.重新提交审核(章号, 标题, 备注)
            return 输出结果规范(result["成功"], result.get("审核任务"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 处理审核不通过(self, 章节内容: str, 章号: int) -> Dict:
        """处理自动审核不通过，生成修复方案"""
        try:
            审核系统 = ContentReviewSystem(self.小说名)
            审核结果 = 审核系统.自动审核(章节内容, 章号)
            策略 = 审核不通过处理策略(self.小说名)
            方案 = 策略.处理自动审核不通过(审核结果, 章节内容, 章号)
            return 输出结果规范(True, 方案)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 处理人工驳回(self, 章号: int) -> Dict:
        """处理人工审核驳回，生成修改指引"""
        try:
            任务列表 = self.审核器.获取章节审核历史(章号)
            if not 任务列表:
                return 输出结果规范(False, 错误信息="该章节无审核记录")
            最新任务 = 任务列表[-1]
            if 最新任务.get("状态") != "已驳回":
                return 输出结果规范(False, 错误信息=f"章节状态为'{最新任务.get('状态')}'，非驳回状态")
            策略 = 审核不通过处理策略(self.小说名)
            方案 = 策略.处理人工审核不通过(最新任务, "")
            return 输出结果规范(True, 方案)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行自动修复(self, 章节内容: str, 章号: int = 0) -> Dict:
        """执行全自动格式修复（标题/空行/引号/行尾等）"""
        try:
            章节配置 = self.config.get_all(章号) if 章号 > 0 else None
            修复后内容, 修改记录 = 自动修复生成器.全自动修复(章节内容, 章节配置)
            return 输出结果规范(True, {
                "原始字数": len(章节内容),
                "修复后字数": len(修复后内容),
                "修改记录": 修改记录,
                "修复后内容": 修复后内容,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行优化(self, 章号: int, 自动触发: bool = True) -> Dict:
        """执行单章优化（多因素决策 + 多维评价 + 合并作者建议）"""
        try:
            引擎 = OptimizationEngine(self.小说名)
            result = 引擎.执行单章优化(章号, 自动触发)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 执行合集优化(self, 起点章: int, 终点章: int) -> Dict:
        """执行合集优化"""
        try:
            引擎 = OptimizationEngine(self.小说名)
            result = 引擎.执行合集优化(起点章, 终点章)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 检查优化触发(self, 章号: int) -> Dict:
        """检查章节是否满足优化触发条件（多因素决策）"""
        try:
            引擎 = OptimizationEngine(self.小说名)
            多因素 = 引擎.计算多因素优先级(章号)
            触发 = 引擎.检查触发(章号)
            return 输出结果规范(True, {
                "多因素评估": 多因素,
                "触发条件": 触发,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 提交优化建议(self, 章号: int, 问题描述: str,
                      建议类型: str = "用词优化",
                      具体位置: str = "",
                      期望效果: str = "",
                      优先级: str = "中") -> Dict:
        """作者提交一条优化建议"""
        try:
            管理器 = 优化建议管理器(self.小说名)
            result = 管理器.提交建议(章号, 问题描述, 建议类型, 具体位置, 期望效果, 优先级=优先级)
            return 输出结果规范(result.get("成功", False), result.get("建议"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 批量提交优化建议(self, 建议列表: List[Dict]) -> Dict:
        """批量提交优化建议"""
        try:
            管理器 = 优化建议管理器(self.小说名)
            results = 管理器.批量提交建议(建议列表)
            return 输出结果规范(True, {
                "提交数": len(results),
                "成功数": sum(1 for r in results if r.get("成功")),
                "结果": results,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取待处理优化建议(self, 优先级: str = None) -> Dict:
        """获取所有待处理的优化建议"""
        try:
            管理器 = 优化建议管理器(self.小说名)
            建议 = 管理器.获取待处理建议(优先级)
            return 输出结果规范(True, {
                "待处理数": len(建议),
                "建议列表": 建议,
                "摘要": 管理器.导出建议摘要(),
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 管理优化建议(self, 建议ID: str, 操作: str, 备注: str = "") -> Dict:
        """管理优化建议（采纳/驳回/标记已执行）"""
        try:
            管理器 = 优化建议管理器(self.小说名)
            if 操作 == "采纳":
                result = 管理器.采纳建议(建议ID, 备注)
            elif 操作 == "驳回":
                result = 管理器.驳回建议(建议ID, 备注)
            elif 操作 == "标记已执行":
                result = 管理器.标记已执行(建议ID, 备注)
            else:
                return 输出结果规范(False, 错误信息=f"未知操作: {操作}")
            return 输出结果规范(result.get("成功", False), result.get("建议"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取优化统计(self) -> Dict:
        """获取优化系统的统计信息"""
        try:
            引擎 = OptimizationEngine(self.小说名)
            from ..优化系统.优化历史 import HistoryQuery
            查询器 = HistoryQuery(
                引擎.记录目录, 引擎.章节目录, 引擎.优化目录)
            汇总 = 查询器.获取汇总统计()
            趋势 = 查询器.获取趋势分析()
            return 输出结果规范(True, {"汇总": 汇总, "趋势": 趋势})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取优化建议统计(self) -> Dict:
        """获取优化建议的统计信息"""
        try:
            管理器 = 优化建议管理器(self.小说名)
            统计 = 管理器.获取建议统计()
            return 输出结果规范(True, 统计)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 多小说管理 ======

    @staticmethod
    def 获取小说列表() -> Dict:
        """获取所有小说名称列表"""
        try:
            管理器 = 小说管理器()
            列表 = 管理器.获取小说列表()
            return 输出结果规范(True, {"小说列表": 列表, "总数": len(列表)})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 创建小说(
        小说名: str,
        主题名: str = "",
        风格基调: str = "爽文",
        叙事视角: str = "第三人称有限视角",
        总章数: int = 1200,
        总字数目标: int = 3500000,
        卷数: int = 10,
        覆盖配置: Optional[Dict] = None,
    ) -> Dict:
        """创建新小说"""
        try:
            管理器 = 小说管理器()
            result = 管理器.创建小说(
                小说名, 主题名, 风格基调, 叙事视角,
                总章数, 总字数目标, 卷数, 覆盖配置,
            )
            if result.get("成功") and 主题名:
                主题管理器实例 = 主题管理器(小说名=小说名)
                主题管理器实例.设置当前主题(主题名)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 删除小说(小说名: str, 确认: bool = False) -> Dict:
        """删除一本小说"""
        try:
            管理器 = 小说管理器()
            result = 管理器.删除小说(小说名, 确认)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 获取所有小说概况() -> Dict:
        """获取所有小说的概况"""
        try:
            管理器 = 小说管理器()
            概况 = 管理器.获取所有小说概况()
            return 输出结果规范(True, {"小说列表": 概况, "总数": len(概况)})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取本小说概况(self) -> Dict:
        """获取当前小说的概况"""
        try:
            result = self.小说管理器.获取小说概况(self.小说名)
            return 输出结果规范(result.get("成功", False), result.get("概况"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 获取指定小说概况(小说名: str) -> Dict:
        """获取指定小说的概况"""
        try:
            管理器 = 小说管理器()
            result = 管理器.获取小说概况(小说名)
            return 输出结果规范(result.get("成功", False), result.get("概况"))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 克隆其他小说配置(self, 源小说名: str,
                          复制设定集: bool = False) -> Dict:
        """从其他小说克隆配置到当前小说"""
        try:
            result = self.小说管理器.复制小说配置(源小说名, self.小说名, 复制设定集)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 小说级主题管理 ======

    def 获取小说主题(self) -> Dict:
        """获取当前小说绑定的主题"""
        try:
            主题信息 = self.主题管理器.获取当前主题()
            return 输出结果规范(True, 主题信息)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 设置小说主题(self, 主题名称: str, 分类: str = "") -> Dict:
        """为当前小说设置主题"""
        try:
            result = self.主题管理器.设置当前主题(主题名称, 分类)
            return 输出结果规范(result, {"主题": 主题名称, "小说": self.小说名})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取小说主题摘要(self) -> Dict:
        """获取当前小说的主题+风格摘要"""
        try:
            摘要 = self.主题管理器.获取小说主题摘要()
            return 输出结果规范(True, 摘要)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 小说级配置管理（优化配置 + 审核配置） ======

    def _获取配置管理器(self) -> 小说配置管理器:
        """获取当前小说的配置管理器"""
        return 小说配置管理器(self.小说名)

    # ----- 优化配置 -----

    def 获取优化配置(self, 刷新: bool = False) -> Dict:
        """获取当前小说的优化配置"""
        try:
            管理器 = self._获取配置管理器()
            配置 = 管理器.获取优化配置(刷新)
            警告 = 管理器.验证优化配置()
            return 输出结果规范(True, {
                "配置": 配置,
                "警告": 警告,
                "小说名": self.小说名,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 更新优化配置(self, 更新数据: Dict, 变更说明: str = "") -> Dict:
        """更新当前小说的优化配置（合并式更新）"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.更新优化配置(更新数据, 变更说明)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 设置优化配置项(self, 配置路径: str, 值: Any) -> Dict:
        """设置单个优化配置项（支持点路径）"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.设置优化配置项(配置路径, 值)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 批量设置优化选项(self, 设置项: Dict[str, Any]) -> Dict:
        """批量设置优化配置"""
        try:
            管理器 = self._获取配置管理器()
            results = 管理器.批量设置优化选项(设置项)
            return 输出结果规范(True, {
                "小说名": self.小说名,
                "总设置数": len(results),
                "成功数": sum(1 for r in results if r.get("成功")),
                "结果": results,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 重置优化配置(self) -> Dict:
        """重置优化配置为默认值"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.重置优化配置()
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 验证优化配置(self) -> Dict:
        """验证优化配置的完整性"""
        try:
            管理器 = self._获取配置管理器()
            警告 = 管理器.验证优化配置()
            return 输出结果规范(len(警告) == 0, {
                "有效": len(警告) == 0,
                "警告数": len(警告),
                "警告": 警告,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ----- 审核配置 -----

    def 获取审核配置(self, 刷新: bool = False) -> Dict:
        """获取当前小说的审核配置"""
        try:
            管理器 = self._获取配置管理器()
            配置 = 管理器.获取审核配置(刷新)
            警告 = 管理器.验证审核配置()
            return 输出结果规范(True, {
                "配置": 配置,
                "警告": 警告,
                "小说名": self.小说名,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 更新审核配置(self, 更新数据: Dict, 变更说明: str = "") -> Dict:
        """更新当前小说的审核配置（合并式更新）"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.更新审核配置(更新数据, 变更说明)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 设置审核配置项(self, 配置路径: str, 值: Any) -> Dict:
        """设置单个审核配置项（支持点路径）"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.设置审核配置项(配置路径, 值)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 批量设置审核选项(self, 设置项: Dict[str, Any]) -> Dict:
        """批量设置审核配置"""
        try:
            管理器 = self._获取配置管理器()
            results = 管理器.批量设置审核选项(设置项)
            return 输出结果规范(True, {
                "小说名": self.小说名,
                "总设置数": len(results),
                "成功数": sum(1 for r in results if r.get("成功")),
                "结果": results,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 重置审核配置(self) -> Dict:
        """重置审核配置为默认值"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.重置审核配置()
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 验证审核配置(self) -> Dict:
        """验证审核配置的完整性"""
        try:
            管理器 = self._获取配置管理器()
            警告 = 管理器.验证审核配置()
            return 输出结果规范(len(警告) == 0, {
                "有效": len(警告) == 0,
                "警告数": len(警告),
                "警告": 警告,
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ----- 敏感词库管理 -----

    def 获取敏感词库(self) -> Dict:
        """获取当前小说的敏感词库"""
        try:
            管理器 = self._获取配置管理器()
            词库 = 管理器.获取敏感词库()
            return 输出结果规范(True, {"敏感词库": 词库, "总数": len(词库)})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 添加敏感词(self, 词: str) -> Dict:
        """添加一个敏感词"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.添加敏感词(词)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 批量添加敏感词(self, 词列表: List[str]) -> Dict:
        """批量添加敏感词"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.批量添加敏感词(词列表)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 删除敏感词(self, 词: str) -> Dict:
        """删除一个敏感词"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.删除敏感词(词)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ----- 配置版本历史 -----

    def 获取优化配置版本历史(self) -> Dict:
        """获取优化配置的版本历史"""
        try:
            管理器 = self._获取配置管理器()
            版本列表 = 管理器.获取优化配置版本历史()
            return 输出结果规范(True, {
                "版本列表": 版本列表,
                "总版本数": len(版本列表),
                "配置类型": "优化配置",
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取审核配置版本历史(self) -> Dict:
        """获取审核配置的版本历史"""
        try:
            管理器 = self._获取配置管理器()
            版本列表 = 管理器.获取审核配置版本历史()
            return 输出结果规范(True, {
                "版本列表": 版本列表,
                "总版本数": len(版本列表),
                "配置类型": "审核配置",
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 对比优化配置版本(self, 版本A: int, 版本B: int) -> Dict:
        """对比两个优化配置版本的差异"""
        try:
            管理器 = self._获取配置管理器()
            差异 = 管理器.对比优化配置版本(版本A, 版本B)
            return 输出结果规范("错误" not in 差异, 差异)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 对比审核配置版本(self, 版本A: int, 版本B: int) -> Dict:
        """对比两个审核配置版本的差异"""
        try:
            管理器 = self._获取配置管理器()
            差异 = 管理器.对比审核配置版本(版本A, 版本B)
            return 输出结果规范("错误" not in 差异, 差异)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 回滚优化配置(self, 目标版本号: int) -> Dict:
        """回滚优化配置到指定版本"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.回滚优化配置(目标版本号)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 回滚审核配置(self, 目标版本号: int) -> Dict:
        """回滚审核配置到指定版本"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.回滚审核配置(目标版本号)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ----- 配置导入/导出 -----

    def 导出优化配置(self) -> Dict:
        """导出当前小说的优化配置"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.导出优化配置()
            return 输出结果规范(True, result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 导出审核配置(self) -> Dict:
        """导出当前小说的审核配置"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.导出审核配置()
            return 输出结果规范(True, result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 导入配置(self, 导入数据: Dict, 覆盖: bool = True) -> Dict:
        """导入配置到当前小说"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.导入配置(导入数据, 覆盖)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 复制配置到(self, 目标小说名: str, 配置类型: str = "全部") -> Dict:
        """将当前小说的配置复制到目标小说"""
        try:
            管理器 = self._获取配置管理器()
            result = 管理器.复制配置到(目标小说名, 配置类型)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 系列小说管理 ======

    @staticmethod
    def 获取系列列表() -> Dict:
        """获取所有系列"""
        try:
            管理器 = 小说管理器()
            return 输出结果规范(True, {"系列列表": 管理器.获取系列列表()})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 创建系列(系列名: str, 描述: str = "") -> Dict:
        """创建系列"""
        try:
            管理器 = 小说管理器()
            result = 管理器.创建系列(系列名, 描述)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 添加小说到系列(小说名: str, 系列名: str) -> Dict:
        """将小说加入系列"""
        try:
            管理器 = 小说管理器()
            result = 管理器.添加小说到系列(小说名, 系列名)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 一键生成管线 ======

    def 一键生成(self, 主题名: str = "", 风格基调: str = "爽文",
                叙事视角: str = "第三人称有限视角",
                创作说明: str = "", 总章数: int = 20,
                作者设定: str = "", 自动提交审核: bool = True) -> Dict:
        """一键生成全流程：创建→设定→细纲→章节→优化→审核"""
        try:
            管线 = 一键生成管线(self.小说名)
            result = 管线.执行全流程(
                主题名=主题名, 风格基调=风格基调,
                叙事视角=叙事视角, 创作说明=创作说明,
                总章数=总章数, 作者设定=作者设定,
                自动提交审核=自动提交审核,
            )
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== AI辅助（提示词优化） ======

    def AI辅助优化文本(self, 作者输入: str, 上下文: str = "") -> Dict:
        """AI自动优化作者输入的文本"""
        try:
            优化器 = 提示词优化器(self.小说名)
            result = 优化器.自动优化输入(作者输入, 上下文)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def AI生成创作灵感(self, 关键词: str, 主题: str = "",
                      风格: str = "爽文") -> Dict:
        """AI基于关键词生成创作灵感"""
        try:
            优化器 = 提示词优化器(self.小说名)
            result = 优化器.扩展创作灵感(关键词, 主题, 风格)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def AI对话辅助(self, 问题: str, 上下文: str = "") -> Dict:
        """AI创作顾问对话"""
        try:
            顾问 = 创作顾问()
            回答 = 顾问.咨询(问题, 上下文)
            return 输出结果规范(True, {"回答": 回答})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def AI生成人物设定(self, 角色名: str, 角色定位: str,
                       世界观: str = "") -> Dict:
        """AI生成人物设定"""
        try:
            优化器 = 提示词优化器(self.小说名)
            result = 优化器.生成人物设定(角色名, 角色定位, 世界观)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def AI扩展细纲(self, 核心事件: str, 字数目标: int = 500) -> Dict:
        """AI将核心事件扩展为章节细纲"""
        try:
            优化器 = 提示词优化器(self.小说名)
            result = 优化器.生成细纲扩展(核心事件, 字数目标)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def AI增强设定(self, 设定文本: str) -> Dict:
        """AI增强世界观设定"""
        try:
            优化器 = 提示词优化器(self.小说名)
            result = 优化器.批量增强设定(设定文本)
            return 输出结果规范(result.get("成功", False), result)
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 人物管理 ======

    def 获取人物列表(self) -> Dict:
        """获取小说中所有人物名称列表"""
        try:
            self.lorebook.加载全部(验证=False)
            人物列表 = self.lorebook.获取所有角色()
            return 输出结果规范(True, {"人物列表": 人物列表, "数量": len(人物列表)})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取人物详情(self, 角色名: str) -> Dict:
        """获取指定人物的完整信息"""
        try:
            self.lorebook.加载全部(验证=False)
            信息 = self.lorebook.获取角色信息(角色名)
            if 信息:
                return 输出结果规范(True, {"角色名": 角色名, "信息": 信息})
            return 输出结果规范(False, 错误信息=f"人物 '{角色名}' 不存在")
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 更新人物信息(self, 角色名: str, 新信息: dict) -> Dict:
        """更新人物信息（深度合并），自动保存至人物库.json"""
        try:
            self.lorebook.加载全部(验证=False)
            if self.lorebook.更新角色信息(角色名, 新信息):
                self.lorebook.保存全部()
                return 输出结果规范(True, {
                    "角色名": 角色名,
                    "已更新字段": list(新信息.keys()),
                })
            return 输出结果规范(False, 错误信息=f"人物 '{角色名}' 不存在")
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 重命名人物(self, 旧名: str, 新名: str) -> Dict:
        """重命名人物，自动更新所有关系引用，保存至人物库.json"""
        try:
            self.lorebook.加载全部(验证=False)
            if self.lorebook.重命名角色(旧名, 新名):
                self.lorebook.保存全部()
                return 输出结果规范(True, {"旧名": 旧名, "新名": 新名})
            return 输出结果规范(False, 错误信息=f"无法重命名 '{旧名}'(不存在或 '{新名}' 已存在)")
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 删除人物(self, 角色名: str, 确认: bool = False) -> Dict:
        """删除人物，自动清理关系引用，保存至人物库.json"""
        try:
            self.lorebook.加载全部(验证=False)
            if self.lorebook.删除角色(角色名):
                self.lorebook.保存全部()
                return 输出结果规范(True, {"已删除": 角色名})
            return 输出结果规范(False, 错误信息=f"人物 '{角色名}' 不存在")
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 模型管理 ======

    @staticmethod
    def 获取模型列表() -> Dict:
        """获取所有可用模型"""
        try:
            mm = 模型管理器()
            return 输出结果规范(True, {
                "当前模型": mm.当前模型,
                "当前模型信息": mm.当前模型信息,
                "所有模型": mm.获取所有可用模型(),
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 切换模型(模型ID: str) -> Dict:
        """切换到指定模型"""
        try:
            mm = 模型管理器()
            成功 = mm.切换模型(模型ID)
            return 输出结果规范(成功, {"模型ID": 模型ID, "成功": 成功})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 设置API密钥(密钥: str, 模型ID: str = "") -> Dict:
        """设置API密钥"""
        try:
            mm = 模型管理器()
            mid = 模型ID or mm.当前模型
            mm.设置API密钥(mid, 密钥)
            return 输出结果规范(True, {"模型ID": mid, "已设置": True})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    @staticmethod
    def 添加自定义模型(显示名称: str, 模型ID: str, API地址: str, 描述: str = "") -> Dict:
        """添加自定义模型"""
        try:
            mm = 模型管理器()
            成功 = mm.添加自定义模型(显示名称, 模型ID, API地址, 描述)
            return 输出结果规范(成功, {"模型ID": 模型ID, "成功": 成功})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 进度跟踪 ======

    def 获取章节进度(self, 章号: int) -> Dict:
        """获取指定章节的创作进度"""
        try:
            pt = 进度跟踪器(self.小说名)
            return 输出结果规范(True, pt.获取章节进度(章号))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取卷进度(self, 卷号: int = None) -> Dict:
        """获取指定卷的创作进度"""
        try:
            pt = 进度跟踪器(self.小说名)
            return 输出结果规范(True, pt.获取卷进度(卷号))
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取全书进度(self) -> Dict:
        """获取整部小说的创作进度"""
        try:
            pt = 进度跟踪器(self.小说名)
            return 输出结果规范(True, pt.获取全书进度())
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    # ====== 文件管理 ======

    def 打开章节文件(self, 章号: int, 版本: str = "原始") -> Dict:
        """用编辑器打开指定章节文件"""
        try:
            fm = 文件管理器(self.小说名)
            文件 = fm.获取章节文件路径(章号, 版本)
            if not 文件:
                return 输出结果规范(False, 错误信息=f"第{章号}章文件不存在")
            成功 = fm.打开文件(文件)
            return 输出结果规范(成功, {"文件路径": str(文件), "章号": 章号})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 获取章节文件列表(self) -> Dict:
        """获取所有章节文件列表"""
        try:
            fm = 文件管理器(self.小说名)
            列表 = fm.获取章节文件列表()
            return 输出结果规范(True, {"文件列表": 列表, "总数": len(列表)})
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

    def 健康检查(self) -> Dict:
        """管道健康检查"""
        try:
            配置状态 = bool(self.config.load_小说配置())
            设定集状态 = self.lorebook.加载全部()
            return 输出结果规范(True, {
                "状态": "健康",
                "配置": "正常" if 配置状态 else "未加载",
                "设定集": "正常" if 设定集状态 else "未加载",
                "小说名": self.小说名,
                "时间": datetime.now().isoformat(),
            })
        except Exception as e:
            return 输出结果规范(False, 错误信息=str(e))

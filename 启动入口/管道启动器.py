"""
管道启动器 — 文心创世管道的统一启动入口

提供统一的命令行接口，整合所有模块。
"""

import sys
import os
import json
from pathlib import Path

# 添加项目根到路径（用于直接运行）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 兼容作为子模块导入和直接运行两种模式
try:
    from ..标准接口.API接口 import PipelineAPI
    from ..标准接口.输入输出规范 import 获取API规范文档 as get_API规范文档
except ImportError:
    from 标准接口.API接口 import PipelineAPI
    from 标准接口.输入输出规范 import 获取API规范文档 as get_API规范文档


def 打印标题(title: str):
    print()
    print("=" * 60)
    print(f"  文心创世 · {title}")
    print("=" * 60)


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="文心创世·小说生成管道 — 统一启动入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # ├── 小说管理
  # python 启动入口/管道启动器.py --小说列表
  # python 启动入口/管道启动器.py --创建小说 天渊 --主题 "废柴逆袭" --风格 "爽文"
  # python 启动入口/管道启动器.py --小说 天渊 --小说概况
  # python 启动入口/管道启动器.py --所有小说概况
  # python 启动入口/管道启动器.py --小说 天渊 --设置主题 "废柴逆袭" --主题分类 玄幻奇幻
  # python 启动入口/管道启动器.py --小说 天渊 --当前主题
  # python 启动入口/管道启动器.py --小说 天渊 --克隆配置 源小说名

  # ├── 生成章节
  # python 启动入口/管道启动器.py --小说 天渊 --生成章节 11

  # ├── 审核相关
  # python 启动入口/管道启动器.py --小说 天渊 --提交审核 11
  # python 启动入口/管道启动器.py --小说 天渊 --执行审核 --审核ID <ID> --操作 通过
  # python 启动入口/管道启动器.py --小说 天渊 --审核状态 11

  # ├── 主题推荐
  # python 启动入口/管道启动器.py --主题推荐 --随机

  # └── 其他
  # python 启动入口/管道启动器.py --健康检查
        """
    )

    parser.add_argument("--小说", help="小说名称")

    # ====== 小说管理 ======
    parser.add_argument("--小说列表", action="store_true", help="列出所有小说")
    parser.add_argument("--创建小说", help="创建新小说（指定小说名）")
    parser.add_argument("--删除小说", help="删除小说（需配合 --确认删除）")
    parser.add_argument("--确认删除", action="store_true", help="确认删除操作")
    parser.add_argument("--小说概况", action="store_true", help="获取当前小说概况")
    parser.add_argument("--所有小说概况", action="store_true", help="获取所有小说概况")
    parser.add_argument("--查看小说", help="查看指定小说的概况")
    parser.add_argument("--克隆配置", help="从其他小说克隆配置到当前小说")
    parser.add_argument("--克隆设定集", action="store_true", help="克隆配置时同时复制设定集")
    parser.add_argument("--风格", default="爽文", help="创建小说时的风格基调")
    parser.add_argument("--视角", default="第三人称有限视角", help="创建小说时的叙事视角")
    parser.add_argument("--总章数", type=int, default=1200, help="创建小说时的总章数")
    parser.add_argument("--总字数", type=int, default=3500000, help="创建小说时的总字数目标")

    # ====== 小说级主题管理 ======
    parser.add_argument("--当前主题", action="store_true", help="获取当前小说绑定的主题")
    parser.add_argument("--设置主题", help="为当前小说设置主题名称")
    parser.add_argument("--主题分类", help="主题分类（设置主题时可选）")

    # ====== 小说级配置管理 ======
    parser.add_argument("--获取优化配置", action="store_true", help="获取当前小说的优化配置")
    parser.add_argument("--更新优化配置", type=str, help="更新优化配置（JSON字符串）")
    parser.add_argument("--设置优化项", nargs=2, metavar=("路径", "值"), help="设置单个优化配置项：如 单章优化.启用 True")
    parser.add_argument("--批量优化设置", type=str, help="批量设置优化选项（JSON字典字符串）")
    parser.add_argument("--重置优化配置", action="store_true", help="重置优化配置为默认值")
    parser.add_argument("--验证优化配置", action="store_true", help="验证优化配置完整性")

    parser.add_argument("--获取审核配置", action="store_true", help="获取当前小说的审核配置")
    parser.add_argument("--更新审核配置", type=str, help="更新审核配置（JSON字符串）")
    parser.add_argument("--设置审核项", nargs=2, metavar=("路径", "值"), help="设置单个审核配置项")
    parser.add_argument("--批量审核设置", type=str, help="批量设置审核选项（JSON字典字符串）")
    parser.add_argument("--重置审核配置", action="store_true", help="重置审核配置为默认值")
    parser.add_argument("--验证审核配置", action="store_true", help="验证审核配置完整性")

    # 敏感词管理
    parser.add_argument("--获取敏感词库", action="store_true", help="获取敏感词库")
    parser.add_argument("--添加敏感词", help="添加一个敏感词")
    parser.add_argument("--批量添加敏感词", type=str, help="批量添加敏感词（JSON列表字符串）")
    parser.add_argument("--删除敏感词", help="删除一个敏感词")

    # 配置版本历史
    parser.add_argument("--优化配置版本历史", action="store_true", help="获取优化配置版本历史")
    parser.add_argument("--审核配置版本历史", action="store_true", help="获取审核配置版本历史")
    parser.add_argument("--对比配置版本", nargs=3, metavar=("类型", "版本A", "版本B"),
                        help="对比配置版本差异：优化配置 1 2 或 审核配置 1 2")
    parser.add_argument("--回滚优化配置", type=int, metavar="版本号", help="回滚优化配置到指定版本")
    parser.add_argument("--回滚审核配置", type=int, metavar="版本号", help="回滚审核配置到指定版本")

    # 配置导入导出
    parser.add_argument("--导出优化配置", action="store_true", help="导出优化配置")
    parser.add_argument("--导出审核配置", action="store_true", help="导出审核配置")

    # 生成相关
    parser.add_argument("--生成章节", type=int, help="生成单章")
    parser.add_argument("--批量生成", nargs=2, type=int, metavar=("起始", "结束"), help="批量生成章节")

    # 审核相关
    parser.add_argument("--提交审核", type=int, help="提交审核")
    parser.add_argument("--审核状态", type=int, help="检查审核状态")
    parser.add_argument("--审核ID", help="审核任务ID")
    parser.add_argument("--操作", choices=["通过", "驳回", "部分采纳"], help="审核操作")
    parser.add_argument("--审核意见", help="审核意见")
    parser.add_argument("--执行审核", action="store_true", help="执行审核操作")

    # 发布相关
    parser.add_argument("--输出发布", type=int, help="输出可发布版本")
    parser.add_argument("--批量发布", nargs=2, type=int, metavar=("起始", "结束"), help="批量输出可发布版本")

    # 主题推荐（全局）
    parser.add_argument("--主题推荐", action="store_true", help="获取全局主题推荐")
    parser.add_argument("--随机", action="store_true", help="随机主题")

    # 设定集相关
    parser.add_argument("--设定集", help="获取设定集（指定名称）")
    parser.add_argument("--设定集摘要", action="store_true", help="获取设定集摘要")
    parser.add_argument("--关系图谱", action="store_true", help="获取角色关系图谱")
    parser.add_argument("--情节建议", type=int, help="获取情节发展建议")

    # 世界观相关
    parser.add_argument("--世界观扩展", choices=["单部", "三部曲", "五部曲"], help="执行世界观扩展")

    # 统计相关
    parser.add_argument("--生产统计", action="store_true", help="获取生产统计")
    parser.add_argument("--审核统计", action="store_true", help="获取审核统计")

    # 版本相关
    parser.add_argument("--版本历史", type=int, help="获取版本历史")

    # 其他
    parser.add_argument("--健康检查", action="store_true", help="管道健康检查")
    parser.add_argument("--API规范", action="store_true", help="查看API规范文档")

    args = parser.parse_args()

    if args.API规范:
        print(get_API规范文档())
        return

    # ====== 小说管理命令（不需 --小说 参数） ======

    if args.小说列表:
        打印标题("小说列表")
        result = PipelineAPI.获取小说列表()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.创建小说:
        打印标题(f"创建小说: {args.创建小说}")
        result = PipelineAPI.创建小说(
            小说名=args.创建小说,
            主题名=args.设置主题 or "",
            风格基调=args.风格,
            叙事视角=args.视角,
            总章数=args.总章数,
            总字数目标=args.总字数,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.删除小说:
        打印标题(f"删除小说: {args.删除小说}")
        result = PipelineAPI.删除小说(args.删除小说, args.确认删除)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.所有小说概况:
        打印标题("所有小说概况")
        result = PipelineAPI.获取所有小说概况()
        for 小说 in result.get("数据", {}).get("小说列表", []):
            print(f"\n  📖 {小说.get('小说名','?')}")
            print(f"     主题: {小说.get('主题','') or '未设置'}")
            print(f"     风格: {小说.get('风格基调','')} | 视角: {小说.get('叙事视角','')}")
            print(f"     状态: {小说.get('状态','')} | 章节: {小说.get('已生成章节',0)}/{小说.get('总章数',0)}")
        if not result.get("数据", {}).get("小说列表"):
            print("  （暂无小说）")
        return

    if args.查看小说:
        打印标题(f"小说概况: {args.查看小说}")
        result = PipelineAPI.获取指定小说概况(args.查看小说)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # ====== 主题推荐（可以不指定小说） ======

    if args.主题推荐:
        if not args.小说:
            api = PipelineAPI("临时")
        else:
            api = PipelineAPI(args.小说)
        result = api.推荐主题(args.主题分类, args.随机)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.健康检查:
        小说名 = args.小说 or ""
        api = PipelineAPI(小说名)
        result = api.健康检查()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # ====== 以下命令需要 --小说 参数 ======

    if not args.小说:
        parser.print_help()
        return

    api = PipelineAPI(args.小说)

    # 小说级主题管理
    if args.当前主题:
        打印标题(f"当前主题: {args.小说}")
        result = api.获取小说主题()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.设置主题 and not args.创建小说:
        打印标题(f"设置主题: {args.小说} -> {args.设置主题}")
        result = api.设置小说主题(args.设置主题, args.主题分类 or "")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 小说概况
    if args.小说概况:
        打印标题(f"小说概况: {args.小说}")
        result = api.获取本小说概况()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # ====== 配置管理 ======

    if args.获取优化配置:
        打印标题(f"优化配置: {args.小说}")
        result = api.获取优化配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.更新优化配置:
        打印标题(f"更新优化配置: {args.小说}")
        try:
            数据 = json.loads(args.更新优化配置)
            result = api.更新优化配置(数据)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return

    if args.设置优化项:
        路径, 值 = args.设置优化项
        打印标题(f"设置优化项: {路径} = {值}")
        try:
            解析值 = json.loads(值) if 值.lower() in ("true","false","null") or 值.isdigit() or (值.startswith("[") or 值.startswith("{")) else 值
        except (json.JSONDecodeError, ValueError):
            解析值 = 值
        result = api.设置优化配置项(路径, 解析值)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.批量优化设置:
        打印标题(f"批量优化设置: {args.小说}")
        try:
            设置项 = json.loads(args.批量优化设置)
            result = api.批量设置优化选项(设置项)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return

    if args.重置优化配置:
        打印标题(f"重置优化配置: {args.小说}")
        result = api.重置优化配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.验证优化配置:
        打印标题(f"验证优化配置: {args.小说}")
        result = api.验证优化配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.获取审核配置:
        打印标题(f"审核配置: {args.小说}")
        result = api.获取审核配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.更新审核配置:
        打印标题(f"更新审核配置: {args.小说}")
        try:
            数据 = json.loads(args.更新审核配置)
            result = api.更新审核配置(数据)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return

    if args.设置审核项:
        路径, 值 = args.设置审核项
        打印标题(f"设置审核项: {路径} = {值}")
        try:
            解析值 = json.loads(值) if 值.lower() in ("true","false","null") or 值.isdigit() or (值.startswith("[") or 值.startswith("{")) else 值
        except (json.JSONDecodeError, ValueError):
            解析值 = 值
        result = api.设置审核配置项(路径, 解析值)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.批量审核设置:
        打印标题(f"批量审核设置: {args.小说}")
        try:
            设置项 = json.loads(args.批量审核设置)
            result = api.批量设置审核选项(设置项)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return

    if args.重置审核配置:
        打印标题(f"重置审核配置: {args.小说}")
        result = api.重置审核配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.验证审核配置:
        打印标题(f"验证审核配置: {args.小说}")
        result = api.验证审核配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 敏感词
    if args.获取敏感词库:
        打印标题(f"敏感词库: {args.小说}")
        result = api.获取敏感词库()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.添加敏感词:
        打印标题(f"添加敏感词: {args.添加敏感词}")
        result = api.添加敏感词(args.添加敏感词)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.批量添加敏感词:
        打印标题(f"批量添加敏感词: {args.小说}")
        try:
            词列表 = json.loads(args.批量添加敏感词)
            result = api.批量添加敏感词(词列表)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return

    if args.删除敏感词:
        打印标题(f"删除敏感词: {args.删除敏感词}")
        result = api.删除敏感词(args.删除敏感词)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 配置版本历史
    if args.优化配置版本历史:
        打印标题(f"优化配置版本历史: {args.小说}")
        result = api.获取优化配置版本历史()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.审核配置版本历史:
        打印标题(f"审核配置版本历史: {args.小说}")
        result = api.获取审核配置版本历史()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.对比配置版本:
        类型, 版本A, 版本B = args.对比配置版本
        打印标题(f"对比配置版本: {类型} v{版本A} vs v{版本B}")
        try:
            if 类型 == "优化配置":
                result = api.对比优化配置版本(int(版本A), int(版本B))
            else:
                result = api.对比审核配置版本(int(版本A), int(版本B))
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except ValueError:
            print("版本号必须是整数")
        return

    if args.回滚优化配置 is not None:
        打印标题(f"回滚优化配置到 v{args.回滚优化配置}")
        result = api.回滚优化配置(args.回滚优化配置)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.回滚审核配置 is not None:
        打印标题(f"回滚审核配置到 v{args.回滚审核配置}")
        result = api.回滚审核配置(args.回滚审核配置)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.导出优化配置:
        打印标题(f"导出优化配置: {args.小说}")
        result = api.导出优化配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.导出审核配置:
        打印标题(f"导出审核配置: {args.小说}")
        result = api.导出审核配置()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 克隆配置
    if args.克隆配置:
        打印标题(f"克隆配置: {args.克隆配置} -> {args.小说}")
        result = api.克隆其他小说配置(args.克隆配置, args.克隆设定集)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # ====== 原有功能 ======

    if args.生成章节:
        打印标题(f"生成第{args.生成章节}章")
        result = api.生成章节(args.生成章节)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    elif args.批量生成:
        打印标题(f"批量生成 第{args.批量生成[0]}章~第{args.批量生成[1]}章")
        result = api.生成批量章节(args.批量生成[0], args.批量生成[1])
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    elif args.提交审核:
        打印标题(f"提交第{args.提交审核}章审核")
        result = api.提交审核(args.提交审核)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.审核状态:
        打印标题(f"检查第{args.审核状态}章审核状态")
        result = api.检查审核状态(args.审核状态)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.执行审核:
        if not args.审核ID or not args.操作:
            print("错误: 执行审核需要 --审核ID 和 --操作 参数")
            return
        打印标题(f"执行审核: {args.审核ID} -> {args.操作}")
        result = api.执行审核(args.审核ID, args.操作, args.审核意见 or "")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.输出发布:
        打印标题(f"输出第{args.输出发布}章可发布版本")
        result = api.输出可发布版本(args.输出发布)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    elif args.设定集:
        打印标题(f"获取设定集: {args.设定集}")
        result = api.获取设定集(args.设定集)
        data_str = json.dumps(result, ensure_ascii=False, indent=2)
        print(data_str[:2000])

    elif args.设定集摘要:
        打印标题("获取设定集摘要")
        result = api.获取设定集(摘要模式=True)
        print(result.get("数据", "无数据")[:1000])

    elif args.关系图谱:
        打印标题("角色关系图谱")
        result = api.获取角色关系图谱()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.情节建议:
        打印标题(f"第{args.情节建议}章情节发展建议")
        result = api.获取情节建议(args.情节建议)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.世界观扩展:
        打印标题(f"世界观扩展: {args.世界观扩展}")
        result = api.执行世界观扩展(args.世界观扩展)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    elif args.生产统计:
        打印标题("生产统计")
        result = api.获取生产统计()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.审核统计:
        打印标题("审核统计")
        result = api.获取审核统计()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.版本历史:
        打印标题(f"第{args.版本历史}章版本历史")
        result = api.获取版本历史(args.版本历史)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

"""
文心创世 · 作者工具箱 v4.0 — 智能创作向导系统

导航说明:
  q    — 退出应用程序
  0    — 返回上一级菜单
  1-9  — 选择功能
  Enter— 确认输入

所有输入使用原生 input()，支持中文和退格。
"""

import os
import sys
import json
from pathlib import Path

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT.parent))
import 文心创世管道

from 文心创世管道.标准接口.API接口 import PipelineAPI
from 文心创世管道.核心引擎.小说管理器 import 小说管理器
from 文心创世管道.配置管理.小说配置管理器 import 小说配置管理器
from 文心创世管道.扩展系统.主题库系统 import 主题管理器
from 文心创世管道.扩展系统.模型配置 import 模型管理器
from 文心创世管道.扩展系统.进度跟踪 import 进度跟踪器
from 文心创世管道.扩展系统.文件管理 import 文件管理器

# ====== 全局状态 ======
当前小说 = ""
管理器 = 小说管理器()
全局主题库 = 主题管理器()
全局模型管理器 = 模型管理器()
运行中 = True
当前层级 = 0  # 0=主菜单, 1+=子菜单


# ====== 工具函数 ======

def 清屏():
    os.system("cls" if os.name == "nt" else "clear")

def 显示标题(文本):
    print()
    print("=" * 58)
    print(f"  {文本}")
    print("=" * 58)

def 等待按键():
    """等待用户按 Enter 继续"""
    try:
        input()
    except EOFError:
        pass

def 显示导航栏():
    """在底部永久显示导航提示"""
    print(f"\n{'='*58}")
    print("  [Enter]确认输入  [0]返回上级  [1-9]选择功能  [q]退出")
    print(f"{'='*58}")

def 等待确认(提示: str) -> bool:
    """y/n 确认"""
    try:
        r = input(f"  {提示} (y/n): ").strip().lower()
        return r in ("y", "是", "yes")
    except EOFError:
        return False

def 读输入(提示: str = "", 文本格式: bool = False) -> str:
    """读取一行输入。

    参数:
        提示: 简短提示（如"小说名"）
        文本格式: True=绘制输入框，适合长文本输入；False=单行简洁输入
    """
    try:
        if 文本格式:
            print()
            print("  ┌" + "─" * 56 + "┐")
            print(f"  │ {提示:<54} │")
            print(f"  │ {'（输入完成后按 Enter 继续）':<44} │")
            print("  └" + "─" * 56 + "┘")
            return input().strip()
        else:
            print(f"\n  {提示}")
            return input("  ❯ ").strip()
    except EOFError:
        return "q"

def 读数字(提示: str = "", 默认: int = None) -> int:
    """读取数字输入，空输入返回-2，非数字返回-2"""
    r = 读输入(提示)
    if not r and 默认 is not None:
        return 默认
    if not r:
        return -2
    try:
        return int(r)
    except ValueError:
        return -2

def 读输入_可返回(提示: str = "") -> str:
    """读取文本输入，输入 0 返回上级、q 退出程序。
    返回 None 表示触发了导航命令，调用者应 return。
    """
    global 运行中
    r = 读输入(提示)
    if r == "0":
        print("\n  ↪ 返回上级...")
        return None
    if r.lower() == "q":
        print("\n  👋 退出程序...")
        运行中 = False
        return None
    return r

def 选择小说() -> bool:
    global 当前小说
    小说列表 = 管理器.获取小说列表()
    if not 小说列表:
        print("\n  📭 还没有小说")
        print("\n  按 Enter 返回...")
        等待按键()
        return False
    print(f"\n  当前: {当前小说 or '（未选择）'}")
    for i, 名 in enumerate(小说列表, 1):
        概况 = 管理器.获取小说概况(名)
        主题 = 概况.get("概况", {}).get("主题", "") or "未设置"
        print(f"  {i}. {名}  [{主题}]")
    print(f"  0. 返回")
    显示导航栏()
    n = 读数字("  请选择: ")
    if 1 <= n <= len(小说列表):
        当前小说 = 小说列表[n - 1]
        return True
    return False

def 获取当前API() -> PipelineAPI:
    return PipelineAPI(当前小说)

def 获取当前配置管理器() -> 小说配置管理器:
    return 小说配置管理器(当前小说)

def 显示进度_章节(章号: int):
    """显示单个章节的进度条"""
    if not 当前小说:
        return
    try:
        p = 进度跟踪器(当前小说).获取章节进度(章号)
        w = 25
        f = int(p["进度百分比"] / 100 * w)
        ico = "✅" if p["字数达标"] else "📝"
        print(f"  {ico} 第{章号:03d}章: [{'█'*f}{'░'*(w-f)}] {p['实际字数']}/{p['目标字数']}字 ({p['进度百分比']:.0f}%) {p['状态']}")
    except Exception:
        pass

def 显示进度_全书():
    """显示全书进度概览"""
    if not 当前小说:
        return
    try:
        p = 进度跟踪器(当前小说).获取全书进度()
        w = 30
        f = int(p["完成百分比"] / 100 * w)
        print(f"\n  📊 全书进度: [{'█'*f}{'░'*(w-f)}] {p['完成百分比']:.0f}%")
        print(f"     字数: {p['总实际字数']:,}/{p['总目标字数']:,} | 章节: {p['已生成章数']}/{p['总章数']} | 卷: {p['总卷数']}")
        print(f"     已优化: {p['已优化章数']} | 已审核: {p['已审核章数']} | 状态: {p['状态']}")
    except Exception:
        pass


# ====== 主菜单 ======

def 显示主菜单():
    清屏()
    print(f"""
{'='*58}
  文心创世 · 作者工具箱 v4.0
{'='*58}
  当前: {当前小说 or '（未选择）'}
  模型: {全局模型管理器.当前模型信息.get("显示名称", "未配置")}
  密钥: {"已设置 ✅" if 全局模型管理器.当前API密钥 else "未设置 ⚠️"}
{'='*58}

  🚀  1. 开始创作      — 主题→世界观→角色→生成（全流程向导）
  🌍  2. 世界观总控    — 设定/人物关系/情节/角色管理
  📚  3. 小说管理      — 创建/切换/详情/系列
  ✅  4. 审核与发布    — 提交/通过/驳回/输出
  ⚙️  5. 设置面板      — 模型/优化/审核/参数
  📂  6. 文件管理      — 打开章节/文件导航
  💡  0. 快速入门      — 新手引导
  🔚  q. 退出程序
""")
    if 当前小说:
        try:
            显示进度_全书()
        except Exception:
            pass
    显示导航栏()

def 菜单_快速入门():
    清屏()
    显示标题("快速入门")
    print("""
  👋 欢迎使用文心创世！

  📌 第一步：设置API密钥
     菜单 → 5.设置面板 → 1.模型管理 → 2.设置密钥

  📌 第二步：创建小说
     菜单 → 3.小说管理 → 2.创建新小说

  📌 第三步：完整创作流程
     菜单 → 1.开始创作 → 跟随向导完成全流程

  📌 流程包含：
     主题选择 → 世界观设定 → 角色生成 → 细纲生成
     → 书籍命名 → 章节生成 → 优化 → 审核发布

  💡 导航: q退出 | 0返回 | 数字选择功能

  按 Enter 返回...
""")
    等待按键()


# ====== 世界观总控台 ======

def 菜单_世界观总控台():
    global 当前层级
    当前层级 = 1
    while 运行中:
        清屏()
        显示标题("世界观总控台")
        if not 当前小说:
            print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
            print("  按 Enter 返回...")
            等待按键()
            return
        print(f"\n  当前: {当前小说}")
        显示进度_全书()
        print("""
  1. 📖 查看设定集
  2. 🔗 角色关系图谱
  3. 💡 情节发展建议
  4. 🌌 世界观扩展
  5. 👥 角色管理
""")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            r = 获取当前API().获取设定集(摘要模式=True)
            if r.get("成功"): print(f"\n{str(r.get('数据',''))[:1500]}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 2: 子_关系图谱()
        elif n == 3: 子_情节()
        elif n == 4: 子_世界观扩展()
        elif n == 5: 菜单_角色管理()


# ====== 角色管理子菜单 ======

def _显示角色摘要(信息: dict, 角色名: str = ""):
    """格式化显示单个角色信息"""
    if not isinstance(信息, dict):
        print(f"  {信息}")
        return
    显示名 = 角色名 or "未知"
    if isinstance(信息.get("基本信息"), dict):
        bi = 信息["基本信息"]
        显示名 = bi.get("姓名", 显示名)
        print(f"  🎭 {显示名}")
        print(f"    性别: {bi.get('性别','?')} | 年龄: {bi.get('年龄','?')} | 身份: {bi.get('身份','?')} | 阵营: {bi.get('阵营','?')}")
    else:
        print(f"  🎭 {显示名}")
    if isinstance(信息.get("性格特征"), dict):
        c = 信息["性格特征"]
        print(f"    性格: {c.get('核心性格','')} | MBTI: {c.get('MBTI','') or '?'}")
        优点 = c.get("优点", [])
        缺点 = c.get("缺点", [])
        if 优点: print(f"    优点: {', '.join(优点[:3])}")
        if 缺点: print(f"    缺点: {', '.join(缺点[:3])}")
    if 信息.get("外貌特征"):
        print(f"    外貌: {str(信息['外貌特征'])[:60]}")
    if 信息.get("背景故事"):
        print(f"    背景: {str(信息['背景故事'])[:100]}")
    if 信息.get("具体身份"):
        print(f"    具体身份: {信息['具体身份']}")
    if 信息.get("阵营归属"):
        print(f"    阵营归属: {信息['阵营归属']}")

def 菜单_角色管理():
    """角色信息管理子菜单"""
    global 当前层级
    当前层级 = 2
    while 运行中:
        清屏();显示标题("角色管理")
        if not 当前小说:
            print("\n  ❌ 请先选择小说")
            print("  按 Enter 返回...")
            等待按键()
            return
        print(f"\n  当前: {当前小说}")
        api = 获取当前API()
        r = api.获取人物列表()
        if r.get("成功"):
            列表 = r["数据"]["人物列表"]
            print(f"\n  📋 共 {r['数据']['数量']} 个角色:")
            for i, 名 in enumerate(列表, 1):
                print(f"    {i}. {名}")
        else:
            列表 = []
            print(f"\n  ⚠️ 无法加载人物列表")
        显示进度_全书()
        print("\n  1. 查看角色详情  2. 修改角色信息  3. 删除角色")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            子_角色详情(api, 列表)
        elif n == 2:
            子_修改角色(api, 列表)
        elif n == 3:
            子_删除角色(api, 列表)

def 子_角色详情(api, 列表):
    if not 列表:
        print("\n  📭 暂无角色")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    for i, 名 in enumerate(列表, 1):
        print(f"  {i}. {名}")
    选 = 读数字("  选择角色: ")
    if 1 <= 选 <= len(列表):
        名 = 列表[选 - 1]
        r = api.获取人物详情(名)
        if r.get("成功"):
            print()
            _显示角色摘要(r["数据"]["信息"], 名)
        else:
            print(f"\n  ❌ {r.get('数据',{}).get('错误','加载失败')}")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_修改角色(api, 列表):
    if not 列表:
        print("\n  📭 暂无角色")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    for i, 名 in enumerate(列表, 1):
        print(f"  {i}. {名}")
    选 = 读数字("  选择角色: ")
    if not (1 <= 选 <= len(列表)):
        return
    名 = 列表[选 - 1]
    r = api.获取人物详情(名)
    if not r.get("成功"):
        print(f"\n  ❌ {r.get('数据',{}).get('错误','加载失败')}")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    信息 = r["数据"]["信息"]
    bi = 信息.get("基本信息", {}) if isinstance(信息, dict) else {}
    性格 = 信息.get("性格特征", {}) if isinstance(信息, dict) else {}
    print(f"\n  📝 编辑角色: {名}")
    print("     （Enter 跳过不修改，输入 0 取消）")
    print(f"\n  ── 基本信息 ──")
    新名 = 读输入_可返回(f"  姓名 [{bi.get('姓名',名)}]: ")
    if 新名 is None: return
    新性别 = 读输入_可返回(f"  性别 [{bi.get('性别','')}]: ")
    if 新性别 is None: return
    新年龄 = 读输入_可返回(f"  年龄 [{bi.get('年龄','')}]: ")
    if 新年龄 is None: return
    新身份 = 读输入_可返回(f"  身份 [{bi.get('身份','')}]: ")
    if 新身份 is None: return
    新阵营 = 读输入_可返回(f"  阵营 [{bi.get('阵营','')}]: ")
    if 新阵营 is None: return
    print(f"\n  ── 性格特征 ──")
    新性格 = 读输入_可返回(f"  核心性格 [{性格.get('核心性格','')}]: ")
    if 新性格 is None: return
    新MBTI = 读输入_可返回(f"  MBTI [{性格.get('MBTI','')}]: ")
    if 新MBTI is None: return
    print(f"\n  ── 其他 ──")
    新外貌 = 读输入_可返回(f"  外貌特征 [{str(信息.get('外貌特征',''))[:40]}]: ")
    if 新外貌 is None: return
    新背景 = 读输入_可返回(f"  背景故事 [{str(信息.get('背景故事',''))[:40]}]: ")
    if 新背景 is None: return
    更新数据 = {}
    if 新名 and 新名 != bi.get("姓名", 名): 更新数据["姓名"] = 新名
    if 新性别: 更新数据.setdefault("基本信息", {})["性别"] = 新性别
    if 新年龄: 更新数据.setdefault("基本信息", {})["年龄"] = 新年龄
    if 新身份: 更新数据.setdefault("基本信息", {})["身份"] = 新身份
    if 新阵营: 更新数据.setdefault("基本信息", {})["阵营"] = 新阵营
    if 新性格: 更新数据.setdefault("性格特征", {})["核心性格"] = 新性格
    if 新MBTI: 更新数据.setdefault("性格特征", {})["MBTI"] = 新MBTI
    if 新外貌: 更新数据["外貌特征"] = 新外貌
    if 新背景: 更新数据["背景故事"] = 新背景
    if 更新数据:
        if "姓名" in 更新数据:
            新名称 = 更新数据["姓名"]
            if api.重命名人物(名, 新名称).get("成功"):
                print(f"\n  ✅ 已重命名: {名} → {新名称}")
                名 = 新名称
                del 更新数据["姓名"]
            else:
                print(f"\n  ❌ 重命名失败（新名可能已存在）")
                更新数据.pop("姓名", None)
        if 更新数据 and api.更新人物信息(名, 更新数据).get("成功"):
            print(f"\n  ✅ 已更新: {len(更新数据)} 项")
    else:
        print("\n  （未修改任何字段）")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_删除角色(api, 列表):
    if not 列表:
        print("\n  📭 暂无角色")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    for i, 名 in enumerate(列表, 1):
        print(f"  {i}. {名}")
    选 = 读数字("  选择角色: ")
    if not (1 <= 选 <= len(列表)):
        return
    名 = 列表[选 - 1]
    print(f"\n  ⚠️ 即将永久删除角色 '{名}'")
    if not 等待确认("确定？此操作不可恢复！"):
        print("\n  已取消删除")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    if api.删除人物(名).get("成功"):
        print(f"\n  🗑️ 已删除: {名}")
    else:
        print(f"\n  ❌ 删除失败")
    print("\n  按 Enter 返回...")
    等待按键()
    清屏();显示标题("角色关系图谱")
    r = 获取当前API().获取角色关系图谱()
    if r.get("成功"):
        for 角色, 关系s in r.get("数据",{}).items():
            print(f"\n  🎭 {角色}")
            for 目标, 详情 in 关系s.items():
                print(f"    → {目标}: {'、'.join(详情.get('关系',[]))}")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_情节():
    清屏();显示标题("情节建议")
    章号 = 读数字("当前章号: ")
    if 章号 <= 0:
        print("\n  按 Enter 返回...")
        等待按键()
        return
    r = 获取当前API().获取情节建议(章号)
    if r.get("成功"):
        print(f"\n{json.dumps(r.get('数据',{}), ensure_ascii=False, indent=2)[:1500]}")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_世界观扩展():
    清屏();显示标题("世界观扩展")
    print("  1.单部 2.三部曲 3.五部曲")
    n = 读数字("  选择: ")
    m = {1:"单部",2:"三部曲",3:"五部曲"}
    if n in m:
        r = 获取当前API().执行世界观扩展(m[n])
        print(f"\n  {'✅ 完成' if r.get('成功') else '❌ 失败'}")
    print("\n  按 Enter 返回...")
    等待按键()


# ====== 菜单3: 小说管理 ======

def 菜单_小说管理():
    global 当前层级, 当前小说
    当前层级 = 1
    while 运行中:
        清屏()
        显示标题("小说管理")
        if 当前小说:
            概况 = 管理器.获取小说概况(当前小说)
            if 概况.get("成功"):
                g = 概况["概况"]
                print(f"\n  当前: {当前小说}")
                print(f"  主题: {g.get('主题','') or '未设置'} | {g.get('已生成章节',0)}/{g.get('总章数',0)}章")
        print("""
  1. 📖 查看所有小说
  2. ✨ 创建新小说（一站式）
  3. 🔄 切换小说
  4. ❌ 删除小说
  5. 📋 小说详情
  6. 📚 系列管理
""")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1: 子_查看全部()
        elif n == 2: 子_创建小说()
        elif n == 3: 选择小说()
        elif n == 4: 子_删除小说()
        elif n == 5: 子_详情()
        elif n == 6: 菜单_系列管理()

def 子_查看全部():
    清屏();显示标题("所有小说")
    列表 = 管理器.获取小说列表()
    if not 列表:
        print("\n  📭 还没有小说")
    else:
        for 名 in 列表:
            g = 管理器.获取小说概况(名).get("概况",{})
            t = " ◀" if 名 == 当前小说 else ""
            print(f"  📖 {名}{t}  {g.get('主题','') or '无主题'} | {g.get('已生成章节',0)}/{g.get('总章数',0)}章")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_创建小说():
    global 当前小说
    清屏();显示标题("创建新小说")
    小说名 = 读输入_可返回("① 小说名: ")
    if 小说名 is None: return
    if not 小说名:
        print("\n  按 Enter 返回...")
        等待按键()
        return
    # 主题选择
    print("\n  ② 选择主题:")
    分类列表 = 全局主题库.获取分类列表()
    所有主题 = []; idx = 1
    for 分类 in 分类列表:
        for 主题 in 全局主题库.按分类检索(分类):
            所有主题.append((分类, 主题["名称"]))
            print(f"    {idx}. {主题['名称']}（{分类}）"); idx += 1
    print(f"    {idx}. 不选择")
    选 = 读数字("  编号: ")
    主题名 = 所有主题[选 - 1][1] if 1 <= 选 < idx else ""
    # 风格
    print("\n  ③ 风格: 1.爽文 2.写实 3.轻松 4.热血 5.黑暗 6.悬疑 7.温馨 8.史诗")
    风格列表 = ["爽文","写实","轻松","热血","黑暗","悬疑","温馨","史诗"]
    风格选 = 读数字("  编号（默认1）: ", 默认=1)
    风格 = 风格列表[风格选 - 1] if 1 <= 风格选 <= 8 else "爽文"
    视角 = 读输入_可返回("④ 视角（回车默认: 第三人称有限视角）: ")
    if 视角 is None: return
    if not 视角: 视角 = "第三人称有限视角"
    章 = 读数字("⑤ 预计总章数（回车默认1200）: ", 默认=1200)
    if 章 <= 0: 章 = 1200
    if not 等待确认(f"确认创建 '{小说名}'？"):
        print("\n  已取消创建")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    r = PipelineAPI.创建小说(小说名=小说名, 主题名=主题名, 风格基调=风格, 叙事视角=视角, 总章数=章)
    if r.get("成功"):
        print(f"\n  🎉 创建成功！")
        当前小说 = 小说名
        print("\n  🌍 正在生成初始世界观与设定...")
        api = PipelineAPI(小说名)
        wr = api.执行世界观扩展("单部")
        if wr.get("成功"):
            print("  ✅ 世界观已生成")
        else:
            print(f"  ⚠️ 世界观: {wr.get('数据',{}).get('错误','未完成')}")
        cr = api.AI生成人物设定("主角", "主角")
        if cr.get("成功"):
            d = cr.get("数据",{})
            信息 = d.get("基本信息",{})
            print(f"  ✅ 主角设定: {信息.get('姓名','主角')}（{信息.get('年龄','?')}岁）")
        else:
            print(f"  ⚠️ 人物设定: {cr.get('数据',{}).get('错误','未完成')}")
    else:
        print(f"\n  ❌ {r.get('数据',{}).get('错误','')}")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_删除小说():
    global 当前小说
    清屏();显示标题("删除小说")
    if not 选择小说():
        print("\n  按 Enter 返回...")
        等待按键()
        return
    名 = 当前小说
    print(f"\n  ⚠️ 即将永久删除 '{名}'")
    if not 等待确认("确定？不可恢复！"):
        print("\n  已取消删除")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    if not 等待确认("最后确认？"):
        print("\n  已取消删除")
        print("\n  按 Enter 返回...")
        等待按键()
        return
    if 管理器.删除小说(名, 确认=True).get("成功"):
        print(f"\n  🗑️ 已删除")
        if 当前小说 == 名: 当前小说 = ""
    print("\n  按 Enter 返回...")
    等待按键()

def 子_详情():
    清屏();显示标题("小说详情")
    if not 当前小说:
        print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
        print("  按 Enter 返回...")
        等待按键()
        return
    g = 管理器.获取小说概况(当前小说).get("概况",{})
    print(f"\n  📖 {当前小说}")
    for k,v in [("主题",g.get("主题","")),("风格",g.get("风格基调","")),("视角",g.get("叙事视角","")),
                ("状态",g.get("状态","")),("总章数",g.get("总章数",0)),("已生成",f"{g.get('已生成章节',0)}章"),
                ("总目标字数",f"{g.get('目标字数',0):,}字"),("单章目标",f"{g.get('单章目标字数',0)}字")]:
        print(f"  {k}: {v}")
    显示进度_全书()
    print("\n  按 Enter 返回...")
    等待按键()


# ====== 系列管理 ======

def 菜单_系列管理():
    global 当前层级
    当前层级 = 2
    while 运行中:
        清屏();显示标题("系列管理")
        系列列表 = 管理器.获取系列列表()
        if not 系列列表:
            print("\n  📭 还没有系列")
        else:
            for s in 系列列表:
                print(f"\n  📚 {s.get('系列名','')}（{s.get('部数',0)}部）")
                for n in s.get("小说列表",[]):
                    print(f"     · {n.get('小说名','')}")
        print(f"\n  当前小说: {当前小说 or '（未选择）'}")
        print("\n  1. 创建系列  2. 加入系列  3. 系列详情")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            名 = 读输入_可返回("系列名: ")
            if 名 is None: continue
            if 名:
                描述 = 读输入_可返回("描述: ")
                if 描述 is None: continue
                管理器.创建系列(名, 描述)
                print("\n  ✅ 已创建")
                print("\n  按 Enter 返回...")
                等待按键()
        elif n == 2:
            if not 当前小说:
                print("\n  ❌ 请先在『3.小说管理』中选择一本小说")
                print("  按 Enter 返回...")
                等待按键()
                continue
            系列列表 = 管理器.获取系列列表()
            if not 系列列表:
                print("\n  📭 还没有系列，请先创建")
                print("  按 Enter 返回...")
                等待按键()
                continue
            for i, s in enumerate(系列列表, 1):
                print(f"\n  {i}. {s.get('系列名','')}（{s.get('部数',0)}部）")
            选 = 读数字("  选择系列: ")
            if 1 <= 选 <= len(系列列表):
                管理器.添加小说到系列(当前小说, 系列列表[选-1]["系列名"])
                print(f"\n  ✅ 已将 '{当前小说}' 加入 '{系列列表[选-1]['系列名']}'")
                print("\n  按 Enter 返回...")
                等待按键()
        elif n == 3:
            系列列表 = 管理器.获取系列列表()
            if not 系列列表:
                print("\n  📭 还没有系列")
                print("  按 Enter 返回...")
                等待按键()
                continue
            for i, s in enumerate(系列列表, 1):
                print(f"\n  {i}. {s.get('系列名','')}（{s.get('部数',0)}部）")
            选 = 读数字("  选择系列查看详情: ")
            if 1 <= 选 <= len(系列列表):
                s = 系列列表[选-1]
                print(f"\n  📚 {s.get('系列名','')}")
                print(f"  描述: {s.get('描述','无')}")
                print(f"  部数: {s.get('部数',0)}")
                print(f"  小说列表:")
                for n in s.get("小说列表", []):
                    print(f"     · {n.get('小说名','')} — {n.get('状态','')}")
                print("\n  按 Enter 返回...")
                等待按键()


# ====== 审核与发布 ======

def 菜单_审核与发布():
    global 当前层级
    当前层级 = 1
    while 运行中:
        清屏();显示标题("审核与发布")
        if not 当前小说:
            print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
            print("  按 Enter 返回...")
            等待按键()
            return
        print(f"\n  当前: {当前小说}")
        print("""
  1. 📤 提交审核
  2. 📋 查看审核状态
  3. ✅ 通过审核
  4. ❌ 驳回审核
  5. 🔄 重新提交
  6. 📤 输出可发布版本
  7. 📊 审核统计
""")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            章号 = 读数字("章号: ")
            if 章号 > 0:
                r = 获取当前API().提交审核(章号)
                print(f"\n  {'✅ 提交成功' if r.get('成功') else '❌ 失败'}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 2:
            章号 = 读数字("章号: ")
            if 章号 > 0:
                r = 获取当前API().检查审核状态(章号)
                if r.get("成功"): print(f"\n  第{章号}章: {r['数据'].get('审核状态','未知')}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 3:
            审核ID = 读输入_可返回("审核ID: ")
            if 审核ID is None: continue
            if 审核ID:
                意见 = 读输入_可返回("意见（可选）: ")
                if 意见 is None: continue
                r = 获取当前API().执行审核(审核ID, "通过", 意见)
                print(f"\n  {'✅ 已通过' if r.get('成功') else '❌ 失败'}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 4:
            审核ID = 读输入_可返回("审核ID: ")
            if 审核ID is None: continue
            if 审核ID:
                意见 = 读输入_可返回("驳回原因: ")
                if 意见 is None: continue
                if 意见:
                    r = 获取当前API().执行审核(审核ID, "驳回", 意见)
                    print(f"\n  {'✅ 已驳回' if r.get('成功') else '❌ 失败'}")
                else:
                    print("\n  ❌ 驳回原因不能为空")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 5:
            章号 = 读数字("章号: ")
            if 章号 > 0:
                r = 获取当前API().重新提交审核(章号)
                print(f"\n  {'✅ 已重新提交' if r.get('成功') else '❌ 失败'}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 6:
            章号 = 读数字("章号: ")
            if 章号 > 0:
                r = 获取当前API().输出可发布版本(章号)
                print(f"\n  {'✅ 已生成' if r.get('成功') else '❌ '+str(r.get('错误',''))}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 7:
            r = 获取当前API().获取审核统计()
            if r.get("成功"): print(f"\n{json.dumps(r.get('数据',{}), ensure_ascii=False, indent=2)}")
            print("\n  按 Enter 返回...")
            等待按键()


# ====== 设置面板 ======

def 菜单_设置面板():
    global 当前层级
    当前层级 = 1
    while 运行中:
        清屏();显示标题("设置面板")
        print(f"""
  当前模型: {全局模型管理器.当前模型信息.get("显示名称", "未配置")}
  API密钥: {"已设置 ✅" if 全局模型管理器.当前API密钥 else "未设置 ⚠️"}
{'='*58}
  1. 🤖 模型管理 — 切换/添加/配置模型
  2. 🔧 优化配置 — 优化系统参数
  3. ✅ 审核配置 — 审核标准/敏感词
  4. 📖 小说参数 — 字数/卷/章节设定
""")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1: 菜单_模型管理()
        elif n == 2: 子_优化配置()
        elif n == 3: 子_审核配置()
        elif n == 4: 子_小说参数()

def 菜单_模型管理():
    global 当前层级
    当前层级 = 2
    while 运行中:
        清屏();显示标题("模型管理")
        print(f"\n  当前模型: {全局模型管理器.当前模型信息.get('显示名称','')}")
        print(f"  API密钥: {'已设置 ✅' if 全局模型管理器.当前API密钥 else '未设置 ⚠️'}")
        print(f"\n  可用模型:")
        for m in 全局模型管理器.获取所有可用模型():
            act = " ◀ 当前" if m["当前"] else ""
            key = " 🔑" if m["已配置密钥"] else ""
            print(f"    {m['模型ID']}{act}{key} — {m['显示名称']}")
        print(f"\n  1. 切换模型")
        print(f"  2. 设置API密钥")
        print(f"  3. 添加自定义模型")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            列表 = 全局模型管理器.获取所有可用模型()
            for i,m in enumerate(列表,1):
                print(f"  {i}. {m['显示名称']} ({m['模型ID']})")
            选 = 读数字("  选择: ")
            if 1 <= 选 <= len(列表):
                if 全局模型管理器.切换模型(列表[选-1]["模型ID"]):
                    print(f"\n  ✅ 已切换到: {列表[选-1]['显示名称']}")
                else:
                    print(f"\n  ❌ 切换失败")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 2:
            密钥 = 读输入_可返回("输入API密钥: ")
            if 密钥 is None: continue
            if 密钥:
                全局模型管理器.设置API密钥(全局模型管理器.当前模型, 密钥)
                print("\n  ✅ 密钥已保存")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 3:
            名称 = 读输入_可返回("显示名称: ")
            if 名称 is None: continue
            mid = 读输入_可返回("模型ID: ")
            if mid is None: continue
            api = 读输入_可返回("API地址: ")
            if api is None: continue
            if 名称 and mid and api:
                if 全局模型管理器.添加自定义模型(名称, mid, api):
                    print("\n  ✅ 已添加")
                else:
                    print("\n  ❌ 添加失败（可能已存在）")
            print("\n  按 Enter 返回...")
            等待按键()

def 子_优化配置():
    清屏();显示标题("优化配置")
    if not 当前小说:
        print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
        print("  按 Enter 返回...")
        等待按键()
        return
    m = 获取当前配置管理器()
    c = m.获取优化配置()
    print(f"\n  启用: {'✅' if c.get('启用') else '❌'} | 自动触发: {c.get('自动触发','')}")
    print(f"  合集间隔: {c.get('合集优化',{}).get('触发间隔章数','')}章")
    print(f"  单章自动应用: {c.get('单章优化',{}).get('自动应用简单修改','')}")
    print(f"\n  1. 启用/禁用  2. 触发方式  3. 合集间隔  4. 重置")
    显示导航栏()
    n = 读数字("  选择: ")
    if n == 1:
        m.设置优化配置项("启用", 等待确认("启用？"))
        print("\n  ✅ 已更新")
    elif n == 2:
        m.设置优化配置项("自动触发", 等待确认("自动触发？"))
        print("\n  ✅ 已更新")
    elif n == 3:
        v = 读数字("间隔章数: ")
        if v > 0:
            m.设置优化配置项("合集优化.触发间隔章数", v)
            print("\n  ✅ 已更新")
    elif n == 4:
        if 等待确认("重置为默认？"):
            m.重置优化配置()
            print("\n  ✅ 已重置")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_审核配置():
    清屏();显示标题("审核配置")
    if not 当前小说:
        print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
        print("  按 Enter 返回...")
        等待按键()
        return
    m = 获取当前配置管理器()
    c = m.获取审核配置()
    敏感词 = c.get("自动审核",{}).get("敏感词库",[])
    print(f"\n  启用: {'✅' if c.get('启用') else '❌'}")
    print(f"  敏感词库: {len(敏感词)}个")
    print(f"  驳回上限: {c.get('人工审核',{}).get('驳回上限次数','')}次")
    print(f"\n  1. 启用/禁用")
    print(f"  2. 查看更多配置详情")
    print(f"  3. 管理敏感词")
    显示导航栏()
    n = 读数字("  选择: ")
    if n == 1:
        m.设置审核配置项("启用", 等待确认("启用？"))
        print("\n  ✅ 已更新")
    elif n == 2:
        print(f"\n  审核流程: {' → '.join(c.get('审核流程',[]))}")
        print(f"  审核标准: {', '.join(c.get('自动审核',{}).get('审核标准',[]))}")
    elif n == 3: 子_敏感词管理()
    print("\n  按 Enter 返回...")
    等待按键()

def 子_敏感词管理():
    清屏();显示标题("敏感词管理")
    m = 获取当前配置管理器()
    词库 = m.获取敏感词库()
    print(f"\n  当前: {len(词库)}个敏感词")
    for i,词 in enumerate(词库,1): print(f"  {i}. {词}")
    print("\n  1. 添加  2. 删除")
    显示导航栏()
    n = 读数字("  选择: ")
    if n == 1:
        词 = 读输入_可返回("敏感词: ")
        if 词 is None: return
        if 词:
            m.添加敏感词(词)
            print("\n  ✅ 已添加")
    elif n == 2:
        选 = 读数字("编号: ")
        if 1 <= 选 <= len(词库):
            if 等待确认(f"删除 '{词库[选-1]}'？"):
                m.删除敏感词(词库[选-1])
                print("\n  ✅ 已删除")
    print("\n  按 Enter 返回...")
    等待按键()

def 子_小说参数():
    清屏();显示标题("小说参数")
    if not 当前小说:
        print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
        print("  按 Enter 返回...")
        等待按键()
        return
    cfg = 获取当前配置管理器()
    c = cfg.获取优化配置()
    print(f"\n  当前小说: {当前小说}")
    print(f"\n  1. 修改小说参数（字数/章节/卷设置）")
    显示导航栏()
    n = 读数字("  选择: ")
    if n == 1:
        cl = 管理器.config if hasattr(管理器,'config') else None
        if cl:
            d = cl.get_all()
            print(f"\n    单章目标字数: {d.get('小说',{}).get('单章目标字数',3200)}")
            print(f"    单章最少字数: {d.get('小说',{}).get('单章最少字数',2880)}")
            print(f"    总章数: {d.get('小说',{}).get('总章数',1200)}")
            print(f"    卷数: {d.get('小说',{}).get('卷数',10)}")
        print("\n    （小说参数可在小说配置.json中直接修改）")
    print("\n  按 Enter 返回...")
    等待按键()


# ====== 文件管理 ======

def 菜单_文件管理():
    global 当前层级
    当前层级 = 1
    while 运行中:
        清屏();显示标题("文件管理")
        if not 当前小说:
            print("\n  ❌ 请先在『3.小说管理』中创建或选择一本小说")
            print("  按 Enter 返回...")
            等待按键()
            return
        print(f"\n  当前: {当前小说}")
        try:
            fm = 文件管理器(当前小说)
            ctx = fm.打开上下文菜单()
            print(f"  章节文件: {ctx.get('总章节文件数',0)}个")
            print(f"  原始版: {ctx.get('原始版本',0)} | 优化版: {ctx.get('优化版本',0)} | 发布版: {ctx.get('发布版本',0)}")
        except Exception:
            pass
        print("""
  1. 📂 打开章节文件（用Notepad++）
  2. 🗂️ 查看所有章节文件列表
""")
        显示导航栏()
        n = 读数字("  请选择: ")
        if n == 0: break
        if n == 1:
            章号 = 读数字("章号: ")
            if 章号 > 0:
                r = 获取当前API().打开章节文件(章号)
                if r.get("成功"):
                    print(f"\n  📂 已打开第{章号}章文件")
                else:
                    print(f"\n  ❌ {r.get('错误','文件不存在')}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif n == 2:
            r = 获取当前API().获取章节文件列表()
            if r.get("成功"):
                for f in r.get("数据",{}).get("文件列表",[]):
                    版本 = []
                    if f.get("原始"): 版本.append("原始")
                    if f.get("优化"): 版本.append("优化")
                    if f.get("发布"): 版本.append("发布")
                    print(f"  第{f['章号']:03d}章: {', '.join(版本)}")
            print("\n  按 Enter 返回...")
            等待按键()


# ====== 开始创作 · 智能向导 ======

def _向导进度条(当前步: int, 总步: int = 9):
    """显示创作流程进度条"""
    步名 = ["主题", "系列", "世界观", "修改", "角色", "审核", "细纲档", "书名", "生成"]
    w = 44
    f = int(当前步 / 总步 * w)
    bar = "█" * f + "░" * (w - f)
    print(f"\n  📊 创作进度: [{bar}] {当前步}/{总步}")
    print(f"  📍 当前环节: {步名[min(当前步-1,8)]}")

def _显示实体框(内容: str):
    print("  ┌" + "─" * 56 + "┐")
    for 行 in 内容.split("\n")[:12]:
        print(f"  │ {行:<54} │")
    print("  └" + "─" * 56 + "┘")

def 菜单_开始创作():
    """统一创作向导 — 9步完整流程"""
    global 当前层级, 当前小说
    当前层级 = 1
    ctx = {
        "小说名": 当前小说 or None, "主题": None, "风格": None,
        "是系列": False, "系列名": None, "系列序号": None,
        "世界观方案": None, "世界观内容": None,
        "角色列表": [], "细纲": None, "书籍档案": None,
        "当前步": 1,
    }
    if 当前小说:
        try:
            api = 获取当前API()
            配置 = api.config.get_all() or {}
            ctx["主题"] = 配置.get("主题名", "") or 配置.get("主题", "")
            ctx["风格"] = 配置.get("风格基调", "") or 配置.get("风格", "")
            ctx["视角"] = 配置.get("叙事视角", "") or 配置.get("视角", "")
            r = api.获取人物列表()
            if r.get("成功"):
                ctx["角色列表"] = r["数据"].get("人物列表", [])
        except Exception:
            pass
        if ctx["小说名"]:
            ctx["当前步"] = 9
            print(f"\n  📖 已找到小说「{当前小说}」，直接进入最终操作")
            print("  按 Enter 继续或输入 0 重新开始向导...")
            等待按键()
    while 运行中:
        清屏()
        显示标题("开始创作 · 智能向导")
        if ctx["小说名"]:
            print(f"  小说: {ctx['小说名']} | 主题: {ctx.get('主题','-')} | 风格: {ctx.get('风格','-')}")
        _向导进度条(ctx["当前步"])

        if ctx["当前步"] == 1:
            ctx = _步骤1_主题(ctx)
        elif ctx["当前步"] == 2:
            ctx = _步骤2_系列(ctx)
        elif ctx["当前步"] == 3:
            ctx = _步骤3_世界观(ctx)
        elif ctx["当前步"] == 4:
            ctx = _步骤4_世界观修改(ctx)
        elif ctx["当前步"] == 5:
            ctx = _步骤5_角色(ctx)
        elif ctx["当前步"] == 6:
            ctx = _步骤6_角色审核(ctx)
        elif ctx["当前步"] == 7:
            ctx = _步骤7_细纲档案(ctx)
        elif ctx["当前步"] == 8:
            ctx = _步骤8_书名(ctx)
        elif ctx["当前步"] == 9:
            ctx = _步骤9_生成(ctx)

        if ctx is None:
            break
        if ctx["当前步"] < 1:
            break
        if ctx["当前步"] > 9:
            ctx["当前步"] = 9

    return


def _步骤1_主题(ctx: dict) -> dict:
    """步骤1: 作者确定小说主题"""
    print("\n  ── 第1步：确定小说主题 ──")
    print("  输入关键词获取主题建议，或直接输入主题名")
    print("  留空则按分类浏览所有主题\n")
    r = 读输入_可返回("  关键词（如: 重生、星际）: ")
    if r is None:
        ctx["当前步"] -= 1
        return ctx
    if r:
        print(f"\n  🔍 搜索主题: \"{r}\"...")
        搜索结果 = 全局主题库.搜索主题(r)
        if 搜索结果:
            print(f"  ✅ 找到 {len(搜索结果)} 个匹配主题:\n")
            for i, t in enumerate(搜索结果[:5], 1):
                简介 = t.get("描述", "") or t.get("简介", "")
                print(f"  {i}. {t.get('名称','?')}  [{t.get('分类','')}]")
                if 简介:
                    print(f"     {简介[:72]}")
                元素 = t.get("核心元素", [])
                if 元素:
                    print(f"     核心: {', '.join(元素[:5])}")
            print(f"\n  {len(搜索结果)+1}. 输入自定义主题名")
            选 = 读数字("  选择 (0=上一步): ")
            if 选 == 0:
                ctx["当前步"] -= 1
                return ctx
            if 1 <= 选 <= min(len(搜索结果), 5):
                ctx["主题"] = 搜索结果[选-1].get("名称","")
            else:
                自定义 = 读输入_可返回("  输入主题名: ")
                if 自定义:
                    ctx["主题"] = 自定义
                else:
                    ctx["主题"] = r
        else:
            print(f"  ⚠️ 未找到匹配 \"{r}\" 的主题")
            print(f"  将使用 \"{r}\" 作为主题名")
            ctx["主题"] = r
    else:
        print("\n  📂 按分类浏览主题库:\n")
        分类列表 = 全局主题库.获取分类列表()
        for c_idx, 分类 in enumerate(分类列表, 1):
            themes = 全局主题库.按分类检索(分类)
            print(f"\n  ── {分类}（{len(themes)}个）──")
            for t in themes[:4]:
                print(f"    · {t.get('名称','?')}")
            if len(themes) > 4:
                print(f"    ... 还有 {len(themes)-4} 个")
        自定义 = 读输入_可返回("\n  直接输入主题名 (0=上一步): ")
        if 自定义 is None or 自定义 == "0":
            ctx["当前步"] -= 1
            return ctx
        ctx["主题"] = 自定义 if 自定义 else "未命名"

    # 选择风格
    风格选项 = ["爽文", "文艺", "写实", "轻松", "暗黑", "史诗", "悬疑"]
    print(f"\n  ── 选择写作风格 ──")
    for i, s in enumerate(风格选项, 1):
        print(f"  {i}. {s}")
    print(f"  0. 上一步")
    选 = 读数字("  风格: ", 默认=1)
    if 选 == 0:
        ctx["当前步"] -= 1
        return ctx
    if 1 <= 选 <= len(风格选项):
        ctx["风格"] = 风格选项[选-1]
    else:
        ctx["风格"] = "爽文"

    视角选项 = ["第三人称有限视角", "第三人称全知视角", "第一人称", "多视角"]
    print(f"\n  ── 选择叙事视角 ──")
    for i, p in enumerate(视角选项, 1):
        print(f"  {i}. {p}")
    选 = 读数字("  视角: ", 默认=1)
    if 选 == 0:
        ctx["当前步"] -= 1
        return ctx
    if 1 <= 选 <= len(视角选项):
        ctx["视角"] = 视角选项[选-1]
    else:
        ctx["视角"] = "第三人称有限视角"

    ctx["当前步"] = 2
    return ctx


def _步骤2_系列(ctx: dict) -> dict:
    """步骤2: 是否为系列作品"""
    print("\n  ── 第2步：系列判定 ──")
    if 等待确认("  是否为系列作品？"):
        ctx["是系列"] = True
        系列名 = 读输入_可返回("  系列名称 (0=上一步): ")
        if 系列名 is None:
            ctx["当前步"] -= 1
            return ctx
        if 系列名 == "0":
            ctx["当前步"] -= 1
            return ctx
        ctx["系列名"] = 系列名
        序号 = 读数字("  第几部 (1-20): ", 默认=1)
        if 序号 == 0:
            ctx["当前步"] -= 1
            return ctx
        ctx["系列序号"] = 序号
    else:
        ctx["是系列"] = False
    ctx["当前步"] = 3
    return ctx


def _步骤3_世界观(ctx: dict) -> dict:
    """步骤3: 系统提供多个世界观方案供选择"""
    print("\n  ── 第3步：世界观方案 ──\n  ⏳ 正在生成世界观方案（基于主题: {}）...".format(ctx.get('主题','')))

    if not 当前小说:
        print("\n  💡 需要先创建小说以生成世界观")
        if 等待确认("  是否现在创建？"):
            ctx = _确保小说存在(ctx)
            if 当前小说:
                print(f"  ✅ 小说已创建: {当前小说}")
            else:
                print("  ❌ 创建失败，请前往 3.小说管理")
                print("\n  按 Enter 返回...")
                等待按键()
                ctx["当前步"] -= 2
                return ctx
        else:
            ctx["当前步"] -= 2
            return ctx

    # 小说已存在，重新获取正确的API实例
    api = 获取当前API()

    # 生成世界观
    try:
        wr = api.执行世界观扩展("三部曲")
        if wr.get("成功"):
            ctx["世界观内容"] = "世界观已生成（三部曲扩展）"
            print("\n  ✅ 世界观已生成！")
            print("  📋 世界观包含: 基础设定/势力分布/魔法体系/历史年表")
        else:
            ctx["世界观内容"] = "基础世界观（手动构建）"
            print("\n  ⚠️ 使用基础世界观")
    except Exception:
        ctx["世界观内容"] = "基础世界观"

    print("\n  ── 世界观方案选择 ──")
    方案们 = [
        {"名": "经典东方玄幻", "特色": "灵气修炼/宗门体系/飞升渡劫", "类型": "仙侠"},
        {"名": "星际科幻未来", "特色": "基因进化/星域势力/维度战争", "类型": "科幻"},
        {"名": "西方奇幻史诗", "特色": "魔法体系/种族对立/神祇斗争", "类型": "奇幻"},
        {"名": "现代都市异能", "特色": "觉醒/都市势力/科学狂人", "类型": "都市"},
        {"名": "自定义世界观", "特色": "自由定义核心规则与设定", "类型": "自定义"},
    ]
    for i, s in enumerate(方案们, 1):
        print(f"\n  {i}. {s['名']}")
        print(f"     特色: {s['特色']}")
        print(f"     适用: {s['类型']}")
    print(f"  0. 上一步")
    选 = 读数字("  选择世界观框架: ", 默认=1)
    if 选 == 0:
        ctx["当前步"] -= 1
        return ctx
    if 1 <= 选 <= len(方案们):
        ctx["世界观方案"] = 方案们[选-1]
    else:
        ctx["世界观方案"] = 方案们[0]
    ctx["当前步"] = 4
    return ctx


def _步骤4_世界观修改(ctx: dict) -> dict:
    """步骤4: 世界观的交流、修改与确认"""
    方案 = ctx.get("世界观方案",{})
    print(f"\n  ── 第4步：世界观修改确认 ──")
    print(f"\n  当前方案: {方案.get('名','未选择')}")
    print(f"  特色: {方案.get('特色','')}")
    print(f"  世界观状态: {ctx.get('世界观内容','未生成')}")
    print(f"\n  如需修改，可以:")
    print(f"    1. 通过AI对话完善世界观")
    print(f"    2. 查看/修改世界观设定")
    print(f"    3. 直接确认当前方案")
    print(f"  0. 上一步")
    显示导航栏()
    选 = 读数字("  选择: ", 默认=3)
    if 选 == 0:
        ctx["当前步"] -= 1
        return ctx
    if 选 == 1:
        api = 获取当前API()
        问题 = 读输入_可返回("  对世界观的补充要求: ")
        if 问题 is None or 问题 == "0":
            return ctx
        if 问题:
            print("\n  ⏳ AI优化世界观中...")
            r = api.AI对话辅助(f"请根据以下要求完善世界观设定: {问题}")
            if r.get("成功"):
                print(f"\n  {r.get('数据',{}).get('回答','')[:800]}")
            print("\n  按 Enter 返回...")
            等待按键()
    elif 选 == 2:
        api = 获取当前API()
        r = api.获取设定集(摘要模式=True)
        if r.get("成功"):
            print(f"\n{str(r.get('数据',''))[:1500]}")
        print("\n  按 Enter 返回...")
        等待按键()
    ctx["当前步"] = 5
    return ctx


def _步骤5_角色(ctx: dict) -> dict:
    """步骤5: 系统基于选定世界观自动生成主要角色"""
    print(f"\n  ── 第5步：自动生成角色 ──")
    print(f"\n  ⏳ 正在基于主题'{ctx.get('主题','')}'和世界观生成角色...")
    api = 获取当前API()
    r = api.获取人物列表()
    if r.get("成功") and r["数据"]["数量"] > 0:
        角色们 = r["数据"]["人物列表"]
        ctx["角色列表"] = 角色们
        print(f"\n  ✅ 已有 {len(角色们)} 个角色:")
        for 名 in 角色们[:8]:
            info = api.获取人物详情(名)
            if info.get("成功"):
                信息 = info["数据"]["信息"]
                if isinstance(信息, dict):
                    bi = 信息.get("基本信息",{})
                    sc = 信息.get("性格特征",{})
                    print(f"\n  🎭 {名}")
                    print(f"    身份: {bi.get('身份','?')} | 阵营: {bi.get('阵营','?')}")
                    print(f"    性格: {sc.get('核心性格','?')}")
    else:
        print("\n  💡 暂无角色，将自动生成...")
        cr = api.AI生成人物设定("主角", "主角")
        if cr.get("成功"):
            d = cr.get("数据",{})
            bi = d.get("基本信息",{})
            角色名 = bi.get("姓名","主角")
            print(f"\n  🎭 {角色名}（{bi.get('年龄','?')}岁）")
            print(f"     {d.get('背景故事','')[:100]}")
            # 持久化到 lorebook
            try:
                api.更新人物信息(角色名, d)
            except Exception:
                pass
            ctx["角色列表"] = [角色名]
        else:
            ctx["角色列表"] = ["主角"]

    if not 等待确认("\n  角色生成完成，是否继续？"):
        ctx["当前步"] -= 1
    else:
        ctx["当前步"] = 6
    return ctx


def _步骤6_角色审核(ctx: dict) -> dict:
    """步骤6: 作者对生成角色进行修改或审核确认"""
    print(f"\n  ── 第6步：角色审核修改 ──")
    print("\n  可对角色进行以下操作:")
    print("    1. 查看角色详情")
    print("    2. 修改角色信息（名称/性别/身份/性格等）")
    print("    3. 添加新角色")
    print("    4. 删除角色")
    print("    5. 确认通过，进入下一步")
    print("  0. 上一步")
    显示导航栏()
    api = 获取当前API()
    r = api.获取人物列表()
    列表 = r.get("数据",{}).get("人物列表",[]) if r.get("成功") else []
    while True:
        选 = 读数字("  选择: ", 默认=5)
        if 选 == 0:
            ctx["当前步"] -= 1
            return ctx
        if 选 == 5:
            ctx["当前步"] = 7
            return ctx
        if 选 == 1:
            子_角色详情(api, 列表)
        elif 选 == 2:
            子_修改角色(api, 列表)
            r = api.获取人物列表()
            列表 = r.get("数据",{}).get("人物列表",[]) if r.get("成功") else []
        elif 选 == 3:
            角色名 = 读输入_可返回("  角色名: ")
            if 角色名:
                定位 = 读输入_可返回("  定位: ")
                if 定位:
                    api.AI生成人物设定(角色名, 定位)
                    r = api.获取人物列表()
                    列表 = r.get("数据",{}).get("人物列表",[]) if r.get("成功") else []
                    print(f"\n  ✅ 已生成")
                    print("\n  按 Enter 返回...")
                    等待按键()
        elif 选 == 4:
            子_删除角色(api, 列表)
            r = api.获取人物列表()
            列表 = r.get("数据",{}).get("人物列表",[]) if r.get("成功") else []
        print(f"\n  ── 操作完成，继续审核或确认通过 ──")


def _步骤7_细纲档案(ctx: dict) -> dict:
    """步骤7: 系统自动生成分章细纲、小说档案、地方势力等"""
    print(f"\n  ── 第7步：生成细纲与基础配置 ──")
    print(f"\n  ⏳ 正在自动生成...")
    api = 获取当前API()

    产出 = []
    # 生成细纲
    try:
        r = api.AI扩展细纲(f"《{ctx.get('主题','新小说')}》完整故事大纲", 字数目标=800)
        if r.get("成功"):
            ctx["细纲"] = r.get("数据",{}).get("扩展细纲","")[:500]
            产出.append("✅ 分章细纲")
        else:
            产出.append("⚠️ 细纲未生成")
    except Exception:
        产出.append("⚠️ 细纲异常")

    # 小说档案（通过创建小说实现）
    if not 当前小说:
        ctx = _确保小说存在(ctx)
        if 当前小说:
            产出.append("✅ 小说档案")
    else:
        产出.append("✅ 小说档案（已有）")

    # 势力配置（通过世界观扩展）
    try:
        wr = api.执行世界观扩展("单部")
        if wr.get("成功"):
            产出.append("✅ 势力配置")
    except Exception:
        产出.append("⚠️ 势力待手动")

    for o in 产出:
        print(f"  {o}")

    if not 等待确认("\n  是否继续？"):
        ctx["当前步"] -= 1
    else:
        ctx["当前步"] = 8
    return ctx


def _步骤8_书名(ctx: dict) -> dict:
    """步骤8: 根据上述选择生成小说名称"""
    print(f"\n  ── 第8步：自动生成书名 ──")
    print(f"\n  ⏳ 基于以下信息生成候选书名...")
    print(f"     主题: {ctx.get('主题','')} | 风格: {ctx.get('风格','')}")

    候选 = [
        f"《{ctx.get('主题','新书')}》",
        f"《{ctx.get('主题','新纪元')}之{ctx.get('风格','传奇')}录》",
        f"《{ctx.get('主题','无尽')}：起源》",
        f"《{ctx.get('风格','命运')}之{ctx.get('主题','篇章')}》",
    ]
    if ctx.get("是系列"):
        候选.append(f"《{ctx.get('系列名','系列')} · 第{ctx.get('系列序号','?')}部》")

    print()
    自定义编号 = len(候选) + 1
    for i, n in enumerate(候选, 1):
        print(f"  {i}. {n}")
    print(f"  {自定义编号}. 自定义书名")
    print(f"  0. 上一步")

    选 = 读数字("  选择: ", 默认=1)
    if 选 == 0:
        ctx["当前步"] -= 1
        return ctx
    if 选 == 自定义编号:
        书名 = 读输入_可返回("  输入书名: ")
        if 书名 is None:
            return ctx
        if 书名:
            ctx["小说名"] = 书名
        else:
            ctx["小说名"] = 候选[0]
    elif 1 <= 选 <= len(候选):
        ctx["小说名"] = 候选[选-1]
    else:
        ctx["小说名"] = 候选[0]

    print(f"\n  ✅ 书名已确认: {ctx['小说名']}")
    global 当前小说
    当前小说 = ctx["小说名"]
    ctx["当前步"] = 9
    return ctx


def _步骤9_生成(ctx: dict) -> dict:
    """步骤9: 提供最终操作选项（生成单章/合集/优化/审核）"""
    print(f"\n  ── 第9步：最终创作操作 ──")
    print(f"\n  📖 {ctx.get('小说名','未命名')}")
    print(f"     {ctx.get('主题','')} | {ctx.get('风格','')} | {ctx.get('世界观方案',{}).get('名','')}")
    if ctx.get("是系列"):
        print(f"     系列: {ctx.get('系列名','')} 第{ctx.get('系列序号','?')}部")

    print(f"""
  1. 🖋️ 生成单章     — 输入章号，AI创作单章内容
  2. 📚 批量生成     — 设置起止章号，批量创作
  3. ✨ 优化内容     — 对已有章节进行AI优化
  4. ✅ 提交审核     — 提交章节进入审核流程
  5. 🚀 一键完整生成 — 全自动完成: 世界观→角色→细纲→章节→优化→审核
  6. 📊 查看进度     — 查看当前创作进度和统计
  0. 结束向导       — 返回主菜单
""")
    显示导航栏()
    api = 获取当前API()
    while True:
        选 = 读数字("  请选择: ")
        if 选 == 0:
            ctx["当前步"] = -1
            return ctx
        if 选 == 1:
            章号 = 读数字("  章号: ", 默认=1)
            if 章号 > 0:
                print(f"\n  ⏳ 正在生成第{章号}章（LLM调用中，约30-60秒）...")
                r = api.生成章节(章号)
                if r.get("成功"):
                    print(f"\n  ✅ 第{章号}章生成成功！")
                    显示进度_章节(章号)
                else:
                    错误 = r.get('数据',{}).get('错误','生成失败') if isinstance(r.get('数据'), dict) else str(r.get('数据',''))
                    print(f"\n  ❌ 生成失败: {错误}")
                    print(f"  提示: 请确认API密钥已配置、小说细纲已生成")
            else:
                print(f"\n  ⚠️ 请输入有效的章号（≥1）")
            print("\n  按 Enter 返回...")
            等待按键()
        elif 选 == 2:
            起 = 读数字("  起始章号: ", 默认=1)
            止 = 读数字("  结束章号: ", 默认=5)
            if 起 > 0 and 止 >= 起:
                print(f"\n  ⏳ 正在批量生成第{起}-{止}章（可能需要几分钟）...")
                r = api.生成批量章节(起, 止)
                if r.get("成功"):
                    d = r.get("数据",{})
                    print(f"\n  ✅ 完成！生成{d.get('成功生成',0)}/{止-起+1}章")
                else:
                    print(f"\n  ❌ 批量生成失败")
            else:
                print(f"\n  ⚠️ 请输入有效的章号范围")
            print("\n  按 Enter 返回...")
            等待按键()
        elif 选 == 3:
            章号 = 读数字("  章号: ", 默认=1)
            if 章号 > 0:
                print(f"\n  ⏳ 正在优化第{章号}章...")
                r = api.执行优化(章号)
                if r.get("成功"):
                    print(f"  ✅ 第{章号}章优化完成")
            print("\n  按 Enter 返回...")
            等待按键()
        elif 选 == 4:
            章号 = 读数字("  章号: ", 默认=1)
            if 章号 > 0:
                r = api.提交审核(章号)
                print(f"  {'✅ 已提交审核' if r.get('成功') else '❌ 提交失败'}")
            print("\n  按 Enter 返回...")
            等待按键()
        elif 选 == 5:
            if not 等待确认("  将全自动生成: 世界观→角色→细纲→章节→优化→审核\n  确认启动？"):
                continue
            print("\n  🚀 全自动创作流程启动...")
            print("     📍 阶段1/6: 世界观与设定...")
            wr = api.执行世界观扩展("三部曲")
            print(f"       {'✅' if wr.get('成功') else '⚠️'} 世界观")
            print("     📍 阶段2/6: 角色生成...")
            cr = api.AI生成人物设定("主角", "主角")
            print(f"       {'✅' if cr.get('成功') else '⚠️'} 角色")
            print("     📍 阶段3/6: 细纲生成...")
            or_ = api.AI扩展细纲(f"完整故事大纲", 800)
            print(f"       {'✅' if or_.get('成功') else '⚠️'} 细纲")
            print("     📍 阶段4/6: 章节生成...")
            br = api.生成批量章节(1, min(5, 1200))
            生成了 = br.get("数据",{}).get("成功生成",0) if br.get("成功") else 0
            print(f"       ✅ 生成{生成了}章")
            print("     📍 阶段5/6: 内容优化...")
            for ch in range(1, 生成了+1):
                api.执行优化(ch)
            print(f"       ✅ 优化{生成了}章")
            print("     📍 阶段6/6: 提交审核...")
            for ch in range(1, 生成了+1):
                api.提交审核(ch)
            print(f"       ✅ 提交{生成了}章")
            print(f"\n  🎉 全流程完成！")
            print("\n  按 Enter 返回...")
            等待按键()
        elif 选 == 6:
            显示进度_全书()
            r = api.获取人物列表()
            if r.get("成功"):
                print(f"\n  角色数: {r['数据']['数量']}")
            print("\n  按 Enter 返回...")
            等待按键()
        # Redraw step 9 menu
        print(f"\n  ── 第9步：最终创作操作 ──")
        print(f"  1.单章 2.批量 3.优化 4.审核 5.一键全流程 6.进度 0.返回")


def _确保小说存在(ctx: dict) -> dict:
    """确保小说已创建，如未创建则自动创建"""
    global 当前小说
    if 当前小说:
        return ctx
    小说名 = ctx.get("小说名") or ctx.get("主题") or "新小说"
    r = PipelineAPI.创建小说(
        小说名=小说名,
        主题名=ctx.get("主题",""),
        风格基调=ctx.get("风格","爽文"),
        叙事视角=ctx.get("视角","第三人称有限视角"),
        总章数=1200,
    )
    if r.get("成功"):
        当前小说 = 小说名
        ctx["小说名"] = 小说名
    return ctx


# ====== 主循环 ======

def main():
    global 运行中, 当前层级, 当前小说

    清屏()
    print(f"""
{'★'*30}
★
★   文心创世 · 作者工具箱 v4.0
★   智能创作向导系统
★
★   q  — 退出   0 — 快速入门
★   数字键选择功能 → 1.开始创作
★
{'★'*30}
""")
    print("\n  正在加载...")

    列表 = 管理器.获取小说列表()
    if len(列表) == 1:
        当前小说 = 列表[0]
        print(f"  📖 自动选中: {当前小说}")
    elif 列表:
        print(f"  📚 共 {len(列表)} 本小说")
    else:
        print("  📭 还没有小说")

    # 检查API密钥
    if not 全局模型管理器.当前API密钥:
        print("  ⚠️ 未设置API密钥！请前往 设置面板 → 模型管理 配置")

    print("\n  按 Enter 开始...")
    等待按键()

    while 运行中:
        try:
            显示主菜单()
            r = 读输入("请输入编号 (q=退出): ")
            if not r:
                continue
            if r.lower() == 'q':
                运行中 = False
                break
            try:
                n = int(r)
            except ValueError:
                continue

            if n == 0:
                菜单_快速入门()
            elif n == 1:
                菜单_开始创作()
            elif n == 2:
                菜单_世界观总控台()
            elif n == 3:
                菜单_小说管理()
            elif n == 4:
                菜单_审核与发布()
            elif n == 5:
                菜单_设置面板()
            elif n == 6:
                菜单_文件管理()

        except Exception as e:
            print(f"\n  ⚠️ {e}（按 Enter 继续）")
            等待按键()

if __name__ == "__main__":
    main()

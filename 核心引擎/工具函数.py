"""
工具函数模块 — 提供跨模块共享的公共工具函数

功能说明:
- 正则表达式预编译，提升匹配性能
- 文本处理工具（字数统计、标题提取、对话提取等）
- 文件工具（加载章节、查找文件、哈希计算等）
- 数据工具（安全类型转换、去重、分批等）
"""

import re
import json
import hashlib
from pathlib import Path
from typing import Optional, List, Set, Dict, Any, Tuple

# ====== 预编译正则表达式 ======

RE_CHINESE = re.compile(r'[\u4e00-\u9fff]')
RE_CHAPTER_FILE = re.compile(r'第(\d+)章')
RE_CHAPTER_TITLE = re.compile(r'^#{1,2}\s+(.+)')
RE_DOUBLE_QUOTED = re.compile(r'"([^"]*)"')
RE_SINGLE_QUOTED = re.compile(r"'([^']*)")
RE_DIALOG = re.compile(r'[「「""](.+?)[」」""].*?(?:说|道|问|喊|骂|答|叹)')
RE_GET_ITEM = re.compile(r'(?:掏出|摸出|拿出|取出|接过|拿到|找到|捡到|捡起|得到|收到)(.{2,6})')
RE_LOCATION = re.compile(r'([\u4e00-\u9fff]{2,6}(?:区|室|楼|殿|堂|厅|房|阁|院|园|场|门|口|道|路|街|巷|谷|洞|山|河|湖|海))')

# 状态关键词模式
STATUS_PATTERNS = {
    "受伤": re.compile(r'(?:受伤|吐血|流血|伤口|伤疤|伤到|打伤|重伤|轻伤)'),
    "昏迷": re.compile(r'(?:昏迷|晕倒|晕过去|失去意识|不省人事)'),
    "逃跑": re.compile(r'(?:逃跑|逃走|逃出|逃离|逃脱|越狱)'),
    "升级": re.compile(r'(?:突破|晋级|升级|觉醒|贯通|打通)'),
    "捕获": re.compile(r'(?:抓走|抓获|逮捕|绑住|锁住|关押|囚禁)'),
    "死亡": re.compile(r'(?:死了|被杀|身亡|丧命|断气|尸体|遗体)'),
    "叛变": re.compile(r'(?:背叛|倒戈|反水|出卖|叛变|投靠)'),
    "治愈": re.compile(r'(?:痊愈|康复|恢复|治愈|伤口愈合)'),
    "相遇": re.compile(r'(?:遇见|遇到|撞见|碰见|重逢|偶遇|相会)'),
}

# 记忆化缓存装饰器
_memoize_cache: Dict[str, Any] = {}

def memoize(func):
    """简单的记忆化装饰器"""
    def wrapper(*args):
        key = str(args)
        if key not in _memoize_cache:
            _memoize_cache[key] = func(*args)
        return _memoize_cache[key]
    return wrapper

# ====== 文件操作工具 ======

def 加载章节内容(章号: int, 产出目录: Path) -> Optional[str]:
    """从指定目录加载章节内容"""
    path = 产出目录 / f"第{章号:03d}章.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return None

def 查找章节文件(章节目录: Path) -> List[int]:
    """获取所有已生成的章节号列表（按升序排列）"""
    chapter_numbers = []
    if 章节目录.exists():
        for f in 章节目录.glob("第*章.md"):
            match = RE_CHAPTER_FILE.search(f.name)
            if match:
                chapter_numbers.append(int(match.group(1)))
    return sorted(chapter_numbers)

def 获取最新章节号(章节目录: Path, 优化目录: Path = None) -> int:
    """获取当前已写到的最大章号"""
    max_chapter = 0
    for directory in [优化目录, 章节目录]:
        if directory and directory.exists():
            for f in directory.glob("第*章.md"):
                match = RE_CHAPTER_FILE.search(f.name)
                if match:
                    max_chapter = max(max_chapter, int(match.group(1)))
    return max_chapter or 1

def 生成文件哈希(file_path: Path) -> str:
    """计算文件的MD5哈希值，用于版本对比"""
    if not file_path.exists():
        return ""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def 验证JSON文件(file_path: Path) -> Tuple[bool, str]:
    """验证JSON文件格式是否正确"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            json.load(f)
        return True, ""
    except json.JSONDecodeError as e:
        return False, f"JSON解析错误: {e}"
    except IOError as e:
        return False, f"文件读取错误: {e}"

def 获取文件大小字符串(file_path: Path) -> str:
    """获取文件大小的可读字符串"""
    if not file_path.exists():
        return "0 B"
    size = file_path.stat().st_size
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / (1024 * 1024):.1f} MB"

def 确保目录存在(path: Path):
    """确保目录存在，如不存在则创建"""
    path.mkdir(parents=True, exist_ok=True)

# ====== 文本处理工具 ======

def 计算中文字数(text: str) -> int:
    """计算正文中文字符数（去除标题行只计中文字符）"""
    lines = text.strip().split("\n")
    content = "\n".join(lines[1:]) if len(lines) > 1 else text
    return len(RE_CHINESE.findall(content))

def 提取章节标题(text: str) -> str:
    """从章节内容中提取标题（支持##或#格式）"""
    for line in text.strip().split("\n"):
        stripped = line.strip()
        match = RE_CHAPTER_TITLE.match(stripped)
        if match:
            return match.group(1).strip()
    return ""

def 计算短段率(text: str) -> float:
    """计算短段（≤40字）占比，网文要求高短段率"""
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return 0.0
    short_count = sum(1 for p in paragraphs if len(p) <= 40)
    return short_count / len(paragraphs)

def 计算对话密度(text: str) -> float:
    """计算对话字符占总字符的占比"""
    lines = text.strip().split("\n")
    content = "\n".join(lines[1:]) if len(lines) > 1 else text
    if not content:
        return 0.0
    double_matches = RE_DOUBLE_QUOTED.findall(content)
    single_matches = RE_SINGLE_QUOTED.findall(content)
    dialog_chars = sum(len(m) for m in double_matches) + sum(len(m) for m in single_matches)
    return dialog_chars / len(content)

def 提取已知角色(人物库: Dict[str, Any]) -> List[str]:
    """从人物库中提取已知角色名称列表"""
    return [
        k for k in 人物库.keys()
        if not k.startswith("_") and not k.startswith("★")
        and isinstance(人物库.get(k), dict)
    ]

def 提取对话(text: str) -> List[str]:
    """提取文本中的所有对话内容"""
    matches = RE_DIALOG.findall(text)
    return [m.strip() for m in matches if m.strip()]

def 提取物品(text: str) -> List[str]:
    """提取文本中通过获取动作出现的物品"""
    matches = RE_GET_ITEM.findall(text)
    return [m.strip() for m in matches if m.strip()]

def 提取地点(text: str) -> List[str]:
    """提取文本中的地点名称"""
    matches = RE_LOCATION.findall(text)
    return list(set(matches))

def 检测状态变化(text: str) -> List[Tuple[str, str]]:
    """检测文本中的角色状态变化"""
    results = []
    for status_name, pattern in STATUS_PATTERNS.items():
        match = pattern.search(text)
        if match:
            start = max(0, match.start() - 30)
            context = text[start:match.start()]
            results.append((status_name, context))
    return results

def 规范化文件名(name: str) -> str:
    """规范化文件名，移除非法字符"""
    return re.sub(r'[\\/:*?"<>|]', '', name)

def 清理文本(text: str) -> str:
    """清理文本中的控制字符和多余空白"""
    text = re.sub(r'[\x00-\x1f\x7f]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def 截断文本(text: str, max_length: int, ellipsis: str = "...") -> str:
    """截断文本到指定长度"""
    if len(text) <= max_length:
        return text
    return text[:max_length] + ellipsis

def 移除空行(text: str) -> str:
    """移除文本中的空行"""
    lines = [line for line in text.split("\n") if line.strip()]
    return "\n".join(lines)

# ====== 数据工具 ======

def 安全转换为整数(value, default: int = 0) -> int:
    """安全转换为整数"""
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

def 安全转换为浮点数(value, default: float = 0.0) -> float:
    """安全转换为浮点数"""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def 安全转换为字符串(value, default: str = "") -> str:
    """安全转换为字符串"""
    if value is None:
        return default
    try:
        return str(value)
    except (ValueError, TypeError):
        return default

def 格式化时长(seconds: float) -> str:
    """格式化时长为可读字符串"""
    if seconds < 60:
        return f"{seconds:.1f}秒"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}分{secs}秒"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours}时{minutes}分{secs}秒"

def 解析范围字符串(range_str: str) -> List[int]:
    """解析范围字符串，如 '1-5,8,10-12' -> [1,2,3,4,5,8,10,11,12]"""
    result = []
    parts = range_str.split(",")
    for part in parts:
        part = part.strip()
        if "-" in part:
            try:
                start, end = part.split("-")
                result.extend(range(int(start), int(end) + 1))
            except ValueError:
                pass
        else:
            try:
                result.append(int(part))
            except ValueError:
                pass
    return sorted(set(result))

def 合并字典(*dicts: Dict) -> Dict:
    """合并多个字典，后面的字典覆盖前面的"""
    result = {}
    for d in dicts:
        if d:
            result.update(d)
    return result

def 分批处理(items: List, batch_size: int):
    """分批处理列表，返回生成器"""
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]

def 查找重复项(items: List) -> List:
    """查找列表中的重复项"""
    seen = set()
    duplicates = []
    for item in items:
        if item in seen:
            if item not in duplicates:
                duplicates.append(item)
        else:
            seen.add(item)
    return duplicates

def 计算阅读时间(chinese_chars: int, wpm: int = 500) -> float:
    """计算阅读时间（分钟）"""
    return chinese_chars / wpm

def 格式化数字(num: int) -> str:
    """格式化数字，添加千分位分隔符"""
    return "{:,}".format(num)

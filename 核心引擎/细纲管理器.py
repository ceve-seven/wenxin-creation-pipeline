"""
细纲管理器 — 支持按卷拆分加载的分章细纲管理模块

特性:
  - 支持单文件和多文件（按卷拆分）两种模式
  - 按需加载，只加载需要的卷数据
  - 细纲验证和统计
  - 自动检测最佳加载策略
  - 细纲版本管理
"""

import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple

from .配置加载器 import PROJECT_ROOT


class OutlineManager:
    """分章细纲管理器"""

    def __init__(self, 小说名: str):
        self.小说名 = 小说名
        self.小说目录 = PROJECT_ROOT / "小说库" / 小说名
        self.细纲目录 = self.小说目录 / "细纲"
        self._cache = {}
        self._meta = None
        self._mode = None

    @property
    def meta(self) -> dict:
        if self._meta is None:
            self._load_meta()
        return self._meta

    def _load_meta(self):
        meta_path = self.小说目录 / "细纲_meta.json"
        if meta_path.exists():
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    self._meta = json.load(f)
            except json.JSONDecodeError:
                self._meta = self._build_meta()
        else:
            self._meta = self._build_meta()

    def _build_meta(self) -> dict:
        if self.细纲目录.exists():
            files = list(self.细纲目录.glob("卷*.json"))
            if files:
                volumes = []
                total_chapters = 0
                for f in files:
                    m = re.search(r'卷(\d+)\.json', f.name)
                    if m:
                        vol_num = int(m.group(1))
                        try:
                            with open(f, "r", encoding="utf-8") as fp:
                                data = json.load(fp)
                                chapters = data.get("分章细纲", data.get("chapters", []))
                                if isinstance(chapters, list):
                                    count = len(chapters)
                                    first = chapters[0].get("章号", total_chapters + 1) if chapters else total_chapters + 1
                                    last = chapters[-1].get("章号", first) if chapters else first
                                    volumes.append({
                                        "卷号": vol_num, "文件": f.name,
                                        "章节数": count, "起始章": first, "结束章": last,
                                    })
                                    total_chapters += count
                        except Exception:
                            pass
                volumes.sort(key=lambda x: x["卷号"])
                return {"mode": "split", "总卷数": len(volumes), "总章数": total_chapters,
                        "卷信息": volumes, "last_modified": datetime.now().isoformat()}

        single_path = self.小说目录 / "分章细纲.json"
        if single_path.exists():
            try:
                with open(single_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    chapters = data.get("分章细纲", data.get("chapters", data))
                    if isinstance(chapters, list):
                        return {"mode": "single", "总章数": len(chapters),
                                "last_modified": datetime.now().isoformat()}
            except Exception:
                pass

        return {"mode": "empty", "总章数": 0, "last_modified": datetime.now().isoformat()}

    def _determine_mode(self) -> str:
        if self._mode is None:
            self._mode = self.meta.get("mode", "single")
        return self._mode

    def _load_single(self) -> List[dict]:
        path = self.小说目录 / "分章细纲.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                chapters = data.get("分章细纲", data.get("chapters", data))
                if isinstance(chapters, list):
                    return chapters
        return []

    def _load_volume(self, 卷号: int) -> List[dict]:
        if 卷号 in self._cache:
            return self._cache[卷号]
        path = self.细纲目录 / f"卷{卷号:02d}.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                chapters = data.get("分章细纲", data.get("chapters", data))
                if isinstance(chapters, list):
                    self._cache[卷号] = chapters
                    return chapters
        return []

    def _find_volume_for_chapter(self, 章号: int) -> Optional[int]:
        卷信息 = self.meta.get("卷信息", [])
        for 卷 in 卷信息:
            if 卷["起始章"] <= 章号 <= 卷["结束章"]:
                return 卷["卷号"]
        return None

    def get_chapter(self, 章号: int) -> Optional[dict]:
        """获取指定章节的细纲信息"""
        mode = self._determine_mode()
        if mode == "split":
            卷号 = self._find_volume_for_chapter(章号)
            if 卷号 is None:
                return None
            for ch in self._load_volume(卷号):
                if ch.get("章号") == 章号:
                    return ch
        else:
            for ch in self._load_single():
                if ch.get("章号") == 章号:
                    return ch
        return None

    def get_chapters_in_range(self, 起始章: int, 结束章: int) -> List[dict]:
        """获取指定范围的章节细纲"""
        result = []
        mode = self._determine_mode()
        if mode == "split":
            covered = set()
            for 章号 in range(起始章, 结束章 + 1):
                卷号 = self._find_volume_for_chapter(章号)
                if 卷号:
                    covered.add(卷号)
            for 卷号 in covered:
                for ch in self._load_volume(卷号):
                    if 起始章 <= ch.get("章号", 0) <= 结束章:
                        result.append(ch)
        else:
            for ch in self._load_single():
                if 起始章 <= ch.get("章号", 0) <= 结束章:
                    result.append(ch)
        result.sort(key=lambda x: x.get("章号", 0))
        return result

    def get_all(self, use_cache: bool = True) -> List[dict]:
        """获取所有章节细纲"""
        if self._determine_mode() == "split":
            all_chapters = []
            for 卷 in sorted(self.meta.get("卷信息", []), key=lambda x: x["卷号"]):
                all_chapters.extend(self._load_volume(卷["卷号"]))
            return all_chapters
        else:
            return self._load_single()

    def get_statistics(self) -> dict:
        """获取细纲统计信息"""
        chapters = self.get_all()
        stats = {"总章数": len(chapters), "模式": self._determine_mode()}
        status_counts = {}
        for ch in chapters:
            状态 = ch.get("状态", "未生成")
            status_counts[状态] = status_counts.get(状态, 0) + 1
        stats["状态分布"] = status_counts
        total_target = sum(ch.get("目标字数", ch.get("单章目标字数", 0))
                          for ch in chapters if ch.get("目标字数", ch.get("单章目标字数", 0)) > 0)
        count = sum(1 for ch in chapters if ch.get("目标字数", ch.get("单章目标字数", 0)) > 0)
        stats["平均目标字数"] = round(total_target / count) if count > 0 else 0
        return stats

    def validate(self) -> List[str]:
        """验证细纲数据完整性"""
        errors = []
        chapters = self.get_all()
        chapter_nums = sorted([ch.get("章号") for ch in chapters if ch.get("章号")])
        for i in range(len(chapter_nums) - 1):
            if chapter_nums[i + 1] != chapter_nums[i] + 1:
                errors.append(f"章节编号不连续: 第{chapter_nums[i]}章后缺少第{chapter_nums[i] + 1}章")
        for ch in chapters:
            章号 = ch.get("章号")
            if not ch.get("标题"):
                errors.append(f"第{章号}章缺少标题")
            if not ch.get("核心事件") and not ch.get("事件"):
                errors.append(f"第{章号}章缺少核心事件")
        return errors

    def create_or_update(self, 章号: int, 细纲数据: dict) -> bool:
        """创建或更新指定章节的细纲（支持单文件和多卷模式）"""
        try:
            mode = self._determine_mode()
            if mode == "split":
                卷号 = self._find_volume_for_chapter(章号)
                if 卷号 is None:
                    return False
                path = self.细纲目录 / f"卷{卷号:02d}.json"
                if not path.exists():
                    return False
                with open(path, "r", encoding="utf-8") as f:
                    file_data = json.load(f)
                if "分章细纲" in file_data:
                    chapters = file_data["分章细纲"]
                elif "chapters" in file_data:
                    chapters = file_data["chapters"]
                else:
                    chapters = file_data if isinstance(file_data, list) else []
                updated = False
                for ch in chapters:
                    if ch.get("章号") == 章号:
                        ch.update(细纲数据)
                        updated = True
                        break
                if not updated:
                    chapters.append({"章号": 章号, **细纲数据})
                    chapters.sort(key=lambda x: x.get("章号", 0))
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(file_data, f, ensure_ascii=False, indent=2)
                self._cache.pop(卷号, None)
                self._meta = None
                return True
            else:
                path = self.小说目录 / "分章细纲.json"
                if not path.exists():
                    return False
                with open(path, "r", encoding="utf-8") as f:
                    file_data = json.load(f)
                if "分章细纲" in file_data:
                    chapters = file_data["分章细纲"]
                elif "chapters" in file_data:
                    chapters = file_data["chapters"]
                else:
                    chapters = file_data if isinstance(file_data, list) else []
                updated = False
                for ch in chapters:
                    if ch.get("章号") == 章号:
                        ch.update(细纲数据)
                        updated = True
                        break
                if not updated:
                    chapters.append({"章号": 章号, **细纲数据})
                    chapters.sort(key=lambda x: x.get("章号", 0))
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(file_data, f, ensure_ascii=False, indent=2)
                self._meta = None
                return True
        except Exception:
            return False

    def clear_cache(self):
        """清除缓存"""
        self._cache.clear()

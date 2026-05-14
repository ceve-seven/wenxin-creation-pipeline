"""
LLM调用客户端 — 多通道、可扩展的AI模型调用接口

特性:
- 多通道支持: HTTP API（主通道）、CLI降级、备用模型
- 自动故障切换与重试
- JSON模式输出解析
- 请求超时与流控
- 调用统计与日志
"""

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, Optional, List

# 可选的requests导入
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def _加载模型配置() -> Dict:
    """从模型配置JSON文件读取API密钥等信息"""
    try:
        配置路径 = Path(__file__).resolve().parent.parent / "配置模板" / "模型配置.json"
        if 配置路径.exists():
            with open(配置路径, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


class LLMClient:
    """LLM API 客户端 — 多通道自动切换"""

    def __init__(self, 模型: str = "deepseek-chat", 温度: float = 0.8,
                 最大token: int = 4000, top_p: float = 0.9):
        self.模型 = 模型
        self.温度 = 温度
        self.最大token = 最大token
        self.top_p = top_p

        # 优先从环境变量读取，其次从模型配置文件读取
        self.api_key = os.environ.get("NOVEL_API_KEY", "")
        self.api_base = os.environ.get("NOVEL_API_BASE",
                                        os.environ.get("OPENAI_API_BASE",
                                                        "https://api.deepseek.com/v1"))
        self.备用模型 = os.environ.get("NOVEL_BACKUP_MODEL", "")

        if not self.api_key:
            模型配置 = _加载模型配置()
            API密钥表 = 模型配置.get("API密钥", {})
            self.api_key = API密钥表.get(模型, "") or 模型配置.get("激活的密钥", "")
            if not self.api_key:
                通用密钥 = 模型配置.get("激活的密钥", "")
                if 通用密钥:
                    self.api_key = 通用密钥
        self._调用次数 = 0
        self._失败次数 = 0
        self._调用记录 = []

    @property
    def 调用统计(self) -> Dict[str, Any]:
        return {
            "总调用": self._调用次数,
            "失败": self._失败次数,
            "当前模型": self.模型,
            "备用模型": self.备用模型,
        }

    def generate(self, prompt: str, system: str = "", timeout: int = 300) -> str:
        """调用LLM生成文本，自动使用多通道

        优先级: HTTP API主通道 -> 备用模型 -> hermes CLI降级
        """
        self._调用次数 += 1
        开始时间 = time.time()

        # 主通道: HTTP API
        if self.api_key and HAS_REQUESTS:
            result = self._http_generate(prompt, system, timeout)
            if result is not None:
                self._记录调用(True, time.time() - 开始时间)
                return result

        # 备用模型
        if self.备用模型 and HAS_REQUESTS:
            result = self._http_generate(prompt, system, timeout, 备用=True)
            if result is not None:
                self._记录调用(True, time.time() - 开始时间)
                return result

        # 降级: hermes CLI
        result = self._hermes_generate(prompt, timeout)
        if result is not None:
            self._记录调用(True, time.time() - 开始时间)
            return result

        self._失败次数 += 1
        self._记录调用(False, time.time() - 开始时间)
        return "[生成失败: 无可用的LLM调用通道]"

    def _http_generate(self, prompt: str, system: str, timeout: int,
                       备用: bool = False) -> Optional[str]:
        """HTTP API调用"""
        if not HAS_REQUESTS:
            return None

        model = self.备用模型 if 备用 else self.模型
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            }
            payload = {
                "model": model,
                "messages": messages,
                "temperature": self.温度,
                "max_tokens": self.最大token,
                "top_p": self.top_p,
            }

            resp = requests.post(
                f"{self.api_base}/chat/completions",
                headers=headers, json=payload, timeout=timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

        except requests.exceptions.RequestException as e:
            print(f"  [LLM] HTTP API调用失败 ({'备用' if 备用 else '主'}:{model}): {e}")
            return None

    def _hermes_generate(self, prompt: str, timeout: int) -> Optional[str]:
        """hermes CLI降级调用"""
        try:
            result = subprocess.run(
                ["hermes", "-z", prompt, "--model", f"deepseek/{self.模型}"],
                capture_output=True, text=True, timeout=timeout,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
            return None
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None

    def generate_json(self, prompt: str, system: str = "", timeout: int = 120) -> Dict[str, Any]:
        """调用LLM并解析JSON响应"""
        raw = self.generate(prompt, system, timeout)
        if not raw or raw.startswith("[生成失败"):
            return {"错误": "LLM调用失败", "原始输出": raw[:200] if raw else ""}
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            return json.loads(raw[start:end])
        except (ValueError, json.JSONDecodeError):
            return {"错误": "无法解析JSON", "原始输出": raw[:500]}

    def _记录调用(self, 成功: bool, 耗时: float):
        """记录调用信息"""
        self._调用记录.append({
            "时间": time.strftime("%Y-%m-%d %H:%M:%S"),
            "模型": self.模型,
            "成功": 成功,
            "耗时": round(耗时, 2),
        })
        if len(self._调用记录) > 100:
            self._调用记录 = self._调用记录[-100:]

    def 获取最近调用(self, n: int = 10) -> List[Dict]:
        """获取最近N次调用记录"""
        return self._调用记录[-n:]

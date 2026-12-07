"""第二题 RAG 的路径与模型配置。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "corpus"
STORAGE = ROOT / "storage"
RUNS = ROOT / "runs"

# 真实 Embedding：本地 BGE 中文小模型（fastembed / ONNX）
EMBED_MODEL = "BAAI/bge-small-zh-v1.5"
EMBED_DIM = 512

# 真实生成模型：DeepSeek OpenAI 兼容端点
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

QUESTION = "登录会话的有效期是多少分钟？"

# .env 可能位于仓库根目录或作业目录，按顺序查找。
ENV_CANDIDATES = [
    Path(__file__).resolve().parents[3] / ".env",  # ai-agent-fullstack-project/.env
    ROOT / ".env",
    ROOT.parent / ".env",
]


def load_env() -> dict[str, str]:
    """极简 .env 读取：只返回值，不打印、不落任何日志。"""
    values: dict[str, str] = {}
    for path in ENV_CANDIDATES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def deepseek_settings() -> tuple[str, str, str]:
    env = load_env()
    key = env.get("DEEPSEEK_API_KEY", "")
    base = env.get("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL) or DEEPSEEK_BASE_URL
    model = env.get("DEEPSEEK_MODEL", DEEPSEEK_MODEL) or DEEPSEEK_MODEL
    if not key:
        raise RuntimeError("未找到 DEEPSEEK_API_KEY（请在仓库根目录 .env 中配置）")
    return key, base, model

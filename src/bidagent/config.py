import os

from dotenv import load_dotenv

# 从项目根 .env 加载配置,使 web/CLI 任一入口读取环境变量前都能拿到值
load_dotenv()

# ---- Provider 开关:deepseek / glm(智谱)。用 BIDAGENT_PROVIDER 切换 ----
# 各 provider 的默认端点 + 三档模型(便宜路由 tier1 / 提取 tier2 / 审计判断 tier3)。
# 任一项都可被对应的 BIDAGENT_*_MODEL / BIDAGENT_API_BASE 环境变量覆盖。
_PROVIDERS = {
    "glm": {
        "api_base": "https://open.bigmodel.cn/api/paas/v4",
        "models": {"tier1": "glm-4-flash", "tier2": "glm-4", "tier3": "glm-4-plus"},
    },
    "deepseek": {
        "api_base": "https://api.deepseek.com",
        # DeepSeek 只有 deepseek-chat(通用)和 deepseek-reasoner(推理)。
        # 三档统一用 deepseek-chat(便宜快);tier3 审计判断可用 reasoner,按需切换。
        "models": {"tier1": "deepseek-chat", "tier2": "deepseek-chat", "tier3": "deepseek-chat"},
    },
}

PROVIDER = os.getenv("BIDAGENT_PROVIDER", "glm").lower()
_preset = _PROVIDERS.get(PROVIDER, _PROVIDERS["glm"])

API_BASE = os.getenv("BIDAGENT_API_BASE", _preset["api_base"])
MODEL_MAP = {
    "tier1": os.getenv("BIDAGENT_TIER1_MODEL", _preset["models"]["tier1"]),
    "tier2": os.getenv("BIDAGENT_TIER2_MODEL", _preset["models"]["tier2"]),
    "tier3": os.getenv("BIDAGENT_TIER3_MODEL", _preset["models"]["tier3"]),
}
API_KEY = os.getenv("BIDAGENT_API_KEY", "")
DB_PATH = os.getenv("BIDAGENT_DB_PATH", "bidagent.db")
VECTOR_DIR = os.getenv("BIDAGENT_VECTOR_DIR", ".bidagent_vectors")
CHUNK_MAX_CHARS = 2000
OUTPUT_DIR = os.getenv("BIDAGENT_OUTPUT_DIR", "output")

import os

MODEL_MAP = {
    "tier1": os.getenv("BIDAGENT_TIER1_MODEL", "glm-4-flash"),
    "tier2": os.getenv("BIDAGENT_TIER2_MODEL", "glm-4"),
    "tier3": os.getenv("BIDAGENT_TIER3_MODEL", "glm-4-plus"),
}
API_BASE = os.getenv("BIDAGENT_API_BASE", "https://open.bigmodel.cn/api/paas/v4")
API_KEY = os.getenv("BIDAGENT_API_KEY", "")
DB_PATH = os.getenv("BIDAGENT_DB_PATH", "bidagent.db")
VECTOR_DIR = os.getenv("BIDAGENT_VECTOR_DIR", ".bidagent_vectors")
CHUNK_MAX_CHARS = 2000
OUTPUT_DIR = os.getenv("BIDAGENT_OUTPUT_DIR", "output")

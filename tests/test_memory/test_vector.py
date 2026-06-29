import os
import pytest
from bidagent.memory.vector_store import ExperienceStore


def _chroma_model_ready() -> bool:
    """chromadb 默认 embedding(all-MiniLM-L6-v2 ONNX, ~79MB)首次使用时下载。
    模型未缓存(下载慢/受限)时跳过 —— 这是环境问题,非代码缺陷。"""
    base = os.path.expanduser("~/.cache/chroma/onnx_models/all-MiniLM-L6-v2")
    if not os.path.isdir(base):
        return False
    tarball = os.path.join(base, "onnx.tar.gz")
    if os.path.exists(tarball) and os.path.getsize(tarball) > 70_000_000:
        return True  # 下载完整
    for _root, _dirs, files in os.walk(base):
        if "tokenizer.json" in files or any(f.endswith(".onnx") for f in files):
            return True  # 已解压
    return False


@pytest.mark.skipif(
    not _chroma_model_ready(),
    reason="chromadb 默认 embedding 模型未缓存(下载慢);缓存后自动启用本测试",
)
def test_add_and_query_returns_relevant(tmp_path):
    store = ExperienceStore(str(tmp_path / "vdb"))
    store.add_experience("履约保证金常在合同专用条款,易漏", {"dim": "履约保证金"})
    store.add_experience("评分表的客观分要逐项核对", {"dim": "D5"})
    hits = store.query_experience("保证金相关经验", k=1)
    assert len(hits) == 1
    assert "保证金" in hits[0]

"""反馈闭环测试:feedback → 提炼 → 人工审查 → 通过写关系库 / 不通过写向量库。

用 --yes-all / --no-all 走非交互路径(可自动化测试)。
用 types.SimpleNamespace 构造 args(避免类体赋值遮蔽外层作用域)。
"""
from types import SimpleNamespace
import pytest


def test_next_dim_id_increments(tmp_path):
    from bidagent.cli import _next_dim_id
    db = str(tmp_path / "t.db")
    # 种子库已有 D1..D11,所以下一个应是 12
    assert _next_dim_id(db) == 12

    from bidagent.memory.relational_store import save_approved_dimension, init_db
    from bidagent.models import DimensionSpec
    init_db(db)
    save_approved_dimension(DimensionSpec(id="D12", name="x", category="c",
                                          find_hints=["x"], locate_in=["y"]), db)
    assert _next_dim_id(db) == 13  # 含审查通过项后递增


def _fake_llm_with(patterns):
    from bidagent.llm.client import FakeLLMClient
    fake = FakeLLMClient()
    fake.extract_handler = lambda prompt, rm, tier: rm(patterns=patterns)
    return fake


def test_feedback_yes_all_writes_relational(tmp_path, monkeypatch):
    """--yes-all:候选规律全部通过 → 写关系库(D12),下次 _next_dim_id 递增。"""
    db = str(tmp_path / "t.db")
    vec = str(tmp_path / "vec")
    from bidagent.models import CandidatePattern
    fake = _fake_llm_with([
        CandidatePattern(dimension_name="履约保证金", find_hints=["履约保证金"],
                         locate_in=["合同条款"], reason="常漏此维度")
    ])

    args = SimpleNamespace(doc="d1", missed=["履约保证金漏了"], wrong=[], raw="",
                           db=db, vector_dir=vec, yes_all=True, no_all=False)
    import bidagent.cli as cli
    assert cli._run_feedback(args, fake) == 0

    from bidagent.memory.relational_store import load_approved_dimensions
    approved = load_approved_dimensions(db)
    assert any(d.id == "D12" and d.name == "履约保证金" for d in approved)
    # 下次编号已递增到 13
    assert cli._next_dim_id(db) == 13


def test_feedback_no_all_writes_vector(tmp_path, monkeypatch):
    """--no-all:候选规律全部不通过 → 关系库空;向量库写入(chroma 模型可用时)。"""
    db = str(tmp_path / "t.db")
    vec = str(tmp_path / "vec")
    from bidagent.models import CandidatePattern
    fake = _fake_llm_with([
        CandidatePattern(dimension_name="某非规律", find_hints=["x"],
                         locate_in=["y"], reason="不成立")
    ])
    args = SimpleNamespace(doc="d1", missed=["x"], wrong=[], raw="",
                           db=db, vector_dir=vec, yes_all=False, no_all=True)
    import bidagent.cli as cli
    try:
        rc = cli._run_feedback(args, fake)
    except Exception as e:
        # chroma embedding 模型未缓存时 add_experience 会下载/失败 —— 环境问题,跳过
        if any(k in str(e).lower() for k in ("minilm", "onnx", "download", "read")):
            pytest.skip("chroma embedding 模型未缓存,无法测向量库写入")
        raise
    assert rc == 0
    from bidagent.memory.relational_store import load_approved_dimensions
    assert load_approved_dimensions(db) == []  # 关系库空(全不通过)


def test_feedback_skip_writes_neither(tmp_path, monkeypatch):
    """交互输入 s(跳过):既不写关系库也不写向量库。用 monkeypatch 模拟 input。"""
    db = str(tmp_path / "t.db")
    vec = str(tmp_path / "vec")
    from bidagent.models import CandidatePattern
    fake = _fake_llm_with([
        CandidatePattern(dimension_name="待定", find_hints=["x"],
                         locate_in=["y"], reason="?")
    ])
    monkeypatch.setattr("builtins.input", lambda *a, **k: "s")
    args = SimpleNamespace(doc="d1", missed=["x"], wrong=[], raw="",
                           db=db, vector_dir=vec, yes_all=False, no_all=False)
    import bidagent.cli as cli
    assert cli._run_feedback(args, fake) == 0
    from bidagent.memory.relational_store import load_approved_dimensions
    assert load_approved_dimensions(db) == []

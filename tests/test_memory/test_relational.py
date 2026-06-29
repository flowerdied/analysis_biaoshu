from bidagent.memory.relational_store import init_db, save_approved_dimension, load_approved_dimensions
from bidagent.models import DimensionSpec

def test_save_and_load_approved(tmp_path):
    db = str(tmp_path / "t.db")
    init_db(db)
    spec = DimensionSpec(id="D12", name="履约保证金", category="商务", requirement_type="实质性",
                         find_hints=["履约保证金"], locate_in=["合同条款"])
    save_approved_dimension(spec, db, approved_by="reviewer1")
    loaded = load_approved_dimensions(db)
    assert len(loaded) == 1
    assert loaded[0].id == "D12" and loaded[0].name == "履约保证金"

def test_load_empty_when_no_rows(tmp_path):
    db = str(tmp_path / "t.db")
    init_db(db)
    assert load_approved_dimensions(db) == []

def test_reapprove_overwrites_same_id(tmp_path):
    db = str(tmp_path / "t.db"); init_db(db)
    s1 = DimensionSpec(id="D12", name="履约保证金v1", category="商务", requirement_type="实质性", find_hints=["a"], locate_in=["b"])
    s2 = DimensionSpec(id="D12", name="履约保证金v2", category="商务", requirement_type="评分项", find_hints=["c"], locate_in=["d"])
    save_approved_dimension(s1, db)
    save_approved_dimension(s2, db)
    loaded = load_approved_dimensions(db)
    assert len(loaded) == 1                       # overwrite, NOT duplicate
    assert loaded[0].name == "履约保证金v2"
    assert loaded[0].requirement_type == "评分项"
    assert loaded[0].find_hints == ["c"]

def test_load_multiple_and_field_roundtrip(tmp_path):
    db = str(tmp_path / "t.db"); init_db(db)
    save_approved_dimension(DimensionSpec(id="D12", name="履约保证金", category="商务", requirement_type="实质性",
                         find_hints=["履约保证金", "保函"], locate_in=["合同条款", "专用条款"]), db)
    save_approved_dimension(DimensionSpec(id="D13", name="其他", category="法律", requirement_type="信息性",
                         find_hints=["x"], locate_in=["y"]), db)
    loaded = {d.id: d for d in load_approved_dimensions(db)}
    assert set(loaded.keys()) == {"D12", "D13"}
    assert loaded["D12"].find_hints == ["履约保证金", "保函"]
    assert loaded["D12"].locate_in == ["合同条款", "专用条款"]

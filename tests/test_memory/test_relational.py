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

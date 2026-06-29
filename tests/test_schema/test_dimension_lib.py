from bidagent.schema.dimension_lib import load_dimensions


def test_load_dimensions_has_11():
    dims = load_dimensions()
    assert len(dims) == 11


def test_d8_security_deposit_exists():
    dims = {d.id: d for d in load_dimensions()}
    assert "D8" in dims
    assert dims["D8"].name == "投标保证金"
    assert dims["D8"].requirement_type == "实质性"


def test_every_dim_has_find_hints_and_locate_in():
    for d in load_dimensions():
        assert d.find_hints, f"{d.id} 缺 find_hints"
        assert d.locate_in, f"{d.id} 缺 locate_in"


from bidagent.models import DimensionSpec


def test_load_dimensions_extra_overrides_same_id():
    seed = {d.id: d for d in load_dimensions()}
    override = DimensionSpec(id="D8", name="保证金(覆盖)", category="商务",
                             requirement_type="实质性", find_hints=["x"], locate_in=["y"])
    merged = {d.id: d for d in load_dimensions(extra=[override])}
    assert len(merged) == 11                       # same count — override in place
    assert merged["D8"].name == "保证金(覆盖)"      # seed D8 overridden
    assert merged["D8"].find_hints == ["x"]


def test_load_dimensions_extra_appends_new_id():
    new = DimensionSpec(id="D12", name="履约保证金", category="商务",
                        requirement_type="实质性", find_hints=["履约保证金"], locate_in=["合同条款"])
    merged = load_dimensions(extra=[new])
    assert len(merged) == 12
    assert merged[-1].id == "D12"                  # new id appended at end


def test_load_dimensions_no_extra_returns_seed():
    assert load_dimensions(extra=None) == load_dimensions(extra=[])

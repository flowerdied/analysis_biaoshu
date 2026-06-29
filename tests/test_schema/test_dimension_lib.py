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

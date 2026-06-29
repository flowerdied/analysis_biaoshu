from bidagent.extraction.router import route_chunks_to_dimensions
from bidagent.models import Chunk, DimensionSpec

def _dim(id, hints, locate):
    return DimensionSpec(id=id, name=id, category="x", find_hints=hints, locate_in=locate)

def test_route_by_find_hint():
    dims = [_dim("D2", ["限价"], ["投标人须知"])]
    chunks = [Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="最高限价 100 万")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D2"] == ["c1"]

def test_route_by_section_path():
    dims = [_dim("D5", ["评分"], ["评标办法"])]
    chunks = [Chunk(id="c2", doc_id="d", page_start=2, page_end=2, section_path="评标办法", content="正文")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D5"] == ["c2"]

def test_no_match_returns_empty_list():
    dims = [_dim("D2", ["限价"], ["报价要求"])]
    chunks = [Chunk(id="c3", doc_id="d", page_start=1, page_end=1, content="无关内容")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D2"] == []

def test_route_by_table_type():
    # table chunk matched via table_type being a substring of a locate_in keyword
    dims = [_dim("D5", ["评分"], ["评分标准"])]
    chunks = [Chunk(id="c4", doc_id="d", page_start=1, page_end=1, content="正文无关键词",
                    chunk_type="table", table_type="评分")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D5"] == ["c4"]

def test_one_chunk_routes_to_multiple_dimensions():
    d2 = _dim("D2", ["限价"], ["报价要求"])
    d6 = _dim("D6", ["截止"], ["投标人须知"])
    chunks = [Chunk(id="c5", doc_id="d", page_start=1, page_end=1, content="最高限价 与 投标截止时间")]
    r = route_chunks_to_dimensions(chunks, [d2, d6])
    assert r["D2"] == ["c5"]
    assert r["D6"] == ["c5"]

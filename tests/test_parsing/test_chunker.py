from bidagent.parsing.chunker import looks_like_table, split_chunks
from bidagent.models import Chunk

def test_looks_like_table_true():
    md = "| 项 | 权重 |\n|---|---|\n| 技术 | 40 |\n| 价格 | 30 |"
    assert looks_like_table(md) is True

def test_looks_like_table_false():
    assert looks_like_table("普通段落文字,没有竖线。") is False

def test_split_chunks_preserves_page_and_keeps_under_max():
    long_text = "段落。\n" * 500  # no paragraph breaks, only single newlines
    c = Chunk(id="c1", doc_id="d1", page_start=2, page_end=2, content=long_text)
    out = split_chunks([c], max_chars=300)
    assert len(out) > 1
    assert all(o.page_start == 2 and o.page_end == 2 for o in out)
    assert all(len(o.content) <= 300 for o in out)

def test_split_chunks_short_unchanged():
    c = Chunk(id="c1", doc_id="d1", page_start=1, page_end=1, content="短")
    assert split_chunks([c], max_chars=300) == [c]

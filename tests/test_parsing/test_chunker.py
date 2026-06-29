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

def test_split_hard_wraps_unbroken_long_line():
    # a single line with NO newlines at all, longer than max_chars → must hard-wrap, every piece <= max
    line = "段" * 1000
    c = Chunk(id="c1", doc_id="d1", page_start=5, page_end=5, content=line)
    out = split_chunks([c], max_chars=100)
    assert len(out) == 10                      # 1000 / 100
    assert all(len(o.content) <= 100 for o in out)
    assert all(o.page_start == 5 for o in out)
    # nothing lost: concatenating the pieces reconstructs the original
    assert "".join(o.content for o in out) == line

def test_split_paragraph_tier():
    # multiple \n\n-separated paragraphs whose TOTAL exceeds max but each fits → splits on \n\n
    paras = "第一段内容。" * 50 + "\n\n" + "第二段内容。" * 50  # each para ~250 chars, total ~500
    c = Chunk(id="c1", doc_id="d1", page_start=1, page_end=1, content=paras)
    out = split_chunks([c], max_chars=300)
    assert len(out) >= 2
    assert all(len(o.content) <= 300 for o in out)
    # both paragraph tokens survive somewhere in the output
    joined = "".join(o.content for o in out)
    assert "第一段内容。" in joined and "第二段内容。" in joined

def test_fidelity_under_whitespace_normalization():
    # split_chunks may change whitespace; verify a quote still matches after whitespace normalization
    # (mirrors the critic's _normalize: remove all whitespace then substring-check)
    def normalize(s):
        return "".join(s.split())
    original = "投标人须知\n最高限价 100 万元\n" * 100   # ~3000 chars, single \n separators
    c = Chunk(id="c1", doc_id="d1", page_start=1, page_end=1, content=original)
    out = split_chunks([c], max_chars=200)
    assert len(out) > 1
    # a quote drawn from the ORIGINAL text must be a substring of SOME output chunk after normalization
    quote = "最高限价 100 万元"
    assert any(normalize(quote) in normalize(o.content) for o in out)

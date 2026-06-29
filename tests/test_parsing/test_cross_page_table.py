"""跨页表格合并 + 表格原子化(不切)测试。

用合成的 Chunk 对象直接测合并逻辑,不依赖 PDF 文本抽取(抽取会重排行序,
不适合测跨页合并这种行级判断)。
"""
from bidagent.parsing.pdf_digital import _merge_cross_page_tables, _is_table_continuation
from bidagent.parsing.chunker import split_chunks
from bidagent.models import Chunk


def _tbl(doc_id, page_start, page_end, content):
    return Chunk(id=f"{doc_id}-p{page_start}", doc_id=doc_id,
                 page_start=page_start, page_end=page_end,
                 content=content, chunk_type="table")


def _txt(doc_id, page, content):
    return Chunk(id=f"{doc_id}-p{page}", doc_id=doc_id,
                 page_start=page, page_end=page,
                 content=content, chunk_type="text")


# ---- _is_table_continuation ----

def test_continuation_detected_when_prev_ends_table_and_cur_starts_separator():
    prev = "| a | b |\n|---|---|\n| 1 | 2 |"
    cur = "|---|---|\n| 3 | 4 |"   # 续表:以表头分隔行开头
    assert _is_table_continuation(cur, prev) is True

def test_continuation_detected_when_cur_starts_data_row():
    prev = "| a | b |\n| 1 | 2 |"
    cur = "| 3 | 4 |\n| 5 | 6 |"   # 续表:以数据行开头
    assert _is_table_continuation(cur, prev) is True

def test_no_continuation_when_cur_is_narrative():
    prev = "| a | b |\n| 1 | 2 |"
    assert _is_table_continuation("正文段落,不是表", prev) is False

def test_no_continuation_when_prev_not_table():
    assert _is_table_continuation("| 1 | 2 |", "一段正文结尾。") is False


# ---- _merge_cross_page_tables ----

def test_merge_two_page_table_into_one():
    c1 = _tbl("d", 1, 1, "| a | b |\n|---|---|\n| 1 | 2 |")
    c2 = _tbl("d", 2, 2, "|---|---|\n| 3 | 4 |")  # 续表
    out = _merge_cross_page_tables([c1, c2])
    assert len(out) == 1
    assert out[0].page_start == 1 and out[0].page_end == 2  # 跨页范围
    assert "| 1 | 2 |" in out[0].content and "| 3 | 4 |" in out[0].content

def test_merge_skipped_between_table_and_text():
    c1 = _tbl("d", 1, 1, "| a | b |\n| 1 | 2 |")
    c2 = _txt("d", 2, "正文页,不是表")             # 文本,不合并
    c3 = _tbl("d", 3, 3, "| 5 | 6 |")              # 表,但前一个不是表 → 不合并
    out = _merge_cross_page_tables([c1, c2, c3])
    assert len(out) == 3  # 三个都不合并

def test_merge_chain_three_pages():
    c1 = _tbl("d", 1, 1, "| a | b |\n|---|---|\n| 1 | 2 |")
    c2 = _tbl("d", 2, 2, "| 3 | 4 |")
    c3 = _tbl("d", 3, 3, "| 5 | 6 |")
    out = _merge_cross_page_tables([c1, c2, c3])
    assert len(out) == 1
    assert out[0].page_start == 1 and out[0].page_end == 3


# ---- 表格原子化(split_chunks 不切表格)----

def test_split_chunks_keeps_table_atomic():
    rows = ["| h1 | h2 |", "|---|---|"] + [f"| {i} | {i*10} |" for i in range(1, 500)]
    long_table = "\n".join(rows)  # 远超 max_chars
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1,
              content=long_table, chunk_type="table")
    out = split_chunks([c], max_chars=300)
    assert len(out) == 1, "表格 chunk 应保持原子,不切分"
    assert out[0].content == long_table  # 完整保留

def test_split_chunks_still_splits_text():
    # 文本 chunk 仍按硬上限切(回归保护)
    long_text = "段落内容。" * 200
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1,
              content=long_text, chunk_type="text")
    out = split_chunks([c], max_chars=300)
    assert len(out) > 1
    assert all(len(o.content) <= 300 for o in out)

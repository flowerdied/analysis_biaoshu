"""Chunking utilities: table-shape detection and long-content splitting.

NOTE on fidelity: split_chunks() may normalize whitespace in the content it
emits (newlines can become \\n\\n, leading/trailing whitespace stripped). It does
NOT drop any non-whitespace characters. Downstream verbatim-substring checks
(e.g. the critic's evidence verification) must normalize whitespace before
comparing — which they do. Quote-extraction and verification both read the same
chunk.content, so they stay consistent.
"""
from bidagent.models import Chunk
from bidagent.config import CHUNK_MAX_CHARS

def looks_like_table(text: str) -> bool:
    """Heuristic: detects MARKDOWN pipe tables (our parsers emit these). Space-aligned tables without '|' are NOT detected."""
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    pipe_lines = sum(1 for ln in lines if "|" in ln)
    return pipe_lines >= max(2, len(lines) // 2)

def split_chunks(chunks: list[Chunk], max_chars: int = CHUNK_MAX_CHARS) -> list[Chunk]:
    """Split over-long TEXT chunks so each output content <= max_chars (hard cap).

    Page/section metadata preserved on every derived chunk. TABLE chunks are kept
    ATOMIC (never split) — splitting a markdown table mid-row breaks its structure
    and corrupts downstream extraction. Assumes single-pass chunking (the pipeline
    calls it once); do not re-split already-split chunks.
    """
    out: list[Chunk] = []
    for ch in chunks:
        if ch.chunk_type == "table":
            out.append(ch)  # 表格原子化:不切(即便超长),保住表结构
            continue
        if len(ch.content) <= max_chars:
            out.append(ch)
            continue
        seq = 0
        cur, cur_len = "", 0
        for leaf in _leaves(ch.content, max_chars):
            leaf = leaf.strip()
            if not leaf:
                continue
            if cur and cur_len + len(leaf) + 2 > max_chars:
                seq += 1
                out.append(_derive(ch, seq, cur))
                cur, cur_len = "", 0
            cur = leaf if not cur else f"{cur}\n\n{leaf}"
            cur_len = len(cur)
        if cur.strip():
            seq += 1
            out.append(_derive(ch, seq, cur))
    return out

def _leaves(text: str, max_chars: int):
    """Yield text units each <= max_chars. Degrade: \n\n -> \n -> hard char-wrap."""
    for para in text.split("\n\n"):
        if len(para) <= max_chars:
            yield para
            continue
        for line in para.split("\n"):
            if len(line) <= max_chars:
                yield line
                continue
            for i in range(0, len(line), max_chars):
                yield line[i:i + max_chars]

def _derive(parent: Chunk, seq: int, content: str) -> Chunk:
    return Chunk(
        id=f"{parent.id}-{seq}",
        doc_id=parent.doc_id,
        page_start=parent.page_start,
        page_end=parent.page_end,
        section_path=parent.section_path,
        content=content,
        chunk_type=parent.chunk_type,
        table_type=parent.table_type,
    )

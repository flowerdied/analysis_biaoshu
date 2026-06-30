"""Word (.docx) parser.

Word has no stable native page numbers (pagination is renderer-dependent), so
section_path (heading path) is used as the primary locator and page_start/
page_end use sequential chunk numbering (1, 2, 3...) to give users a rough
position reference within the document.

python-docx can ONLY read OOXML .docx, NOT legacy binary .doc. Legacy .doc is
rejected up-front with a clear error so callers don't hit an opaque failure
inside Document().
"""
from pathlib import Path
from docx import Document

from bidagent.models import Chunk


def parse_docx(path: str, doc_id: str) -> list[Chunk]:
    # Legacy .doc guard: must run BEFORE Document(path), which raises an opaque
    # error on OLE2 binary files. The router maps both .doc and .docx to this
    # function, so we need to reject .doc explicitly here.
    if Path(path).suffix.lower() == ".doc":
        raise ValueError(
            "legacy .doc not supported (python-docx reads only .docx); "
            "convert to .docx first (e.g. LibreOffice: soffice --convert-to docx)"
        )

    doc = Document(path)
    chunks: list[Chunk] = []
    section_stack: list[str] = []
    buf: list[str] = []
    seq = 0

    def flush():
        nonlocal seq
        if not buf:
            return
        content = "\n".join(buf).strip()
        buf.clear()
        if not content:
            return
        seq += 1
        chunks.append(Chunk(
            id=f"{doc_id}-{seq}",
            doc_id=doc_id,
            page_start=seq, page_end=seq,  # docx 无原生页码，用段落块序号定位
            section_path=" / ".join(section_stack),
            content=content,
            chunk_type="text",
        ))

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "").lower()
        if "heading" in style or style.startswith("title"):
            flush()
            # TODO(i18n): digit extraction mis-levels renamed/localized heading styles with no
            # digit (defaults to level 1). Stock "标题 N"/"Heading N" styles work. Consider
            # reading the paragraph's XML outline level as a fallback.
            level = int("".join(filter(str.isdigit, para.style.name)) or "1")
            section_stack = section_stack[:level - 1] + [text]
        else:
            buf.append(text)
    flush()

    # Each table as its own chunk
    # TODO(fidelity): tables are stamped with the FINAL heading's section_path, not the
    # heading they actually sit under. Fix later by interleaving paragraphs+tables via a
    # single pass over doc.element.body in document order. (Router has content/table_type
    # fallback signals, so impact is limited for now.)
    for table in doc.tables:
        rows = [" | ".join(c.text.strip() for c in row.cells) for row in table.rows]
        md = "\n".join(rows)
        if not md.strip():
            continue
        seq += 1
        chunks.append(Chunk(
            id=f"{doc_id}-tbl{seq}",
            doc_id=doc_id,
            page_start=seq, page_end=seq,  # docx 无原生页码，用表格序号定位
            section_path=" / ".join(section_stack),
            content=md,
            chunk_type="table",
        ))
    return chunks

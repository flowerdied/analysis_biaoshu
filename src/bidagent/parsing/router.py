from pathlib import Path
from bidagent.models import Chunk

def detect_type(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in (".doc", ".docx"):
        return "docx"
    if ext in (".xls", ".xlsx"):
        return "xlsx"
    raise ValueError(f"不支持的文件类型: {ext}")

def parse_file(path: str, doc_id: str, *, enable_ocr: bool = False) -> list[Chunk]:
    """按类型路由到对应解析器。"""
    kind = detect_type(path)
    if kind == "pdf":
        from bidagent.parsing.pdf_digital import is_scanned_pdf, parse_digital_pdf
        if enable_ocr and is_scanned_pdf(path):
            from bidagent.parsing.pdf_scanned import parse_scanned_pdf
            return parse_scanned_pdf(path, doc_id)
        return parse_digital_pdf(path, doc_id)
    if kind == "docx":
        if Path(path).suffix.lower() == ".doc":
            from bidagent.parsing.office_convert import convert_to
            import tempfile
            tmpdir = tempfile.mkdtemp(prefix="bidagent_doc_")
            converted = convert_to(path, "docx", tmpdir)
            from bidagent.parsing.docx_parser import parse_docx
            return parse_docx(converted, doc_id)
        from bidagent.parsing.docx_parser import parse_docx
        return parse_docx(path, doc_id)
    if kind == "xlsx":
        if Path(path).suffix.lower() == ".xls":
            from bidagent.parsing.xls_parser import parse_xls
            return parse_xls(path, doc_id)
        from bidagent.parsing.xlsx_parser import parse_xlsx
        return parse_xlsx(path, doc_id)
    raise ValueError(f"无法解析: {kind}")

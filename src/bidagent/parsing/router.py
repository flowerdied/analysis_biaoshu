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
        # Word 没有原生页码，先转 PDF 再用 PDF 解析器，获得真实页码定位。
        from bidagent.parsing.office_convert import convert_to
        from bidagent.parsing.pdf_digital import parse_digital_pdf
        import tempfile
        ext = Path(path).suffix.lower()
        try:
            tmpdir = tempfile.mkdtemp(prefix="bidagent_doc2pdf_")
            pdf_path = convert_to(path, "pdf", tmpdir)
            return parse_digital_pdf(pdf_path, doc_id)
        except Exception:
            # 旧版二进制 .doc 必须经 LibreOffice 转换（python-docx 读不了）。
            # 此时不能降级——应让 convert_to 的可操作错误（“请安装 LibreOffice”）
            # 直接抛给用户，而不是吞掉后降级到 parse_docx 报一条没用的
            # “legacy .doc not supported”。
            if ext == ".doc":
                raise
            # .docx 转换失败可降级到 python-docx 直读（仅丢失页码）。
            import logging
            logging.getLogger(__name__).warning(
                "DOCX→PDF 转换失败，降级到原始 DOCX 解析（无页码）: %s", path, exc_info=True
            )
            from bidagent.parsing.docx_parser import parse_docx
            return parse_docx(path, doc_id)
    if kind == "xlsx":
        if Path(path).suffix.lower() == ".xls":
            from bidagent.parsing.xls_parser import parse_xls
            return parse_xls(path, doc_id)
        from bidagent.parsing.xlsx_parser import parse_xlsx
        return parse_xlsx(path, doc_id)
    raise ValueError(f"无法解析: {kind}")

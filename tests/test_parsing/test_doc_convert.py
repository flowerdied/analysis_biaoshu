import pytest
from pathlib import Path
from bidagent.parsing import office_convert
from bidagent.parsing.office_convert import find_soffice, convert_to
from bidagent.parsing.router import parse_file

SAMPLE_DOC = "江西同益高分子产业园装修工程项目招标文件-2024-5-10.doc"


def test_convert_raises_clear_error_when_soffice_missing(monkeypatch):
    monkeypatch.setattr(office_convert, "find_soffice", lambda: None)
    with pytest.raises(RuntimeError, match="LibreOffice"):
        convert_to("anything.doc", "docx", "/tmp/_nope")


@pytest.mark.skipif(find_soffice() is None,
                    reason="LibreOffice (soffice) 未安装 —— 装好后自动启用 .doc 转换测试")
def test_doc_real_conversion_via_soffice(tmp_path):
    if not Path(SAMPLE_DOC).exists():
        pytest.skip("样本 .doc 不在项目根目录")
    out = convert_to(SAMPLE_DOC, "docx", str(tmp_path))
    assert Path(out).exists() and out.endswith(".docx")
    from bidagent.parsing.docx_parser import parse_docx
    chunks = parse_docx(out, "sample")
    assert len(chunks) >= 1
    assert any("招" in c.content or "标" in c.content or "投" in c.content for c in chunks)


@pytest.mark.skipif(find_soffice() is None,
                    reason="LibreOffice (soffice) 未安装 —— 装好后自动启用 .doc 端到端测试")
def test_router_parses_doc_end_to_end(tmp_path):
    if not Path(SAMPLE_DOC).exists():
        pytest.skip("样本 .doc 不在项目根目录")
    chunks = parse_file(SAMPLE_DOC, "sample")
    assert len(chunks) >= 1

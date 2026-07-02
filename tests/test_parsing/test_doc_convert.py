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


def test_router_doc_raises_libreoffice_error_when_soffice_missing(monkeypatch, tmp_path):
    """.doc 在缺 LibreOffice 时，parse_file 应直接抛出 convert_to 的可操作错误
    （引导用户安装 LibreOffice），而不是吞掉后降级到 parse_docx —— 后者对 .doc
    只会报一条没用的 'legacy .doc not supported'。"""
    from bidagent.parsing import office_convert, docx_parser

    monkeypatch.setattr(office_convert, "find_soffice", lambda: None)

    # 守卫：若代码错误地降级到 parse_docx，立即让测试失败并说明原因
    def _fail_if_fallback(*args, **kwargs):
        raise AssertionError("不应降级到 parse_docx：.doc 缺 LibreOffice 时应直接抛转换错误")
    monkeypatch.setattr(docx_parser, "parse_docx", _fail_if_fallback)

    fake_doc = tmp_path / "sample.doc"
    fake_doc.write_bytes(b"fake legacy doc binary")

    with pytest.raises(RuntimeError, match="LibreOffice"):
        parse_file(str(fake_doc), "docid")


def test_router_docx_still_falls_back_when_conversion_fails(monkeypatch, tmp_path):
    """相反契约：.docx 转换失败时仍应降级到 parse_docx（python-docx 能读 .docx），
    修复 .doc 时不能误伤这条合法的降级路径。"""
    from bidagent.parsing import office_convert, docx_parser

    monkeypatch.setattr(office_convert, "find_soffice", lambda: None)
    # 模拟降级成功：parse_docx 被调用并返回空列表
    called = {"n": 0}

    def _stub_parse_docx(path, doc_id):
        called["n"] += 1
        return []

    monkeypatch.setattr(docx_parser, "parse_docx", _stub_parse_docx)

    fake_docx = tmp_path / "sample.docx"
    fake_docx.write_bytes(b"fake docx")

    chunks = parse_file(str(fake_docx), "docid")
    assert chunks == []
    assert called["n"] == 1, ".docx 转换失败时应降级调用 parse_docx"

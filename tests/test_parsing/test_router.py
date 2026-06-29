import pytest
from bidagent.parsing.router import detect_type

def test_detect_pdf():
    assert detect_type("a/b.pdf") == "pdf"

def test_detect_docx():
    assert detect_type("spec.docx") == "docx"

def test_detect_xlsx():
    assert detect_type("data.xlsx") == "xlsx"

def test_detect_unsupported():
    with pytest.raises(ValueError):
        detect_type("readme.txt")

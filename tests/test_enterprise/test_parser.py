from bidagent.enterprise.enterprise_parser import (
    parse_enterprise_file, _guess_capability_type,
)
from bidagent.models import EnterpriseCapability


def test_guess_capability_type_qualification():
    assert _guess_capability_type("建筑装修装饰工程专业承包壹级资质") == "资质"
    assert _guess_capability_type("建筑工程施工总承包特级") == "资质"


def test_guess_capability_type_personnel():
    assert _guess_capability_type("项目经理张三 一级注册建造师 社保") == "人员"


def test_guess_capability_type_performance():
    assert _guess_capability_type("项目名称:某工业园装修工程 合同金额500万 已竣工") == "业绩"


def test_guess_capability_type_finance():
    assert _guess_capability_type("注册资本5000万元 总资产") == "财务"


def test_parse_enterprise_file_returns_list():
    # 用一份空/最小文件验证函数签名可调用且不崩(无真实企业文件时返回空列表)
    import tempfile
    import fitz
    p = tempfile.mktemp(suffix=".pdf")
    d = fitz.open(); d.new_page(); d.save(p); d.close()
    caps = parse_enterprise_file(p, "test")
    assert isinstance(caps, list)
    # 空白 PDF 不应有企业能力条目

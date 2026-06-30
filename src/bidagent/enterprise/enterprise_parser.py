"""企业资质文件解析:把企业文件(PDF/Word/Excel)转成 EnterpriseCapability 列表。

复用现有parsing层(chunk→结构化提取),但prompt聚焦企业能力维度(资质/人员/业绩/财务)。
"""
from bidagent.models import EnterpriseCapability
from bidagent.parsing.router import parse_file
from bidagent.parsing.chunker import split_chunks


def parse_enterprise_file(path: str, doc_id: str = "ent") -> list[EnterpriseCapability]:
    """解析一份企业文件,返回从该文件直接能识别到的企业能力条目。

    当前版本:从文件名/章节/表格做启发式分类,后续版本接 LLM 结构化提取。
    返回的 capability 条目供下游匹配引擎使用。
    """
    chunks = split_chunks(parse_file(path, doc_id))
    capabilities: list[EnterpriseCapability] = []

    for ch in chunks:
        # 启发式:从 chunk 内容猜测 type
        cap_type = _guess_capability_type(ch.content)
        if cap_type == "其他":
            # 跳过无明显企业能力信号的 chunk
            continue

        capabilities.append(EnterpriseCapability(
            type=cap_type,
            name=_guess_name(ch.content, cap_type),
            detail=ch.content[:300],
            source_file=path,
            chunk_id=ch.id,
        ))

    return capabilities


def _guess_capability_type(content: str) -> str:
    """从内容猜测企业能力类型。"""
    content = content.lower()
    if any(kw in content for kw in ["项目经理", "注册建造师", "工程师", "安全生产考核", "社保", "职称"]):
        return "人员"
    if any(kw in content for kw in ["资质", "承包", "壹级", "贰级", "特级", "一级", "二级", "甲级", "许可"]):
        return "资质"
    if any(kw in content for kw in ["合同", "项目名称", "竣工", "签约", "委托方", "甲方", "业绩证明"]):
        return "业绩"
    if any(kw in content for kw in ["资产", "负债", "利润", "营收", "审计报告", "注册资本"]):
        return "财务"
    return "其他"


def _guess_name(content: str, cap_type: str) -> str:
    """从 chunk 前 100 个字符中提取一个粗略名称。"""
    head = content.strip()[:100]
    if "\n" in head:
        head = head.split("\n")[0]
    return head.strip()

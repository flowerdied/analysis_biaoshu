"""从分析结果提炼标准。"""
from fastapi import APIRouter, Request, HTTPException
import re

router = APIRouter(prefix="/api/standards", tags=["standards"])


@router.post("/extract")
async def extract_standards(body: dict, request: Request):
    """从分析报告的维度中提炼'当...应...'标准。"""
    dimensions = body.get("dimensions", []) or []
    hidden = body.get("hidden_dimensions", []) or []

    items = []
    for d in dimensions[:15]:
        if d.get("found"):
            items.append(f"维度 [{d.get('dimension_name', '')}]: 标书要求={d.get('value', '')}")
    for h in hidden[:5]:
        items.append(f"隐藏要求 [{h.get('dimension_name', '')}]: {h.get('value', '')}")

    if not items:
        return {"standards": []}

    prompt = (
        "你是标书分析专家。你的任务不是复述标书的维度内容,而是提炼'读标书的方法论标准'。\n\n"
        "请不要提取具体的数值/金额/等级——那些是一次性的事实,不是可复用的标准。\n"
        "你应该提炼的是**过程性规律**,例如:\n"
        "- 当招标文件多处出现同一要求(如保证金、有效期)时,应交叉比对是否有额外处罚或例外说明\n"
        "- 当评分标准中出现'否决'或'废标'字眼时,应提取所有相关条款并逐条标注风险等级\n"
        "- 当合同条款中的付款节点与进度计划的时间线不一致时,应标注为潜在履约风险\n\n"
        "每条标准的格式为:'当[条件/情况],应[怎么做/行动]'。\n"
        "最多提炼 5 条,只保留真正有复用价值的规律。\n"
        "每条给出来源(source)和分类(category)。\n\n"
        "以下本次分析中发现的维度(供参考,不要逐条复述):\n"
        + "\n".join(items) + "\n\n"
        "请直接输出标准,每条一行,格式:'当...,应...。'(来源:xxx,分类:xxx)"
    )

    llm = request.app.state.llm
    if not llm:
        raise HTTPException(503, "LLM 未配置")

    text = llm.complete(prompt, tier="tier3")

    standards = []
    for line in text.split("\n"):
        line = line.strip()
        if "当" in line and "应" in line and len(line) > 10:
            source_m = re.search(r"来源[:：](.+?)(?:[,，)]|$)", line)
            cat_m = re.search(r"分类[:：](.+?)(?:[,，)]|$)", line)
            standard_text = line
            # 剥离元信息得到纯标准文本
            for pat in [r"\s*\(来源.+$", r"\s*（来源.+$"]:
                standard_text = re.sub(pat, "", standard_text)
            for pat in [r"\s*\(分类.+$", r"\s*（分类.+$"]:
                standard_text = re.sub(pat, "", standard_text)
            standard_text = standard_text.strip().rstrip("。,，;；")
            standards.append({
                "standard": standard_text,
                "source": (source_m.group(1) if source_m else "").strip().rstrip(")）"),
                "category": (cat_m.group(1) if cat_m else "").strip().rstrip(")）") or "风险",
            })

    return {"standards": standards}

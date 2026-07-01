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
        "你是招标分析专家。请从下面的标书分析结果中提炼出可复用的'当...应...'标准。\n"
        "每条标准的格式为:'当[情况/条件],应[怎么做/要求]'。\n"
        "只提炼确实有价值的规律,不要臆造。每条给出来源(source)和分类(category)。\n\n"
        + "\n".join(items) + "\n\n"
        "请直接输出标准列表,每条一行,格式:'当...,应...。'(来源:xxx,分类:xxx)"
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

"""经验知识库 CRUD API。"""
import os
import json, logging, re
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from backend.schemas import ExperienceItem, ExperienceCreate, ExperienceUpdate

class _ExtractStandardsRequest(BaseModel):
    task_id: str = ""

class _BatchSaveRequest(BaseModel):
    ids: list[str] = Field(default_factory=list)
from bidagent.memory.vector_store import ExperienceStore
from bidagent.memory.auto_experience_store import AutoExperienceStore
from bidagent.config import VECTOR_DIR
from bidagent.models import ExperienceStandard

router = APIRouter(prefix="/api/experience", tags=["experience"])
logger = logging.getLogger(__name__)


def _store(request: Request) -> ExperienceStore:
    persist_dir = VECTOR_DIR or ".bidagent_vectors"
    os.makedirs(persist_dir, exist_ok=True)
    return ExperienceStore(persist_dir)

@router.get("", response_model=list[ExperienceItem])
async def list_experience(request: Request, category: str | None = None, search: str = ""):
    return [
        ExperienceItem(**e.model_dump())
        for e in _store(request).list_all(category=category, search=search)
    ]

@router.get("/{exp_id}", response_model=ExperienceItem)
async def get_experience(exp_id: str, request: Request):
    entry = _store(request).get_by_id(exp_id)
    if not entry:
        raise HTTPException(404, "不存在")
    return ExperienceItem(**entry.model_dump())

@router.post("", response_model=ExperienceItem)
async def create_experience(body: ExperienceCreate, request: Request):
    entry = ExperienceStandard(
        standard=body.standard,
        source=body.source or "",
        category=body.category or "",
        tags=body.tags or [],
    )
    result = _store(request).add(entry)
    return ExperienceItem(**result.model_dump())

@router.put("/{exp_id}", response_model=ExperienceItem)
async def update_experience(exp_id: str, body: ExperienceUpdate, request: Request):
    entry = _store(request).get_by_id(exp_id)
    if not entry:
        raise HTTPException(404, "不存在")
    if body.standard is not None: entry.standard = body.standard
    if body.source is not None: entry.source = body.source
    if body.category is not None: entry.category = body.category
    if body.tags is not None: entry.tags = body.tags
    result = _store(request).update(entry)
    return ExperienceItem(**result.model_dump()) if result else None

@router.delete("/{exp_id}")
async def delete_experience(exp_id: str, request: Request):
    if not _store(request).delete(exp_id):
        raise HTTPException(404, "不存在")
    return {"ok": True}


# ── 从自动经验提炼标准 ──

@router.post("/extract-standards")
async def extract_standards(request: Request, body: _ExtractStandardsRequest):
    """LLM 读取自动经验库 → 提炼结构化标准 → 写入 experience.db → 返回前端审核。"""
    task_id = body.task_id
    llm = request.app.state.llm
    if llm is None:
        raise HTTPException(500, "LLM 未配置")

    # 1) 读取自动经验（task_id 匹配或全部）
    auto_store = AutoExperienceStore(VECTOR_DIR)
    if task_id:
        raws = auto_store.list_by_task(task_id)
        if not raws:
            raws = auto_store.list_by_source("post-analysis", limit=20)
    else:
        raws = auto_store.list_by_source("post-analysis", limit=20)

    if not raws:
        return {"standards": [], "message": "没有可提炼的自动经验"}

    # 2) LLM 提炼
    exp_text = "\n".join(f"{i+1}. {r['text']}" for i, r in enumerate(raws))
    prompt = (
        "你是标书分析专家。下面是从历次分析中自动总结的经验。\n"
        "请从中提炼出【可复用的审核标准】，每条用\"当...应...\"的句式描述，同时给出结构化字段。\n"
        "只输出确有规律的内容，不要臆造。\n\n"
        f"【自动经验】\n{exp_text}\n\n"
        "请以 JSON 数组格式输出，每个元素包含：\n"
        '- standard: "当...应..."格式的标准文本（如"当投标文件涉及多个工期节点时，应逐项核对起止日期的一致性"）\n'
        '- dimension_name: 维度名\n'
        '- find_hints: 标志词列表\n'
        '- locate_in: 应检查的章节列表\n'
        '- reason: 提炼理由\n'
        '[{"standard": "当...应...", "dimension_name": "...", "find_hints": [...], "locate_in": [...], "reason": "..."}]'
    )

    try:
        text = llm.complete(prompt, tier="tier2")
    except Exception as e:
        raise HTTPException(500, f"LLM 调用失败: {e}")

    # 3) 解析
    try:
        m = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL)
        data = json.loads(m.group(1) if m else text)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(500, f"LLM 输出无法解析: {text[:300]}")

    if not isinstance(data, list) or len(data) == 0:
        return {"standards": [], "message": "未提炼出标准"}

    # 4) 写入 experience.db（暂不同步 ChromaDB，等用户确认保存）
    store = _store(request)
    saved = []
    for item in data:
        if not isinstance(item, dict) or "standard" not in item:
            continue
        entry = ExperienceStandard(
            standard=item.get("standard", ""),           # "当...应..." 文本
            source=f"auto-extract (task={task_id})" if task_id else "auto-extract",
            category="",
            tags=item.get("find_hints", []),
        )
        # 结构化字段压缩存入 standard 的备用区（供后续解析），前端只展示 standard 文本
        entry.standard = item.get("standard", "")
        result = store.add(entry, sync_chroma=False)  # 不同步 Chroma，等用户点保存
        # 返回时附加结构化信息给前端
        d = result.model_dump()
        d["dimension_name"] = item.get("dimension_name", "")
        d["find_hints"] = item.get("find_hints", [])
        d["locate_in"] = item.get("locate_in", [])
        d["reason"] = item.get("reason", "")
        saved.append(d)

    return {"standards": saved, "message": f"已提炼 {len(saved)} 条标准，请审核后保存到知识库"}


@router.post("/batch-save")
async def batch_save_to_knowledge(request: Request, body: _BatchSaveRequest):
    """用户确认：将选中的标准同步到 ChromaDB 经验知识库。"""
    ids = body.ids
    if not ids:
        raise HTTPException(400, "请提供要保存的标准 ID 列表")

    store = _store(request)
    count = 0
    for exp_id in ids:
        entry = store.get_by_id(exp_id)
        if entry:
            # 用 sync_chroma=True 重新写入，触发 ChromaDB 同步
            store.add(entry, sync_chroma=True)
            count += 1

    return {"ok": True, "saved": count}

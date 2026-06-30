# 标书分析智能体 Step 2 实现计划(隐藏应标要求)

> Step 2 的核心不是新增 LLM 调用,而是**让智能体拥有"法规+经验"知识**,从已提取的显式要求中推断出标书没写但法条/案例强制要求的隐藏应标项。

**Goal:** 在 audit 之后增加独立的 `inferring` 阶段——用法规库规则匹配 + 经验库 RAG,生成 grounded(每条约引到法条/案例)的隐藏应标要求,追加到报告。

**Architecture:** 纯知识驱动(不额外调 LLM 做推理)。法规库 = YAML 种子 + SQLite 扩展(同维度库模式)。推理引擎 = 规则触发(条件→隐藏要求 + 法条溯源) + 向量经验 RAG。在 pipeline 中作为 audit 之后的独立阶段。

**Spec:** `docs/superpowers/specs/2026-06-26-bid-analysis-agent-design.md` 第 4.5 节。

---

## 文件结构(新增/修改)

```
src/bidagent/
├── models.py                          # 🔧 加 RegulationRule 模型
├── regulations/
│   ├── __init__.py                    # 🆕
│   ├── regulations.yaml               # 🆕 建筑行业招投标法规种子(25-35条)
│   └── regulation_lib.py              # 🆕 加载 + 规则触发匹配
├── inference/
│   ├── __init__.py                    # 🆕
│   └── hidden_infer.py               # 🆕 推理引擎(法规匹配 + 经验库 RAG)
├── pipeline.py                        # 🔧 加 inferring 阶段
├── report/templates/
│   └── dimension_report.md.j2         # 🔧 加隐藏要求区域
backend/
├── schemas.py                         # 🔧 hidden_dimensions 字段
└── services/pipeline_service.py       # 🔧 SSE inferring 阶段
frontend/src/
├── types/index.ts                     # 🔧 加 hidden requirement 类型
└── components/analysis/
    └── HiddenRequirementCard.tsx       # 🆕
tests/
└── test_hidden/                       # 🆕
```

## 法规库结构

**RegulationRule 模型:**
```python
class RegulationRule(BaseModel):
    id: str                                # R1, R2, ...
    law: str                               # 法律名称
    article: str                           # 条款号
    trigger:
        dimension_id: str | None           # 触发维度(null=不限)
        keywords: list[str]                # 触发关键词
        condition: Literal["any","all"]    # any=命中任一即触发
    implied_requirement: str               # 隐含的应标要求
    suggestion: str                        # 建议的应对措施(可选)
    requirement_type: Literal["实质性","评分项","信息性"]
    grade: Literal["法律强制","行政法规","行业惯例","风险提示"]
```

**YAML 种子覆盖:**
- 招标投标法及实施条例(10+ 条)
- 建筑法(5+ 条)
- 建设工程质量管理/安全生产条例(5+ 条)
- 建筑业企业资质管理规定(3+ 条)
- 必须招标的工程项目规定(3+ 条)
- 评标/农民工/环保相关(5+ 条)

## 推理引擎(core logic)

```python
def infer_hidden_requirements(
    report: Report,
    regulations: list[RegulationRule],
    experience_store: ExperienceStore,
) -> list[DimensionFinding]:
    """审计后独立阶段:从显式要求 + 法规库 + 经验库推断隐藏应标要求。

    不做独立 LLM 调用 —— 纯规则触发 + RAG。每条结果 grounded 到法条/案例。
    """
    hidden: list[DimensionFinding] = []

    # 1) 法规触发:对于每条法规规则,检查是否存在触发条件
    for rule in regulations:
        if not _rule_triggers(rule, report):
            continue
        # 检查该隐含要求是否已在显式维度中(避免重复)
        if _already_covered(rule.implied_requirement, report):
            continue
        hidden.append(DimensionFinding(
            dimension_id=f"hidden_{rule.id}",
            dimension_name=f"[{rule.grade}] {rule.law} 第{rule.article}条",
            category="法律",
            found=True,
            value=rule.implied_requirement,
            requirement_type=rule.requirement_type,
            evidence=[Evidence(page=0, verbatim_quote=f"{rule.law} 第{rule.article}条:{rule.implied_requirement}", chunk_id=rule.id)],
            hidden=True,
            confidence=0.95 if rule.grade == "法律强制" else 0.7,
            risk_flag=_grade_to_risk(rule.grade),
        ))

    # 2) 经验库 RAG:对每个已提取维度,在经验库中检索关联案例
    for dim in report.dimensions:
        if not dim.found:
            continue
        cases = experience_store.query_experience(f"{dim.dimension_name} {dim.value}", k=3)
        for case in cases:
            if _suggests_risk(case, dim):
                hidden.append(DimensionFinding(
                    ...,
                    hidden=True,
                    value=f"历史案例提示: {case[:200]}",
                    grade="风险提示",
                ))

    return hidden
```

## 任务清单(8-9 任务)

### T1: RegulationRule 模型 + Regulation YAML 种子(建筑行业 25-35 条法规)
### T2: Regulation 加载器(load_regulations + 规则触发匹配)
### T3: 推理引擎(regulation matching + experience RAG)
### T4: Pipeline 集成(新 inferring 阶段,audit 之后)
### T5: 后端 schema + SSE 适配
### T6: 报告模板增强(隐藏要求区域)
### T7: 前端:隐藏要求卡片展示
### T8: 测试(regulation matching + RAG + pipeline integration)
### T9: 真实 DeepSeek 验证(end-to-end)

---

## 设计决策(已定)
- 推理独立阶段(在 audit 之后、report 渲染之前)
- 不额外调 LLM(纯规则+ RAG,Grounded 溯源到法条/案例)
- 不加 Critic(隐藏要求的"证据"是法条,不走证据核验)
- 法规库同维度库模式:YAML 种子 + 可通过 SQLite `approved_regulations` 扩展

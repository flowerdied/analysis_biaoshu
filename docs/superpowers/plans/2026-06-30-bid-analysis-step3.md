# 标书分析智能体 Step 3 实现计划(自资质审验 + 应标打分)

> Step 3 构建智能体 B(自资质审验):输入企业资质文件 → 结构化提取企业能力 → 逐项匹配标书要求 → 两层打分(实质性废标/评分项扣分)→ 答疑生成。

**Goal:** 把企业资质文件(营业执照/资质证书/业绩证明/人员证书)结构化提取,和标书的显式+隐藏要求做逐项匹配,产出**自审查报告**(每项:满足/部分满足/不满足+证据+风险等级+建议)。

**Architecture:** 复用现有解析层+提取层机制。企业材料走"解析→提取企业能力→匹配引擎→打分→答疑"专用管线。匹配基于结构化字段比对+LLM辅助判断(低成本 tier2)。

**Spec:** `docs/superpowers/specs/2026-06-26-bid-analysis-agent-design.md` 第 4.6 节。

---

## 核心设计

### 企业能力模型(EnterpriseCapability)

```python
class EnterpriseCapability(BaseModel):
    type: Literal["资质","人员","业绩","财务","其他"]
    name: str           # 资质名称/人员岗位/业绩项目名
    detail: str         # 具体描述(等级/数量/金额/时间)
    evidence_chunks: list[Chunk]  # 来源文件+定位
    valid_until: str | None  # 有效期限(资质/人员证书)
```

### 匹配矩阵

对每条标书要求(D1资格/D2限价/D8保证金/...):
- **匹配判定**: ✅满足(有明确企业证据)→ ⚠️部分满足(接近但不完全)→ ❌不满足(无对应证据)→ ❓不确定
- **打分**:实质性要求=通过/失败(一票否决,废标风险);评分项=按满足度给分/权重
- **溯源**:每条判定引企业文件原文(带页码/chunk_id)

### 答疑生成(LLM辅助)

对不满足/弱项:输入"标书要求 + 企业实际情况 + 差距"→ LLM(tier2)生成应对建议(怎么补/怎么答辩/是否走联合体/是否放弃)。

---

## 文件结构(新增/修改)

```
src/bidagent/
├── models.py                      # 🔧 EnterpriseCapability, AuditResult, AuditMatch
├── enterprise/
│   ├── __init__.py                # 🆕
│   ├── enterprise_parser.py       # 🆕 企业文件解析 → list[EnterpriseCapability]
│   └── extractor.py               # 🆕 从企业文件提取能力(复用 extractor + tier2 prompt)
├── audit/
│   ├── scorer.py                  # 🆕 匹配引擎 + 打分(无 LLM)
│   └── qa_generator.py            # 🆕 答疑生成(LLM tier2)
├── pipeline.py                    # 🔧 analyze_self_audit 入口
├── cli.py                         # 🔧 self-audit 子命令
backend/
├── schemas.py                     # 🔧 AuditReport 模型
└── services/                      # 🔧 self_audit 路由
frontend/src/                      # 🔧 自查报告展示
tests/
└── test_enterprise/               # 🆕
```

## 任务清单(7 任务)

### T1: 企业能力模型 + 企业文件解析器
### T2: 企业能力提取(LLM辅助,复用 extractor)
### T3: 匹配引擎(逐项比对标书要求与 企业能力)
### T4: 打分引擎(两层:实质性通过/失败 + 评分项计算)
### T5: 答疑生成器(LLM:差距→建议)
### T6: Pipeline + CLI 集成(self-audit 命令)
### T7: 真实验证(企业材料 + 标书 → 自查报告)

---

## 设计决策
- **匹配以确定性比对为主**(字段 match + 阈值判断),LLM 只在模糊判定时辅助(tier2)
- **打分两层**:实质性=p/f(任何一条不满足=废标风险);评分项=按权重加权
- **答疑用 LLM**:输入结构化差距→ LLM 生成应对建议(tier2,不需要 tier3)—— 这是 Step3 唯一的新 LLM 调用
- 企业文件复用现有解析层(PDF/docx/xlsx 全链路)

# 标书分析系统前端设计

> 日期：2026-06-29
> 状态：设计完成，待评审
> 关联：[后端设计文档](./2026-06-26-bid-analysis-agent-design.md)

## 1. 概述

为 bidagent 标书分析系统构建 Web 前端，实现两大用户流程：

1. **标书分析**：上传文件 → LLM 提取 → 维度报告 + 页码溯源
2. **反馈迭代**：逐维度标注错误/补充遗漏 → LLM 提炼模式 → 规则库自进化

## 2. 技术选型

| 层 | 技术 | 原因 |
|---|---|---|
| API 层 | FastAPI（Python） | 与现有 bidagent 同语言，import 即用 |
| 前端 | React 18 + TypeScript | 复杂交互（逐条标注）需要客户端状态管理 |
| UI 库 | shadcn/ui | 高质量组件，Card/Dialog/Progress/Tabs 覆盖需求 |
| 实时通信 | SSE (Server-Sent Events) | 单向进度推送，比 WebSocket 简单 |
| 数据获取 | React Query (TanStack Query) | 缓存、重试、乐观更新 |
| 路由 | React Router v6 | 两个主路由 |
| 样式 | Tailwind CSS | shadcn/ui 默认，快速开发 |

## 3. 路由设计

| 路径 | 页面 | 说明 |
|---|---|---|
| `/` | Dashboard | 分析历史列表 + 维度规则库管理 |
| `/analysis/:taskId` | AnalysisDetail | 报告详情 + 逐维度反馈 |

## 4. 页面布局

### 4.1 Dashboard (`/`)

三栏结构：
- **顶部**：标题"标书分析工作台" + "新建分析"按钮
- **左侧（分析历史）**：任务卡片列表，每卡片显示标书名称、日期、页数、维度命中统计。支持搜索和分页。点击进入详情页。
- **右侧（维度规则库）**：现有维度列表（种子+用户新增），每项显示名称、类别、类型、触发关键词。"新增维度"按钮打开弹窗表单。

### 4.2 AnalysisDetail (`/analysis/:taskId`)

- **顶部摘要栏**：已命中数 / 已标记错误数 / 遗漏数 / 冲突数
- **分析中状态**：ProgressPanel 实时推送 pipeline 阶段进度
- **完成状态**：三大区域维度卡片列表
  - ✅ 已命中维度（绿色）→ 每项有"标记为错误"按钮
  - ❌ 已标记错误（红色）→ 显示原提取值、错误原因输入、可撤销
  - ⚠️ 遗漏补充（黄色虚线）→ 内嵌新维度完整表单
- **底部固定栏**："暂存草稿" / "提交反馈"

### 4.3 维度新增/编辑弹窗

字段对齐 `DimensionSpec` 模型：
- 维度名称（必填）
- 类别：资格 / 商务 / 技术 / 法律 / 价格（必填）
- 要求类型：实质性 / 评分项 / 信息性（必填）
- 触发关键词，逗号分隔（必填）
- 文档中位置提示，逗号分隔（可选）
- 详细说明（可选）

## 5. API 端点

### 5.1 分析任务

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/analysis` | 上传标书文件，multipart/form-data。返回 `{task_id, status: "queued"}` |
| `GET` | `/api/analysis/{task_id}` | 获取任务状态+完整报告。返回 `{task_id, status, report, created_at}` |
| `GET` | `/api/analysis/{task_id}/sse` | SSE 长连接，实时推送阶段进度事件 |

### 5.2 反馈

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/analysis/{task_id}/feedback` | 提交反馈。Body: `{wrong: [{dim_id, reason}], missed: [{name, category, type, hints, locate_in}]}` |
| `GET` | `/api/analysis/{task_id}/patterns` | 获取 LLM 提炼的 `CandidatePattern` 列表，供人工审核 |
| `POST` | `/api/analysis/{task_id}/patterns/approve` | 批准/拒绝候选模式。Body: `{approved: [pattern_id], rejected: [pattern_id]}` |

### 5.3 维度规则库

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/dimensions` | 列出所有维度（种子+用户新增），`?source=seed|user` 过滤 |
| `POST` | `/api/dimensions` | 新增自定义维度 |
| `PUT` | `/api/dimensions/{id}` | 编辑维度（种子维度不可编辑） |
| `DELETE` | `/api/dimensions/{id}` | 删除维度（种子维度不可删除） |

### 5.4 任务历史

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/tasks` | 历史分析列表。Query: `?page=1&limit=20&q=搜索词` |

### 5.5 SSE 事件规范

```
event: progress
data: {"stage":"parsing","message":"正在解析文档...","percent":5}

event: progress
data: {"stage":"extracting","message":"提取 D1 投标资格...","dimension":"D1","percent":25}

event: progress
data: {"stage":"reducing","message":"合并结果与冲突检测...","percent":75}

event: progress
data: {"stage":"auditing","message":"审计证据可靠性...","percent":90}

event: complete
data: {"task_id":"xxx"}

event: error
data: {"message":"处理失败: 文件无法解析"}
```

阶段枚举：`parsing` → `extracting` → `reducing` → `auditing` → `complete`

## 6. 组件树

```
AppShell (侧边栏导航 + 布局容器)
├── Dashboard          — 路由 /
│   ├── UploadDialog   — 新建分析弹窗
│   ├── TaskList        — 历史任务列表
│   │   └── TaskCard[]  — 任务卡片
│   └── DimensionLibrary — 维度规则库
│       ├── DimensionCard[]  — 维度条目
│       └── DimensionDialog  — 新增/编辑弹窗
│
└── AnalysisDetail     — 路由 /analysis/:id
    ├── ProgressPanel   — SSE 实时进度
    ├── ReportSummary   — 统计摘要（4 卡片）
    ├── HitDimensionList — ✅ 已命中
    │   └── HitDimensionCard[]
    ├── WrongDimensionList — ❌ 已标记错误
    │   └── WrongDimensionCard[]
    ├── MissedDimensionList — ⚠️ 遗漏补充
    │   └── MissedDimensionForm[]
    └── FeedbackSubmitBar — 底部固定操作栏
```

## 7. 自定义 Hooks

| Hook | 职责 |
|---|---|
| `useSSE(taskId)` | EventSource 连接，返回 `{stage, percent, message, isComplete, error}` |
| `useAnalysis(taskId)` | React Query 封装：获取报告详情、提交反馈 |
| `useDimensions()` | React Query 封装：维度规则库 CRUD |
| `useTasks(page, query)` | React Query 封装：历史任务列表 + 分页搜索 |
| `useUpload()` | `useMutation`：上传文件 + 启动分析 + 跳转 |

## 8. 数据流

```
上传文件 → POST /api/analysis → 返回 task_id → navigate(/analysis/:id)
  → ProgressPanel 连接 SSE → 实时展示阶段进度
  → complete 事件触发 → useAnalysis 刷新获取报告
  → 用户浏览维度卡片 → 标记错误 / 补充遗漏
  → 提交反馈 → POST /api/analysis/:id/feedback
  → 后端返回 CandidatePattern[] → 用户审核 approve/reject
  → approved → SQLite（硬规则）/ rejected → ChromaDB（软经验）
```

## 9. 项目文件结构

```
d:\biaoshu_anaylise\
├── src/bidagent/              # 现有后端（不改动）
├── backend/                   # 🆕 FastAPI 层
│   ├── main.py                # FastAPI app + CORS + 路由注册
│   ├── api/
│   │   ├── analysis.py        # 分析 + 反馈 API
│   │   ├── dimensions.py      # 维度 CRUD API
│   │   ├── tasks.py           # 历史任务 API
│   │   └── sse.py             # SSE 端点
│   ├── services/
│   │   ├── pipeline_service.py # 封装 pipeline.analyze/apply_feedback
│   │   ├── dimension_service.py
│   │   ├── task_store.py      # 任务元数据 JSON 文件存储
│   │   └── sse_manager.py     # SSE 连接管理
│   └── schemas.py             # FastAPI Pydantic 模型
├── frontend/                  # 🆕 React 前端
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx
│   │   │   └── AnalysisDetail.tsx
│   │   ├── components/
│   │   │   ├── layout/AppShell.tsx
│   │   │   ├── dashboard/
│   │   │   │   ├── TaskList.tsx
│   │   │   │   ├── TaskCard.tsx
│   │   │   │   └── UploadDialog.tsx
│   │   │   ├── dimensions/
│   │   │   │   ├── DimensionLibrary.tsx
│   │   │   │   ├── DimensionCard.tsx
│   │   │   │   └── DimensionDialog.tsx
│   │   │   ├── analysis/
│   │   │   │   ├── ProgressPanel.tsx
│   │   │   │   ├── ReportSummary.tsx
│   │   │   │   ├── HitDimensionCard.tsx
│   │   │   │   └── EvidencePanel.tsx
│   │   │   └── feedback/
│   │   │       ├── WrongDimensionCard.tsx
│   │   │       ├── MissedDimensionForm.tsx
│   │   │       └── FeedbackSubmitBar.tsx
│   │   ├── hooks/
│   │   │   ├── useSSE.ts
│   │   │   ├── useAnalysis.ts
│   │   │   ├── useDimensions.ts
│   │   │   ├── useTasks.ts
│   │   │   └── useUpload.ts
│   │   ├── api/client.ts
│   │   ├── types/index.ts
│   │   └── App.tsx
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   └── vite.config.ts
└── output/                    # 现有输出目录（不变）
```

## 10. 桥接策略

FastAPI 层以库调用方式使用现有 bidagent 模块，不修改核心 pipeline：

- **分析流程**：`pipeline.analyze(files=[...])` 在 `run_in_executor` 中异步执行。注入 `progress_callback` 参数，每个阶段完成后向 SSE 队列推送事件。
- **反馈流程**：`pipeline.apply_feedback(feedback)` 调用现有 `feedback_store`，返回 `CandidatePattern` 列表。
- **维度管理**：直接操作 `dimension_lib` 和 SQLite `relational_store`。
- **文件上传**：保存到临时目录，传入 pipeline 分析，完成后保留至 `output/` 目录。
- **任务存储**：任务元数据（ID、文件名、状态、时间戳）以 JSON 文件存储于 `output/` 目录下的 `.tasks.json`，或使用 SQLite。

## 11. 与后端设计文档的对应关系

| 后端设计文档（2026-06-26） | 前端实现 |
|---|---|
| 流程 1：标书分析 | Dashboard 上传 + AnalysisDetail 报告展示 |
| 流程 2：反馈 + 自进化 | Wrong/Missed 交互 + Pattern 审核 |
| 流程 3：自查评审（Step 3，未实现） | 前端预留，后端实现后接入 |
| 持续学习机制 | 维度规则库管理界面 + 反馈审核流 |
| 每维度页码+引文溯源 | EvidencePanel 展示证据原文和页码 |

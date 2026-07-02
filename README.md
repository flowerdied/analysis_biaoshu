# 标书分析智能体 (bidagent)

输入招标文件 → 表格感知解析 → 维度路由 → 大模型结构化提取 → 归并 + Critic 审计 → **带页码溯源的要点维度报告**；支持用户反馈→人工审查→入库的自进化闭环。

提供 **CLI 命令行** 和 **Web 界面** 两种使用方式。Web 前端支持拖拽上传、实时进度、逐维度标注错误/补充遗漏、反馈训练。

> Step 1（标书分析主能力）已落地并经真实标书 + DeepSeek 验证。Step 2（隐藏应标要求）/ Step 3（资质审查）待开发。设计见 [`docs/superpowers/specs/`](docs/superpowers/specs/)，前端设计见 [`2026-06-29-bid-analysis-frontend-design.md`](docs/superpowers/specs/2026-06-29-bid-analysis-frontend-design.md)。

## 快速开始

### 1. 安装
```bash
pip install -e ".[dev]"          # 含 dev 测试依赖
# Web 后端额外依赖
pip install fastapi uvicorn python-multipart sse-starlette
# 可选:扫描件 OCR(重量级,按需)
pip install -e ".[ocr]"
```

### 2. 配置大模型(二选一,用环境变量,**勿把 key 写进代码**)
```bash
# DeepSeek
export BIDAGENT_PROVIDER=deepseek
export BIDAGENT_API_KEY=你的_deepseek_key

# 或 智谱 GLM(默认)
export BIDAGENT_PROVIDER=glm
export BIDAGENT_API_KEY=你的_glm_key
```
> 也可用 `BIDAGENT_API_BASE` / `BIDAGENT_TIER1_MODEL` / `BIDAGENT_TIER2_MODEL` / `BIDAGENT_TIER3_MODEL` 单独覆盖端点与三档模型(便宜路由 / 提取 / 审计)。

### 3. 一键启动（推荐，局域网多人共用）

1. 复制 `.env.example` 为 `.env`，填入 `BIDAGENT_API_KEY`。
2. 双击项目根目录的 `start.bat`（首次会自动安装依赖并构建前端）。
3. 控制台会打印本机局域网链接，如 `http://192.168.x.x:8000`。
4. **同一办公室局域网内的其他电脑**，浏览器打开该链接即可使用，无需安装任何东西。

> 首次启动若 Windows 弹出防火墙提示，请勾选“专用网络”并允许；或在管理员 PowerShell 执行：
> `netsh advfirewall firewall add rule name="BidAgent 8000" dir=in action=allow protocol=TCP localport=8000`
>
> 修改前端代码后，双击 `rebuild-frontend.bat` 重新构建，再重启 `start.bat`。

### 4. 使用方式一：Web 界面（分别启动前后端，开发用）

**启动后端：**
```bash
# 确保已配置 BIDAGENT_API_KEY（同上）
pip install fastapi uvicorn python-multipart sse-starlette
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**启动前端（另一个终端）：**
```bash
cd frontend
npm install
npm run dev
```

浏览器打开 `http://localhost:5173`，即可使用：
- **仪表盘** — 查看历史分析记录、管理维度规则库、新建分析
- **上传分析** — 拖拽/选择标书文件（PDF/DOC/DOCX/XLS/XLSX），实时进度条展示 pipeline 各阶段
- **报告审阅** — 维度卡片列表，每条带页码溯源+原文证据。逐条标记错误、补充遗漏维度
- **反馈训练** — 提交反馈后 LLM 提炼候选模式，人工审核批准/拒绝后入库自学习

### 5. 使用方式二：CLI 命令行
```bash
bidagent analyze 某招标文件.doc          # 也支持 .pdf / .docx / .xlsx / .xls
```
产出落到 `output/<时间戳_文档名>/`:
- `chunks.json` —— 切分后的 chunk(人工核验切分质量、页码/章节、表格是否打碎)
- `report.json` —— 提取结果(完整结构化字段,程序复核)
- `report.md` —— 人眼直接读的要点维度报告(每条带**页码溯源 + 原文逐字引用**)

常用参数:
- `--ocr` —— 启用扫描件 OCR(需先装 `[ocr]`)
- `--out <dir>` —— 中间产物输出根目录(默认 `output`)
- `--no-persist` —— 不落盘,只打印报告

### 6. 反馈闭环（发现漏了/错了 → 让智能体下次考虑）
```bash
bidagent feedback --doc 某招标文件.doc \
  --missed "履约保证金没提取" \
  --raw "合同专用条款里的履约保证金漏了"
```
逐条交互:`y`(通过 → 写关系库,**下次 analyze 自动合并进维度库**) / `n`(不通过 → 写向量库软经验) / `s`(跳过)。非交互:`--yes-all` / `--no-all`。

### 7. 旧版 `.doc` / `.xls` 支持
- `.doc` 需本机装 **LibreOffice**(或 `export BIDAGENT_SOFFICE=/path/to/soffice.exe`)。
- `.xls` 用 xlrd,装完即用。
- 注:Word/Excel/经转换的 .doc 无原生页码,溯源显示"第 0 页 / 章节定位";要真页码用 PDF。

## 维度库(系统的"单一数据源"中枢)
内置 11 维种子:`src/bidagent/schema/dimensions.yaml`(D1 投标资格 … D11 废标条款)。
- 调维度直接编辑该 YAML(改 `find_hints`/`requirement_type`、加维度)。
- 反馈审查通过项进 SQLite(`bidagent.db`),与种子合并:`load_dimensions(extra=load_approved_dimensions(db))`。

看当前维度库:
```bash
python -c "
from bidagent.schema.dimension_lib import load_dimensions
for d in load_dimensions(): print(d.id, d.name, '|', d.requirement_type, '| hints:', d.find_hints)
"
```

## 架构（七层管线 + 记忆/评测 + Web 服务层）

```
Web 前端(React + shadcn/ui) ──HTTP/SSE──→ FastAPI ──→ pipeline ──→ 报告
   Dashboard · 上传 · 进度   实时推送      backend/   (异步封装)
   维度报告 · 逐条反馈 · 模式审核

CLI: bidagent analyze / feedback

接入(PDF/Word/Excel)→ 解析(表格感知+OCR)→ chunk(带页码)
  → Tier1 路由 → Tier2 提取 → 归并去重 → Critic 审计 → 报告渲染 → 落盘
                                                          ↑
                          反馈 → 提炼候选规律 → 人工审查 → 关系库(硬规则)/向量库(软经验)
```
准确度三道防线:**(1)** Critic 确定性证据核验(抓臆造)+ LLM 反向查漏;**(2)** 高 recall 路由 + 值归一化 + 骨架化冲突检测;**(3)** 金标集评测(recall/precision/page-accuracy)。

## 测试

```bash
# 后端测试
pytest -q          # 全量 151 个测试（注：个别 chroma 向量库测试需联网下载 embedding 模型，离线会 skip）

# 前端构建验证
cd frontend && npm run build     # TypeScript 类型检查 + Vite 生产构建
```

## 环境变量速查
| 变量 | 默认 | 说明 |
|---|---|---|
| `BIDAGENT_PROVIDER` | glm | `deepseek` / `glm` |
| `BIDAGENT_API_KEY` | (空) | **必填** |
| `BIDAGENT_API_BASE` | 按 provider | 覆盖端点 |
| `BIDAGENT_TIER{1,2,3}_MODEL` | 按 provider | 覆盖三档模型 |
| `BIDAGENT_SOFFICE` | 自动探测 | LibreOffice soffice 路径(.doc 用) |
| `BIDAGENT_DB_PATH` | bidagent.db | 审查通过项关系库 |
| `BIDAGENT_VECTOR_DIR` | .bidagent_vectors | 软经验向量库 |
| `BIDAGENT_OUTPUT_DIR` | output | 中间产物输出根目录 |

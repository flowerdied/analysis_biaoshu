# 一键启动 + 局域网访问 设计文档

日期：2026-07-02
状态：已批准（待实现）

## 背景与目标

当前系统分前后端两进程：
- 后端 FastAPI（`backend/main.py`），`uvicorn backend.main:app --host 0.0.0.0 --port 8000`
- 前端 Vite + React 开发服务器（`npm run dev`，5173 端口），靠 `vite.config.ts` 的 proxy 把 `/api` 转发到后端

用户痛点：每次要先开终端起后端、再开终端起前端，繁琐；且希望**同一办公室局域网内的其他电脑**点击一个链接就能直接用，不需要在它们本机装任何东西。

目标：
1. **一条命令 / 双击 .bat** 启动整套服务（不再开两个终端）。
2. 其他电脑在**同一局域网**内，浏览器访问 `http://<本机局域网IP>:端口` 即可使用完整功能。
3. 前端代码**零改动**。

非目标（本次不做）：外网/公网访问、多用户隔离（按人区分历史/权限）、HTTPS、开机自启后台服务。

## 关键依据

前端 [frontend/src/api/client.ts](../../../frontend/src/api/client.ts) 使用相对路径 `BASE = '/api'`。因此只要让后端在**同一 origin/端口**下同时托管前端静态文件，前端无需任何改动即可正常请求 `/api/*`。这是整个方案的基石。

## 方案选型

| 方案 | 取舍 |
|---|---|
| **① FastAPI 直接托管前端静态文件（采用）** | 一个进程、一个端口；前端相对路径零改动；无新架构 |
| ② 前端单独跑 Vite/Nginx + 代理 | 回到双进程，复杂度更高，无收益 |
| ③ Nginx/Caddy 反代 | 对办公室局域网是杀鸡用牛刀 |

## 架构

```
其他电脑(浏览器) ──HTTP──→ 本机 :8000 (uvicorn + FastAPI)
                            ├── /api/*   → 业务接口（analysis/tasks/experience/...）
                            └── /*       → frontend/dist 静态文件（兜底回 index.html，SPA 路由可用）
```

启动流程（本机，双击 `start.bat`）：
```
start.bat
  ├─ 1. 加载 .env（BIDAGENT_API_KEY 等）
  ├─ 2. 若 frontend/dist 不存在 → npm install + npm run build（仅首次）
  ├─ 3. 探测本机局域网 IP
  ├─ 4. 启动 uvicorn --host 0.0.0.0 --port 8000
  └─ 5. 打开浏览器到 http://<LAN_IP>:8000，并打印同事访问链接
```

## 详细设计

### 1. 后端托管前端静态文件（`backend/main.py`）

在 `create_app()` 中、**所有 `include_router` 之后**追加 SPA 托管逻辑：

- 计算 `dist = 项目根 / "frontend" / "dist"`。
- **若 `dist` 不存在**：跳过托管，保持当前"纯 API 模式"（开发时前端可继续单独 `npm run dev`，互不影响）。
- **若 `dist` 存在**：
  - 用 `StaticFiles` 处理真实存在的静态资源（`/assets/*` 等）。
  - 注册一个**兜底 GET 路由 `/{full_path:path}`**（必须是最后注册的路由）：
    - 若 `full_path` 以 `api` 开头 → 返回 404 JSON（避免把不存在的 API 路径错误地回成 index.html）。
    - 若 `dist/full_path` 是真实文件 → 返回该文件。
    - 否则 → 返回 `dist/index.html`（SPA 前端路由如 `/analysis/xxx` 刷新可用）。
  - 因为所有 `/api/*` 业务路由在此兜底路由**之前**注册，FastAPI 按注册顺序匹配，业务接口优先命中，不受兜底影响。

预期改动文件：`backend/main.py`。

### 2. `.env` 配置加载（`python-dotenv`）

- 新增 Python 依赖 `python-dotenv`（在 `pyproject.toml` 的 `dependencies` 加入）。
- 在 `backend/main.py` 顶部、`from bidagent.config import ...` **之前**调用 `load_dotenv()`，使 `.env` 中的 `BIDAGENT_API_KEY` / `BIDAGENT_PROVIDER` 等在 config 模块读取环境变量前生效。
- 新增 `.env.example`（模板，提交进 git），内容示例：
  ```
  BIDAGENT_PROVIDER=glm
  BIDAGENT_API_KEY=填你的key
  ```
- 新增/更新 `.gitignore`：忽略 `.env`、`frontend/dist/`（构建产物不入库）。

预期改动文件：`backend/main.py`、`pyproject.toml`、`.gitignore`、新增 `.env.example`。

### 3. 一键启动脚本 `start.bat`（项目根目录）

双击执行，逻辑：
1. `chcp 65001` 切 UTF-8，`cd /d %~dp0` 切到脚本所在目录。
2. 检查 `.env` 是否存在；不存在则提示用户先复制 `.env.example` 为 `.env` 并填 key 后退出。
3. 检查 `python` 可用、`pip show fastapi uvicorn` 是否就绪；缺失则提示安装命令后退出。
4. 若 `frontend\dist\index.html` 不存在：进入 `frontend`，执行 `call npm install` 然后 `call npm run build`；失败则报错退出。
5. 探测本机局域网 IPv4（从 `ipconfig` 解析，取首个非回环 IPv4）。
6. 打印同事访问链接 `http://<LAN_IP>:8000`。
7. 启动 `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`（前台运行，关闭窗口即停止）。
8. `start "" http://<LAN_IP>:8000` 打开本机浏览器。

### 4. 重新构建脚本 `rebuild-frontend.bat`（项目根目录）

双击执行：进入 `frontend`，`npm run build`，完成后提示"已重新构建，重启 start.bat 生效"。用于以后修改前端代码的场景。

### 5. 端口与防火墙（局域网访问关键提醒）

- 端口默认 **8000**，无需管理员权限。链接形如 `http://192.168.x.x:8000`。
- **Windows 防火墙**首次启动会弹窗拦截 Python 入站连接，须勾选"专用网络"并允许。这是局域网访问不通的最常见原因。
- `start.bat` 启动信息中明确提示这一点；并附一条可选的、需要管理员权限的 PowerShell 防火墙放行命令（放行入站 TCP 8000）。

## 共享后端特性（已知，非阻塞）

所有同事访问的是本机同一个后端：分析历史、维度规则库、上传的招标文件、经验知识库**全局共享**。对办公室小团队通常正是期望行为（共享经验库）。未来若需按人隔离，属"多用户改造"后续工作，不在本次范围。

## 改动清单

| 文件 | 动作 |
|---|---|
| `backend/main.py` | 改：加 `load_dotenv()` + SPA 静态托管兜底逻辑 |
| `pyproject.toml` | 改：`dependencies` 加 `python-dotenv` |
| `.gitignore` | 改：忽略 `.env`、`frontend/dist/` |
| `.env.example` | 新增 |
| `start.bat` | 新增 |
| `rebuild-frontend.bat` | 新增 |

前端代码：零改动。

## 验收标准

1. 本机双击 `start.bat` 后：自动构建（首次）→ 启动后端 → 浏览器打开 `http://<LAN_IP>:8000` 能看到完整界面并能正常上传/分析。
2. 同一局域网内另一台电脑浏览器访问 `http://<本机LAN_IP>:8000` 能打开同样界面并完整使用（含上传文件、查看报告、反馈）。
3. 前端路由页面（如 `/analysis/<id>`）直接刷新不 404。
4. 删除 `frontend/dist` 后后端仍能以"纯 API 模式"启动（开发态可用，不报错）。
5. `BIDAGENT_API_KEY` 通过 `.env` 生效，不写进代码、不进 git。

## 风险与回滚

- **风险**：兜底路由若意外吞掉 `/api/*` 会导致接口失效 → 设计中通过"兜底对 `api` 前缀返回 404" + "兜底最后注册"双重保证；验收点 2、3 覆盖。
- **风险**：Windows 防火墙拦截 → 脚本明确提示并提供放行命令。
- **回滚**：所有改动均向后兼容（dist 不存在即跳过托管），删除新增脚本、还原 `main.py` 即回到原双进程模式。

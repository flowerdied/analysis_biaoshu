@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo   标书分析系统 - 一键启动
echo ============================================================

REM ---- 1. 检查 .env ----
if not exist ".env" (
  echo [错误] 未找到 .env 配置文件。
  echo 请先复制 .env.example 为 .env，并填写 BIDAGENT_API_KEY：
  echo     copy .env.example .env
  pause
  exit /b 1
)

REM ---- 2. 检查 Python ----
python --version >nul 2>&1
if errorlevel 1 (
  echo [错误] 未检测到 python，请先安装 Python 3.11+ 并加入 PATH。
  pause
  exit /b 1
)

REM ---- 3. 检查/安装依赖（按 pyproject.toml 一次性装齐：web + 解析 + 报告所需）----
python -c "import backend.main" >nul 2>&1
if errorlevel 1 (
  echo [提示] 首次启动，正在按 pyproject.toml 安装依赖（含 chromadb 等，可能较慢）...
  python -m pip install -e .
  if errorlevel 1 (
    echo [错误] 依赖安装失败。请手动执行：python -m pip install -e .
    pause
    exit /b 1
  )
)

REM ---- 4. 首次构建前端 ----
if not exist "frontend\dist\index.html" (
  echo [提示] 首次启动，正在构建前端（约 10-30 秒）...
  pushd frontend
  if not exist "node_modules" (
    call npm install
    if errorlevel 1 (
      echo [错误] npm install 失败，请确认已安装 Node.js（带 npm）。
      popd
      pause
      exit /b 1
    )
  )
  call npm run build
  if errorlevel 1 (
    echo [错误] 前端构建失败。
    popd
    pause
    exit /b 1
  )
  popd
)

REM ---- 5. 探测本机局域网 IPv4（优先有默认网关的活动网卡，避开虚拟网卡）----
set "LAN_IP="
for /f "delims=" %%a in ('powershell -NoProfile -Command "try { (Get-NetIPConfiguration -ErrorAction Stop | Where-Object { $_.NetAdapter.Status -eq 'Up' -and $_.IPv4DefaultGateway -ne $null } | Select-Object -First 1).IPv4Address.IPAddress } catch { '' }"') do set "LAN_IP=%%a"
if not defined LAN_IP set "LAN_IP=127.0.0.1"
if "%LAN_IP%"=="" set "LAN_IP=127.0.0.1"

echo.
echo ============================================================
echo   服务正在启动...
echo   本机访问：  http://127.0.0.1:8000
echo   同事访问：  http://%LAN_IP%:8000   （同一办公室局域网）
echo.
echo   注意：首次启动若 Windows 弹出防火墙提示，
echo         请勾选"专用网络"并允许，否则其他电脑无法访问。
echo         （也可用管理员 PowerShell 执行一次性放行：）
echo   netsh advfirewall firewall add rule name="BidAgent 8000" ^
echo       dir=in action=allow protocol=TCP localport=8000
echo   关闭此窗口即停止服务。
echo ============================================================
echo.

REM ---- 6. 延迟 5 秒打开浏览器（等 uvicorn 绑定端口），再前台启动服务 ----
start "" /b powershell -NoProfile -Command "Start-Sleep -Seconds 5; Start-Process 'http://%LAN_IP%:8000'"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

pause

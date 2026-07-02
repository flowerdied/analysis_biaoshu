@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo 正在重新构建前端...
pushd frontend
if not exist "node_modules" call npm install
call npm run build
if errorlevel 1 (
  echo [错误] 前端构建失败。
  popd
  pause
  exit /b 1
)
popd

echo.
echo 构建完成。请重启 start.bat 使新前端生效。
pause

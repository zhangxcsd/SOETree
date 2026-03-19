@echo off
REM 一键打包 SOETree 为绿色免安装版
REM 使用前请确保已安装 Node 与 Python，并在本机可执行 `pyinstaller`

setlocal

echo [1/4] 切换到项目根目录...
cd /d %~dp0

echo [2/4] 构建前端静态资源 (npm run build) ...
cd frontend
npm install
if %ERRORLEVEL% NEQ 0 (
  echo npm install 失败，终止。
  pause
  exit /b 1
)
npm run build
if %ERRORLEVEL% NEQ 0 (
  echo npm run build 失败，终止。
  pause
  exit /b 1
)

cd ..

echo [3/4] 使用 PyInstaller 打包後端與前端 (SOETree.exe) ...
pyinstaller --name SOETree --onefile ^
  --add-data "frontend\\dist;frontend/dist" ^
  --add-data "database;database" ^
  backend\\main.py

if %ERRORLEVEL% NEQ 0 (
  echo PyInstaller 打包失败，终止。
  pause
  exit /b 1
)

echo [4/4] 打包完成。可执行文件位于 dist\\SOETree.exe
echo 建议將 dist\\SOETree.exe 連同 database 目錄拷貝到單獨資料夾即為綠色版。

pause
endlocal


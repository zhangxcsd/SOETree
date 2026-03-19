@echo off
echo ===== SOETree 打包脚本 =====

echo [1/3] 构建前端...
cd frontend
call npm run build
cd ..

echo [2/3] 复制前端产物...
xcopy /E /Y /I frontend\dist backend\frontend_dist

echo [3/3] PyInstaller 打包...
cd backend
pyinstaller --onefile --name SOETree ^
  --add-data "frontend_dist;frontend_dist" ^
  --hidden-import=uvicorn.logging ^
  --hidden-import=uvicorn.loops.auto ^
  --hidden-import=uvicorn.protocols.http.auto ^
  --hidden-import=uvicorn.protocols.websockets.auto ^
  --hidden-import=uvicorn.lifespan.on ^
  --hidden-import=sqlalchemy.dialects.sqlite ^
  main.py
cd ..

echo ===== 打包完成：backend\dist\SOETree.exe =====
pause

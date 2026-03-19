@echo off
start "后端" cmd /k "cd /d d:\PythonCode\SOETree\backend && python main.py"
timeout /t 3 /nobreak > nul
start "前端" cmd /k "cd /d d:\PythonCode\SOETree\frontend && npm run dev"
echo 等待服务启动，请在浏览器访问 http://localhost:5173
pause
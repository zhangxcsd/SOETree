"""
SOE Hierarchy & Equity Management System
FastAPI 入口：使用 get_db_path() 管理数据库路径
"""
import sys
import os

# 优先从 backend 目录下的 .env 文件加载环境变量（若存在）
_env_dir = os.path.dirname(os.path.abspath(__file__))
_env_path = os.path.join(_env_dir, ".env")
if os.path.isfile(_env_path):
    from dotenv import load_dotenv
    load_dotenv(_env_path)
import webbrowser
import threading
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from database import get_db_path, get_db, get_engine
from routers import auth, group1, import_router, batch, hierarchy, tree, export_router, history, user_mgmt

app = FastAPI(title="SOE Hierarchy & Equity Management System")


@app.on_event("startup")
def on_startup():
    """启动时补全 STG_ORG_MANUAL_INPUT 缺失列（兼容旧库），避免导入时报 no such column"""
    from init_db import _add_manual_input_columns_if_missing
    _add_manual_input_columns_if_missing(get_engine())

# CORS：开发时前端端口与后端不同
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(group1.router)
app.include_router(import_router.router)
app.include_router(batch.router)
app.include_router(hierarchy.router)
app.include_router(tree.router)
app.include_router(export_router.router)
app.include_router(history.router)
app.include_router(user_mgmt.router)


@app.get("/api/health")
def health():
    """健康检查"""
    return {"status": "ok"}


# 挂载前端静态文件
def get_frontend_path():
    if getattr(sys, "frozen", False):
        # PyInstaller 打包后，使用 --add-data "frontend\\dist;frontend_dist"
        # 前端文件将解压到 sys._MEIPASS/frontend_dist
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        return os.path.join(base, "frontend_dist")
    # 开发环境：直接使用源码目录下的 dist
    return os.path.join(os.path.dirname(__file__), "../frontend/dist")


frontend_path = get_frontend_path()
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


if __name__ == "__main__":
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)

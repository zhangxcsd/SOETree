"""
SQLAlchemy 数据库连接配置
数据库文件存放在 database 文件夹
"""
import sys
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

Base = declarative_base()


def get_db_path():
    """数据库文件路径：优先使用环境变量 SOETREE_DB_PATH；否则开发为项目 database/，打包为 exe 同目录 database/"""
    env_path = os.environ.get("SOETREE_DB_PATH")
    if env_path:
        return env_path.strip()
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), "database", "soetree.db")
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "soetree.db")


def get_engine():
    """获取 SQLAlchemy 引擎（Windows 下使用正斜杠避免路径解析问题）"""
    db_path = get_db_path()
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir)
    # Windows 路径需转为正斜杠，否则 SQLite URL 可能解析错误
    url = f"sqlite:///{db_path.replace(os.sep, '/')}"
    return create_engine(url, connect_args={"check_same_thread": False})


engine = get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """依赖注入用：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

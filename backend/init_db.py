"""
数据库初始化脚本：创建所有表并插入默认管理员用户
运行方式：cd backend && python init_db.py

表结构以 code_reference/DIM_ORG_HIERARCHY_FULL_V3.SQL 为参考；
模型定义在 backend/models/ 下，create_all 按模型建表，本文件内常量列出需迁移的字段名以兼容旧库。
"""
import hashlib
import os
from datetime import datetime
from database import get_db_path, get_engine, Base
from models import Group1Catalog, EquityEntity, EquityShareholder, OrgHierarchy, OrgManualInput, User, BatchLog, ImportLog

# ---------------------------------------------------------------------------
# 表名与字段名常量（与 code_reference/DIM_ORG_HIERARCHY_FULL_V3.SQL 保持一致）
# 新增列时：1) 在模型中添加 2) 在下方对应表的 EXTRA 列表中追加 3) 在参考 SQL 中补充 DDL
# ---------------------------------------------------------------------------

# 表5：STG_ORG_MANUAL_INPUT（手工填报暂存表）
# 完整字段见参考 SQL 表5；以下为后续新增、需对旧库执行 ALTER 的列名
STG_ORG_MANUAL_INPUT_TABLE = "STG_ORG_MANUAL_INPUT"
STG_ORG_MANUAL_INPUT_EXTRA_COLUMNS = (
    "group1_id",           # 所属一级集团社会信用代码 VARCHAR(50)
    "invest_parent_id",    # 上级投资单位社会信用代码 VARCHAR(50)
    "mgmt_parent_id",      # 上级管理单位社会信用代码 VARCHAR(50)
)


def ensure_db_dir():
    """确保 database 目录存在"""
    import os
    db_path = get_db_path()
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir)
        print(f"已创建目录: {db_dir}")


def create_tables(engine):
    """创建所有表。新建库时表结构以 models 中定义为准，STG_ORG_MANUAL_INPUT 会包含全部字段（含 group1_id、invest_parent_id、mgmt_parent_id 等）。"""
    Base.metadata.create_all(bind=engine)
    print("已创建表: DIM_GROUP1_CATALOG, DIM_EQUITY_ENTITY, DIM_EQUITY_SHAREHOLDER, DIM_ORG_HIERARCHY, STG_ORG_MANUAL_INPUT, USER, BATCH_RUN_LOG, IMPORT_LOG")
    # 兼容旧库：若表已存在但缺少后续新增列，则补全，避免导入时报 no such column
    _add_manual_input_columns_if_missing(engine)


def _add_manual_input_columns_if_missing(engine):
    """为已有 STG_ORG_MANUAL_INPUT 表补全后续新增列（兼容旧库）。列名见本文件 STG_ORG_MANUAL_INPUT_EXTRA_COLUMNS。"""
    from sqlalchemy import text
    with engine.connect() as conn:
        try:
            r = conn.execute(text(f"PRAGMA table_info({STG_ORG_MANUAL_INPUT_TABLE})"))
            cols = [row[1] for row in r.fetchall()]
        except Exception:
            return
        for col_name in STG_ORG_MANUAL_INPUT_EXTRA_COLUMNS:
            if col_name not in cols:
                try:
                    conn.execute(text(f"ALTER TABLE {STG_ORG_MANUAL_INPUT_TABLE} ADD COLUMN {col_name} VARCHAR(50)"))
                    conn.commit()
                    print(f"已为 {STG_ORG_MANUAL_INPUT_TABLE} 添加列: {col_name}")
                except Exception:
                    conn.rollback()


def init_admin(engine):
    """初始化默认管理员 admin/admin123"""
    from sqlalchemy.orm import Session
    from utils.auth import hash_password
    password_hash = hash_password("admin123")
    admin_id = hashlib.md5("admin".encode()).hexdigest()
    now = datetime.now()

    with Session(engine) as db:
        existing = db.query(User).filter(User.username == "admin").first()
        if not existing:
            db.add(User(
                id=admin_id,
                username="admin",
                password_hash=password_hash,
                role="admin",
                status=1,
                update_time=now,
            ))
            db.commit()
            print("已创建默认管理员: admin / admin123")
        else:
            print("默认管理员已存在，跳过")


if __name__ == "__main__":
    ensure_db_dir()
    engine = get_engine()
    create_tables(engine)
    init_admin(engine)
    print("数据库初始化完成。")

"""
导入相关 API：产权登记、有限合伙、手工填报。

- 产权登记：上传 Excel → etl_equity.run_etl → 写入企业表+股东表（source_system=产权登记数据）。
- 有限合伙：上传 Excel → etl_limited.run_etl → 追加/补充企业表+股东表（source_system=有限合伙数据）。
- 手工填报：上传模板 → etl_manual.run_etl → merge_manual_to_hierarchy + run_batch，一次完成写入层级并跑批。
导入历史列表来自 IMPORT_LOG；若表不存在会返回空列表并记录日志。
"""
import os
import tempfile
from datetime import datetime
from fastapi import APIRouter, Depends, UploadFile, File, Form, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from sqlalchemy.exc import OperationalError
from database import get_db
from utils.permission import require_admin, require_admin_or_entry
from models import User, ImportLog, EquityEntity, EquityShareholder
from services.etl_equity import run_etl
from services.etl_manual import run_etl as run_manual_etl
from services.etl_limited import run_etl as run_limited_etl
from services.batch_service import merge_manual_to_hierarchy, run_batch

router = APIRouter(prefix="/api", tags=["import"])

# Excel 上传限制：单文件不超过 20MB，避免内存与解析超时
MAX_UPLOAD_SIZE_BYTES = 20 * 1024 * 1024


def _log_import(db: Session, source_type: str, stat_year: int, added: int, updated: int,
                shareholder_count: int = 0, error_msg: str = None, operator: str = None):
    try:
        db.add(ImportLog(
            source_type=source_type,
            stat_year=stat_year,
            run_time=datetime.now(),
            added=added,
            updated=updated,
            shareholder_count=shareholder_count,
            error_msg=error_msg,
            operator=operator,
        ))
        db.commit()
    except OperationalError:
        # IMPORT_LOG 表不存在时忽略日志写入，避免导入失败
        db.rollback()


@router.post("/import/equity")
async def import_equity(
    file: UploadFile = File(...),
    stat_year: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        return {"code": 1, "msg": "请上传 Excel 文件（.xlsx）", "data": None}
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        return {"code": 1, "msg": f"文件大小超过限制（最大 {MAX_UPLOAD_SIZE_BYTES // (1024*1024)}MB），请拆分后分批导入", "data": None}
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        result = run_etl(db, tmp_path, stat_year)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        err_str = "; ".join(result["errors"]) if result.get("errors") else None
        _log_import(
            db,
            "产权登记数据",
            stat_year,
            result["added"],
            result["updated"],
            result["shareholder_count"],
            error_msg=err_str,
            operator=current_user.username,
        )
        return {
            "code": 0,
            "msg": "success",
            "data": {
                "added": result["added"],
                "updated": result["updated"],
                "shareholder_count": result["shareholder_count"],
                "errors": result["errors"],
            },
        }
    except Exception as e:
        return {"code": 1, "msg": str(e), "data": None}


@router.post("/import/limited-partnership")
async def import_limited_partnership(
    file: UploadFile = File(...),
    stat_year: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """有限合伙数据导入：补充/追加到 DIM_EQUITY_ENTITY & DIM_EQUITY_SHAREHOLDER，不新增列。"""
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        return {"code": 1, "msg": "请上传 Excel 文件（.xlsx）", "data": None}
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        return {"code": 1, "msg": f"文件大小超过限制（最大 {MAX_UPLOAD_SIZE_BYTES // (1024*1024)}MB），请拆分后分批导入", "data": None}
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        result = run_limited_etl(db, tmp_path, stat_year)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        err_str = "; ".join(result["errors"]) if result.get("errors") else None
        _log_import(
            db,
            "有限合伙数据",
            stat_year,
            result["added"],
            result["updated"],
            result["shareholder_count"],
            error_msg=err_str,
            operator=current_user.username,
        )
        return {
            "code": 0,
            "msg": "success",
            "data": {
                "added": result["added"],
                "updated": result["updated"],
                "shareholder_count": result["shareholder_count"],
                "errors": result["errors"],
            },
        }
    except Exception as e:
        return {"code": 1, "msg": str(e), "data": None}


@router.post("/import/manual")
async def import_manual(
    file: UploadFile = File(...),
    stat_year: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_entry),
):
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        return {"code": 1, "msg": "请上传 Excel 文件", "data": None}
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        return {"code": 1, "msg": f"文件大小超过限制（最大 {MAX_UPLOAD_SIZE_BYTES // (1024*1024)}MB），请拆分后分批导入", "data": None}
    batch = datetime.now().strftime("%Y%m%d_01")
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        result = run_manual_etl(db, tmp_path, stat_year, batch, current_user.username, dry_run=False)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        err_str = "; ".join(result["errors"]) if result.get("errors") else None
        _log_import(db, "手工填报", stat_year, result["added"], 0, 0, error_msg=err_str, operator=current_user.username)
        # 手工路径：直接将结果合并进层级表，视为最终层级结果，不再触发整年度跑批
        merge_manual_to_hierarchy(db, stat_year)
        return {"code": 0, "msg": "success", "data": {"added": result["added"], "errors": result["errors"]}}
    except Exception as e:
        return {"code": 1, "msg": str(e), "data": None}


@router.post("/import/manual/preview")
async def import_manual_preview(
    file: UploadFile = File(...),
    stat_year: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_entry),
):
    """
    手工填报模板导入预检查：
    - 仅解析 Excel 并做字段/一致性校验，不写入任何数据表。
    - added 表示通过全部校验的有效行数。
    """
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        return {"code": 1, "msg": "请上传 Excel 文件", "data": None}
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        return {"code": 1, "msg": f"文件大小超过限制（最大 {MAX_UPLOAD_SIZE_BYTES // (1024*1024)}MB），请拆分后分批导入", "data": None}
    batch = datetime.now().strftime("%Y%m%d_01")
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        result = run_manual_etl(db, tmp_path, stat_year, batch, current_user.username, dry_run=True)
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        # 预检查不记入 IMPORT_LOG，也不合并层级表
        return {"code": 0, "msg": "success", "data": {"added": result["added"], "errors": result["errors"]}}
    except Exception as e:
        return {"code": 1, "msg": str(e), "data": None}


@router.get("/import/log")
def import_log_list(
    limit: int = Query(50, ge=1, le=200),
    source_type: str = Query(None, description="数据来源：产权登记数据 | 有限合伙数据 | 手工填报"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    try:
        q = db.query(ImportLog)
        if source_type:
            # 兼容历史上日志里记录为“产权登记”等值，使用模糊匹配避免空格/前后缀差异
            if source_type == "产权登记数据":
                q = q.filter(ImportLog.source_type.like("%产权登记%"))
            elif source_type == "有限合伙数据":
                q = q.filter(ImportLog.source_type.like("%有限合伙%"))
            else:
                q = q.filter(ImportLog.source_type == source_type)
        q = q.order_by(desc(ImportLog.run_time)).limit(limit)
        rows = q.all()
        data = [
            {
                "id": r.id,
                "source_type": r.source_type,
                "stat_year": r.stat_year,
                "run_time": r.run_time.isoformat() if r.run_time else None,
                "added": r.added,
                "updated": r.updated,
                "shareholder_count": r.shareholder_count,
                "error_msg": r.error_msg,
                "operator": r.operator,
            }
            for r in rows
        ]
        return {"code": 0, "msg": "success", "data": data}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"code": 0, "msg": "success", "data": []}


@router.post("/import/clear-equity")
def clear_equity_data(
    stat_year: int = Query(..., ge=2000, le=2100, description="要清空的统计年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    清空指定年度的产权源数据（DIM_EQUITY_ENTITY & DIM_EQUITY_SHAREHOLDER）。
    仅影响产权/有限合伙导入的源表，不直接删除层级表和导入日志。
    """
    ent_q = db.query(EquityEntity).filter(EquityEntity.stat_year == stat_year)
    sh_q = db.query(EquityShareholder).filter(EquityShareholder.stat_year == stat_year)
    ent_count = ent_q.count()
    sh_count = sh_q.count()
    ent_q.delete(synchronize_session=False)
    sh_q.delete(synchronize_session=False)
    db.commit()

    # 将清空操作也记录到导入历史中，便于审计追踪
    try:
        note = f"清空 {stat_year} 年产权源数据：企业 {ent_count} 条，股东 {sh_count} 条"
        _log_import(
            db,
            "产权登记数据",
            stat_year,
            added=0,
            updated=0,
            shareholder_count=0,
            error_msg=note,
            operator=current_user.username,
        )
    except Exception:
        # 日志记录失败不影响主流程
        pass

    return {
        "code": 0,
        "msg": "success",
        "data": {"entity_deleted": ent_count, "shareholder_deleted": sh_count},
    }

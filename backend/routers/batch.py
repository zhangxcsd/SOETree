from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from database import get_db
from models import BatchLog
from utils.permission import require_admin
from models import User
from services.batch_service import run_batch

router = APIRouter(prefix="/api", tags=["batch"])


@router.post("/batch/run")
def batch_run(
    stat_year: int = Query(..., description="统计年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = run_batch(db, stat_year)
    if result.get("errors"):
        return {"code": 1, "msg": result["errors"][0], "data": result}
    # 记录日志
    log = BatchLog(
        stat_year=stat_year,
        step1_insert=result["step1_insert"],
        step2_update=result["step2_update"],
        step3_manual=result["step3_manual"],
        step4_equity_level=result["step4_equity_level"],
        step5_mgmt_level=result["step5_mgmt_level"],
        duration_ms=result["duration_ms"],
        error_msg=None,
        run_time=datetime.now(),
    )
    db.add(log)
    db.commit()
    return {"code": 0, "msg": "success", "data": result}


@router.get("/batch/log")
def batch_log(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    rows = db.query(BatchLog).order_by(desc(BatchLog.run_time)).limit(limit).all()
    data = [
        {
            "id": r.id,
            "stat_year": r.stat_year,
            "step1_insert": r.step1_insert,
            "step2_update": r.step2_update,
            "step3_manual": r.step3_manual,
            "step4_equity_level": r.step4_equity_level,
            "step5_mgmt_level": r.step5_mgmt_level,
            "duration_ms": r.duration_ms,
            "error_msg": r.error_msg,
            "run_time": r.run_time.isoformat() if r.run_time else None,
        }
        for r in rows
    ]
    return {"code": 0, "msg": "success", "data": data}

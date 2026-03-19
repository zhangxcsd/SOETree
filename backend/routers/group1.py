from datetime import datetime
import json
import os
import sys
from functools import lru_cache
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db
from models import Group1Catalog
from schemas.group1 import Group1Create, Group1Update
from utils.permission import require_admin
from models import User
from utils.md5_util import md5_key

router = APIRouter(prefix="/api", tags=["group1"])


@lru_cache()
def _load_regulators() -> list[str]:
  """从本地配置文件加载国资监管机构列表。

  - 开发环境：读取项目根目录 `config/regulators.json`
  - 打包运行（exe）：优先读取 exe 同目录下的 `config/regulators.json`
  """
  if getattr(sys, "frozen", False):
      base_dir = os.path.dirname(sys.executable)
  else:
      base_dir = os.path.dirname(os.path.dirname(__file__))
  path = os.path.join(base_dir, "config", "regulators.json")
  try:
    with open(path, "r", encoding="utf-8") as f:
      data = json.load(f)
      regs = data.get("regulators") or []
      # 统一去空格并去重
      cleaned = []
      seen = set()
      for r in regs:
        if not isinstance(r, str):
          continue
        s = r.strip()
        if s and s not in seen:
          cleaned.append(s)
          seen.add(s)
      return cleaned
  except Exception:
    return []


def to_dict(row):
    return {
        "catalog_uuid": row.catalog_uuid,
        "stat_year": row.stat_year,
        "group1_id": row.group1_id,
        "group1_fullname": row.group1_fullname,
        "group1_shortname": row.group1_shortname,
        "sasac_name": row.sasac_name,
        "status": row.status,
        "bz": row.bz,
        "update_time": row.update_time.isoformat() if row.update_time else None,
    }


@router.get("/group1/years")
def list_years(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    rows = db.query(Group1Catalog.stat_year).distinct().all()
    years_list = sorted([r[0] for r in rows], reverse=True)
    return {"code": 0, "msg": "success", "data": years_list}


@router.get("/group1/regulators")
def list_regulators(
    current_user: User = Depends(require_admin),
):
  """国资监管机构选项列表，来源于本地配置文件 config/regulators.json"""
  return {"code": 0, "msg": "success", "data": _load_regulators()}


@router.get("/group1")
def list_group1(
    year: int = Query(..., description="统计年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    rows = db.query(Group1Catalog).filter(
        Group1Catalog.stat_year == year
    ).order_by(Group1Catalog.group1_fullname).all()
    return {"code": 0, "msg": "success", "data": [to_dict(r) for r in rows]}


@router.post("/group1")
def create_group1(
    req: Group1Create,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    catalog_uuid = md5_key(req.group1_id, req.stat_year)
    existing = db.query(Group1Catalog).filter(Group1Catalog.catalog_uuid == catalog_uuid).first()
    if existing:
        return {"code": 1, "msg": "该年度已存在相同社会信用代码的一级集团", "data": None}
    row = Group1Catalog(
        catalog_uuid=catalog_uuid,
        stat_year=req.stat_year,
        group1_id=req.group1_id,
        group1_fullname=req.group1_fullname,
        group1_shortname=req.group1_shortname,
        sasac_name=req.sasac_name,
        status=1,
        bz=req.bz,
        update_time=datetime.now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"code": 0, "msg": "success", "data": to_dict(row)}


@router.put("/group1/{catalog_uuid}")
def update_group1(
    catalog_uuid: str,
    req: Group1Update,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    row = db.query(Group1Catalog).filter(Group1Catalog.catalog_uuid == catalog_uuid).first()
    if not row:
        return {"code": 1, "msg": "记录不存在", "data": None}
    if req.group1_fullname is not None:
        row.group1_fullname = req.group1_fullname
    if req.group1_shortname is not None:
        row.group1_shortname = req.group1_shortname
    if req.sasac_name is not None:
        row.sasac_name = req.sasac_name
    if req.bz is not None:
        row.bz = req.bz
    row.update_time = datetime.now()
    db.commit()
    db.refresh(row)
    return {"code": 0, "msg": "success", "data": to_dict(row)}


@router.delete("/group1/{catalog_uuid}")
def delete_group1(
    catalog_uuid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    row = db.query(Group1Catalog).filter(Group1Catalog.catalog_uuid == catalog_uuid).first()
    if not row:
        return {"code": 1, "msg": "记录不存在", "data": None}
    row.status = 0
    row.update_time = datetime.now()
    db.commit()
    return {"code": 0, "msg": "success", "data": None}


@router.post("/group1/copy-from-year")
def copy_from_year(
    from_year: int = Query(..., description="源年度"),
    to_year: int = Query(..., description="目标年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if from_year == to_year:
        return {"code": 1, "msg": "源年度与目标年度不能相同", "data": None}
    sources = db.query(Group1Catalog).filter(
        Group1Catalog.stat_year == from_year,
        Group1Catalog.status == 1,
    ).all()
    if not sources:
        return {"code": 1, "msg": f"{from_year}年度无有效一级集团数据", "data": None}
    added = 0
    now = datetime.now()
    for s in sources:
        new_uuid = md5_key(s.group1_id, to_year)
        if db.query(Group1Catalog).filter(Group1Catalog.catalog_uuid == new_uuid).first():
            continue
        db.add(Group1Catalog(
            catalog_uuid=new_uuid,
            stat_year=to_year,
            group1_id=s.group1_id,
            group1_fullname=s.group1_fullname,
            group1_shortname=s.group1_shortname,
            sasac_name=s.sasac_name,
            status=1,
            bz=s.bz,
            update_time=now,
        ))
        added += 1
    db.commit()
    return {"code": 0, "msg": "success", "data": {"copied_count": added}}

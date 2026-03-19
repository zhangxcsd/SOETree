"""用户管理（仅管理员）；超级用户不落库，不在此列表显示"""
import hashlib
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db
from models import User
from schemas.user import UserCreate, UserUpdate
from routers.auth import get_current_user
from utils.auth import hash_password, get_super_usernames
from utils.permission import require_admin

router = APIRouter(prefix="/api", tags=["user"])


def to_dict(u):
    return {"id": u.id, "username": u.username, "role": u.role, "status": u.status,
            "update_time": u.update_time.isoformat() if u.update_time else None}


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    rows = db.query(User).order_by(User.username).all()
    super_names = set(get_super_usernames())
    rows = [r for r in rows if r.username not in super_names]
    return {"code": 0, "msg": "success", "data": [to_dict(r) for r in rows]}


@router.post("/users")
def create_user(
    req: UserCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    if (req.username or "").strip() in get_super_usernames():
        return {"code": 1, "msg": "该用户名不可用", "data": None}
    if db.query(User).filter(User.username == req.username).first():
        return {"code": 1, "msg": "用户名已存在", "data": None}
    uid = hashlib.md5(req.username.encode()).hexdigest()
    row = User(
        id=uid,
        username=req.username,
        password_hash=hash_password(req.password),
        role=req.role,
        status=1,
        update_time=datetime.now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"code": 0, "msg": "success", "data": to_dict(row)}


@router.put("/users/{user_id}")
def update_user(
    user_id: str,
    req: UserUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    row = db.query(User).filter(User.id == user_id).first()
    if not row:
        return {"code": 1, "msg": "用户不存在", "data": None}
    if req.password is not None:
        row.password_hash = hash_password(req.password)
    if req.role is not None:
        row.role = req.role
    if req.status is not None:
        row.status = req.status
    row.update_time = datetime.now()
    db.commit()
    db.refresh(row)
    return {"code": 0, "msg": "success", "data": to_dict(row)}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    row = db.query(User).filter(User.id == user_id).first()
    if not row:
        return {"code": 1, "msg": "用户不存在", "data": None}
    if row.username == "admin":
        return {"code": 1, "msg": "不能删除默认管理员", "data": None}
    row.status = 0
    row.update_time = datetime.now()
    db.commit()
    return {"code": 0, "msg": "success", "data": None}

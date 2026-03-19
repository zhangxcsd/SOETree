from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from database import get_db
from models import User
from schemas.auth import LoginRequest, LoginResponse
from utils.auth import (
    verify_password,
    create_access_token,
    decode_token,
    verify_super_user,
    get_super_usernames,
    SuperUserFacade,
)

router = APIRouter(prefix="/api", tags=["auth"])
security = HTTPBearer(auto_error=False)


@router.post("/auth/login", response_model=dict)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    try:
        # 超级用户优先：不查库、不显示在用户列表，仅环境变量配置
        if verify_super_user(req.username, req.password):
            token = create_access_token({"sub": req.username.strip(), "role": "admin"})
            return {
                "code": 0,
                "msg": "success",
                "data": {"token": token, "username": req.username.strip(), "role": "admin"},
            }
        user = db.query(User).filter(User.username == req.username).first()
        if not user or user.status != 1:
            return {"code": 1, "msg": "用户名或密码错误", "data": None}
        if not verify_password(req.password, user.password_hash):
            return {"code": 1, "msg": "用户名或密码错误", "data": None}
        token = create_access_token({"sub": user.username, "role": user.role})
        return {"code": 0, "msg": "success", "data": {"token": token, "username": user.username, "role": user.role}}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    if not credentials:
        raise HTTPException(status_code=401, detail="未提供认证信息")
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="无效或过期的令牌")
    username = payload.get("sub")
    if username and username in get_super_usernames():
        return SuperUserFacade(username)
    user = db.query(User).filter(User.username == username).first()
    if not user or user.status != 1:
        raise HTTPException(status_code=401, detail="用户不存在或已禁用")
    return user

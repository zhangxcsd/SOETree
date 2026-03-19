"""权限依赖：管理员/录入员装饰器"""
from fastapi import HTTPException, Depends
from routers.auth import get_current_user
from models import User


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return current_user


def require_admin_or_entry(current_user: User = Depends(get_current_user)) -> User:
    """管理员或录入员可访问（用于手工填报等）"""
    if current_user.role not in ("admin", "entry"):
        raise HTTPException(status_code=403, detail="需要管理员或录入员权限")
    return current_user

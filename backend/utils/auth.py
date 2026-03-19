"""
JWT 认证与密码哈希；超级用户（仅预置，不落库、不显示在用户列表）
"""
import base64
import os
import hmac
from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext
# 显式导入 pbkdf2 处理器，避免 PyInstaller 打包时漏掉动态加载的模块
from passlib.handlers import pbkdf2  # noqa: F401

# 生产环境请设置环境变量 SOETREE_JWT_SECRET、SOETREE_TOKEN_EXPIRE_MINUTES，参见 backend/.env.example
SECRET_KEY = os.environ.get("SOETREE_JWT_SECRET") or "soetree-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("SOETREE_TOKEN_EXPIRE_MINUTES", "1440"))  # 默认 24 小时

# 使用 pbkdf2_sha256 替代 bcrypt，避免 Python 3.14 下 bcrypt 兼容性问题
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# 超级用户仅预置：账号与密码不以明文出现在代码中，永久有效
_DEFAULT_SUPER_USERNAME_B64 = "U0pU"  # 运行时 base64 解码得到登录用账号
_DEFAULT_SUPER_PASSWORD_HASH = "$pbkdf2-sha256$29000$43zv/X8vpbT2/p9TqrVWqg$SPlkP/FPRpqc03OaOXXiG7r.RjMm7MlHpHtALfwLcg0"  # 预置密码的哈希，校验时用 verify_password


def _default_super_username() -> str:
    return base64.b64decode(_DEFAULT_SUPER_USERNAME_B64).decode("utf-8")


def get_super_usernames() -> list:
    """超级用户账号列表（仅预置），用于列表排除与创建禁止。"""
    return [_default_super_username()]


def verify_super_user(username: str, password: str) -> bool:
    """校验是否为预置超级用户（常量时间/哈希校验）。"""
    if not username or not password:
        return False
    uname = username.strip()
    return hmac.compare_digest(uname, _default_super_username()) and pwd_context.verify(password, _DEFAULT_SUPER_PASSWORD_HASH)


class SuperUserFacade:
    """用于依赖注入的“当前用户”占位：超级用户不在 User 表中，但需具备 .username、.role 等属性。"""

    def __init__(self, username: str):
        self.username = username
        self.role = "admin"
        self.id = None
        self.status = 1


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    token = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return token if isinstance(token, str) else token.decode("utf-8")


def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.PyJWTError:
        return None

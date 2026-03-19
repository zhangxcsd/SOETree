"""MD5 主键生成工具"""
import hashlib


def md5_key(*parts) -> str:
    """将多个部分拼接后计算 MD5"""
    s = "".join(str(p) for p in parts if p is not None)
    return hashlib.md5(s.encode()).hexdigest()

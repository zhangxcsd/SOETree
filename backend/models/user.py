from sqlalchemy import Column, String, SmallInteger, DateTime
from database import Base


class User(Base):
    __tablename__ = "USER"

    id = Column(String(32), primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    role = Column(String(20), nullable=False, default="user")  # admin | user
    status = Column(SmallInteger, nullable=False, default=1)  # 1=正常，0=禁用
    update_time = Column(DateTime)

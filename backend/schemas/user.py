from pydantic import BaseModel, Field
from typing import Optional


class UserCreate(BaseModel):
    username: str
    password: str = Field(..., min_length=6, description="密码至少 6 位")
    role: str = "user"


class UserUpdate(BaseModel):
    password: Optional[str] = Field(None, min_length=6, description="留空不修改；若填写则至少 6 位")
    role: Optional[str] = None
    status: Optional[int] = None


class UserResponse(BaseModel):
    id: str
    username: str
    role: str
    status: int
    update_time: Optional[str] = None

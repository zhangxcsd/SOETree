from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class Group1Create(BaseModel):
    stat_year: int
    group1_id: str
    group1_fullname: str
    group1_shortname: Optional[str] = None
    sasac_name: Optional[str] = None
    bz: Optional[str] = None


class Group1Update(BaseModel):
    group1_fullname: Optional[str] = None
    group1_shortname: Optional[str] = None
    sasac_name: Optional[str] = None
    bz: Optional[str] = None


class Group1Response(BaseModel):
    catalog_uuid: str
    stat_year: int
    group1_id: str
    group1_fullname: str
    group1_shortname: Optional[str] = None
    sasac_name: Optional[str] = None
    status: int
    bz: Optional[str] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True

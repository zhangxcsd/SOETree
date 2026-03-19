from pydantic import BaseModel
from typing import Optional


class BatchVerifyRequest(BaseModel):
    hier_uuids: list[str]


class SortItem(BaseModel):
    hier_uuid: str
    invest_sort_order: int | None = None
    mgmt_sort_order: int | None = None


class HierarchySortRequest(BaseModel):
    items: list[SortItem]


class HierarchyUpdate(BaseModel):
    """人工字段更新（只允许这些字段）"""
    mgmt_parent_id: Optional[str] = None
    mgmt_parent_name: Optional[str] = None
    invest_sort_order: Optional[int] = None
    mgmt_sort_order: Optional[int] = None
    prov_equity_level: Optional[int] = None
    invest_parent_id: Optional[str] = None
    invest_parent_name: Optional[str] = None
    invest_status: Optional[int] = None
    mgmt_status: Optional[int] = None
    main_business: Optional[str] = None
    is_manually_verified: Optional[str] = None
    bz: Optional[str] = None


class ManualHierarchyCreate(BaseModel):
    """手工在线填报：直接写入最终层级表的字段"""
    stat_year: int
    entity_id: str
    entity_fullname: str
    group1_id: str
    invest_parent_id: Optional[str] = None
    invest_parent_name: Optional[str] = None
    prov_equity_level: Optional[int] = None
    prov_mgmt_level: Optional[int] = None
    mgmt_parent_id: Optional[str] = None
    mgmt_parent_name: Optional[str] = None
    main_business: Optional[str] = None
    is_manually_verified: Optional[str] = "否"
    bz: Optional[str] = None

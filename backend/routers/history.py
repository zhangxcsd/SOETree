"""跨年度历史对比查询"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from database import get_db
from models import OrgHierarchy
from routers.auth import get_current_user
from models import User

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/history/entity-suggest")
def history_entity_suggest(
    keyword: str = Query(..., min_length=1),
    group1_id: str = Query(None),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """输入联想：按企业名称或社会信用代码模糊匹配，返回候选列表供下拉选择。"""
    q = db.query(OrgHierarchy.entity_id, OrgHierarchy.entity_fullname).filter(
        (OrgHierarchy.entity_id.like(f"%{keyword}%")) | (OrgHierarchy.entity_fullname.like(f"%{keyword}%"))
    )
    if group1_id:
        q = q.filter(OrgHierarchy.group1_id == group1_id)
    rows = q.limit(200).all()
    seen = set()
    data = []
    for r in rows:
        if r.entity_id in seen:
            continue
        seen.add(r.entity_id)
        data.append({"entity_id": r.entity_id, "entity_fullname": r.entity_fullname or r.entity_id})
        if len(data) >= limit:
            break
    return {"code": 0, "msg": "success", "data": data}


@router.get("/history/entity")
def history_entity(
    entity_id: str = Query(None),
    keyword: str = Query(None),
    group1_id: str = Query(None, description="可选，限定在一级集团内查询"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    eid = entity_id
    if not eid and keyword:
        q = db.query(OrgHierarchy).filter(
            (OrgHierarchy.entity_id.like(f"%{keyword}%")) | (OrgHierarchy.entity_fullname.like(f"%{keyword}%"))
        )
        if group1_id:
            q = q.filter(OrgHierarchy.group1_id == group1_id)
        row = q.first()
        eid = row.entity_id if row else None
    if not eid:
        return {"code": 0, "msg": "success", "data": []}
    rows = db.query(OrgHierarchy).filter(OrgHierarchy.entity_id == eid).order_by(OrgHierarchy.stat_year).all()
    data = [
        {
            "stat_year": r.stat_year,
            "entity_fullname": r.entity_fullname,
            "group1_fullname": r.group1_fullname,
            "prov_equity_level": r.prov_equity_level,
            "prov_mgmt_level": r.prov_mgmt_level,
            "equity_level_national": r.equity_level_national,
            "mgmt_level_national": r.mgmt_level_national,
            "invest_parent_name": r.invest_parent_name,
            "mgmt_parent_name": r.mgmt_parent_name,
        }
        for r in rows
    ]
    return {"code": 0, "msg": "success", "data": data}


@router.get("/history/group")
def history_group(
    group1_id: str = Query(...),
    year_from: int = Query(...),
    year_to: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = []
    for y in range(year_from, year_to + 1):
        total = db.query(OrgHierarchy).filter(
            OrgHierarchy.stat_year == y,
            OrgHierarchy.group1_id == group1_id,
        ).count()
        active = db.query(OrgHierarchy).filter(
            OrgHierarchy.stat_year == y,
            OrgHierarchy.group1_id == group1_id,
            OrgHierarchy.invest_status == 1,
        ).count()
        limited_count = db.query(OrgHierarchy).filter(
            OrgHierarchy.stat_year == y,
            OrgHierarchy.group1_id == group1_id,
            OrgHierarchy.data_source == "有限合伙数据",
        ).count()
        data.append({"stat_year": y, "total": total, "active": active, "limited_count": limited_count})
    return {"code": 0, "msg": "success", "data": data}


@router.get("/history/group-change")
def history_group_change(
    group1_id: str = Query(..., description="一级集团 ID"),
    year_from: int = Query(..., description="起始年度"),
    year_to: int = Query(..., description="结束年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """集团维度：对比两个年度之间企业层面的变动情况。

    仅比较起始年度与结束年度的层级表，识别：
    - 新增企业：只存在于 year_to
    - 减少企业：只存在于 year_from
    - 改名：同一企业（按 entity_id）名称变化
    - 省属产权级次 / 省属管理级次 上调或下调
    - 主营业务变更
    """
    if year_from == year_to:
        return {"code": 0, "msg": "success", "data": []}
    if year_from > year_to:
        year_from, year_to = year_to, year_from

    rows_from = db.query(OrgHierarchy).filter(
        OrgHierarchy.stat_year == year_from,
        OrgHierarchy.group1_id == group1_id,
    ).all()
    rows_to = db.query(OrgHierarchy).filter(
        OrgHierarchy.stat_year == year_to,
        OrgHierarchy.group1_id == group1_id,
    ).all()

    def _norm(s: str) -> str:
        return (s or "").strip()

    from_map = {r.entity_id: r for r in rows_from}
    to_map = {r.entity_id: r for r in rows_to}

    data = []

    # 新增：只在 year_to 出现
    for eid, r_to in to_map.items():
        if eid not in from_map:
            data.append(
                {
                    "entity_id": eid,
                    "entity_name_from": None,
                    "entity_name_to": r_to.entity_fullname,
                    "change_types": ["新增"],
                    "prov_equity_from": None,
                    "prov_equity_to": r_to.prov_equity_level,
                    "prov_mgmt_from": None,
                    "prov_mgmt_to": r_to.prov_mgmt_level,
                    "main_business_from": None,
                    "main_business_to": r_to.main_business,
                }
            )

    # 减少：只在 year_from 出现
    for eid, r_from in from_map.items():
        if eid not in to_map:
            data.append(
                {
                    "entity_id": eid,
                    "entity_name_from": r_from.entity_fullname,
                    "entity_name_to": None,
                    "change_types": ["减少"],
                    "prov_equity_from": r_from.prov_equity_level,
                    "prov_equity_to": None,
                    "prov_mgmt_from": r_from.prov_mgmt_level,
                    "prov_mgmt_to": None,
                    "main_business_from": r_from.main_business,
                    "main_business_to": None,
                }
            )

    # 共同存在：比较名称、级次、主业
    common_ids = set(from_map.keys()) & set(to_map.keys())
    for eid in common_ids:
        r_from = from_map[eid]
        r_to = to_map[eid]
        changes = []

        if _norm(r_from.entity_fullname) != _norm(r_to.entity_fullname):
            changes.append("改名")

        # 省属产权级次变更
        e_from = r_from.prov_equity_level
        e_to = r_to.prov_equity_level
        if e_from is not None or e_to is not None:
            if e_from is None and e_to is not None:
                changes.append("产权级次上调")
            elif e_from is not None and e_to is None:
                changes.append("产权级次下调")
            elif e_from is not None and e_to is not None and e_from != e_to:
                if e_to > e_from:
                    changes.append("产权级次上调")
                else:
                    changes.append("产权级次下调")

        # 省属管理级次变更
        m_from = r_from.prov_mgmt_level
        m_to = r_to.prov_mgmt_level
        if m_from is not None or m_to is not None:
            if m_from is None and m_to is not None:
                changes.append("管理级次上调")
            elif m_from is not None and m_to is None:
                changes.append("管理级次下调")
            elif m_from is not None and m_to is not None and m_from != m_to:
                if m_to > m_from:
                    changes.append("管理级次上调")
                else:
                    changes.append("管理级次下调")

        # 主营业务变更
        if _norm(r_from.main_business) != _norm(r_to.main_business):
            changes.append("主营业务变更")

        if not changes:
            continue

        data.append(
            {
                "entity_id": eid,
                "entity_name_from": r_from.entity_fullname,
                "entity_name_to": r_to.entity_fullname,
                "change_types": changes,
                "prov_equity_from": e_from,
                "prov_equity_to": e_to,
                "prov_mgmt_from": m_from,
                "prov_mgmt_to": m_to,
                "main_business_from": r_from.main_business,
                "main_business_to": r_to.main_business,
            }
        )

    # 为了可读性，按变化类型数量和企业名称排序
    data.sort(
        key=lambda x: (
            len(x.get("change_types") or []),
            _norm(x.get("entity_name_to") or x.get("entity_name_from")),
        )
    )
    return {"code": 0, "msg": "success", "data": data}

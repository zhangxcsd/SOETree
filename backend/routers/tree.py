"""组织层级树 API：投资层级树 / 管理层级树（嵌套 JSON）"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db
from models import OrgHierarchy
from routers.auth import get_current_user
from models import User

router = APIRouter(prefix="/api", tags=["tree"])


def _node(h, short_name=None):
    short = short_name or (h.entity_fullname[:20] + "..." if h.entity_fullname and len(h.entity_fullname) > 20 else h.entity_fullname)
    return {
        "id": h.entity_id,
        "hier_uuid": h.hier_uuid,
        "label": short,
        "entity_fullname": h.entity_fullname,
        "entity_id": h.entity_id,
        "prov_equity_level": h.prov_equity_level,
        "prov_mgmt_level": h.prov_mgmt_level,
        "rel_to_invest_parent": h.rel_to_invest_parent,
        "invest_status": h.invest_status,
        "mgmt_status": h.mgmt_status,
        "group1_fullname": h.group1_fullname,
        "invest_parent_name": h.invest_parent_name,
        "invest_parent_id": h.invest_parent_id,
        "mgmt_parent_name": h.mgmt_parent_name,
        "mgmt_parent_id": h.mgmt_parent_id,
        "invest_sort_order": h.invest_sort_order,
        "mgmt_sort_order": h.mgmt_sort_order,
        "main_business": h.main_business,
        "data_source": h.data_source,
        "is_manually_verified": h.is_manually_verified,
        "bz": h.bz,
        "equity_ratio_to_parent": float(h.equity_ratio_to_parent) if h.equity_ratio_to_parent is not None else None,
        "children": [],
    }


def _sort_children(nodes, sort_field, level_field=None):
    """按级次 + 显示排序号对每个父节点的 children 递归排序。

    排序规则：
    - 若提供 level_field（如省属管理级次/产权级次），优先按级次升序（None 视为极大值，排在最后）
    - 同一级次内按 sort_field 升序（None 视为 0，排在最前）
    - 若排序号相同，再按企业名称拼音顺序
    """
    for n in nodes:
        children = n.get("children") or []
        if children:
            children.sort(
                key=lambda c: (
                    c.get(level_field) if level_field and c.get(level_field) is not None else 10**9,
                    c.get(sort_field) if c.get(sort_field) is not None else 0,
                    (c.get("entity_fullname") or "").strip(),
                )
            )
            _sort_children(children, sort_field, level_field)


@router.get("/tree/invest")
def tree_invest(
    year: int = Query(...),
    group1_id: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(OrgHierarchy).filter(
        OrgHierarchy.stat_year == year,
        OrgHierarchy.group1_id == group1_id,
    ).order_by(OrgHierarchy.prov_equity_level, OrgHierarchy.invest_sort_order, OrgHierarchy.entity_fullname).all()

    id_to_node = {}
    roots = []
    for h in rows:
        n = _node(h)
        id_to_node[h.entity_id] = n
    for h in rows:
        n = id_to_node[h.entity_id]
        parent_id = h.invest_parent_id
        if not parent_id or parent_id not in id_to_node:
            roots.append(n)
        else:
            id_to_node[parent_id]["children"].append(n)
    _sort_children(roots, "invest_sort_order", "prov_equity_level")
    return {"code": 0, "msg": "success", "data": roots}


@router.get("/tree/mgmt")
def tree_mgmt(
    year: int = Query(...),
    group1_id: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(OrgHierarchy).filter(
        OrgHierarchy.stat_year == year,
        OrgHierarchy.group1_id == group1_id,
    ).order_by(OrgHierarchy.prov_mgmt_level, OrgHierarchy.mgmt_sort_order, OrgHierarchy.entity_fullname).all()

    id_to_node = {}
    roots = []
    for h in rows:
        n = _node(h)
        id_to_node[h.entity_id] = n
    for h in rows:
        n = id_to_node[h.entity_id]
        parent_id = (h.mgmt_parent_id or "").strip() or None
        # 自引用（如 1 级集团 mgmt_parent_id=自身）或父不在本集团内 → 作为根
        if not parent_id or parent_id == h.entity_id or parent_id not in id_to_node:
            roots.append(n)
        else:
            id_to_node[parent_id]["children"].append(n)
    _sort_children(roots, "mgmt_sort_order", "prov_mgmt_level")
    return {"code": 0, "msg": "success", "data": roots}

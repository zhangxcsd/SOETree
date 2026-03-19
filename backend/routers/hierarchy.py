from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from database import get_db
from models import OrgHierarchy, EquityEntity, Group1Catalog
from schemas.hierarchy import HierarchyUpdate, BatchVerifyRequest, HierarchySortRequest, ManualHierarchyCreate
from routers.auth import get_current_user
from utils.permission import require_admin
from utils.md5_util import md5_key
from models import User

router = APIRouter(prefix="/api", tags=["hierarchy"])


def to_dict(h):
    # 统一对外展示的数据来源名称
    ds = (h.data_source or "").strip()
    if ds in ["产权登记系统", "国资委产权登记系统"]:
        ds = "产权登记数据"
    return {
        "hier_uuid": h.hier_uuid,
        "stat_year": h.stat_year,
        "entity_id": h.entity_id,
        "entity_fullname": h.entity_fullname,
        "enterprise_category": h.enterprise_category,
        "group1_id": h.group1_id,
        "group1_fullname": h.group1_fullname,
        "invest_parent_id": h.invest_parent_id,
        "invest_parent_name": h.invest_parent_name,
        "prov_equity_level": h.prov_equity_level,
        "prov_mgmt_level": h.prov_mgmt_level,
        "equity_level_national": h.equity_level_national,
        "mgmt_level_national": h.mgmt_level_national,
        "invest_sort_order": h.invest_sort_order,
        "mgmt_parent_id": h.mgmt_parent_id,
        "mgmt_parent_name": h.mgmt_parent_name,
        "mgmt_sort_order": h.mgmt_sort_order,
        "invest_status": h.invest_status,
        "mgmt_status": h.mgmt_status,
        "main_business": h.main_business,
        "is_manually_verified": h.is_manually_verified,
        "bz": h.bz,
        "data_source": ds,
    }


@router.get("/hierarchy")
def list_hierarchy(
    year: int = Query(..., description="统计年度"),
    group1_id: str = Query(None, description="一级集团ID"),
    keyword: str = Query(None, description="企业名称关键字"),
    data_source: str = Query(None, description="数据来源"),
    is_manually_verified: str = Query(None, description="人工核验状态"),
    has_main_business: str = Query(None, description="是否已填主业：yes/no"),
    level_filled: str = Query(None, description="省属级次填报情况：all=已填全部级次, missing_mgmt=未填管理级次, missing_equity=未填产权级次"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        q = q.filter(OrgHierarchy.group1_id == group1_id)
    if keyword:
        q = q.filter(OrgHierarchy.entity_fullname.contains(keyword))
    if data_source:
        # 对于“产权登记数据”，兼容历史上存储为“产权登记系统”“国资委产权登记系统”的值
        if data_source == "产权登记数据":
            q = q.filter(OrgHierarchy.data_source.in_(["产权登记数据", "产权登记系统", "国资委产权登记系统"]))
        else:
            q = q.filter(OrgHierarchy.data_source == data_source)
    if is_manually_verified:
        q = q.filter(OrgHierarchy.is_manually_verified == is_manually_verified)
    # 按「去除首尾空格后是否为空」判断是否已填主业，避免仅空格被当成已填
    if has_main_business == "yes":
        q = q.filter(func.trim(func.coalesce(OrgHierarchy.main_business, "")) != "")
    elif has_main_business == "no":
        q = q.filter(or_(OrgHierarchy.main_business.is_(None), func.trim(func.coalesce(OrgHierarchy.main_business, "")) == ""))
    # 省属级次填报过滤
    if level_filled == "all":
        # 两个级次都不为空
        q = q.filter(
            OrgHierarchy.prov_mgmt_level.isnot(None),
            OrgHierarchy.prov_equity_level.isnot(None),
        )
    elif level_filled == "missing_mgmt":
        # 管理级次为空（无论产权级次是否已填）
        q = q.filter(
            OrgHierarchy.prov_mgmt_level.is_(None),
        )
    elif level_filled == "missing_equity":
        # 产权级次为空（无论管理级次是否已填）
        q = q.filter(
            OrgHierarchy.prov_equity_level.is_(None),
        )
    # 默认按省属管理级次升序，其次按省属产权级次、管理排序号、企业名称
    rows = q.order_by(
        OrgHierarchy.prov_mgmt_level,
        OrgHierarchy.prov_equity_level,
        OrgHierarchy.mgmt_sort_order,
        OrgHierarchy.entity_fullname,
    ).all()
    return {"code": 0, "msg": "success", "data": [to_dict(r) for r in rows]}


@router.get("/hierarchy/stats")
def hierarchy_stats(
    year: int = Query(...),
    group1_id: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 统计企业数量时，需要排除虚拟的二级企业集团节点
    # 虚拟节点特征：为统一承载有限合伙企业而创建，其社会信用代码 entity_id 前 8 位为 "00000000"
    base_q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        base_q = base_q.filter(OrgHierarchy.group1_id == group1_id)

    real_rows = base_q.filter(~OrgHierarchy.entity_id.startswith("00000000")).all()
    virtual_count = base_q.filter(OrgHierarchy.entity_id.startswith("00000000")).count()

    total = len(real_rows)
    has_mgmt_parent = sum(1 for r in real_rows if r.mgmt_parent_id)
    verified = sum(1 for r in real_rows if r.is_manually_verified == "是")

    return {
        "code": 0,
        "msg": "success",
        "data": {
            "total": total,
            "has_mgmt_parent": has_mgmt_parent,
            "verified": verified,
            "virtual_node_count": virtual_count,
        },
    }


@router.put("/hierarchy/{hier_uuid}")
def update_hierarchy(
    hier_uuid: str,
    req: HierarchyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    try:
        row = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid == hier_uuid).first()
        if not row:
            return {"code": 1, "msg": "记录不存在", "data": None}
        # 记录原始管理级次与上级管理单位，用于判断本次是否真的调整了管理层级相关字段
        orig_prov_mgmt_level = row.prov_mgmt_level
        orig_mgmt_parent_id = row.mgmt_parent_id
        manual_fields = [
            "mgmt_parent_id",
            "mgmt_parent_name",
            "invest_sort_order",
            "mgmt_sort_order",
            "invest_status",
            "mgmt_status",
            "main_business",
            "is_manually_verified",
            "bz",
        ]
        for k in manual_fields:
            v = getattr(req, k, None)
            if v is not None:
                setattr(row, k, v)

        # 若本次修改了“上级管理单位”，再做一次级次合理性校验；
        # 仅在企业和上级均存在 prov_mgmt_level 时才启用校验，避免用户只是修改主业等字段却被拦截。
        mgmt_level_changed = req.mgmt_parent_id is not None and req.mgmt_parent_id != orig_mgmt_parent_id
        if mgmt_level_changed and row.prov_mgmt_level is not None and row.prov_mgmt_level >= 2 and row.mgmt_parent_id:
            parent = (
                db.query(OrgHierarchy)
                .filter(
                    OrgHierarchy.stat_year == row.stat_year,
                    OrgHierarchy.entity_id == row.mgmt_parent_id,
                )
                .first()
            )
            if parent and parent.prov_mgmt_level is not None:
                expected_level = row.prov_mgmt_level - 1
                if parent.prov_mgmt_level != expected_level:
                    msg = (
                        f"当前企业为省属管理 {row.prov_mgmt_level} 级，上级管理单位应为省属管理 {expected_level} 级，"
                        f"但当前选择的上级管理单位（{parent.entity_fullname}）为省属管理 {parent.prov_mgmt_level} 级，请检查后再保存。"
                    )
                    return {"code": 1, "msg": msg, "data": None}

        # 产权相关字段仅对特定来源开放人工维护
        equity_editable_sources = ["手工填报", "有限合伙数据"]
        if row.data_source in equity_editable_sources:
            if req.prov_equity_level is not None:
                row.prov_equity_level = req.prov_equity_level
                # 企业自身产权级次与省属级次保持一致（手工路径）
                row.equity_level_national = req.prov_equity_level
            if req.invest_parent_id is not None:
                row.invest_parent_id = req.invest_parent_id
            if req.invest_parent_name is not None:
                row.invest_parent_name = req.invest_parent_name

        row.update_time = datetime.now()
        db.commit()
        db.refresh(row)
        return {"code": 0, "msg": "success", "data": to_dict(row)}
    except Exception as e:
        db.rollback()
        # 避免前端只看到 500，将异常信息作为业务错误返回，便于排查
        return {"code": 1, "msg": f"保存失败：{e}", "data": None}


@router.put("/hierarchy/sort")
def update_sort(
    req: HierarchySortRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    for item in req.items:
        uuid = item.hier_uuid
        inv = item.invest_sort_order
        mgmt = item.mgmt_sort_order
        if not uuid:
            continue
        row = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid == uuid).first()
        if row:
            if inv is not None:
                row.invest_sort_order = inv
            if mgmt is not None:
                row.mgmt_sort_order = mgmt
            row.update_time = datetime.now()
    db.commit()
    return {"code": 0, "msg": "success", "data": None}


@router.get("/hierarchy/search-parent")
def search_parent(
    year: int = Query(...),
    keyword: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(OrgHierarchy.entity_id, OrgHierarchy.entity_fullname).filter(
        OrgHierarchy.stat_year == year,
        OrgHierarchy.entity_fullname.contains(keyword),
    ).distinct().limit(limit)
    rows = q.all()
    data = [{"entity_id": r[0], "entity_fullname": r[1]} for r in rows]
    return {"code": 0, "msg": "success", "data": data}


@router.post("/hierarchy/sync-levels-from-equity")
def sync_levels_from_equity(
    stat_year: int = Query(..., description="统计年度"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """从 DIM_EQUITY_ENTITY 的 equity_level、mgmt_level 同步到 DIM_ORG_HIERARCHY 的 equity_level_national、mgmt_level_national（按 entity_id+年度 匹配）"""
    entities = db.query(EquityEntity).filter(EquityEntity.stat_year == stat_year).all()
    entity_map = {(e.entity_id or "").strip(): e for e in entities}
    rows = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == stat_year).all()
    updated = 0
    now = datetime.now()
    for h in rows:
        ent = entity_map.get((h.entity_id or "").strip())
        if not ent:
            continue
        h.equity_level_national = ent.equity_level
        h.mgmt_level_national = ent.mgmt_level
        h.update_time = now
        updated += 1
    db.commit()
    return {"code": 0, "msg": "success", "data": {"updated": updated, "total_hierarchy": len(rows), "total_equity": len(entities)}}


@router.post("/hierarchy/batch-verify")
def batch_verify(
    req: BatchVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    hier_uuids = req.hier_uuids
    if not hier_uuids:
        return {"code": 1, "msg": "请选择记录", "data": None}
    n = db.query(OrgHierarchy).filter(
        OrgHierarchy.hier_uuid.in_(hier_uuids),
    ).update({"is_manually_verified": "是", "update_time": datetime.now()}, synchronize_session=False)
    db.commit()
    return {"code": 0, "msg": "success", "data": {"count": n}}


@router.post("/hierarchy/manual")
def create_manual_hierarchy(
    req: ManualHierarchyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """手工在线填报：直接在层级表中新增/更新手工来源的企业"""
    stat_year = req.stat_year
    # 基本字段去掉首尾空格，避免录入时误加空格导致重复或查询困难
    entity_id = (req.entity_id or "").strip()
    entity_fullname = (req.entity_fullname or "").strip()
    group1_id = (req.group1_id or "").strip()
    if not entity_id or not entity_fullname or not group1_id:
        return {"code": 1, "msg": "企业名称、统一社会信用代码和所属一级集团为必填项", "data": None}

    invest_parent_id = (req.invest_parent_id or "").strip() or None
    invest_parent_name = (req.invest_parent_name or "").strip() or None
    mgmt_parent_id = (req.mgmt_parent_id or "").strip() or None
    mgmt_parent_name = (req.mgmt_parent_name or "").strip() or None
    main_business = (req.main_business or "").strip() or None
    bz = (req.bz or "").strip() or None
    # 查找一级集团信息
    g1 = db.query(Group1Catalog).filter(
        Group1Catalog.stat_year == stat_year,
        Group1Catalog.group1_id == group1_id,
    ).first()
    if not g1:
        return {"code": 1, "msg": "未找到对应年度的一级集团，请先在一级集团名单中维护", "data": None}

    hier_uuid = md5_key(entity_id, stat_year)
    row = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid == hier_uuid).first()

    now = datetime.now()
    if row and row.data_source != "手工填报":
        return {"code": 1, "msg": "该企业已通过其他数据来源维护，请在补录层级信息中编辑", "data": None}

    if not row:
        row = OrgHierarchy(
            hier_uuid=hier_uuid,
            stat_year=stat_year,
            entity_id=entity_id,
            entity_fullname=entity_fullname,
            group1_id=g1.group1_id,
            group1_fullname=g1.group1_fullname,
            group1_shortname=g1.group1_shortname,
            invest_parent_id=invest_parent_id,
            invest_parent_name=invest_parent_name,
            equity_level_national=req.prov_equity_level,
            prov_equity_level=req.prov_equity_level,
            invest_sort_order=None,
            invest_status=1,
            mgmt_parent_id=mgmt_parent_id,
            mgmt_parent_name=mgmt_parent_name,
            mgmt_sort_order=None,
            mgmt_level_national=req.prov_mgmt_level,
            prov_mgmt_level=req.prov_mgmt_level,
            mgmt_status=1,
            main_business=main_business,
            data_source="手工填报",
            is_manually_verified=req.is_manually_verified or "否",
            bz=bz,
            batch_time=now,
            update_time=now,
        )
        db.add(row)
    else:
        row.entity_fullname = entity_fullname
        row.group1_id = g1.group1_id
        row.group1_fullname = g1.group1_fullname
        row.group1_shortname = g1.group1_shortname
        row.invest_parent_id = invest_parent_id
        row.invest_parent_name = invest_parent_name
        row.mgmt_parent_id = mgmt_parent_id
        row.mgmt_parent_name = mgmt_parent_name
        row.prov_equity_level = req.prov_equity_level
        row.prov_mgmt_level = req.prov_mgmt_level
        row.equity_level_national = req.prov_equity_level
        row.mgmt_level_national = req.prov_mgmt_level
        row.main_business = main_business
        row.is_manually_verified = req.is_manually_verified or "否"
        row.bz = bz
        row.data_source = "手工填报"
        row.update_time = now

    db.commit()
    db.refresh(row)
    return {"code": 0, "msg": "success", "data": to_dict(row)}


@router.post("/hierarchy/batch-unverify")
def batch_unverify(
    req: BatchVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """批量取消核验：将选中记录的人工核验状态置为“否”"""
    hier_uuids = req.hier_uuids
    if not hier_uuids:
        return {"code": 1, "msg": "请选择记录", "data": None}
    n = db.query(OrgHierarchy).filter(
        OrgHierarchy.hier_uuid.in_(hier_uuids),
    ).update({"is_manually_verified": "否", "update_time": datetime.now()}, synchronize_session=False)
    db.commit()
    return {"code": 0, "msg": "success", "data": {"count": n}}


@router.post("/hierarchy/batch-delete")
def batch_delete(
    req: BatchVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    批量删除层级记录：
    - 仅允许删除数据来源为"手工填报"的记录；
    - 其他数据来源（产权登记数据、有限合伙数据等）不允许删除，会被跳过。
    """
    hier_uuids = req.hier_uuids
    if not hier_uuids:
        return {"code": 1, "msg": "请选择记录", "data": None}

    rows = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid.in_(hier_uuids)).all()
    if not rows:
        return {"code": 1, "msg": "未找到对应记录", "data": None}

    deleted = 0
    skipped = 0
    skipped_names = []

    for row in rows:
        if row.data_source == "手工填报":
            db.delete(row)
            deleted += 1
        else:
            skipped += 1
            skipped_names.append(row.entity_fullname or row.entity_id)

    db.commit()

    if skipped > 0 and deleted == 0:
        return {
            "code": 1,
            "msg": f"所选 {skipped} 条记录的数据来源不是「手工填报」，不允许删除",
            "data": {"deleted": 0, "skipped": skipped},
        }

    msg = f"已删除 {deleted} 条记录"
    if skipped > 0:
        msg += f"，另有 {skipped} 条非手工填报记录已跳过"

    return {"code": 0, "msg": msg, "data": {"deleted": deleted, "skipped": skipped}}


@router.post("/hierarchy/import-main-business-from-prev")
def import_main_business_from_prev(
    year: int = Query(..., description="目标统计年度"),
    group1_id: str = Query(None, description="可选，限定在某一级集团内复制"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    将上一年度（year-1）的核定主业批量复制到本年度：
    - 按 entity_id + stat_year 对齐上一年度与本年度的企业；
    - 仅在“本年度 main_business 为空或仅空格”且“上一年度 main_business 非空”的情况下进行覆盖；
    - 可选按 group1_id 限定在当前一级集团范围内复制。
    """
    target_year = year
    prev_year = year - 1

    # 目标年度记录
    target_q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == target_year)
    if group1_id:
        target_q = target_q.filter(OrgHierarchy.group1_id == group1_id)
    targets = target_q.all()

    if not targets:
        return {
            "code": 0,
            "msg": "本年度暂无层级数据，无需复制",
            "data": {"updated": 0, "total_targets": 0, "total_sources": 0},
        }

    # 上一年度记录，仅取有主业的
    prev_q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == prev_year)
    if group1_id:
        prev_q = prev_q.filter(OrgHierarchy.group1_id == group1_id)
    prev_rows = prev_q.all()

    def _norm(text: str) -> str:
        return (text or "").strip()

    prev_map = {
        (r.entity_id or "").strip(): r
        for r in prev_rows
        if _norm(r.main_business)
    }

    updated = 0
    now = datetime.now()
    for row in targets:
        key = (row.entity_id or "").strip()
        prev = prev_map.get(key)
        # 仅在本年度主业为空且上一年度主业非空时复制
        if not prev:
            continue
        if _norm(row.main_business):
            continue
        row.main_business = _norm(prev.main_business)
        row.update_time = now
        updated += 1

    db.commit()

    return {
        "code": 0,
        "msg": "success",
        "data": {
            "updated": updated,
            "total_targets": len(targets),
            "total_sources": len(prev_rows),
            "from_year": prev_year,
            "to_year": target_year,
        },
    }


@router.post("/hierarchy/import-mgmt-from-invest-parent")
def import_mgmt_from_invest_parent(
    year: int = Query(..., description="目标统计年度"),
    group1_id: str = Query(None, description="可选，限定在某一级集团内处理"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    按「产权上级」为 3 级及以下、且管理上级为空的企业补充上级管理单位：
    - 仅处理本年度、省属管理级次 >= 3 的企业，1/2 级企业不动；
    - 仅在“当前 mgmt_parent_id 为空”时补充，不覆盖已填写的管理上级；
    - 对于任意 L 级企业（L >= 3），只在其产权上级的省属管理级次 = L-1 时，
      才将该产权上级引为管理上级（mgmt_parent_id/name），否则不引入；
    - 跳过有限合伙虚拟节点本身（entity_id 前 8 位为 '00000000'），
      也不会把虚拟节点当作候选管理上级。

    这等价于：在“省属管理 3 级只能挂在 2 级、4 级只能挂在 3 级…”的约束下，
    尝试用产权链条为尚未维护管理上级的企业做一轮安全的初始化。
    """
    base_q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        base_q = base_q.filter(OrgHierarchy.group1_id == group1_id)
    # 真实企业：排除有限合伙虚拟节点
    real_q = base_q.filter(~OrgHierarchy.entity_id.startswith("00000000"))
    rows = real_q.all()

    if not rows:
        return {
            "code": 0,
            "msg": "本年度暂无层级数据，无需处理",
            "data": {"updated": 0, "total": 0},
        }

    id_map = {(r.entity_id or "").strip(): r for r in rows}

    def _is_blank(text: str) -> bool:
        return (text or "").strip() == ""

    updated = 0
    now = datetime.now()

    for row in rows:
        # 仅处理 3 级及以上、管理上级为空的企业
        if row.prov_mgmt_level is None or row.prov_mgmt_level < 3:
            continue
        if not _is_blank(row.mgmt_parent_id):
            continue

        parent_id = (row.invest_parent_id or "").strip()
        if not parent_id:
            continue
        parent = id_map.get(parent_id)
        if not parent:
            continue
        # 父级若为虚拟有限合伙节点，也不作为管理上级
        if (parent.entity_id or "").startswith("00000000"):
            continue
        # 仅当父级管理级次 = 子级管理级次 - 1 时，引为管理上级
        if parent.prov_mgmt_level is None:
            continue
        expected_parent_level = row.prov_mgmt_level - 1
        if parent.prov_mgmt_level != expected_parent_level:
            continue

        row.mgmt_parent_id = parent.entity_id
        row.mgmt_parent_name = parent.entity_fullname
        row.update_time = now
        updated += 1

    db.commit()

    return {
        "code": 0,
        "msg": "success",
        "data": {"updated": updated, "total": len(rows)},
    }

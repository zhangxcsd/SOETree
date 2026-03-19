"""
跑批服务：将产权登记数据、有限合伙数据 + 手工填报整合为 DIM_ORG_HIERARCHY

核心步骤（简要说明，便于日后排查逻辑）：

- Step 1: 产权/有限合伙企业数据按「国家出资企业 -> 一级集团」写入 DIM_ORG_HIERARCHY（INSERT）
- Step 2: 已存在企业只更新系统字段（不覆盖人工字段）
- Step 3: 手工填报 STG_ORG_MANUAL_INPUT 合并进层级表
- Step 3.5: 为每个一级集团创建虚拟 2 级节点「有限合伙」（entity_id = 前 8 位 0 + 集团 group1_id 后 10 位，共 18 位），
            并将尚未定级（省属产权/管理级次均有值视为已维护）的「有限合伙数据」来源企业挂到该虚拟节点下为 3 级；
            已有级次的企业不改动
- Step 4: 省属投资级次递归计算
- Step 5: 省属管理级次递归计算
- Step 6: 用企业表 DIM_EQUITY_ENTITY 回填「企业名称 / 企业产权级次 / 企业管理级次」到层级表
"""
from datetime import datetime
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import and_

from models import EquityEntity, EquityShareholder, Group1Catalog, OrgHierarchy, OrgManualInput
from utils.md5_util import md5_key


# 人工字段：跑批不覆盖
MANUAL_FIELDS = ["invest_sort_order", "invest_status", "mgmt_parent_id", "mgmt_parent_name", "mgmt_sort_order",
                 "mgmt_status", "main_business", "is_manually_verified", "bz"]

# Step2 产权更新时：这些字段仅当新值非空时才覆盖，避免源表空值冲掉层级表已有值
OVERWRITE_ONLY_IF_NON_EMPTY = [
    "invest_parent_id", "invest_parent_name", "rel_to_invest_parent", "equity_ratio_to_parent",
    "equity_level_national", "mgmt_level_national",
]


def _is_empty(v):
    """新值为空则不应覆盖原值"""
    if v is None:
        return True
    if isinstance(v, str) and (not v.strip()):
        return True
    return False


def _entity_to_hierarchy_system(ent, g1, invest_parent_id, invest_parent_name, rel_to_parent, equity_ratio,
                                equity_level_nat, mgmt_level_nat, data_source):
    """
    从 EquityEntity 构建 OrgHierarchy 系统字段。

    data_source 取值约定：
    - 产权登记导入企业：  "产权登记数据"
    - 有限合伙导入企业： "有限合伙数据"
    - 手工填报合并：     "手工填报"
    - 虚拟节点（有限合伙）："有限合伙虚拟节点"
    """
    return {
        "entity_id": ent.entity_id,
        "entity_fullname": ent.entity_fullname,
        "enterprise_category": ent.enterprise_category,
        "is_listed": ent.is_listed,
        "is_consolidated": ent.is_consolidated,
        "is_overseas": ent.is_overseas,
        "is_shell": ent.is_shell,
        "has_dormant": ent.has_dormant,
        "has_proxy_holding": ent.has_proxy_holding,
        "is_spv": ent.is_spv,
        "group1_id": g1.group1_id,
        "group1_fullname": g1.group1_fullname,
        "group1_shortname": g1.group1_shortname,
        "invest_parent_id": invest_parent_id,
        "invest_parent_name": invest_parent_name,
        "rel_to_invest_parent": rel_to_parent,
        "equity_ratio_to_parent": equity_ratio,
        "equity_level_national": equity_level_nat,
        "mgmt_level_national": mgmt_level_nat,
        "invest_status": 1,
        "mgmt_status": 1,
        "data_source": data_source,
        "batch_time": datetime.now(),
    }


def _get_equity_ratio(db: Session, entity_id: str, shareholder_id: str, shareholder_name: str, stat_year: int):
    """从 DIM_EQUITY_SHAREHOLDER 获取股权比例"""
    q = db.query(EquityShareholder).filter(
        EquityShareholder.entity_id == entity_id,
        EquityShareholder.stat_year == stat_year,
    )
    rows = q.all()
    for r in rows:
        if (shareholder_id and r.shareholder_id == shareholder_id) or \
           (shareholder_name and r.shareholder_name == shareholder_name):
            return r.equity_ratio
    return None


def _get_rel_to_entity(db: Session, entity_id: str, shareholder_id: str, shareholder_name: str, stat_year: int):
    q = db.query(EquityShareholder).filter(
        EquityShareholder.entity_id == entity_id,
        EquityShareholder.stat_year == stat_year,
    )
    for r in q.all():
        if (shareholder_id and r.shareholder_id == shareholder_id) or \
           (shareholder_name and r.shareholder_name == shareholder_name):
            return r.rel_to_entity
    return None


def _build_virtual_limited_entity_id(group1_id: str) -> str:
    """
    构造虚拟「有限合伙」节点的 entity_id 编码规则：
    - 前 8 位固定为 0
    - 后 10 位取一级集团社会信用代码 group1_id 的后 10 位
    这样既保持 18 位长度，又能保证每个集团对应一个唯一的虚拟节点。
    """
    base = (group1_id or "").strip()
    tail = base[-10:] if len(base) >= 10 else base
    virtual_id = "00000000" + tail
    # 如果不足 18 位，右侧补 0；若超过则截断到 18 位
    if len(virtual_id) < 18:
        virtual_id = virtual_id.ljust(18, "0")
    return virtual_id[:18]


def merge_manual_to_hierarchy(db: Session, stat_year: int) -> int:
    """将 STG_ORG_MANUAL_INPUT 手工填报数据合并进 DIM_ORG_HIERARCHY，一次写入即得到层级结果。返回合并条数。"""
    group1_list = db.query(Group1Catalog).filter(
        Group1Catalog.stat_year == stat_year,
        Group1Catalog.status == 1,
    ).all()
    if not group1_list:
        return 0
    g1_by_id = {(g.group1_id or "").strip(): g for g in group1_list if (g.group1_id or "").strip()}
    g1_by_name = {g.group1_fullname.strip(): g for g in group1_list}
    now = datetime.now()
    count = 0
    manuals = db.query(OrgManualInput).filter(OrgManualInput.stat_year == stat_year).all()
    for m in manuals:
        g1 = None
        group1_id = (getattr(m, "group1_id", None) or "").strip()
        if group1_id:
            g1 = g1_by_id.get(group1_id)
        if not g1 and (m.group1_fullname or "").strip():
            g1 = g1_by_name.get((m.group1_fullname or "").strip())
        if not g1:
            for g in group1_list:
                if (m.group1_fullname or "").strip() == (g.group1_fullname or "").strip():
                    g1 = g
                    break
        if not g1:
            continue
        hier_uuid = md5_key(m.entity_id, stat_year)
        existing = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid == hier_uuid).first()
        sys_data = {
            "entity_id": m.entity_id,
            "entity_fullname": m.entity_fullname,
            "enterprise_category": m.enterprise_category,
            "is_listed": m.is_listed,
            "is_consolidated": m.is_consolidated,
            "is_overseas": m.is_overseas,
            "is_shell": m.is_shell,
            "group1_id": g1.group1_id,
            "group1_fullname": g1.group1_fullname,
            "group1_shortname": g1.group1_shortname,
            "invest_parent_name": m.invest_parent_name,
            "rel_to_invest_parent": m.rel_to_invest_parent,
            "equity_ratio_to_parent": m.equity_ratio_to_parent,
            # 手工路径：视为最终层级结果，企业级次与省属级次保持一致
            "equity_level_national": m.equity_level,
            "mgmt_level_national": m.mgmt_level,
            "prov_equity_level": m.equity_level,
            "prov_mgmt_level": m.mgmt_level,
            "invest_status": 1,
            "mgmt_status": 1,
            "data_source": "手工填报",
            "batch_time": now,
        }
        invest_parent_id = (getattr(m, "invest_parent_id", None) or "").strip() or None
        mgmt_parent_id = (getattr(m, "mgmt_parent_id", None) or "").strip() or None
        if not existing:
            row = OrgHierarchy(
                hier_uuid=hier_uuid,
                stat_year=stat_year,
                **sys_data,
                invest_parent_id=invest_parent_id,
                invest_sort_order=None,
                mgmt_parent_id=mgmt_parent_id,
                mgmt_parent_name=m.mgmt_parent_name,
                mgmt_sort_order=None,
                main_business=m.main_business,
                is_manually_verified="否",
                bz=None,
                update_time=now,
            )
            db.add(row)
        else:
            for k, v in sys_data.items():
                if k not in MANUAL_FIELDS:
                    setattr(existing, k, v)
            existing.invest_parent_id = invest_parent_id
            existing.mgmt_parent_id = mgmt_parent_id
            existing.batch_time = now
            existing.update_time = now
        count += 1
    db.commit()
    return count


def attach_limited_under_virtual_nodes(db: Session, stat_year: int, group1_list):
    """
    将尚未定级的「有限合伙数据」来源企业统一挂到各集团对应的虚拟 2 级节点「有限合伙」之下。

    业务规则（与产品约定，后续排查时请参考）：
    - 虚拟节点编码：entity_id = 8 个 0 + 一级集团 group1_id 的后 10 位（不足 10 位则全取），共 18 位
    - 每个一级集团有且仅有一个虚拟节点，名称为「有限合伙（<集团全称>）」
    - 对于来源为「有限合伙数据」的企业：
        * 如果「省属产权级次」与「省属管理级次」均已有值，说明已通过产权登记或人工维护确定层级，保持不变
        * 否则：
            - 自动将其投资/管理上级设为本集团的虚拟节点
            - 在后续 Step 4/5 递归中，这些企业将被计算为 3 级企业（虚拟节点为 2 级）
    """
    from models import EquityEntity as EE, OrgHierarchy as OH  # 避免循环导入

    now = datetime.now()
    # 1. 先为每个集团创建/确保虚拟节点企业 + 层级记录
    g1_id_to_virtual_id = {}
    for g1 in group1_list:
        g1_code = (g1.group1_id or "").strip()
        if not g1_code:
            continue
        virtual_entity_id = _build_virtual_limited_entity_id(g1_code)
        g1_id_to_virtual_id[g1_code] = virtual_entity_id

        # 虚拟企业：若不存在则创建（source_system = "有限合伙虚拟节点"）
        ent = db.query(EE).filter(
            EE.stat_year == stat_year,
            EE.entity_id == virtual_entity_id,
        ).first()
        if not ent:
            ent = EE(
                entity_uuid=md5_key(virtual_entity_id, stat_year),
                stat_year=stat_year,
                entity_id=virtual_entity_id,
                entity_fullname=f"有限合伙（{g1.group1_fullname}）",
                source_system="有限合伙虚拟节点",
                update_time=now,
            )
            db.add(ent)
        else:
            # 旧数据场景下，已存在的虚拟企业也统一标记来源，便于后续按数据来源筛选
            ent.source_system = "有限合伙虚拟节点"
            ent.entity_fullname = ent.entity_fullname or f"有限合伙（{g1.group1_fullname}）"
            ent.update_time = now

        # 虚拟层级节点：若不存在则创建为 2 级企业，父级为该集团自身；
        # 若已存在（历史跑批遗留），补齐数据来源等关键字段，避免筛选不到
        hier_uuid = md5_key(virtual_entity_id, stat_year)
        h = db.query(OH).filter(OH.hier_uuid == hier_uuid).first()
        if not h:
            h = OH(
                hier_uuid=hier_uuid,
                stat_year=stat_year,
                entity_id=virtual_entity_id,
                entity_fullname=f"有限合伙（{g1.group1_fullname}）",
                group1_id=g1.group1_id,
                group1_fullname=g1.group1_fullname,
                group1_shortname=g1.group1_shortname,
                invest_parent_id=g1.group1_id,
                invest_parent_name=g1.group1_fullname,
                equity_level_national=None,
                prov_equity_level=2,
                # 虚拟节点在排序上默认放在同级最后
                invest_sort_order=99,
                invest_status=1,
                mgmt_parent_id=g1.group1_id,
                mgmt_parent_name=g1.group1_fullname,
                mgmt_sort_order=99,
                mgmt_level_national=None,
                prov_mgmt_level=2,
                mgmt_status=1,
                main_business=None,
                data_source="有限合伙虚拟节点",
                is_manually_verified="否",
                bz=None,
                batch_time=now,
                update_time=now,
            )
            db.add(h)
        else:
            # 旧数据兼容：确保虚拟节点的关键信息与当前规则一致
            h.group1_id = g1.group1_id
            h.group1_fullname = g1.group1_fullname
            h.group1_shortname = g1.group1_shortname
            h.data_source = "有限合伙虚拟节点"
            h.entity_fullname = h.entity_fullname or f"有限合伙（{g1.group1_fullname}）"
            if h.invest_sort_order is None:
                h.invest_sort_order = 99
            if h.mgmt_sort_order is None:
                h.mgmt_sort_order = 99
            h.update_time = now
    db.flush()

    # 2. 将尚未定级的有限合伙企业挂到对应虚拟节点之下
    # 「尚未定级」判定：省属产权级次 / 省属管理级次均为空
    from sqlalchemy import and_ as _and

    q = db.query(OH, EE).join(
        EE,
        _and(
            EE.entity_id == OH.entity_id,
            EE.stat_year == OH.stat_year,
        ),
    ).filter(
        OH.stat_year == stat_year,
        EE.source_system == "有限合伙数据",
        OH.prov_equity_level.is_(None),
        OH.prov_mgmt_level.is_(None),
    )

    for h, ent in q.all():
        g1_code = (h.group1_id or "").strip()
        virtual_id = g1_id_to_virtual_id.get(g1_code)
        if not virtual_id:
            # 未能匹配到一级集团（例如国家出资企业为空），则不处理
            continue
        v_name = f"有限合伙（{h.group1_fullname}）"
        h.invest_parent_id = virtual_id
        h.invest_parent_name = v_name
        h.mgmt_parent_id = virtual_id
        h.mgmt_parent_name = v_name
        h.update_time = now

    db.commit()


def run_batch(db: Session, stat_year: int) -> dict:
    """执行跑批，返回各步骤处理数和错误"""
    start = datetime.now()
    result = {"step1_insert": 0, "step2_update": 0, "step3_manual": 0, "step4_equity_level": 0, "step5_mgmt_level": 0, "errors": []}
    now = datetime.now()

    try:
        # 获取一级集团名单（有效）
        group1_list = db.query(Group1Catalog).filter(
            Group1Catalog.stat_year == stat_year,
            Group1Catalog.status == 1,
        ).all()
        if not group1_list:
            result["errors"].append("一级集团名单为空，请先在「一级集团名单管理」维护该年度名单后再跑批")
            result["duration_ms"] = int((datetime.now() - start).total_seconds() * 1000)
            return result

        g1_by_name = {g.group1_fullname.strip(): g for g in group1_list}
        g1_by_short = {g.group1_shortname.strip(): g for g in group1_list if g.group1_shortname}

        # Step 1 & 2: 产权系统 + 有限合伙数据（均来自 DIM_EQUITY_ENTITY）
        entities = db.query(EquityEntity).filter(EquityEntity.stat_year == stat_year).all()
        for ent in entities:
            nat_name = (ent.nat_invest_corp_name or "").strip()
            g1 = g1_by_name.get(nat_name) or g1_by_short.get(nat_name)
            if not g1:
                continue

            hier_uuid = md5_key(ent.entity_id, stat_year)
            existing = db.query(OrgHierarchy).filter(OrgHierarchy.hier_uuid == hier_uuid).first()

            equity_ratio = _get_equity_ratio(db, ent.entity_id, ent.main_investor_id, ent.main_investor_name, stat_year)
            rel_to = _get_rel_to_entity(db, ent.entity_id, ent.main_investor_id, ent.main_investor_name, stat_year)

            # data_source 按企业来源区分：产权登记数据 / 有限合伙数据 / 其它
            data_source = ent.source_system or "产权登记数据"

            sys_data = _entity_to_hierarchy_system(
                ent, g1,
                ent.main_investor_id, ent.main_investor_name,
                rel_to, equity_ratio,
                ent.equity_level, ent.mgmt_level,
                data_source,
            )

            if not existing:
                row = OrgHierarchy(
                    hier_uuid=hier_uuid,
                    stat_year=stat_year,
                    **sys_data,
                    invest_sort_order=None,
                    mgmt_parent_id=None,
                    mgmt_parent_name=None,
                    mgmt_sort_order=None,
                    main_business=None,
                    is_manually_verified="否",
                    bz=None,
                    prov_equity_level=None,
                    prov_mgmt_level=None,
                    update_time=now,
                )
                db.add(row)
                result["step1_insert"] += 1
            else:
                # 若该企业记录来源为手工填报，则视为人工已确定最终层级，跑批不再覆盖
                if existing.data_source == "手工填报":
                    continue
                for k, v in sys_data.items():
                    if k in OVERWRITE_ONLY_IF_NON_EMPTY and _is_empty(v):
                        continue
                    setattr(existing, k, v)
                existing.batch_time = now
                existing.update_time = now
                result["step2_update"] += 1

        db.commit()

        # Step 3: 手工填报合并
        result["step3_manual"] = merge_manual_to_hierarchy(db, stat_year)

        # Step 3.5: 为每个一级集团创建虚拟 2 级节点「有限合伙」，
        # 并将尚未定级（省属产权/管理级次均为空）的「有限合伙数据」来源企业统一挂到其下作为 3 级企业
        attach_limited_under_virtual_nodes(db, stat_year, group1_list)

        # Step 4: 省属产权级次递归
        # 根节点 = 一级集团自身（group1_id == entity_id）赋 1 级，再按 invest_parent_id 逐层向下赋 2～N 级
        hierarchies = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == stat_year).all()
        id_to_hier = {h.entity_id: h for h in hierarchies}
        for h in hierarchies:
            if h.group1_id and h.entity_id == h.group1_id:
                # 只有在此前不是 1 级时才视为本次有“核算/赋值”，避免重复跑批时计数偏大
                if h.prov_equity_level != 1:
                    h.prov_equity_level = 1
                    result["step4_equity_level"] += 1
        db.commit()
        # 递归向下
        for level in range(2, 16):
            updated = 0
            for h in hierarchies:
                if h.prov_equity_level is not None:
                    continue
                if not h.invest_parent_id:
                    continue
                parent = id_to_hier.get(h.invest_parent_id)
                if parent and parent.prov_equity_level == level - 1:
                    h.prov_equity_level = level
                    updated += 1
            if updated == 0:
                break
            result["step4_equity_level"] += updated
            db.commit()

        # Step 5: 省属管理级次计算
        # 5.1 管理根 = 名单内一级集团自身赋 1 级、自管（group1_id == entity_id）；
        #      当省属管理级次为 1 时，上级管理单位默认为自己（未填则跑批补齐）
        id_to_hier = {h.entity_id: h for h in hierarchies}
        for h in hierarchies:
            if h.group1_id and h.entity_id == h.group1_id:
                if h.prov_mgmt_level != 1:
                    h.prov_mgmt_level = 1
                    result["step5_mgmt_level"] += 1
                if not (h.mgmt_parent_id or "").strip():
                    h.mgmt_parent_id = h.entity_id
                    h.mgmt_parent_name = h.entity_fullname
                    h.update_time = now
        db.commit()

        # 5.2 依据全国管理级次与集团的全国级次做“平移”，自动推算省属管理级次
        # 思路：将集团在全国树中的级次压缩为省内 1 级，其下企业整体平移
        # L_prov(ent) = (L_nat(ent) - L_nat(group)) + 1
        # 仅在 prov_mgmt_level 为空、且全国级次信息完备时生效，避免覆盖人工维护结果
        group_nat_level = {}
        for h in hierarchies:
            if h.group1_id and h.entity_id == h.group1_id and h.mgmt_level_national is not None:
                group_nat_level[h.group1_id] = h.mgmt_level_national

        for h in hierarchies:
            if h.prov_mgmt_level is not None:
                continue
            if not h.group1_id:
                continue
            if h.mgmt_level_national is None:
                continue
            nat_root = group_nat_level.get(h.group1_id)
            if nat_root is None:
                continue
            # 平移计算：以集团为 1 级，将全国级次整体平移到省属级次
            delta = 1 - nat_root
            prov_level = (h.mgmt_level_national or 0) + delta
            if prov_level < 1:
                prov_level = 1
            if prov_level > 20:
                prov_level = 20
            h.prov_mgmt_level = prov_level
            result["step5_mgmt_level"] += 1
        db.commit()

        # 5.3 对仍未能确定级次的企业，退回到按 mgmt_parent_id 逐层递归推算
        for h in hierarchies:
            if h.prov_mgmt_level is not None:
                continue
            if not h.mgmt_parent_id:
                continue
            parent = id_to_hier.get(h.mgmt_parent_id)
            if parent and parent.prov_mgmt_level == 1:
                h.prov_mgmt_level = 2
                result["step5_mgmt_level"] += 1
        db.commit()
        for level in range(3, 16):
            updated = 0
            for h in hierarchies:
                if h.prov_mgmt_level is not None:
                    continue
                if not h.mgmt_parent_id:
                    continue
                parent = id_to_hier.get(h.mgmt_parent_id)
                if parent and parent.prov_mgmt_level == level - 1:
                    h.prov_mgmt_level = level
                    updated += 1
            if updated == 0:
                break
            result["step5_mgmt_level"] += updated
            db.commit()

        # 5.4 对省属管理级次为 2 的企业，若所属「国家出资企业」本身就是省属一级集团，
        #     且当前尚未填写上级管理单位，则默认其上级管理单位为该 1 级集团（保证“2 级=直接隶属于 1 级”的含义）
        for h in hierarchies:
            if h.prov_mgmt_level != 2:
                continue
            if not h.group1_id or h.entity_id == h.group1_id:
                continue
            # 若已经有人为维护的上级管理单位，则尊重人工结果，不强制覆盖
            if h.mgmt_parent_id:
                continue
            root = id_to_hier.get(h.group1_id)
            if not root or root.prov_mgmt_level != 1:
                continue
            h.mgmt_parent_id = root.entity_id
            h.mgmt_parent_name = root.entity_fullname
            h.update_time = now
        db.commit()

        # Step 6: 用企业表回填层级表的企业名称、企业产权级次、企业管理级次（entity_id 去空格匹配）
        # 名称：层级表为空则用企业表；企业表也为空则用统一社会信用代码占位；若层级表有而企业表无则反向回写企业表
        entities = db.query(EquityEntity).filter(EquityEntity.stat_year == stat_year).all()
        entity_map = {(e.entity_id or "").strip(): e for e in entities}
        all_hier = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == stat_year).all()
        for h in all_hier:
            # 手工路径视为最终结果，不再用企业表覆盖其名称和级次
            if h.data_source == "手工填报":
                continue
            ent = entity_map.get((h.entity_id or "").strip())
            if ent is None:
                continue
            name_from_ent = (ent.entity_fullname or "").strip()
            name_from_hier = (h.entity_fullname or "").strip()
            code = (h.entity_id or ent.entity_id or "").strip()
            # 1）优先用企业表名称回填层级表
            if not name_from_hier:
                if name_from_ent:
                    h.entity_fullname = name_from_ent
                elif code:
                    # 2）如果企业表也没有名称，则至少用统一社会信用代码占位
                    h.entity_fullname = code
            # 3）如果企业表自己没有名称，但层级表已有名称，则反向回写企业表，保持一致
            if not name_from_ent and h.entity_fullname:
                ent.entity_fullname = h.entity_fullname
                ent.update_time = now
            h.equity_level_national = ent.equity_level
            h.mgmt_level_national = ent.mgmt_level
            h.update_time = now
        db.flush()
        db.commit()

    except Exception as e:
        db.rollback()
        result["errors"].append(str(e))

    result["duration_ms"] = int((datetime.now() - start).total_seconds() * 1000)
    return result

"""
产权登记数据 Excel 解析与入库 ETL。

- 数据来源：国资委产权登记系统导出的 Excel。
- 写入表：DIM_EQUITY_ENTITY（标的企业，按 entity_id + 年度去重）、DIM_EQUITY_SHAREHOLDER（出资人）。
- 来源标记：source_system = "产权登记数据"。
- 前 37 列为企业信息，后 12 列为出资人信息；企业主键 entity_uuid = md5(entity_id, stat_year)，股东主键含 entity_id + 股东标识 + 年度。
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional
import openpyxl
from sqlalchemy.orm import Session

from models import EquityEntity, EquityShareholder
from utils.md5_util import md5_key


def _to_int(v):
    if v is None or v == "":
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        return None


def _to_int_level(v):
    """级次字段：去前后空、按整数处理（小数点截断），空或无效返回 None"""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def _to_decimal(v):
    if v is None or v == "":
        return None
    try:
        return Decimal(str(v))
    except (ValueError, TypeError):
        return None


def _to_date(v):
    if v is None or v == "":
        return None
    if hasattr(v, "date"):
        return v.date()
    try:
        return datetime.strptime(str(v)[:10].replace("/", "-"), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _to_str(v, max_len=500):
    if v is None:
        return ""
    s = str(v).strip()
    return s[:max_len] if len(s) > max_len else s


def _build_col_map(ws, row=1):
    """第一行标题 -> 列索引(1-based)"""
    m = {}
    for c in range(1, ws.max_column + 1):
        val = _to_str(ws.cell(row=row, column=c).value, 200).strip()
        if val:
            m[val] = c
    return m


def _get(ws, row_idx, col_map, *names):
    """按标题名取单元格值（支持部分匹配）"""
    for h, col in col_map.items():
        for n in names:
            if n in h and "出资人" not in h or h == n:
                v = ws.cell(row=row_idx, column=col).value
                return _to_str(v, 500) if v else ""
    return ""


def _get_num(ws, row_idx, col_map, *names):
    for h, col in col_map.items():
        for n in names:
            if n in h:
                v = ws.cell(row=row_idx, column=col).value
                return _to_decimal(v) if v is not None and v != "" else None
    return None


def _get_int(ws, row_idx, col_map, *names):
    for h, col in col_map.items():
        for n in names:
            if n in h:
                v = ws.cell(row=row_idx, column=col).value
                return _to_int(v) if v is not None and v != "" else None
    return None


def _get_int_level(ws, row_idx, col_map, *names):
    """取级次整数值：去前后空、小数点按整数处理"""
    for h, col in col_map.items():
        for n in names:
            if n in h:
                v = ws.cell(row=row_idx, column=col).value
                return _to_int_level(v)
    return None


def _get_date(ws, row_idx, col_map, *names):
    for h, col in col_map.items():
        for n in names:
            if n in h:
                v = ws.cell(row=row_idx, column=col).value
                return _to_date(v)
    return None


def _parse_entity(ws, row_idx, col_map):
    """解析标的企业信息（前37列对应标题）"""
    entity_id = _get(ws, row_idx, col_map, "统一社会信用编码", "统一社会信用代码")
    entity_fullname = ""
    for h, col in col_map.items():
        if "企业名称" in h and "出资人" not in h:
            v = ws.cell(row=row_idx, column=col).value
            entity_fullname = _to_str(v, 500) if v else ""
            break
    if not entity_id and not entity_fullname:
        return None
    reg_dom = _get(ws, row_idx, col_map, "境内注册地")
    reg_ov = _get(ws, row_idx, col_map, "境外注册地")
    reg_location = (reg_dom or reg_ov).strip()
    main_industry = _get(ws, row_idx, col_map, "主要行业") or _get(ws, row_idx, col_map, "国民经济行业大类")
    return {
        "entity_id": entity_id or "",
        "entity_fullname": entity_fullname,
        "nat_invest_corp_name": _get(ws, row_idx, col_map, "国家出资企业"),
        "main_investor_name": _get(ws, row_idx, col_map, "主要出资人"),
        "enterprise_category": _get(ws, row_idx, col_map, "企业类别"),
        "org_form": _get(ws, row_idx, col_map, "组织形式"),
        "main_industry": main_industry,
        "currency": _get(ws, row_idx, col_map, "币种"),
        "reg_capital_cny": _get_num(ws, row_idx, col_map, "注册资本（人民币万元）"),
        "reg_capital_orig": _get_num(ws, row_idx, col_map, "注册资本（原币万元）"),
        "equity_level": _get_int_level(ws, row_idx, col_map, "企业产权级次", "产权级次"),
        "mgmt_level": _get_int_level(ws, row_idx, col_map, "企业管理级次", "管理级次"),
        "reg_date": _get_date(ws, row_idx, col_map, "注册日期"),
        "rel_to_nat_invest_corp": _get(ws, row_idx, col_map, "与国家出资企业的关系"),
        "is_listed": _get(ws, row_idx, col_map, "是否上市公司"),
        "is_consolidated": _get(ws, row_idx, col_map, "是否并表"),
        "has_dormant": _get(ws, row_idx, col_map, "是否存在休眠"),
        "is_shell": _get(ws, row_idx, col_map, "是否空壳"),
        "has_proxy_holding": _get(ws, row_idx, col_map, "是否存在个人代持股"),
        "is_spv": _get(ws, row_idx, col_map, "是否特殊目的公司"),
        "reg_purpose": _get(ws, row_idx, col_map, "注册目的"),
        "sasac_name": _get(ws, row_idx, col_map, "国资监管机构"),
        "rel_to_sasac": _get(ws, row_idx, col_map, "与隶属的国资监管机构的关系"),
        "is_overseas": _get(ws, row_idx, col_map, "境内/境外"),
        "is_overseas_to_domestic": _get(ws, row_idx, col_map, "是否境外转投境内企业"),
        "reg_location": reg_location,
        "total_paid_capital_cny": _get_num(ws, row_idx, col_map, "合计出资实缴资本（人民币万元）"),
        "total_paid_capital_orig": _get_num(ws, row_idx, col_map, "合计出资实缴资本（原币万元）"),
    }


def _parse_shareholder(ws, row_idx, col_map):
    """解析出资人信息"""
    name = ""
    for h, col in col_map.items():
        if "出资人名称" in h or (h == "出资人" and "名称" in str(ws.cell(row=1, column=col).value)):
            v = ws.cell(row=row_idx, column=col).value
            name = _to_str(v, 500) if v else ""
            break
    if not name:
        return None
    sid = _get(ws, row_idx, col_map, "出资人组织机构代码")
    return {
        "shareholder_name": name,
        "shareholder_id": sid,
        "shareholder_category": _get(ws, row_idx, col_map, "出资人类别"),
        "invest_method": _get(ws, row_idx, col_map, "出资方式"),
        "invest_info": _get(ws, row_idx, col_map, "出资信息"),
        "rel_to_entity": _get(ws, row_idx, col_map, "与标的企业关系"),
        "paid_capital_orig": _get_num(ws, row_idx, col_map, "实缴金额（原币万元）"),
        "paid_capital_cny": _get_num(ws, row_idx, col_map, "实缴金额（人民币万元）"),
        "subscribed_capital_orig": _get_num(ws, row_idx, col_map, "认缴金额（原币万元）"),
        "subscribed_capital_cny": _get_num(ws, row_idx, col_map, "认缴金额（人民币万元）"),
        "equity_ratio": _get_num(ws, row_idx, col_map, "股权比例"),
    }


def run_etl(db: Session, excel_path: str, stat_year: int) -> dict:
    """执行 ETL，返回 {added, updated, shareholder_count, errors}"""
    wb = openpyxl.load_workbook(excel_path, read_only=False, data_only=True)
    ws = wb.active
    if not ws:
        return {"added": 0, "updated": 0, "shareholder_count": 0, "errors": ["Excel 无有效工作表"]}

    col_map = _build_col_map(ws)
    if not col_map:
        return {"added": 0, "updated": 0, "shareholder_count": 0, "errors": ["未找到表头"]}

    entities_seen = {}
    shareholders_in_batch = {}  # 本批已处理的 shareholder_uuid -> 实例，避免 autoflush=False 下重复 add
    added = 0
    updated = 0
    shareholder_count = 0
    errors = []
    now = datetime.now()

    for row_idx in range(2, ws.max_row + 1):
        try:
            ent = _parse_entity(ws, row_idx, col_map)
            entity_id = (ent.get("entity_id") or "").strip() if ent else ""
            entity_fullname = (ent.get("entity_fullname") or "").strip() if ent else ""
            if not entity_id and not entity_fullname:
                continue
            if not entity_id:
                errors.append(f"第{row_idx}行：缺少统一社会信用编码")
                continue
            if not ent:
                continue

            entity_uuid = md5_key(entity_id, stat_year)
            if entity_uuid not in entities_seen:
                entities_seen[entity_uuid] = True
                existing = db.query(EquityEntity).filter(EquityEntity.entity_uuid == entity_uuid).first()
                row = EquityEntity(
                    entity_uuid=entity_uuid,
                    stat_year=stat_year,
                    entity_id=entity_id,
                    entity_fullname=entity_fullname,
                    nat_invest_corp_name=ent.get("nat_invest_corp_name") or None,
                    main_investor_name=ent.get("main_investor_name") or None,
                    enterprise_category=ent.get("enterprise_category") or None,
                    org_form=ent.get("org_form") or None,
                    main_industry=ent.get("main_industry") or None,
                    currency=ent.get("currency") or None,
                    reg_capital_orig=ent.get("reg_capital_orig"),
                    reg_capital_cny=ent.get("reg_capital_cny"),
                    equity_level=ent.get("equity_level"),
                    mgmt_level=ent.get("mgmt_level"),
                    reg_date=ent.get("reg_date"),
                    rel_to_nat_invest_corp=ent.get("rel_to_nat_invest_corp") or None,
                    is_listed=ent.get("is_listed") or None,
                    is_consolidated=ent.get("is_consolidated") or None,
                    has_dormant=ent.get("has_dormant") or None,
                    is_shell=ent.get("is_shell") or None,
                    has_proxy_holding=ent.get("has_proxy_holding") or None,
                    is_spv=ent.get("is_spv") or None,
                    reg_purpose=ent.get("reg_purpose") or None,
                    sasac_name=ent.get("sasac_name") or None,
                    rel_to_sasac=ent.get("rel_to_sasac") or None,
                    is_overseas=ent.get("is_overseas") or None,
                    is_overseas_to_domestic=ent.get("is_overseas_to_domestic") or None,
                    reg_location=ent.get("reg_location") or None,
                    total_paid_capital_cny=ent.get("total_paid_capital_cny"),
                    total_paid_capital_orig=ent.get("total_paid_capital_orig"),
                    source_system="产权登记数据",
                    update_time=now,
                )
                if existing:
                    for k in ["entity_fullname", "nat_invest_corp_name", "main_investor_name", "enterprise_category",
                              "org_form", "main_industry", "currency", "reg_capital_orig", "reg_capital_cny",
                              "equity_level", "mgmt_level", "reg_date", "rel_to_nat_invest_corp", "is_listed",
                              "is_consolidated", "has_dormant", "is_shell", "has_proxy_holding", "is_spv",
                              "reg_purpose", "sasac_name", "rel_to_sasac", "is_overseas", "is_overseas_to_domestic",
                              "reg_location", "total_paid_capital_cny", "total_paid_capital_orig"]:
                        setattr(existing, k, getattr(row, k))
                    existing.update_time = now
                    updated += 1
                else:
                    db.add(row)
                    added += 1

            sh = _parse_shareholder(ws, row_idx, col_map)
            if sh:
                sh_id = (sh.get("shareholder_id") or sh.get("shareholder_name") or "").strip()
                sh_uuid = md5_key(entity_id, sh_id or sh["shareholder_name"], stat_year)
                # 先看本批是否已处理过（Session 为 autoflush=False，query 看不到本批刚 add 的）
                existing_sh = shareholders_in_batch.get(sh_uuid)
                if existing_sh is None:
                    existing_sh = db.query(EquityShareholder).filter(
                        EquityShareholder.shareholder_uuid == sh_uuid
                    ).first()
                if existing_sh:
                    existing_sh.entity_uuid = entity_uuid
                    existing_sh.stat_year = stat_year
                    existing_sh.entity_id = entity_id
                    existing_sh.entity_fullname = entity_fullname
                    existing_sh.shareholder_name = sh["shareholder_name"]
                    existing_sh.shareholder_id = sh.get("shareholder_id") or None
                    existing_sh.shareholder_category = sh.get("shareholder_category") or None
                    existing_sh.invest_method = sh.get("invest_method") or None
                    existing_sh.invest_info = sh.get("invest_info") or None
                    existing_sh.rel_to_entity = sh.get("rel_to_entity") or None
                    existing_sh.paid_capital_orig = sh.get("paid_capital_orig")
                    existing_sh.paid_capital_cny = sh.get("paid_capital_cny")
                    existing_sh.subscribed_capital_orig = sh.get("subscribed_capital_orig")
                    existing_sh.subscribed_capital_cny = sh.get("subscribed_capital_cny")
                    existing_sh.equity_ratio = sh.get("equity_ratio")
                    existing_sh.source_system = "产权登记数据"
                    existing_sh.update_time = now
                    shareholders_in_batch[sh_uuid] = existing_sh
                else:
                    sh_row = EquityShareholder(
                        shareholder_uuid=sh_uuid,
                        entity_uuid=entity_uuid,
                        stat_year=stat_year,
                        entity_id=entity_id,
                        entity_fullname=entity_fullname,
                        shareholder_name=sh["shareholder_name"],
                        shareholder_id=sh.get("shareholder_id") or None,
                        shareholder_category=sh.get("shareholder_category") or None,
                        invest_method=sh.get("invest_method") or None,
                        invest_info=sh.get("invest_info") or None,
                        rel_to_entity=sh.get("rel_to_entity") or None,
                        paid_capital_orig=sh.get("paid_capital_orig"),
                        paid_capital_cny=sh.get("paid_capital_cny"),
                        subscribed_capital_orig=sh.get("subscribed_capital_orig"),
                        subscribed_capital_cny=sh.get("subscribed_capital_cny"),
                        equity_ratio=sh.get("equity_ratio"),
                        source_system="产权登记数据",
                        update_time=now,
                    )
                    db.add(sh_row)
                    shareholders_in_batch[sh_uuid] = sh_row
                shareholder_count += 1

        except Exception as e:
            errors.append(f"第{row_idx}行：{str(e)}")

    db.commit()

    # 回写 main_investor_id、nat_invest_corp_id
    entities = db.query(EquityEntity).filter(EquityEntity.stat_year == stat_year).all()
    name_to_id = {e.entity_fullname.strip(): e.entity_id for e in entities if e.entity_fullname}
    for e in entities:
        up = False
        if e.main_investor_name:
            mid = name_to_id.get(e.main_investor_name.strip())
            if mid and e.main_investor_id != mid:
                e.main_investor_id = mid
                up = True
        if e.nat_invest_corp_name:
            nid = name_to_id.get(e.nat_invest_corp_name.strip())
            if nid and e.nat_invest_corp_id != nid:
                e.nat_invest_corp_id = nid
                up = True
        if up:
            e.update_time = now
    db.commit()

    return {"added": added, "updated": updated, "shareholder_count": shareholder_count, "errors": errors}

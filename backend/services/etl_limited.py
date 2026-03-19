"""
有限合伙数据 Excel 解析与入库 ETL。

业务约定（详见 docs/业务逻辑说明.md）：
- 目标：将有限合伙 Excel 按字段映射追加到 DIM_EQUITY_ENTITY、DIM_EQUITY_SHAREHOLDER，不新增列。
- 去重：仅对本次导入按 entity_id（企业）、entity_id+股东标识（出资人）去重；不与产权登记数据逐条比对。
- 已有企业：若企业表已存在该 entity_id+年度，则仅在原字段为空时用有限合伙数据补充，不覆盖已有值。
- 来源标记：source_system = "有限合伙数据"。
- 列映射：主体信用码取 Excel 第 3 列；国家出资企业第 30 列；认缴/实缴取第 38、41 列（合伙人维度）。其余按表头匹配。
"""
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, Optional

import openpyxl
from sqlalchemy.orm import Session

from models import EquityEntity, EquityShareholder
from utils.md5_util import md5_key


def _to_dec(v) -> Optional[Decimal]:
  if v is None or v == "":
    return None
  try:
    return Decimal(str(v))
  except (ValueError, TypeError):
    return None


def _to_str(v, max_len: int = 500) -> str:
  if v is None:
    return ""
  s = str(v).strip()
  return s[:max_len] if len(s) > max_len else s


def _to_date(v):
  if v is None or v == "":
    return None
  if hasattr(v, "date"):
    return v.date()
  from datetime import datetime as _dt
  try:
    return _dt.strptime(str(v)[:10].replace("/", "-"), "%Y-%m-%d").date()
  except (ValueError, TypeError):
    return None


def _build_header_map(ws) -> Dict[str, int]:
  """首行标题 -> 首次出现的列索引(1-based)"""
  m: Dict[str, int] = {}
  for c in range(1, ws.max_column + 1):
    val = _to_str(ws.cell(row=1, column=c).value, 200)
    if val and val not in m:
      m[val] = c
  return m


def _get_by_header(ws, row_idx: int, headers: Dict[str, int], *names: str, max_len: int = 500) -> str:
  """按表头模糊匹配取字符串"""
  for h, col in headers.items():
    for n in names:
      if n in h:
        v = ws.cell(row=row_idx, column=col).value
        return _to_str(v, max_len) if v is not None else ""
  return ""


def _get_dec_by_header(ws, row_idx: int, headers: Dict[str, int], *names: str) -> Optional[Decimal]:
  for h, col in headers.items():
    for n in names:
      if n in h:
        v = ws.cell(row=row_idx, column=col).value
        return _to_dec(v)
  return None


def _is_empty_str(v) -> bool:
  return v is None or (isinstance(v, str) and not v.strip())


def _set_if_empty_str(obj, field: str, value: str):
  if not value:
    return
  cur = getattr(obj, field, None)
  if _is_empty_str(cur):
    setattr(obj, field, value)


def _set_if_none(obj, field: str, value):
  if value is None:
    return
  if getattr(obj, field, None) is None:
    setattr(obj, field, value)


def _parse_entity_from_limited(ws, row_idx: int, headers: Dict[str, int]) -> Optional[Dict[str, Any]]:
  """从有限合伙行解析企业层面字段"""
  # 主体统一社会信用编码：明确取第 3 列
  entity_id = _to_str(ws.cell(row=row_idx, column=3).value, 50)
  entity_fullname = _get_by_header(ws, row_idx, headers, "有限合伙企业", "企业名称")
  if not entity_id and not entity_fullname:
    return None

  data: Dict[str, Any] = {
    "entity_id": entity_id or "",
    "entity_fullname": entity_fullname or "",
    # 国家出资企业：第 30 列
    "nat_invest_corp_name": _to_str(ws.cell(row=row_idx, column=30).value, 500),
    "org_form": _get_by_header(ws, row_idx, headers, "组织形式"),
    "currency": _get_by_header(ws, row_idx, headers, "币种"),
    "reg_date": _to_date(ws.cell(row=row_idx, column=headers.get("成立日期", 0))) if headers.get("成立日期") else _to_date(
      _get_by_header(ws, row_idx, headers, "成立日期")
    ),
    "is_consolidated": _get_by_header(ws, row_idx, headers, "是否并表"),
    "sasac_name": _get_by_header(ws, row_idx, headers, "所属国资监管机构", "国资监管机构"),
    "is_overseas": _get_by_header(ws, row_idx, headers, "境内境外", "境内/境外"),
  }
  return data


def _parse_shareholder_from_limited(ws, row_idx: int, headers: Dict[str, int]) -> Optional[Dict[str, Any]]:
  """从有限合伙行解析合伙人 -> 股东信息"""
  name = _get_by_header(ws, row_idx, headers, "合伙人名称")
  if not name:
    return None

  # 认缴出资额（万元）取第 38 列（合伙人维度）
  subscribed_orig = _to_dec(ws.cell(row=row_idx, column=38).value)
  # 实缴出资额（万元）取第 41 列（合伙人维度）
  paid_orig = _to_dec(ws.cell(row=row_idx, column=41).value)

  return {
    "shareholder_name": name,
    "shareholder_id": _get_by_header(ws, row_idx, headers, "合伙人统一信用编码"),
    "shareholder_category": _get_by_header(ws, row_idx, headers, "合伙人类别"),
    "invest_method": _get_by_header(ws, row_idx, headers, "出资方式"),
    "subscribed_capital_orig": subscribed_orig,
    "paid_capital_orig": paid_orig,
    "equity_ratio": _get_dec_by_header(ws, row_idx, headers, "认缴出资比例", "出资比例"),
  }


def run_etl(db: Session, excel_path: str, stat_year: int) -> dict:
  """
  有限合伙数据 ETL。
  - 按主体统一社会信用编码(entity_id) + 年度 构造 entity_uuid，与产权登记数据共用主键；
  - 若 DIM_EQUITY_ENTITY 已存在，则仅在原字段为空时用有限合伙数据补充；
  - 股东信息写入 DIM_EQUITY_SHAREHOLDER，source_system 标记为“有限合伙数据”。
  返回：{added, updated, shareholder_count, errors}
  """
  wb = openpyxl.load_workbook(excel_path, read_only=False, data_only=True)
  ws = wb.active
  if not ws:
    return {"added": 0, "updated": 0, "shareholder_count": 0, "errors": ["Excel 无有效工作表"]}

  headers = _build_header_map(ws)
  if not headers:
    return {"added": 0, "updated": 0, "shareholder_count": 0, "errors": ["未找到表头"]}

  added = 0
  updated = 0
  shareholder_count = 0
  errors = []
  now = datetime.now()

  # 批内缓存，避免同一批次重复 add 同一企业/股东
  entities_seen = set()
  shareholders_in_batch: Dict[str, EquityShareholder] = {}

  for row_idx in range(2, ws.max_row + 1):
    try:
      ent = _parse_entity_from_limited(ws, row_idx, headers)
      if not ent:
        continue
      entity_id = (ent.get("entity_id") or "").strip()
      entity_fullname = (ent.get("entity_fullname") or "").strip()
      if not entity_id:
        errors.append(f"第{row_idx}行：缺少统一社会信用编码")
        continue

      entity_uuid = md5_key(entity_id, stat_year)

      # 同一批次内，同一个 entity_uuid 只处理一次企业层面，避免重复 INSERT 触发唯一约束
      if entity_uuid not in entities_seen:
        entities_seen.add(entity_uuid)
        existing_ent = db.query(EquityEntity).filter(EquityEntity.entity_uuid == entity_uuid).first()

        if existing_ent:
          _set_if_empty_str(existing_ent, "entity_fullname", entity_fullname)
          _set_if_empty_str(existing_ent, "nat_invest_corp_name", ent.get("nat_invest_corp_name"))
          _set_if_empty_str(existing_ent, "org_form", ent.get("org_form"))
          _set_if_empty_str(existing_ent, "currency", ent.get("currency"))
          _set_if_none(existing_ent, "reg_date", ent.get("reg_date"))
          _set_if_empty_str(existing_ent, "is_consolidated", ent.get("is_consolidated"))
          _set_if_empty_str(existing_ent, "sasac_name", ent.get("sasac_name"))
          _set_if_empty_str(existing_ent, "is_overseas", ent.get("is_overseas"))
          existing_ent.update_time = now
          updated += 1
        else:
          row = EquityEntity(
            entity_uuid=entity_uuid,
            stat_year=stat_year,
            entity_id=entity_id,
            entity_fullname=entity_fullname or entity_id,
            nat_invest_corp_name=ent.get("nat_invest_corp_name") or None,
            main_investor_name=None,
            enterprise_category=None,
            org_form=ent.get("org_form") or None,
            main_industry=None,
            currency=ent.get("currency") or None,
            reg_capital_orig=None,
            reg_capital_cny=None,
            equity_level=None,
            mgmt_level=None,
            reg_date=ent.get("reg_date"),
            rel_to_nat_invest_corp=None,
            is_listed=None,
            is_consolidated=ent.get("is_consolidated") or None,
            has_dormant=None,
            is_shell=None,
            has_proxy_holding=None,
            is_spv=None,
            reg_purpose=None,
            sasac_name=ent.get("sasac_name") or None,
            rel_to_sasac=None,
            is_overseas=ent.get("is_overseas") or None,
            is_overseas_to_domestic=None,
            reg_location=None,
            total_paid_capital_cny=None,
            total_paid_capital_orig=None,
            source_system="有限合伙数据",
            update_time=now,
          )
          db.add(row)
          added += 1

      # 解析合伙人 -> 股东
      sh = _parse_shareholder_from_limited(ws, row_idx, headers)
      if sh:
        sh_id_or_name = (sh.get("shareholder_id") or sh.get("shareholder_name") or "").strip()
        sh_uuid = md5_key(entity_id, sh_id_or_name or sh["shareholder_name"], stat_year)

        existing_sh = shareholders_in_batch.get(sh_uuid)
        if existing_sh is None:
          existing_sh = db.query(EquityShareholder).filter(
            EquityShareholder.shareholder_uuid == sh_uuid
          ).first()

        if existing_sh:
          existing_sh.entity_uuid = entity_uuid
          existing_sh.stat_year = stat_year
          existing_sh.entity_id = entity_id
          existing_sh.entity_fullname = entity_fullname or existing_sh.entity_fullname
          existing_sh.shareholder_name = sh["shareholder_name"]
          _set_if_empty_str(existing_sh, "shareholder_id", sh.get("shareholder_id"))
          _set_if_empty_str(existing_sh, "shareholder_category", sh.get("shareholder_category"))
          _set_if_empty_str(existing_sh, "invest_method", sh.get("invest_method"))
          _set_if_none(existing_sh, "subscribed_capital_orig", sh.get("subscribed_capital_orig"))
          _set_if_none(existing_sh, "paid_capital_orig", sh.get("paid_capital_orig"))
          _set_if_none(existing_sh, "equity_ratio", sh.get("equity_ratio"))
          if _is_empty_str(existing_sh.source_system):
            existing_sh.source_system = "有限合伙数据"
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
            invest_info=None,
            rel_to_entity=None,
            paid_capital_orig=sh.get("paid_capital_orig"),
            paid_capital_cny=None,
            subscribed_capital_orig=sh.get("subscribed_capital_orig"),
            subscribed_capital_cny=None,
            equity_ratio=sh.get("equity_ratio"),
            source_system="有限合伙数据",
            update_time=now,
          )
          db.add(sh_row)
          shareholders_in_batch[sh_uuid] = sh_row
        shareholder_count += 1

    except Exception as e:
      errors.append(f"第{row_idx}行：{str(e)}")

  db.commit()

  return {
    "added": added,
    "updated": updated,
    "shareholder_count": shareholder_count,
    "errors": errors,
  }


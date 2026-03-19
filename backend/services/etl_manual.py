"""手工填报 Excel 解析入库 STG_ORG_MANUAL_INPUT"""
from datetime import datetime

# 单次导入最大数据行数（不含表头），避免内存与超时
MAX_IMPORT_ROWS = 10000
from decimal import Decimal
import openpyxl
from sqlalchemy.orm import Session
from models import OrgManualInput, OrgHierarchy, Group1Catalog
from utils.md5_util import md5_key


def _to_str(v, max_len=500):
    if v is None:
        return ""
    return str(v).strip()[:max_len]


def _to_decimal(v):
    if v is None or v == "":
        return None
    try:
        return Decimal(str(v))
    except (ValueError, TypeError):
        return None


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


def run_etl(db: Session, excel_path: str, stat_year: int, import_batch: str, submit_user: str = None, dry_run: bool = False) -> dict:
    """
    解析手工填报 Excel，写入 STG_ORG_MANUAL_INPUT。

    返回 {added, errors}。
    - 正式导入（dry_run=False）：added 表示新增的 STG 记录数。
    - 预检查（dry_run=True）：added 表示通过全部校验的有效行数，本函数不对数据库做任何写入。
    """
    wb = openpyxl.load_workbook(excel_path, read_only=False, data_only=True)
    ws = wb.active
    if not ws:
        return {"added": 0, "errors": ["无有效工作表"]}

    col_map = {}
    for c in range(1, ws.max_column + 1):
        v = _to_str(ws.cell(row=1, column=c).value, 100)
        if v:
            col_map[v] = c
    # 匹配列：统一社会信用、企业全称、所属一级集团
    def g(r, *names):
        for n in names:
            for h, col in col_map.items():
                if n in h:
                    v = ws.cell(row=r, column=col).value
                    return _to_str(v, 500) if v else ""
        return ""

    def gd(r, *names):
        for n in names:
            for h, col in col_map.items():
                if n in h:
                    v = ws.cell(row=r, column=col).value
                    return _to_decimal(v) if v not in (None, "") else None
        return None

    def gi(r, *names):
        for n in names:
            for h, col in col_map.items():
                if n in h:
                    v = ws.cell(row=r, column=col).value
                    return _to_int(v) if v not in (None, "") else None
        return None

    def gi_level(r, *names):
        """级次：去前后空、小数点按整数"""
        for n in names:
            for h, col in col_map.items():
                if n in h:
                    v = ws.cell(row=r, column=col).value
                    return _to_int_level(v)
        return None

    added = 0
    errors = []
    max_row_to_process = min(ws.max_row, 1 + MAX_IMPORT_ROWS)
    if ws.max_row > max_row_to_process:
        errors.append(f"表格共 {ws.max_row} 行数据，仅处理前 {MAX_IMPORT_ROWS} 行；超出部分请拆分后分批导入。")
    now = datetime.now()

    # 一级集团名单：用于校验所属一级集团社会信用代码必填且存在
    group1_rows = db.query(Group1Catalog).filter(
        Group1Catalog.stat_year == stat_year,
        Group1Catalog.status == 1,
    ).all()
    g1_by_id = {(g.group1_id or "").strip(): g for g in group1_rows if (g.group1_id or "").strip()}

    # 读取系统内已有的代码-名称映射，用于质量校验（避免一码多名/一名多码）
    existing_rows = db.query(OrgHierarchy.entity_id, OrgHierarchy.entity_fullname).filter(
        OrgHierarchy.stat_year == stat_year
    ).all()
    existing_by_id = {}
    existing_by_name = {}
    for eid, name in existing_rows:
        code = _to_str(eid, 32)
        nm = _to_str(name, 500)
        if code:
            if code not in existing_by_id and nm:
                existing_by_id[code] = nm
        if nm:
            if nm not in existing_by_name and code:
                existing_by_name[nm] = code

    # 当前导入文件内的映射，用于检测本次模板中的自相矛盾情况
    file_id_to_name = {}
    file_name_to_id = {}

    for row_idx in range(2, max_row_to_process + 1):
        try:
            entity_id = g(row_idx, "统一社会信用", "entity_id")
            entity_fullname = g(row_idx, "企业全称", "entity_fullname")
            group1_id_raw = _to_str(g(row_idx, "所属一级集团社会信用代码", "group1_id"), 50).strip()
            group1_fullname = g(row_idx, "所属一级集团全称", "group1_fullname")
            prov_equity = gi_level(row_idx, "省属产权级次", "产权级次")
            prov_mgmt = gi_level(row_idx, "省属管理级次", "管理级次")
            invest_parent_id = _to_str(g(row_idx, "上级投资单位社会信用代码", "invest_parent_id"), 50).strip()
            invest_parent_name = g(row_idx, "上级投资", "invest_parent_name")
            mgmt_parent_id = _to_str(g(row_idx, "上级管理单位社会信用代码", "mgmt_parent_id"), 50).strip()
            mgmt_parent_name = g(row_idx, "上级管理", "mgmt_parent_name")
            if not entity_id or not entity_fullname:
                errors.append(f"第{row_idx}行：统一社会信用代码、企业全称为必填")
                continue
            if not group1_id_raw or not (group1_fullname or "").strip():
                errors.append(f"第{row_idx}行：所属一级集团社会信用代码、所属一级集团全称为必填")
                continue
            if len(group1_id_raw) != 18:
                errors.append(f"第{row_idx}行：所属一级集团社会信用代码“{group1_id_raw}”长度为 {len(group1_id_raw)}，应为 18 位")
                continue
            g1 = g1_by_id.get(group1_id_raw)
            if not g1:
                errors.append(f"第{row_idx}行：所属一级集团社会信用代码“{group1_id_raw}”不在本年度一级集团名单中，请先在一级集团名单中维护")
                continue
            group1_fullname = g1.group1_fullname or (group1_fullname or "").strip()
            if prov_equity is None or prov_mgmt is None:
                errors.append(f"第{row_idx}行：省属产权级次、省属管理级次为必填，且须为有效整数")
                continue
            if not (1 <= prov_equity <= 20) or not (1 <= prov_mgmt <= 20):
                errors.append(f"第{row_idx}行：省属产权级次、省属管理级次应在 1～20 之间")
                continue
            if not invest_parent_id or not (invest_parent_name or "").strip() or not mgmt_parent_id or not (mgmt_parent_name or "").strip():
                errors.append(
                    f"第{row_idx}行：上级投资单位社会信用代码、上级投资单位名称、上级管理单位社会信用代码、上级管理单位名称为必填"
                )
                continue
            if len(invest_parent_id) != 18:
                errors.append(f"第{row_idx}行：上级投资单位社会信用代码“{invest_parent_id}”长度为 {len(invest_parent_id)}，应为 18 位")
                continue
            if len(mgmt_parent_id) != 18:
                errors.append(f"第{row_idx}行：上级管理单位社会信用代码“{mgmt_parent_id}”长度为 {len(mgmt_parent_id)}，应为 18 位")
                continue

            # 统一社会信用代码质量检查：长度 18，去除首尾空格后一致
            code = entity_id.strip()
            if len(code) != 18:
                errors.append(f"第{row_idx}行：统一社会信用代码“{code}”长度为 {len(code)}，应为 18 位，请检查")
                continue

            # 当前文件内自查：同一代码对应不同名称 / 同一名称对应不同代码
            prev_name = file_id_to_name.get(code)
            if prev_name and prev_name != entity_fullname:
                errors.append(
                    f"第{row_idx}行：统一社会信用代码“{code}”在本文件中已对应企业名称“{prev_name}”，本行名称为“{entity_fullname}”，请统一后再导入"
                )
                continue
            file_id_to_name[code] = entity_fullname

            prev_code = file_name_to_id.get(entity_fullname)
            if prev_code and prev_code != code:
                errors.append(
                    f"第{row_idx}行：企业名称“{entity_fullname}”在本文件中已对应统一社会信用代码“{prev_code}”，本行为“{code}”，请统一后再导入"
                )
                continue
            file_name_to_id[entity_fullname] = code

            # 与系统现有数据比对：同一码多名 / 一名多码
            exist_name = existing_by_id.get(code)
            if exist_name and exist_name != entity_fullname:
                errors.append(
                    f"第{row_idx}行：统一社会信用代码“{code}”在系统中已对应企业名称“{exist_name}”，本行名称为“{entity_fullname}”，"
                    f"为避免一码多名，请先在系统中统一名称或确认后再导入"
                )
                continue

            exist_code = existing_by_name.get(entity_fullname)
            if exist_code and exist_code != code:
                errors.append(
                    f"第{row_idx}行：企业名称“{entity_fullname}”在系统中已对应统一社会信用代码“{exist_code}”，本行为“{code}”，"
                    f"为避免一名多码，请检查是否录入错误"
                )
                continue

            main_business_val = (g(row_idx, "核定主业", "main_business") or "").strip()
            if not main_business_val:
                errors.append(f"第{row_idx}行：核定主业为必填项")
                continue

            # 预检查模式：到这里说明该行通过所有校验，只统计有效行数，不写库
            if dry_run:
                added += 1
                continue

            stg_uuid = md5_key(code, stat_year, "manual")
            existing = db.query(OrgManualInput).filter(OrgManualInput.stg_uuid == stg_uuid).first()
            row = OrgManualInput(
                stg_uuid=stg_uuid,
                stat_year=stat_year,
                entity_id=code,
                entity_fullname=entity_fullname,
                group1_id=group1_id_raw,
                group1_fullname=group1_fullname,
                invest_parent_id=invest_parent_id,
                invest_parent_name=(invest_parent_name or "").strip() or None,
                mgmt_parent_id=mgmt_parent_id,
                mgmt_parent_name=(mgmt_parent_name or "").strip() or None,
                main_business=main_business_val,
                bz=g(row_idx, "备注", "bz") or None,
                equity_ratio_to_parent=gd(row_idx, "股权比例", "equity_ratio") or None,
                rel_to_invest_parent=g(row_idx, "与上级关系") or None,
                equity_level=prov_equity,
                mgmt_level=prov_mgmt,
                import_batch=import_batch,
                submit_user=submit_user,
                submit_time=now,
                update_time=now,
            )
            if existing:
                for k in ["entity_fullname", "group1_id", "group1_fullname", "invest_parent_id", "invest_parent_name", "mgmt_parent_id", "mgmt_parent_name",
                          "main_business", "bz", "equity_ratio_to_parent", "rel_to_invest_parent", "equity_level", "mgmt_level"]:
                    setattr(existing, k, getattr(row, k))
                existing.update_time = now
            else:
                db.add(row)
                added += 1
        except Exception as e:
            errors.append(f"第{row_idx}行：{str(e)}")

    if not dry_run:
        db.commit()
    return {"added": added, "errors": errors}

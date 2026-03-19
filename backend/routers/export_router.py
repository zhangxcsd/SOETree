"""层级导出（Excel / JSON）与模板下载"""
import io
import os
import sys
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db
from models import OrgHierarchy
from routers.auth import get_current_user
from models import User
import openpyxl
from openpyxl.styles import Font, PatternFill

router = APIRouter(prefix="/api", tags=["export"])


def _get_template_path():
    """获取打包后模板路径"""
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "templates", "manual_template.xlsx")
    return os.path.join(os.path.dirname(__file__), "..", "templates", "manual_template.xlsx")


@router.get("/export/hierarchy")
def export_hierarchy(
    year: int = Query(...),
    group1_id: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        q = q.filter(OrgHierarchy.group1_id == group1_id)
    rows = q.order_by(OrgHierarchy.prov_equity_level, OrgHierarchy.invest_sort_order,
                      OrgHierarchy.prov_mgmt_level, OrgHierarchy.mgmt_sort_order).all()

    wb = openpyxl.Workbook()
    # Sheet 1: 投资层级
    ws1 = wb.active
    ws1.title = "投资层级"
    headers1 = ["企业名称", "社会信用代码", "所属一级集团", "上级投资单位", "省属产权级次", "企业产权级次", "与上级关系", "核定主业", "状态"]
    for c, h in enumerate(headers1, 1):
        ws1.cell(row=1, column=c, value=h)
    for r, row in enumerate(rows, 2):
        ws1.cell(row=r, column=1, value=row.entity_fullname)
        ws1.cell(row=r, column=2, value=row.entity_id)
        ws1.cell(row=r, column=3, value=row.group1_fullname)
        ws1.cell(row=r, column=4, value=row.invest_parent_name)
        ws1.cell(row=r, column=5, value=row.prov_equity_level)
        ws1.cell(row=r, column=6, value=row.equity_level_national)
        ws1.cell(row=r, column=7, value=row.rel_to_invest_parent)
        ws1.cell(row=r, column=8, value=row.main_business)
        ws1.cell(row=r, column=9, value="正常" if row.invest_status == 1 else "注销")
    # Sheet 2: 管理层级
    ws2 = wb.create_sheet("管理层级")
    headers2 = ["企业名称", "社会信用代码", "所属一级集团", "上级管理单位", "省属管理级次", "企业管理级次", "核定主业", "状态"]
    for c, h in enumerate(headers2, 1):
        ws2.cell(row=1, column=c, value=h)
    for r, row in enumerate(rows, 2):
        ws2.cell(row=r, column=1, value=row.entity_fullname)
        ws2.cell(row=r, column=2, value=row.entity_id)
        ws2.cell(row=r, column=3, value=row.group1_fullname)
        ws2.cell(row=r, column=4, value=row.mgmt_parent_name)
        ws2.cell(row=r, column=5, value=row.prov_mgmt_level)
        ws2.cell(row=r, column=6, value=row.mgmt_level_national)
        ws2.cell(row=r, column=7, value=row.main_business)
        ws2.cell(row=r, column=8, value="正常" if row.mgmt_status == 1 else "注销")

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=hierarchy_{year}.xlsx"},
    )


@router.get("/export/hierarchy/json")
def export_hierarchy_json(
    year: int = Query(...),
    group1_id: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    导出层级数据为 JSON：
    - 结构对齐「主业与层级维护」表格字段，便于二次处理
    - 按年度 + 可选一级集团过滤，排序与 Excel 导出保持一致
    """
    q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        q = q.filter(OrgHierarchy.group1_id == group1_id)
    rows = q.order_by(
        OrgHierarchy.prov_equity_level,
        OrgHierarchy.invest_sort_order,
        OrgHierarchy.prov_mgmt_level,
        OrgHierarchy.mgmt_sort_order,
    ).all()

    result = []
    for r in rows:
        result.append(
            {
                "stat_year": r.stat_year,
                "entity_id": r.entity_id,
                "entity_fullname": r.entity_fullname,
                "group1_id": r.group1_id,
                "group1_fullname": r.group1_fullname,
                "data_source": r.data_source,
                "prov_equity_level": r.prov_equity_level,
                "equity_level_national": r.equity_level_national,
                "prov_mgmt_level": r.prov_mgmt_level,
                "mgmt_level_national": r.mgmt_level_national,
                "invest_parent_id": r.invest_parent_id,
                "invest_parent_name": r.invest_parent_name,
                "rel_to_invest_parent": r.rel_to_invest_parent,
                "equity_ratio_to_parent": float(r.equity_ratio_to_parent) if r.equity_ratio_to_parent is not None else None,
                "invest_status": r.invest_status,
                "invest_sort_order": r.invest_sort_order,
                "mgmt_parent_id": r.mgmt_parent_id,
                "mgmt_parent_name": r.mgmt_parent_name,
                "mgmt_status": r.mgmt_status,
                "mgmt_sort_order": r.mgmt_sort_order,
                "main_business": r.main_business,
                "is_manually_verified": r.is_manually_verified,
                "bz": r.bz,
            }
        )
    # FastAPI 会自动以 JSON 返回 result 列表
    return result


@router.get("/export/hierarchy/manual-format")
def export_hierarchy_manual_format(
    year: int = Query(...),
    group1_id: str = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """按企业维度导出：每条记录包含管理+产权层级，列格式与「下载手工填报模板」一致，便于二次编辑或导入。"""
    q = db.query(OrgHierarchy).filter(OrgHierarchy.stat_year == year)
    if group1_id:
        q = q.filter(OrgHierarchy.group1_id == group1_id)
    rows = q.order_by(
        OrgHierarchy.group1_id,
        OrgHierarchy.prov_mgmt_level,
        OrgHierarchy.mgmt_sort_order,
        OrgHierarchy.prov_equity_level,
        OrgHierarchy.invest_sort_order,
    ).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "按企业导出"
    red_font = Font(color="FF0000")
    # 与手工填报模板列顺序一致：本企业 → 所属集团 → 管理块 → 产权块 → 主业与备注
    headers = [
        "统一社会信用代码*", "企业全称*",
        "所属一级集团社会信用代码*", "所属一级集团全称*",
        "省属管理级次*", "上级管理单位社会信用代码*", "上级管理单位名称*",
        "省属产权级次*", "上级投资单位社会信用代码*", "上级投资单位名称*",
        "核定主业*", "备注"
    ]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=c, value=h)
        if "*" in h:
            cell.font = red_font
    for r, row in enumerate(rows, 2):
        ws.cell(row=r, column=1, value=row.entity_id or "")
        ws.cell(row=r, column=2, value=row.entity_fullname or "")
        ws.cell(row=r, column=3, value=row.group1_id or "")
        ws.cell(row=r, column=4, value=row.group1_fullname or "")
        ws.cell(row=r, column=5, value=row.prov_mgmt_level)
        ws.cell(row=r, column=6, value=row.mgmt_parent_id or "")
        ws.cell(row=r, column=7, value=row.mgmt_parent_name or "")
        ws.cell(row=r, column=8, value=row.prov_equity_level)
        ws.cell(row=r, column=9, value=row.invest_parent_id or "")
        ws.cell(row=r, column=10, value=row.invest_parent_name or "")
        ws.cell(row=r, column=11, value=row.main_business or "")
        ws.cell(row=r, column=12, value=row.bz or "")

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=hierarchy_manual_{year}.xlsx"},
    )


@router.get("/export/template/manual")
def export_template_manual(
    current_user: User = Depends(get_current_user),
):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "手工填报"
    red_font = Font(color="FF0000")
    # 列顺序：本企业标识 → 所属集团 → 管理块（级次→代码→名称）→ 产权块（级次→代码→名称）→ 主业与备注，避免填报时在管理与产权间跳跃
    labels = [
        "统一社会信用代码*", "企业全称*",
        "所属一级集团社会信用代码*", "所属一级集团全称*",
        "省属管理级次*", "上级管理单位社会信用代码*", "上级管理单位名称*",
        "省属产权级次*", "上级投资单位社会信用代码*", "上级投资单位名称*",
        "核定主业*", "备注"
    ]
    for c, l in enumerate(labels, 1):
        cell = ws.cell(row=1, column=c, value=l)
        if "*" in l:
            cell.font = red_font
    ws.cell(row=2, column=1, value="示例：91100000XXXXXXXX")
    ws.cell(row=2, column=2, value="示例企业有限公司")
    ws.cell(row=2, column=3, value="18位，与一级集团名单中代码一致")
    ws.cell(row=2, column=4, value="需与一级集团名单一致")
    ws.cell(row=2, column=5, value="1")
    ws.cell(row=2, column=6, value="18位")
    ws.cell(row=2, column=7, value="上级管理单位全称")
    ws.cell(row=2, column=8, value="2")
    ws.cell(row=2, column=9, value="18位")
    ws.cell(row=2, column=10, value="上级投资单位全称")
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=manual_template.xlsx"},
    )

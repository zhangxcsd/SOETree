from sqlalchemy import Column, String, Integer, DateTime, Numeric
from database import Base


class OrgManualInput(Base):
    __tablename__ = "STG_ORG_MANUAL_INPUT"

    stg_uuid = Column(String(32), primary_key=True)
    stat_year = Column(Integer, nullable=False)
    entity_id = Column(String(50), nullable=False)
    entity_fullname = Column(String(500), nullable=False)
    group1_id = Column(String(50))
    group1_fullname = Column(String(500), nullable=False)
    enterprise_category = Column(String(50))
    org_form = Column(String(50))
    is_overseas = Column(String(10))
    reg_location = Column(String(500))
    currency = Column(String(20))
    reg_capital_cny = Column(Numeric(20, 4))
    is_listed = Column(String(2))
    is_consolidated = Column(String(2))
    is_shell = Column(String(2))
    invest_parent_id = Column(String(50))
    invest_parent_name = Column(String(500))
    rel_to_invest_parent = Column(String(50))
    equity_ratio_to_parent = Column(Numeric(10, 4))
    equity_level = Column(Integer)
    invest_sort_order = Column(Integer)
    mgmt_parent_id = Column(String(50))
    mgmt_parent_name = Column(String(500))
    mgmt_level = Column(Integer)
    mgmt_sort_order = Column(Integer)
    main_business = Column(String(1000))
    bz = Column(String(500))
    import_batch = Column(String(100))
    submit_user = Column(String(100))
    submit_time = Column(DateTime)
    update_time = Column(DateTime)

from sqlalchemy import Column, String, Integer, DateTime, Numeric
from database import Base


class EquityShareholder(Base):
    __tablename__ = "DIM_EQUITY_SHAREHOLDER"

    shareholder_uuid = Column(String(32), primary_key=True)
    entity_uuid = Column(String(32), nullable=False)
    stat_year = Column(Integer, nullable=False)
    entity_id = Column(String(50), nullable=False)
    entity_fullname = Column(String(500))
    shareholder_name = Column(String(500), nullable=False)
    shareholder_id = Column(String(50))
    shareholder_category = Column(String(100))
    invest_method = Column(String(200))
    invest_info = Column(String(500))
    rel_to_entity = Column(String(50))
    paid_capital_orig = Column(Numeric(20, 6))
    paid_capital_cny = Column(Numeric(20, 6))
    subscribed_capital_orig = Column(Numeric(20, 6))
    subscribed_capital_cny = Column(Numeric(20, 6))
    equity_ratio = Column(Numeric(10, 4))
    source_system = Column(String(50), default="产权登记数据")
    update_time = Column(DateTime)

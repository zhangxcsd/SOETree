"""产权数据导入历史记录"""
from sqlalchemy import Column, Integer, String, DateTime, Text
from database import Base


class ImportLog(Base):
    __tablename__ = "IMPORT_LOG"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_type = Column(String(20), nullable=False)  # 产权登记 | 有限合伙 | 手工填报
    stat_year = Column(Integer, nullable=False)
    run_time = Column(DateTime, nullable=False)
    added = Column(Integer, default=0)
    updated = Column(Integer, default=0)
    shareholder_count = Column(Integer, default=0)  # 产权/有限合伙用；手工填报时可为 0
    error_msg = Column(Text)
    operator = Column(String(50))

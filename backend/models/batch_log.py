from sqlalchemy import Column, String, Integer, DateTime, Text
from database import Base


class BatchLog(Base):
    """跑批历史记录"""
    __tablename__ = "BATCH_RUN_LOG"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stat_year = Column(Integer, nullable=False)
    step1_insert = Column(Integer, default=0)
    step2_update = Column(Integer, default=0)
    step3_manual = Column(Integer, default=0)
    step4_equity_level = Column(Integer, default=0)
    step5_mgmt_level = Column(Integer, default=0)
    duration_ms = Column(Integer, default=0)
    error_msg = Column(Text)
    run_time = Column(DateTime)

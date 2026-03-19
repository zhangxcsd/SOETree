from sqlalchemy import Column, String, Integer, SmallInteger, DateTime
from database import Base


class Group1Catalog(Base):
    __tablename__ = "DIM_GROUP1_CATALOG"

    catalog_uuid = Column(String(32), primary_key=True)
    stat_year = Column(Integer, nullable=False)
    group1_id = Column(String(50), nullable=False)
    group1_fullname = Column(String(500), nullable=False)
    group1_shortname = Column(String(50))
    sasac_name = Column(String(200))
    status = Column(SmallInteger, nullable=False, default=1)
    bz = Column(String(500))
    update_time = Column(DateTime)

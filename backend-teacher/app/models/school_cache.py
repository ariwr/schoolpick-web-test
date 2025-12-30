from sqlalchemy import Column, Integer, String, JSON, DateTime
from sqlalchemy.sql import func
from app.database import Base

class SchoolCache(Base):
    __tablename__ = "cached_schools"
    
    # Standard Code (SD_SCHUL_CODE) as PK
    standard_code = Column(String(20), primary_key=True, index=True)
    
    # Text Fields
    name = Column(String(100), nullable=False) # SCHUL_NM
    address = Column(String(200)) # ORG_RDNMA
    
    # Codes for API Calls
    edu_office_code = Column(String(10)) # ATPT_OFCDC_SC_CODE
    schul_knd_code = Column(String(10)) # SCHUL_KND_SC_CODE (04 for High School)
    
    # Cached Data (JSON for flexibility)
    # Stores: { "1": 10, "2": 9, "3": 10 } (Grade -> Class Count)
    class_count_data = Column(JSON, nullable=True) 
    
    # Stores: { "Mathematics": 5, "Korean": 4 } (Subject -> Teacher Count)
    teacher_count_data = Column(JSON, nullable=True)
    
    # Stores: Class Hours Status (apiType 08)
    class_hours_data = Column(JSON, nullable=True)
    
    # Stores: Teacher Qualification Status (apiType 64)
    teacher_qualification_data = Column(JSON, nullable=True)
    
    # Stores: School Status (apiType 62)
    school_status_data = Column(JSON, nullable=True)
    
    last_updated = Column(DateTime(timezone=True), onupdate=func.now(), default=func.now())

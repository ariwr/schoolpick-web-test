from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base
import enum

class SchoolDataCategory(str, enum.Enum):
    STUDENT_COUNT = "STUDENT_COUNT"     # apiType 09
    CLASS_HOURS = "CLASS_HOURS"         # apiType 08
    TEACHER_STATS = "TEACHER_STATS"     # apiType 24
    TEACHER_QUAL = "TEACHER_QUAL"       # apiType 64
    SCHOOL_STATUS = "SCHOOL_STATUS"     # apiType 62

class SchoolDataCache(Base):
    """
    Smart Cache for School API Data.
    Stores raw JSON from API, but allows manual override.
    """
    __tablename__ = "school_data_caches"

    id = Column(Integer, primary_key=True, index=True)
    
    # Link to the School (Basic Info)
    school_code = Column(String(20), ForeignKey("cached_schools.standard_code", ondelete="CASCADE"), nullable=False, index=True)
    
    # Category of data
    category = Column(String(50), nullable=False) # We store Enum as string for simplicity in some DBs, or use Enum type
    
    # The actual data
    raw_json = Column(JSON, nullable=True)
    
    # Smart Cache Flags
    is_manually_edited = Column(Boolean, default=False)
    
    # Fresheness
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), default=func.now())
    
    # Relationship
    school = relationship("SchoolCache", backref="data_caches")

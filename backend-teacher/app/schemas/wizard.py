from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from app.schemas.school_data import DepartmentCreate, SubjectCreate

class BaseWizardModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

# School Configuration
class SchoolConfigurationBase(BaseWizardModel):
    schul_nm: Optional[str] = None
    sd_schul_code: Optional[str] = None # Added for linking to API
    sido_code: Optional[str] = None
    total_grades: int = 3
    periods_per_day: int = 7
    days_per_week: int = 5
    lunch_period: Optional[int] = None
    facilities: List[str] = [] 
    grades: Optional[List[dict]] = None # Input: Class counts per grade

class SchoolConfigurationCreate(SchoolConfigurationBase):
    pass

class TeacherCreateBase(BaseModel):
    # Base fields for Teacher creation
    name: str # Added name
    temp_id: Optional[str] = None # Added for ID resolution
    
    # We need to redefine Teacher fields or inherit?
    # Teacher model in existing_db.py has many fields.
    # The payload 'teachers' is List[dict]. We should define a schema for it ideally.
    # But currently validate_wizard_data uses model_dump which might be loose?
    # No, validate_wizard_data takes data.model_dump().
    # Data is WizardSaveAllRequest.
    # teachers: List[dict] -> This is loose.
    # We should probably define a TeacherCreate schema and use List[TeacherCreate] for better validation?
    # But existing code uses List[dict].
    # I will stick to List[dict] in WizardSaveAllRequest for now to avoid massive refactor,
    # BUT I need to know where to add 'temp_id'.
    # Ah, if it's List[dict], I don't strictly NEED to add it to schema validation if I just access it in the endpoint.
    # However, it's better documentation.
    # But 'teachers' is defined as List[dict] in WizardSaveAllRequest.
    # So I don't need to change schema for 'teachers' list validation if it accepts any dict.
    
    # Wait, 'teacher_time_offs' IS defined as List[TeacherTimeOffCreate].
    # So I MUST update TeacherTimeOffCreate.
    pass

class SchoolConfigurationResponse(SchoolConfigurationBase):
    id: int
    user_id: int
    class_counts: Optional[str] = None # Output: JSON string of class counts

# Teacher Time-Off
class TeacherTimeOffBase(BaseWizardModel):
    teacher_id: int
    day: str
    period: int
    reason: Optional[str] = None

class TeacherTimeOffCreate(TeacherTimeOffBase):
    teacher_id: Optional[int] = None # Make optional since we might use temp_id
    teacher_temp_id: Optional[str] = None # Added for linking to Teacher temp_id

class TeacherTimeOffResponse(TeacherTimeOffBase):
    id: int
    user_id: int

# Block Group
class BlockGroupDefinitionBase(BaseWizardModel):
    name: str
    days: List[str]
    periods: List[int]

class BlockGroupDefinitionCreate(BlockGroupDefinitionBase):
    pass

class BlockGroupDefinitionResponse(BlockGroupDefinitionBase):
    id: int
    user_id: int

# Save All Request
class WizardSaveAllRequest(BaseModel):
    school_config: SchoolConfigurationCreate
    departments: List[dict] 
    teachers: List[dict] # Added teachers
    subjects: List[dict]
    teacher_time_offs: List[TeacherTimeOffCreate]
    block_groups: List[BlockGroupDefinitionCreate]

# Complete Data Response
class WizardDataResponse(BaseModel):
    school_config: Optional[SchoolConfigurationResponse]
    departments: List[dict]
    teachers: List[dict] # Added teachers
    subjects: List[dict]
    teacher_time_offs: List[TeacherTimeOffResponse]
    block_groups: List[BlockGroupDefinitionResponse]


# === Full Wizard Automation Schemas ===

class ClassInfo(BaseModel):
    """학급 정보"""
    grade: int
    class_num: int
    student_count: int


class SubjectInfo(BaseModel):
    """과목 정보 (시수 포함)"""
    sbjt_nm: str
    department_name: Optional[str] = None
    total_hours: int
    grade_hours: dict  # {"1": 4, "2": 3, "3": 3}


class TeacherInfoFull(BaseModel):
    """교사 정보 (완전 자동화용)"""
    name: str
    department_name: str
    max_hours_per_week: int = 16


class DepartmentInfoFull(BaseModel):
    """교과군 정보 (완전 자동화용)"""
    name: str
    description: str


class WizardMetadata(BaseModel):
    """메타데이터"""
    sd_schul_code: str
    schul_nm: str
    total_classes: int
    total_teachers: int
    total_subjects: int
    data_freshness: str  # ISO 8601 날짜


class FullWizardDataResponse(BaseModel):
    """완전 자동화 응답"""
    classes: List[ClassInfo]
    subjects: List[SubjectInfo]
    teachers: List[TeacherInfoFull]
    departments: List[DepartmentInfoFull]
    metadata: WizardMetadata
    warnings: List[str] = []


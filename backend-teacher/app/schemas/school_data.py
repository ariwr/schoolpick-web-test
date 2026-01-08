from pydantic import BaseModel
from typing import Optional, List, Any

# --- New School Info Schemas ---
class SchoolInfoResponse(BaseModel):
    standard_code: str
    name: str
    address: Optional[str] = None
    edu_office_code: Optional[str] = None
    schul_knd_code: Optional[str] = None
    
    class Config:
        from_attributes = True

class SchoolSearchResponse(SchoolInfoResponse):
    pass

# --- Restored Schemas ---

# Departments
class DepartmentBase(BaseModel):
    name: str
    description: Optional[str] = None

class DepartmentCreate(DepartmentBase):
    pass

class Department(DepartmentBase):
    id: int
    user_id: Optional[int] = None
    
    class Config:
        from_attributes = True

# Facilities
class FacilityBase(BaseModel):
    name: str
    type: Optional[str] = None # SPECIAL, NORMAL
    capacity: Optional[int] = None
    description: Optional[str] = None

class FacilityCreate(FacilityBase):
    pass

class Facility(FacilityBase):
    id: int
    user_id: Optional[int] = None
    
    class Config:
        from_attributes = True

# Teachers (Detailed Update/Response)
class TeacherDescUpdate(BaseModel):
    name: Optional[str] = None
    position: Optional[str] = None
    department_id: Optional[int] = None
    max_hours_per_week: Optional[int] = None
    is_homeroom_teacher: Optional[bool] = None
    certification_number: Optional[str] = None

class TeacherResponse(BaseModel):
    id: int
    name: Optional[str] = None
    teacher_number: Optional[str] = None
    position: Optional[str] = None
    department_id: Optional[int] = None
    department: Optional[Department] = None
    # Add other fields as needed
    
    class Config:
        from_attributes = True

# Subjects (Detailed Update/Response)
class SubjectDescUpdate(BaseModel):
    name: Optional[str] = None
    department_id: Optional[int] = None
    required_hours: Optional[int] = None
    target_grade: Optional[int] = None
    category: Optional[str] = None
    required_facility_id: Optional[int] = None

class SubjectCreate(BaseModel):
    name: str
    department_id: Optional[int] = None
    required_hours: Optional[int] = 2
    target_grade: Optional[int] = None
    category: Optional[str] = None
    required_facility_id: Optional[int] = None

class SubjectResponse(BaseModel):
    id: int
    sbjt_nm: str
    code: Optional[str] = None
    department_id: Optional[int] = None
    department: Optional[Department] = None
    required_hours: Optional[int] = None
    target_grade: Optional[int] = None
    category: Optional[str] = None
    required_facility_id: Optional[int] = None
    
    class Config:
        from_attributes = True

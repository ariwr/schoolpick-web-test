# 사용자 관련 스키마
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
from app.models.user import UserRole
from app.schemas.school_data import SchoolInfoResponse

class UserBase(BaseModel):
    email: EmailStr
    name: str
    teacher_id: Optional[str] = None
    department: Optional[str] = None
    phone: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    phone: Optional[str] = None
    school_code: Optional[str] = None # Update School
    school_name: Optional[str] = None # For creating cache entry if needed

class UserResponse(UserBase):
    id: int
    user_type: UserRole
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    school_info: Optional[SchoolInfoResponse] = None # School Info
    has_school_config: bool = False # Wizard Step 1 Done?
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

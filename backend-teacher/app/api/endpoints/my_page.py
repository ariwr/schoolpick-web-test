from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.api.deps import get_current_user
from app.models.existing_db import User, SchoolConfiguration
from app.models.school_cache import SchoolCache
from app.models.school_data import SchoolDataCache, SchoolDataCategory
from pydantic import BaseModel
from typing import Optional, List, Dict
import json

router = APIRouter()

# Schema for My Page School Info
class MyPageSchoolInfoResponse(BaseModel):
    school_name: str
    school_code: Optional[str] = None
    address: Optional[str] = None
    homepage: Optional[str] = None
    phone: Optional[str] = None
    fax: Optional[str] = None
    # Add other fields as needed

class MyPageSchoolInfoUpdate(BaseModel):
    school_name: Optional[str] = None
    # We might allow editing other fields like address in future, 
    # but for now SchoolConfig mainly stores name. 
    # If we want to store address overrides, we need a place for it.
    # Currently SchoolConfiguration doesn't have address column, only defaults from API.
    # Let's focus on Name updates for now which are supported.

@router.get("/school-info", response_model=MyPageSchoolInfoResponse)
def get_my_school_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get School Info for My Page.
    Merges:
    1. User's SchoolConfiguration (Highest Priority)
    2. School Alrimi API Cache (Fallback)
    """
    config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == current_user.id).first()
    
    if not config:
         return MyPageSchoolInfoResponse(school_name="학교를 설정해주세요")

    response_data = {
        "school_name": config.school_name,
        "school_code": config.school_code,
        "address": None,
        "homepage": None,
        "phone": None,
        "fax": None
    }
    
    # Fetch Background Data if linked
    if config.school_code:
        # 1. Basic Info (Address, etc.)
        school_cache = db.query(SchoolCache).filter(SchoolCache.standard_code == config.school_code).first()
        if school_cache:
            response_data["address"] = school_cache.address
            response_data["homepage"] = school_cache.homepage
            response_data["phone"] = school_cache.phone
            response_data["fax"] = school_cache.fax
            
        # 2. Could also fetch "Common" data from SchoolDataCache if needed
        
    return MyPageSchoolInfoResponse(**response_data)

@router.patch("/school-info", response_model=MyPageSchoolInfoResponse)
def update_my_school_info(
    info: MyPageSchoolInfoUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update User's School Configuration (e.g. School Name).
    """
    config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=404, detail="School Configuration not found")
        
    if info.school_name:
        config.school_name = info.school_name
        
    db.commit()
    db.refresh(config)
    
    # Re-fetch merged data to return
    return get_my_school_info(db, current_user)

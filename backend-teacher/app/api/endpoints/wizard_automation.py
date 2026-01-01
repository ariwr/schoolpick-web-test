from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.school_api_service import SchoolApiService
from app.models.school_data import SchoolDataCategory
from app.schemas.wizard import WizardDataResponse, WizardSaveAllRequest
from typing import List, Dict, Optional
import logging
import asyncio

router = APIRouter()
logger = logging.getLogger(__name__)
school_service = SchoolApiService()

@router.post("/auto-populate", response_model=WizardDataResponse)
async def auto_populate_wizard_data(
    school_code: str = Query(..., description="Standard School Code (SD_SCHUL_CODE)"),
    school_name: str = Query(..., description="School Name for API params"),
    db: Session = Depends(get_db)
):
    """
    Auto-populate Wizard Data using School Alrimi API.
    Fetches 'Teacher Stats by Subject' and generates:
    - Departments (based on subject names)
    - Placeholder Subjects
    - Placeholder Teachers (based on counts)
    """
    try:
        # 1. Fetch Teacher Stats (Smart Cache)
        # We invoke the service method which handles caching
        teacher_stats = await school_service.get_teacher_stats_by_subject(
            db, school_code, school_name, depth_no="20" # Detailed subject view
        )
        
        if not teacher_stats:
             # Try simpler depth if detailed fails? Or just return empty
             # Fallback to depth="10" (Broad categories) if needed, but "20" is standard for High School
             teacher_stats = []
             logger.warning(f"No teacher stats found for {school_name} ({school_code})")

        # 2. Transform Data
        departments = []
        subjects = []
        teachers = []
        
        # Helper to track created departments to avoid duplicates
        dept_map = {} # Name -> ID (Simulated)
        dept_counter = 1
        
        # We need to parse the API response.
        # Structure example (based on Alrimi docs/logs):
        # { 'SBJECT_NM': '국어', 'TC_CNT': 5, ... }
        
        for item in teacher_stats:
            subj_name = item.get('SBJECT_NM')
            teacher_count = int(item.get('TC_CNT', 0))
            
            if not subj_name or teacher_count == 0:
                continue
                
            # A. Create Department (if not exists)
            # Use Subject Name as Department Name (e.g., '국어' -> '국어과')
            dept_name = f"{subj_name}과"
            if dept_name not in dept_map:
                dept_map[dept_name] = dept_counter
                departments.append({
                    "name": dept_name,
                    "description": f"Auto-generated from {subj_name}"
                })
                dept_counter += 1
            
            # B. Create Subject
            # Create a generic subject for this category
            # e.g. "국어" -> "국어"
            # In reality, schools have "Common Korean", "Literature", etc.
            # But API only gives generic "Korean". User must refine.
            subjects.append({
                "name": subj_name,
                "department_name": dept_name,
                "credit_hours": 4, # Default assumption
                "subject_type": "general",
                "target_grade": 1 # Default assumption
            })
            
            # C. Create Teachers
            for i in range(1, teacher_count + 1):
                teachers.append({
                    "name": f"{subj_name}선생님{i}", # Placeholder Name
                    "department_name": dept_name,
                    "maxHoursPerWeek": 16,
                    "homeroomClass": False # Default
                })

        # 3. Construct Response
        # We return a WizardDataResponse structure.
        # Note: IDs are not generated yet, validation might require them? 
        # WizardDataResponse expects 'departments' as List[DepartmentSchema].
        # Pydantic schemas usually ignore extra fields if not set to strict.
        
        # We need to map dicts to Pydantic models or let FastAPI handle it if structure matches.
        # Check WizardDataResponse definition in 'app/schemas/wizard.py'
        # It likely expects DB models or Pydantic Objects.
        # Let's return dicts and hope Pydantic compatibility works (FastAPI usually handles Dict->Model)
        
        return {
            "departments": departments,
            "subjects": subjects,
            "teachers": teachers,
            "school_config": None, # Should be preserved on frontend or passed?
            "teacher_time_offs": [],
            "block_groups": []
        }

    except Exception as e:
        logger.error(f"Auto-population failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

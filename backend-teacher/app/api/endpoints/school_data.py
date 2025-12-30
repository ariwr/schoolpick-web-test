from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.api.deps import get_current_user
from app.models.existing_db import Department, Facility, Teacher, Subject, User, SchoolConfiguration
from app.schemas.school_data import (
    DepartmentCreate, Department as DepartmentSchema,
    FacilityCreate, Facility as FacilitySchema,
    TeacherDescUpdate, SubjectDescUpdate,
    TeacherResponse, SubjectResponse
)

router = APIRouter()

# --- Departments ---

@router.post("/departments", response_model=DepartmentSchema)
def create_department(dept: DepartmentCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db_dept = Department(**dept.dict(), user_id=current_user.id)
    db.add(db_dept)
    db.commit()
    db.refresh(db_dept)
    return db_dept

@router.get("/departments", response_model=List[DepartmentSchema])
def read_departments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    departments = db.query(Department).filter(Department.user_id == current_user.id).offset(skip).limit(limit).all()
    return departments

# --- Facilities ---

@router.post("/facilities", response_model=FacilitySchema)
def create_facility(facility: FacilityCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db_facility = Facility(**facility.dict(), user_id=current_user.id)
    db.add(db_facility)
    db.commit()
    db.refresh(db_facility)
    return db_facility

@router.get("/facilities", response_model=List[FacilitySchema])
def read_facilities(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    facilities = db.query(Facility).filter(Facility.user_id == current_user.id).offset(skip).limit(limit).all()
    return facilities

# --- Special Bulk Update / Get for Teachers ---

# Endpoint to get detailed teacher list (joined with user name)
@router.get("/teachers-detail", response_model=List[dict])
def read_teachers_detail(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Get teachers owned by current user OR linked to current user
    results = db.query(Teacher, User).outerjoin(User, Teacher.user_id == User.id).filter(
        (Teacher.owner_id == current_user.id) | (Teacher.user_id == current_user.id)
    ).all()
    
    data = []
    for teacher, user in results:
        data.append({
            "id": teacher.id,
            "name": teacher.name or "교사 정보 없음",
            "teacher_number": teacher.teacher_number,
            "department_id": teacher.department_id,
            "max_hours_per_week": teacher.max_hours_per_week or 15
        })
    return data

@router.patch("/teachers/{teacher_id}", response_model=dict)
def update_teacher_info(teacher_id: int, info: TeacherDescUpdate, db: Session = Depends(get_db)):
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    
    if info.department_id is not None:
        teacher.department_id = info.department_id
    if info.max_hours_per_week is not None:
        teacher.max_hours_per_week = info.max_hours_per_week
    if info.position is not None:
        teacher.position = info.position
        
    db.commit()
    return {"status": "success", "id": teacher.id}

# --- Special Bulk Update / Get for Subjects ---

@router.get("/subjects-detail", response_model=List[SubjectResponse])
def read_subjects_detail(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    subjects = db.query(Subject).filter(Subject.user_id == current_user.id).all()
    return subjects

@router.patch("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject_info(subject_id: int, info: SubjectDescUpdate, db: Session = Depends(get_db)):
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
        
    if info.department_id is not None:
        subject.department_id = info.department_id
    if info.required_hours is not None:
        subject.required_hours = info.required_hours
    if info.target_grade is not None:
        subject.target_grade = info.target_grade
    if info.category is not None:
        subject.category = info.category
        
    db.commit()
    db.refresh(subject)
    return subject

@router.get("/info", response_model=dict)
def read_school_info(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Get basic school info (name, grades, class counts) strictly from DB.
    """
    config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == current_user.id).first()
    
    if not config:
        # Return defaults if no config found
        return {
            "school_name": "My School",
            "total_grades": 3,
            "grades": [] 
        }

    import json
    parsed_grades = []
    if config.class_counts:
        try:
            parsed_grades = json.loads(config.class_counts)
        except:
            pass
            
    return {
        "school_name": config.school_name,
        "total_grades": config.total_grades,
        "grades": parsed_grades,
        "days_per_week": config.days_per_week,
        "periods_per_day": config.periods_per_day
    }

@router.get("/debug/dump-tables")
def debug_dump_tables(db: Session = Depends(get_db)):
    from sqlalchemy import text
    try:
        data = {}
        # Users - to find ID of 'Test4'
        result = db.execute(text("SELECT id, email FROM users")) # Removed username, it does not exist
        data['users'] = [dict(row._mapping) for row in result]

        # Subjects - to check user_id
        result = db.execute(text("SELECT id, name, user_id FROM subjects"))
        data['subjects'] = [dict(row._mapping) for row in result]
        
        # Lecture Groups (Sample)
        result = db.execute(text("SELECT id, subject_id, grade, class_num FROM lecture_groups LIMIT 20"))
        data['lecture_groups'] = [dict(row._mapping) for row in result]
        
        return data
    except Exception as e:
        return {"error": str(e)}

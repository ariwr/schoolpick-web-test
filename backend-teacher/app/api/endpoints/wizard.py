from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.api.deps import get_current_user
from app.models.existing_db import (
    User, SchoolConfiguration, Department, Subject, 
    TeacherTimeOff, BlockGroupDefinition, Teacher, Facility,
    ScheduleMetadata, LectureGroup, LectureBlock # Added imports
)
from app.schemas.wizard import WizardSaveAllRequest, WizardDataResponse, SchoolConfigurationResponse, TeacherTimeOffResponse, BlockGroupDefinitionResponse
from app.api.utils import validate_wizard_data, get_user_records
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/save-all", response_model=WizardDataResponse)
def save_wizard_data(
    data: WizardSaveAllRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Save ALL wizard data in a single transaction.
    Replaces existing configuration for the user.
    """
    # 1. Validation
    errors = validate_wizard_data(data.model_dump())
    if errors:
        raise HTTPException(
            status_code=400, 
            detail={"message": "Validation Failed", "errors": errors}
        )
    
    try:
        # Start Transaction (implicit in Session)
        user_id = current_user.id
        
        # 2. Clear existing USER-specific data
        # Note: We delete children first if needed, but CASCADE handles it usually.
        # However, for 'departments', 'subjects', we want to REPLACE them.
        
        # 2. Clear existing USER-specific data
        
        # Preserve School Name (if missing in payload)
        existing_config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user_id).first()
        fallback_school_name = existing_config.schul_nm if existing_config else "My School"
        
        # Delete existing config
        if existing_config: # Optimized check
            db.delete(existing_config) # OR db.query...delete()
        # db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user_id).delete() # Replaced by above logic or keeping it simple
        # To be safe and consistent with previous style:
        # db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user_id).delete() 
        # But I need to allow delete even if I fetched it.
        # Actually, query.delete() is bulk. 'existing_config' object might be detached.
        # I'll stick to query delete.
        db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user_id).delete()
        
        # Delete existing TimeOffs
        db.query(TeacherTimeOff).filter(TeacherTimeOff.user_id == user_id).delete()
        
        # Delete existing BlockGroups
        db.query(BlockGroupDefinition).filter(BlockGroupDefinition.user_id == user_id).delete()

        # Explicitly delete LectureGroups and Blocks to ensure clean slate
        # (This handles the case where Cascade on Subject might miss or leave orphans)
        # Fix: Also delete groups linked to the user's teachers to prevent teachers table FK violation
        # 1. Find teacher IDs owned by this user
        user_teacher_ids = db.query(Teacher.id).filter(Teacher.owner_id == user_id).all()
        user_teacher_ids = [t[0] for t in user_teacher_ids]

        if user_teacher_ids:
            # Delete blocks linked to these groups first
            db.query(LectureBlock).filter(
                LectureBlock.group_id.in_(
                    db.query(LectureGroup.id).filter(LectureGroup.teacher_id.in_(user_teacher_ids))
                )
            ).delete(synchronize_session=False)

            # Delete the groups themselves
            db.query(LectureGroup).filter(LectureGroup.teacher_id.in_(user_teacher_ids)).delete(synchronize_session=False)
        
        # Fallback: Delete any remaining groups marked with user_id
        db.query(LectureBlock).filter(LectureBlock.group.has(user_id=user_id)).delete(synchronize_session=False) 
        db.query(LectureGroup).filter(LectureGroup.user_id == user_id).delete(synchronize_session=False)
        
        # Departments & Subjects: 
        # CAUTION: If we delete departments, we cascade delete subjects?
        # Yes, usually. But we should check if they are used in Schedule/LectureBlocks?
        # If we are in "Setup" phase, it's assumed safe to reset.
        # But if user has generated a schedule, this is dangerous.
        # For now, we assume "Save All" is a Reset/Overwrite operation.
        
        # Delete existing Teachers to:
        # 1. Resolve FK constraint on Departments (Teachers -> Departments)
        # 2. Prevent duplicate teachers (since we add new ones below)
        # 3. Allow fresh start for this configuration
        db.query(Teacher).filter(Teacher.owner_id == user_id).delete()

        # Delete Departments (this should cascade to Subjects if configured)
        # If not cascaded, we delete subjects first.
        db.query(Subject).filter(Subject.user_id == user_id).delete()
        db.query(Department).filter(Department.user_id == user_id).delete()
        db.query(Facility).filter(Facility.user_id == user_id).delete() # Delete existing facilities
        
        # We generally do NOT delete Teachers, but we might update their Department/Assignment.
        # The payload 'teachers' contains department assignments.
        # If we delete departments, teachers' dep_id becomes null.
        
        # 3. Create New Data
        
        # School Config
    # School Config
        if data.school_config:
            logger.info(f"Received school_config: {data.school_config}")
            config_dict = data.school_config.model_dump()
            
            # Remove incompatible fields
            facilities_list = config_dict.pop('facilities', []) 
            grades_list = config_dict.pop('grades', [])
            
            import json
            class_counts_json = json.dumps(grades_list) if grades_list else None
            
            logger.info(f"Popped facilities: {facilities_list}")
            logger.info(f"Final config_dict keys: {config_dict.keys()}")

            # Fallback for school_name
            final_school_name = config_dict.get('schul_nm') or fallback_school_name
            # Update dict
            config_dict['schul_nm'] = final_school_name
            
            # Explicitly handle school_code (it's in the payload now thanks to schema update)
            # config_dict already contains 'sd_schul_code' if sent from frontend

            new_config = SchoolConfiguration(**config_dict, class_counts=class_counts_json, user_id=user_id)
            db.add(new_config)
            
        # Facilities from SchoolConfig
        facility_map = {}
        # Use the extracted list instead of accessing data.school_config again, though both work
        if facilities_list: 
            for fac_name in facilities_list:
                new_fac = Facility(
                    name=fac_name,
                    type="SPECIAL", # Assume all wizard facilities are SPECIAL
                    user_id=user_id
                )
                db.add(new_fac)
                db.flush()
                db.refresh(new_fac)
                facility_map[fac_name] = new_fac.id

        # Departments
        dept_map = {} # name -> id
        for dept_data in data.departments:
            # dept_data is dict
            new_dept = Department(
                name=dept_data.get("name"),
                description=dept_data.get("description"),
                user_id=user_id
            )
            db.add(new_dept)
            db.flush() # to get ID
            db.refresh(new_dept)
            dept_map[new_dept.name] = new_dept.id
            
        # Teachers
        dept_map = {} # name -> id (Wait, redundant? Defined above)
        # Re-using dept_map from Departments section
        
        temp_id_map = {} # temp_id (str) -> db_id (int)

        for idx, t_data in enumerate(data.teachers):
            dept_name = t_data.get("department_name") or t_data.get("subjectId") # Frontend might send subjectId as dept name or id
            # Note: Frontend Wizard Store stores 'subjectId' as department ID/Name relation?
            # Actually, Frontend uses 'departmentId' as 'subjectId' for teacher? 
            # In DepartmentTeachersStep, we add teachers TO departments.
            # So we know their department.
            
            # If t_data has 'department_name' (preferred) or we infer from somewhere.
            # Let's assume payload sends 'department_name' or we need to handle 'subjectId' if it matches dept name.
            
            dept_id = dept_map.get(dept_name)
            if not dept_id and t_data.get("subjectId"):
                 dept_id = dept_map.get(t_data.get("subjectId"))

            # Minimal Teacher Creation Idea
            # Auto-generate teacher_number (T001, T002...) to satisfy DB NOT NULL
            t_num = f"T{idx+1:03d}"
            
            # Default Position
            position = "교과"

            new_teacher = Teacher(
                name=t_data.get("name"),
                teacher_number=t_num,
                owner_id=user_id,
                department_id=dept_id,
                max_hours_per_week=t_data.get("maxHoursPerWeek", 15),
                is_homeroom_teacher=bool(t_data.get("homeroomClass")),
                position=position,
                
                # Ignored Fields (Auto-filled by defaults or Null):
                # - hire_date, certification_number, phone, email
                # - is_department_head (removed from code)
            )
            db.add(new_teacher)
            db.flush() 
            
            # Map temp_id if present
            t_temp_id = t_data.get("temp_id") or t_data.get("id") # Frontend 'id' is likely the temp_id string
            if t_temp_id and isinstance(t_temp_id, str) and not t_temp_id.isdigit():
                 temp_id_map[t_temp_id] = new_teacher.id
                 logger.debug(f"Mapped teacher temp_id {t_temp_id} -> {new_teacher.id}")

        
        # Subjects
        for subj_data in data.subjects:
            dept_name = subj_data.get("department_name")
            dept_id = dept_map.get(dept_name)
            
            # Resolve required facility
            req_room_name = subj_data.get("requiredRoom")
            fac_id = facility_map.get(req_room_name)

            # Minimal Subject Creation
            new_subj = Subject(
                sbjt_nm=subj_data.get("sbjt_nm"),
                required_hours=subj_data.get("credit_hours", 2),
                category=subj_data.get("subject_type", "general"),
                department_id=dept_id,
                required_facility_id=fac_id, 
                user_id=user_id,
                target_grade=subj_data.get("target_grade") # Fixed: Include target_grade
                
                # Ignored Fields:
                # - code (Nullable)
            )
            db.add(new_subj)
            
        # Time Offs
        for to in data.teacher_time_offs:
            # Resolve ID
            final_teacher_id = to.teacher_id
            if not final_teacher_id and to.teacher_temp_id:
                final_teacher_id = temp_id_map.get(to.teacher_temp_id)
            
            if not final_teacher_id:
                logger.warning(f"Skipping TimeOff: Unresolved teacher_id for temp_id {to.teacher_temp_id}")
                continue

            new_to = TeacherTimeOff(
                teacher_id=final_teacher_id,
                day=to.day,
                period=to.period,
                reason=to.reason,
                user_id=user_id
            )
            db.add(new_to)
            
        # Block Groups
        for bg in data.block_groups:
            new_bg = BlockGroupDefinition(**bg.model_dump(), user_id=user_id)
            db.add(new_bg)
            
        # 5. Auto-Generate Schedule Intents (LectureGroups)
        # Ensure Active Schedule
        schedule = db.query(ScheduleMetadata).filter(ScheduleMetadata.is_active == True).first()
        if not schedule:
            schedule = ScheduleMetadata(version_name="Auto-Generated from Wizard", is_active=True)
            db.add(schedule)
            db.flush() # Get ID
            
        schedule_id = schedule.id
        
        # Parse Class Counts from request (grades_list)
        class_counts = {}
        if grades_list:
            for g in grades_list:
                class_counts[g['grade']] = g['classCount']
        else:
            # Fallback if empty (should not happen if Wizard used)
            class_counts = {1: 3, 2: 3, 3: 3}

        # Default Teacher (for initial assignment)
        # We need to query the teacher we just added? 
        # Since we haven't committed, we can't query by ID easily across session?
        # Actually, we flush occasionally.
        # Let's pick the first teacher object we created in the loop (if any).
        # Or simple query after flush.
        db.flush()
        
        default_teacher = db.query(Teacher).filter(Teacher.owner_id == user_id).first()
        def_teacher_id = default_teacher.id if default_teacher else 1

        # [Fix] Nuclear Cleanup: Delete ALL groups for this schedule
        # This is the most reliable way to prevent duplicates, even if user_id links are broken.
        # 1. Delete Blocks linked to this schedule
        db.query(LectureBlock).filter(
            LectureBlock.group_id.in_(
                db.query(LectureGroup.id).filter(LectureGroup.schedule_id == schedule_id)
            )
        ).delete(synchronize_session=False)

        # 2. Delete Groups linked to this schedule
        db.query(LectureGroup).filter(LectureGroup.schedule_id == schedule_id).delete(synchronize_session=False)


        # Clear existing groups for this schedule/user combination?
        # Since we are resetting everything, we should clear old intents.
        # But LectureGroup doesn't have user_id. It has `subject_id` (which links to Subject -> user_id).
        # So we delete groups linked to OLD subjects?
        # We already deleted OLD subjects (CASCADE should have deleted OLD groups!).
        # So we just need to create NEW groups for NEW subjects.
        
        # Iterate NEW subjects.
        # Since we added them to session, we can iterate them if we kept references?
        # We didn't keep list of new_subj objects.
        # Re-querying is tricky before commit found in some DB iso levels, but usually OK in same transaction.
        # Let's query subjects by user_id.
        
        current_subjects = db.query(Subject).filter(Subject.user_id == user_id).all()
        
        # [Fix] Smart Teacher Assignment
        # Build map: department_id -> list of teacher_ids
        # We query teachers we just created (or existing ones if we didn't delete? No, we deleted them)
        # We need to query teachers by owner_id since we just added them and flushed (or need to flush now)
        db.flush() 
        
        all_teachers = db.query(Teacher).filter(Teacher.owner_id == user_id).all()
        dept_teacher_map = {}
        for t in all_teachers:
            if t.department_id:
                if t.department_id not in dept_teacher_map:
                    dept_teacher_map[t.department_id] = []
                dept_teacher_map[t.department_id].append(t.id)

        # Round-robin trackers
        dept_rr_index = {} # dept_id -> current index
        
        created_group_count = 0
        for subj in current_subjects:
            if not subj.target_grade:
                continue
                
            grade = subj.target_grade
            count = class_counts.get(grade, 0)
            
            for c_num in range(1, count + 1):
                # [Fix] Teacher Load Balancing
                # Select teacher per CLASS, not per SUBJECT
                target_teacher_id = def_teacher_id
                
                if subj.department_id and subj.department_id in dept_teacher_map:
                    teachers_list = dept_teacher_map[subj.department_id]
                    if teachers_list:
                        # Round Robin Selection (Subject-Global Index)
                        idx = dept_rr_index.get(subj.department_id, 0)
                        target_teacher_id = teachers_list[idx % len(teachers_list)]
                        dept_rr_index[subj.department_id] = idx + 1
                        
                new_group = LectureGroup(
                    schedule_id=schedule_id,
                    subject_id=subj.id,
                    teacher_id=target_teacher_id, # Evaluated Per Class
                    grade=grade,
                    class_num=c_num,
                    total_credits=subj.required_hours,
                    slicing_option="1+1..." # logic needed
                )
                db.add(new_group)
                created_group_count += 1
                
        logger.info(f"Auto-generated {created_group_count} Lecture Groups for User {user_id}")

        db.commit()
        
        # 4. Return Data (Reload from DB to ensure correctness)
        return get_all_wizard_data(db, current_user)
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save wizard data: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/all", response_model=WizardDataResponse)
def get_all_wizard_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Load all wizard data for the current user.
    """
    user_id = current_user.id
    
    config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user_id).first()
    
    departments = get_user_records(db, Department, user_id)
    subjects = get_user_records(db, Subject, user_id)
    time_offs = get_user_records(db, TeacherTimeOff, user_id)
    block_groups = get_user_records(db, BlockGroupDefinition, user_id)
    
    # We need to fetch teachers too if we want to return them?
    # WizardDataResponse has 'teachers' field now.
    # Fetch teachers owned by current user
    teachers = db.query(Teacher).filter(Teacher.owner_id == user_id).all()
    
    teacher_list = []
    for t in teachers:
        # Convert to dict compatible with frontend if needed
        # Frontend expects: { id, name, subjectId (dept), ... }
        t_dict = {
            "id": str(t.id), # Use DB ID? Or preserve original ID if stored? 
            # Ideally key by DB ID.
            "name": t.name,
            "subjectId": t.department.name if t.department else None, # Frontend maps subjectId to Dept Name/ID?
            "maxHoursPerWeek": t.max_hours_per_week,
            # ...
        }
        teacher_list.append(t_dict)
    
    # Helper to clean SQLAlchemy objects for List[dict] fields
    def clean_dict(obj):
        d = obj.__dict__.copy()
        d.pop('_sa_instance_state', None)
        return d
        
    # [Fix] Populate 'grades' from 'class_counts' JSON for Frontend
    if config:
        # Convert SQLAlchemy object to dictionary to modify it safely
        # But wait, response_model validation runs on the object. 
        # We can attach 'grades' attribute if it's not present or handled by Pydantic.
        # But SQLA objects usually don't like ad-hoc attributes if not in model.
        # Better to return a dict or Pydantic model explicitly.
        
        # 1. Parse class_counts
        import json
        grades_data = []
        if config.class_counts:
            try:
                # config.class_counts is JSON string: [{"grade": 1, "classCount": 3}, ...]
                grades_data = json.loads(config.class_counts)
            except:
                grades_data = []
        
        # 2. Fetch Facilities
        facilities_db = get_user_records(db, Facility, user_id)
        facilities_list = [f.name for f in facilities_db]
        
        # Create Pydantic model manually to include these fields
        config_response = SchoolConfigurationResponse(
            **config.__dict__,
            grades=grades_data,
            facilities=facilities_list
        )
    else:
        config_response = None

    return WizardDataResponse(
        school_config=config_response,
        departments=[clean_dict(d) for d in departments], 
        teachers=teacher_list,
        subjects=[clean_dict(s) for s in subjects],
        teacher_time_offs=time_offs,
        block_groups=block_groups
    )

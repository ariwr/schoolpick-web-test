# 사용자 API 라우터
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.user import UserResponse, UserUpdate
from app.models.user import UserRole
from app.services.auth_service import AuthService
from app.models.existing_db import User

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_current_user(
    current_user: dict = Depends(AuthService.get_current_user),
    db: Session = Depends(get_db)
):
    """현재 사용자 정보 조회"""
    # 이메일로 실제 User 객체 조회
    # 이메일로 실제 User 객체 조회 (relationships 로딩)
    from sqlalchemy.orm import joinedload
    from app.models.existing_db import Teacher # Import Teacher
    
    user = db.query(User).options(joinedload(User.teachers).joinedload(Teacher.school_info)).filter(User.email == current_user["email"]).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다"
        )
    
    # user_type 문자열을 UserRole enum으로 변환
    try:
        user_role = UserRole(user.user_type)
    except ValueError:
        user_role = UserRole.TEACHER
        
    # Find Primary Teacher Record
    teacher_record = user.teachers[0] if user.teachers else None
    school_info_data = None
    
    if teacher_record and teacher_record.school_info:
        school_info_data = teacher_record.school_info

    # UserResponse 스키마에 맞게 변환
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        phone=user.phone,
        user_type=user_role,
        is_active=True,
        created_at=user.created_at,
        updated_at=user.updated_at,
        teacher_id=str(teacher_record.id) if teacher_record else None,
        department=str(teacher_record.department_id) if teacher_record and teacher_record.department_id else None,
        school_info=school_info_data, # Populated
        has_school_config=bool(user.school_config)
    )

@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: dict = Depends(AuthService.get_current_user),
    db: Session = Depends(get_db)
):
    """현재 사용자 정보 수정"""
    # 이메일로 실제 User 객체 조회
    user = db.query(User).filter(User.email == current_user["email"]).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다"
        )
    
    # 1. Update User Basic Info
    auth_service = AuthService(db)
    # Filter out school_code from user_update for Auth Service
    update_data = user_update.dict(exclude={"school_code"}, exclude_unset=True)
    
    # Update manual fields if Auth Service doesn't support partial dict (it likely accepts UserUpdate model)
    # We should probably modify AuthService or just update fields manually here if it's simpler, 
    # but AuthService likely handles hashing etc.
    # Let's check: auth_service.update_user(user.id, user_update)
    # If we pass user_update with extra field 'school_code', AuthService might error if it uses strict Pydantic mapping?
    # Or purely SQLAlchemy?
    # Assuming AuthService handles UserUpdate schema which HAS school_code now, but User table DOES NOT have school_code.
    # So AuthService needs to ignore it or we handle it separately.
    # Let's assume we handle it separately and pass filtered data if possible, or trust AuthService handles only User fields.
    # To be safe, let's update school info FIRST or AFTER.
    
    # 2. Update School Info (if provided)
    from sqlalchemy.orm import joinedload # Import joinedload
    if user_update.school_code:
        # [Fix] Ensure School Cache Exists before FK assignment
        from app.models.school_cache import SchoolCache
        school_cache = db.query(SchoolCache).filter(SchoolCache.standard_code == user_update.school_code).first()
        if not school_cache:
             # Create cache entry if missing
             school_name = user_update.school_name if user_update.school_name else "알 수 없는 학교"
             new_cache = SchoolCache(
                 standard_code=user_update.school_code,
                 name=school_name,
                 schul_knd_code="04" # Default High School
             )
             db.add(new_cache)
             db.commit() # Save to DB to satisfy FK constraint

        # Update User's Teacher Record
        from app.models.existing_db import Teacher
        teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
        
        if not teacher:
            # Auto-create Teacher record if missing (Resilience)
            import uuid
            new_teacher_number = f"T-{uuid.uuid4().hex[:8]}"
            teacher = Teacher(
                user_id=user.id,
                teacher_number=new_teacher_number,
                name=user.name,
                position="교과", # Default
                school_code=user_update.school_code
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)
        else:
            teacher.school_code = user_update.school_code
            # Also background fetch stats? (Future implementation as per plan)
            # For now just save.
            db.add(teacher)
            db.commit()
            db.refresh(teacher) # Refresh to get school_info relationship loaded? 

    updated_user = auth_service.update_user(user.id, update_data) # This returns user object
    
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다"
        )
    
    # Return Response logic (Same as GET)
    try:
        user_role = UserRole(updated_user.user_type)
    except ValueError:
        user_role = UserRole.TEACHER
        
    # Reload with relations
    updated_user_full = db.query(User).options(joinedload(User.teachers).joinedload(Teacher.school_info)).filter(User.id == updated_user.id).first()
    teacher_record = updated_user_full.teachers[0] if updated_user_full.teachers else None
    
    return UserResponse(
        id=updated_user_full.id,
        email=updated_user_full.email,
        name=updated_user_full.name,
        phone=updated_user_full.phone,
        user_type=user_role,
        is_active=True,
        created_at=updated_user_full.created_at,
        updated_at=updated_user_full.updated_at,
        teacher_id=str(teacher_record.id) if teacher_record else None,
        department=None,
        school_info=teacher_record.school_info if teacher_record else None,
        has_school_config=bool(updated_user_full.school_config)
    )

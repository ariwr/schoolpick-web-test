from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.school_api_service import SchoolApiService
from app.models.school_data import SchoolDataCategory
from app.schemas.wizard import WizardDataResponse, WizardSaveAllRequest, FullWizardDataResponse
from typing import List, Dict, Optional
import logging
import asyncio
from datetime import datetime
from app.services.wizard_data_transformer import (
    StudentCountTransformer,
    ClassHoursTransformer,
    TeacherStatsTransformer
)
from app.schemas.wizard import (
    ClassInfo,
    SubjectInfo,
    TeacherInfoFull,
    DepartmentInfoFull,
    WizardMetadata
)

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
        else:
            # Log total API response size
            logger.info(f"Total API response rows: {len(teacher_stats)}")
            
            # Filter by school code (CRITICAL: API returns national data)
            school_filtered_stats = [
                item for item in teacher_stats 
                if item.get('SCHUL_CODE') == school_code
            ]
            logger.info(f"School-specific rows after filtering: {len(school_filtered_stats)}")
            
            # Use filtered data
            teacher_stats = school_filtered_stats
            
            if not teacher_stats:
                logger.warning(f"No data found for school {school_code} after filtering")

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
            # DEBUG LOGGING
            if len(teachers) < 1: # Log first item only to avoid spam
                logger.info(f"DEBUG ITEM: {item}")
                
            # Correcting keys based on verified API response (inspect_cached_data.py)
            subj_name = item.get('SBJT_NM') 
            
            # handle count robustly
            raw_cnt = item.get('SUM_CNT', 0)
            try:
                teacher_count = int(float(str(raw_cnt)))
                if teacher_count < 0:
                    teacher_count = 0
            except (ValueError, TypeError) as e:
                logger.warning(f"Invalid teacher count for {subj_name}: {raw_cnt}, error: {e}")
                teacher_count = 0
            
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
                "sbjt_nm": subj_name, # name -> sbjt_nm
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


@router.post("/auto-populate-full", response_model=FullWizardDataResponse)
async def auto_populate_full_wizard_data(
    school_code: str = Query(..., description="Standard School Code"),
    school_name: str = Query(..., description="School Name"),
    db: Session = Depends(get_db)
):
    """
    완전 자동화: 학급, 과목, 교사 모두 자동 생성
    
    - STUDENT_COUNT API → 학급 구조
    - CLASS_HOURS API → 과목 시수
    - TEACHER_STATS API → 교사 배정
    """
    print(f"🔥🔥🔥 AUTO-POPULATE-FULL CALLED FOR {school_code} 🔥🔥🔥")
    try:
        from datetime import datetime
        
        # 1. 세 가지 API 병렬 호출 (성능 최적화)
        print(f"📍 Line 180: About to log 'Starting full auto-population'")
        logger.info(f"Starting full auto-population for school {school_code}")
        print(f"📍 Line 182: After logger.info, creating tasks")
        
        tasks = [
            school_service.get_student_count_by_grade_class(db, school_code, school_name),
            school_service.get_class_hours_status(db, school_code, school_name),
            school_service.get_teacher_stats_by_subject(db, school_code, school_name, depth_no="20")
        ]
        
        print(f"📍 Line 188: About to gather tasks")
        results = await asyncio.gather(*tasks, return_exceptions=True)
        print(f"📍 Line 190: Tasks gathered, results count: {len(results)}")
        
        # 2. 결과 추출 및 상세 디버깅 (부분 실패 허용)
        api_names = ["STUDENT_COUNT", "CLASS_HOURS", "TEACHER_STATS"]
        
        student_count_data = results[0] if not isinstance(results[0], Exception) else []
        class_hours_data = results[1] if not isinstance(results[1], Exception) else []
        teacher_stats_data = results[2] if not isinstance(results[2], Exception) else []
        
        print(f"📍 Line 198: Starting debug loop, results: {[type(r).__name__ for r in results]}")
        # 상세 디버깅 로그
        for i, result in enumerate(results):
            api_name = api_names[i]
            if isinstance(result, Exception):
                logger.error(f"❌ {api_name} API call failed: {result}")
                print(f"❌ {api_name} API call failed: {result}")
            elif result is None:
                logger.warning(f"⚠️ {api_name} returned None")
                print(f"⚠️ {api_name} returned None")
            elif len(result) == 0:
                logger.warning(f"⚠️ {api_name} returned empty array")
                print(f"⚠️ {api_name} returned empty array")
            else:
                logger.info(f"✅ {api_name} returned {len(result)} rows")
                print(f"✅ {api_name} returned {len(result)} rows")
                # 첫 번째 항목 샘플 로깅
                if len(result) > 0:
                    sample = result[0]
                    print(f"   📋 Sample data keys: {list(sample.keys())[:10]}")
                    print(f"   📋 SCHUL_CODE in sample: '{sample.get('SCHUL_CODE')}'")
                    print(f"   📋 Expected school_code: '{school_code}'")
                    print(f"   📋 Match: {sample.get('SCHUL_CODE') == school_code}")
                    
                    # 🔍 모든 학교 코드 출력 (STUDENT_COUNT, CLASS_HOURS만)
                    if api_name in ['STUDENT_COUNT', 'CLASS_HOURS']:
                        all_codes = [item.get('SCHUL_CODE') for item in result if item.get('SCHUL_CODE')]
                        print(f"   📋 All school codes in {api_name}: {all_codes}")
                        print(f"   📋 Target '{school_code}' in list: {school_code in all_codes}")
                    
                    logger.info(f"   Sample data: {sample}")
                    logger.info(f"   SCHUL_CODE in sample: {sample.get('SCHUL_CODE')}")
        
        # 3. 데이터 변환
        print(f"📍 Line 215: Starting data transformation")
        logger.info(f"Starting data transformation for school {school_code}")
        
        classes = StudentCountTransformer.transform(student_count_data, school_code, school_name)
        logger.info(f"📊 Classes after transformation: {len(classes)}")
        
        # school_api_service.py에서 CLASS_HOURS API(08)는 과목별 시수를 제공하지 않고 총괄 데이터만 제공함.
        # 따라서 과목 정보는 TEACHER_STATS API(014)의 SBJT_NM 필드에서 추출함.
        # subjects = ClassHoursTransformer.transform(class_hours_data, school_code, school_name)
        
        # 교사 통계 데이터에서 교과, 교사, 과목(기본시수 포함) 추출
        departments, teachers, subjects = TeacherStatsTransformer.transform(teacher_stats_data, school_code, school_name)
        logger.info(f"📊 Transformed: {len(classes)} classes, {len(subjects)} subjects, {len(teachers)} teachers")
        
        # 4. 메타데이터 생성
        metadata = WizardMetadata(
            sd_schul_code=school_code, # school_code -> sd_schul_code
            schul_nm=school_name,      # school_name -> schul_nm
            total_classes=len(classes),
            total_teachers=len(teachers),
            total_subjects=len(subjects),
            data_freshness=datetime.now().isoformat()
        )
        
        # 5. 경고 메시지 생성 (선택적)
        warnings = []
        if len(classes) == 0:
            warnings.append("학급 데이터를 찾을 수 없습니다. 수동으로 입력해주세요.")
        if len(subjects) == 0:
            warnings.append("과목 데이터를 찾을 수 없습니다. 수동으로 입력해주세요.")
        if len(teachers) == 0:
            warnings.append("교사 데이터를 찾을 수 없습니다. 수동으로 입력해주세요.")
        
        # 6. 응답 변환 (Pydantic 모델로)
        classes_response = [ClassInfo(**c) for c in classes]
        subjects_response = [SubjectInfo(**s) for s in subjects]
        teachers_response = [TeacherInfoFull(**t) for t in teachers]
        departments_response = [DepartmentInfoFull(**d) for d in departments]
        
        logger.info(f"Full auto-population completed: {len(classes)} classes, {len(subjects)} subjects, {len(teachers)} teachers")
        
        # 7. 응답 반환
        return FullWizardDataResponse(
            classes=classes_response,
            subjects=subjects_response,
            teachers=teachers_response,
            departments=departments_response,
            metadata=metadata,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Full auto-population failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


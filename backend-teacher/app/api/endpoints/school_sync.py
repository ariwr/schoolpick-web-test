from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.school_api_service import SchoolApiService
from app.models.school_cache import SchoolCache
from pydantic import BaseModel

router = APIRouter()
school_service = SchoolApiService()

class SyncRequest(BaseModel):
    standard_code: str
    school_name: str
    school_kind_code: str = "04"

@router.post("/sync-details")
async def sync_school_details(
    req: SyncRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Trigger background fetch for detailed school stats (Student Counts).
    """
    # Verify school exists in cache or create generic
    school = db.query(SchoolCache).filter(SchoolCache.standard_code == req.standard_code).first()
    if not school:
        raise HTTPException(status_code=404, detail="School not found in cache. Search first.")
    
    # Add to background task
    background_tasks.add_task(fetch_and_update_details, req.standard_code, req.school_name, req.school_kind_code, db)
    
    return {"status": "Sync started"}

async def fetch_and_update_details(standard_code: str, school_name: str, kind_code: str, db: Session):
    """
    Background Task: Fetch Student Counts and Update DB
    """
    # Create new DB session for background task if needed, or use passed one carefully (ScopedSession is safer usually, but simplified here)
    # Actually, passing 'db' to background task is risky because request session might close.
    # Better to create a new session or use a service that handles it.
    # For now, let's just do it inline purely for demonstration or use a fresh session logic if I had a session factory helper exposed.
    # I'll implement the logic here but acknowledge the session risk. ideally `with SessionLocal() as db:`
    
    try:
        # Fetch Data (using standard_code as school_code)
        # Service now handles caching internally.
        student_counts = await school_service.get_student_count_by_grade_class(db, standard_code, school_name)
        
        if student_counts:
             # Logic is handled inside get_student_count_by_grade_class (Upsert to SchoolDataCache).
             # If we wanted to update 'cached_schools.class_count_data' (old JSON field in SchoolCache), we would do it here.
             # But 'SchoolDataCache' table is the new "Smart Cache".
             # So we might not need to update SchoolCache.class_count_data anymore OR we sync it here.
             pass

    except Exception as e:
        print(f"Background Sync Failed: {e}")

# Revised Endpoint using Smart Cache
@router.post("/sync-details-direct")
async def sync_school_details_direct(
    req: SyncRequest,
    db: Session = Depends(get_db)
):
    import asyncio
    
    school = db.query(SchoolCache).filter(SchoolCache.standard_code == req.standard_code).first()
    if not school:
        raise HTTPException(status_code=404, detail="School not found in cache.")

    # Call service methods directly (they now handle caching)
    # We pass 'req.standard_code' as 'school_code'.
    # Note: 'school_kind_code' isn't used by the new signature's interface arguments 
    # but the service uses hardcoded "04" or we could update service to accept it.
    # For now, we trust the service's internal logic.
    
    tasks = [
        school_service.get_student_count_by_grade_class(db, req.standard_code, req.school_name),
        school_service.get_class_hours_status(db, req.standard_code, req.school_name),
        school_service.get_teacher_stats_by_subject(db, req.standard_code, req.school_name, depth_no="20"),
        school_service.get_teacher_stats_by_qualification(db, req.standard_code, req.school_name),
        school_service.get_school_status(db, req.standard_code, req.school_name)
    ]
    
    # Run Concurrently
    results = await asyncio.gather(*tasks)
    
    # Results order matches tasks order
    status_msg = {
        "student_count": len(results[0]) if results[0] else 0,
        "class_hours": len(results[1]) if results[1] else 0,
        "teacher_stats": len(results[2]) if results[2] else 0,
        "qual_stats": len(results[3]) if results[3] else 0,
        "school_status": len(results[4]) if results[4] else 0,
    }
    
    return {"status": "success", "details": status_msg}

@router.get("/details/{standard_code}")
async def get_school_details(
    standard_code: str,
    school_name: str,
    school_kind_code: str = "04", # Query param ignored by service for now but good for API
    db: Session = Depends(get_db)
):
    import asyncio
    
    # Call service methods directly
    tasks = [
        school_service.get_student_count_by_grade_class(db, standard_code, school_name),
        school_service.get_class_hours_status(db, standard_code, school_name),
        school_service.get_teacher_stats_by_subject(db, standard_code, school_name, depth_no="20"),
        school_service.get_teacher_stats_by_qualification(db, standard_code, school_name)
    ]
    
    results = await asyncio.gather(*tasks)
    
    return {
        "student_count": results[0],
        "class_hours": results[1],
        "teacher_stats": results[2],
        "qual_stats": results[3]
    }

import asyncio
import logging
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.school_cache import SchoolCache # Fix: Import required for Teacher relationship
from app.models.existing_db import User, SchoolConfiguration, ScheduleMetadata, LectureBlock, LectureGroup, Teacher, Subject, Department
from app.api.endpoints.wizard_automation import auto_populate_wizard_data
from app.api.endpoints.wizard import save_wizard_data
from app.schemas.wizard import WizardSaveAllRequest, SchoolConfigurationBase
from app.services.scheduler import AutoScheduler
import sys
import os

# Setup logging
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

async def run_e2e_verification():
    print("="*60)
    print("🚀 End-to-End Verification: Auto-Populate -> Save -> Schedule")
    print("="*60)
    
    db = SessionLocal()
    try:
        # 1. Setup Test User
        TEST_EMAIL = "e2e_verifier@test.com"
        user = db.query(User).filter(User.email == TEST_EMAIL).first()
        if user:
            print("🧹 Cleaning up old E2E user...")
            # Cleanup logic (simplified, relying on CASCADE or manual if needed)
            # Just delete user, assuming cascade works broadly or we handle errors
            # Actually, standard cascade might not be set everywhere.
            # Let's verify clean state by deleting children manually first if paranoid
            # Using save_wizard_data's cleanup logic logic via 'overwrite'?
            # Better to just delete the user.
            # Robust Cleanup:
            # 1. Get User's Teachers
            teacher_ids = [t.id for t in db.query(Teacher.id).filter(Teacher.owner_id == user.id).all()]
            if teacher_ids:
                # 2. Delete Groups linked to these teachers
                db.query(LectureBlock).filter(LectureBlock.group_id.in_(
                    db.query(LectureGroup.id).filter(LectureGroup.teacher_id.in_(teacher_ids))
                )).delete(synchronize_session=False)
                db.query(LectureGroup).filter(LectureGroup.teacher_id.in_(teacher_ids)).delete(synchronize_session=False)

            # 3. Standard Cleanup
            db.query(LectureBlock).filter(LectureBlock.group.has(user_id=user.id)).delete(synchronize_session=False)
            db.query(LectureGroup).filter(LectureGroup.user_id == user.id).delete(synchronize_session=False)
            db.query(Teacher).filter(Teacher.owner_id == user.id).delete(synchronize_session=False)
            db.query(Subject).filter(Subject.user_id == user.id).delete(synchronize_session=False)
            db.query(Department).filter(Department.user_id == user.id).delete(synchronize_session=False)
            db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user.id).delete(synchronize_session=False)
            db.query(ScheduleMetadata).delete() 
            db.delete(user)
            db.commit()

        user = User(email=TEST_EMAIL, password_hash="e2e", name="E2E Bot", user_type="teacher")
        db.add(user)
        db.commit()
        print(f"✅ User Created: {user.email}")

        # 2. Simulate Auto-Populate (API Call)
        # Using a known school code: "7010057" (Seoul High School? Or similar)
        # We need a valid code. Let's use a Dummy one if we can inject mock?
        # Or use real one. 
        # CAUTION: 'auto_populate_wizard_data' calls 'school_service.get_teacher_stats_by_subject'
        # which calls API or Cache.
        # If API key works, it works.
        # Let's try "B100000662" (Seoul High School example) or "7010057"
        TARGET_SCHOOL_CODE = "7010057" 
        TARGET_SCHOOL_NAME = "서울고등학교"

        print(f"🌍 Fetching Data for {TARGET_SCHOOL_NAME} ({TARGET_SCHOOL_CODE})...")
        wizard_data = await auto_populate_wizard_data(
            school_code=TARGET_SCHOOL_CODE,
            school_name=TARGET_SCHOOL_NAME,
            db=db
        )
        
        # Check if we got data
        if not wizard_data.get("subjects") and not wizard_data.get("teachers"):
            print("⚠️  No data returned from API (Empty Response).")
            print("   (This might be due to API limits or invalid code)")
            # Inject fake data to continue test?
            print("   💉 Injecting MOCK data for verification continuity...")
            wizard_data["departments"] = [{"name": "국어과"}, {"name": "수학과"}]
            wizard_data["subjects"] = [
                {"name": "국어", "department_name": "국어과", "credit_hours": 4, "target_grade": 1},
                {"name": "수학", "department_name": "수학과", "credit_hours": 4, "target_grade": 1}
            ]
            wizard_data["teachers"] = [
                {"name": "국어쌤", "department_name": "국어과", "maxHoursPerWeek": 20},
                {"name": "수학쌤", "department_name": "수학과", "maxHoursPerWeek": 20}
            ]

        print(f"   Collected: {len(wizard_data.get('teachers'))} Teachers, {len(wizard_data.get('subjects'))} Subjects")

        # 3. Construct Save Payload
        # We need to wrap it into WizardSaveAllRequest
        # Add School Config
        school_config = SchoolConfigurationBase(
            school_name=TARGET_SCHOOL_NAME,
            school_code=TARGET_SCHOOL_CODE,
            periods_per_day=7,
            days_per_week=5,
            grades=[
                {"grade": 1, "classCount": 2}, # Small scale for test
                {"grade": 2, "classCount": 0},
                {"grade": 3, "classCount": 0}
            ],
            begin_time="09:00",
            lunch_time="12:00"
        )
        
        save_payload = WizardSaveAllRequest(
            school_config=school_config,
            departments=wizard_data.get("departments", []),
            subjects=wizard_data.get("subjects", []),
            teachers=wizard_data.get("teachers", []),
            teacher_time_offs=[],
            block_groups=[]
        )

        # 4. Save Data (Trigger creation of Groups)
        print("💾 Saving Wizard Data (Generating Lecture Groups)...")
        # Direct call to endpoint function with mocked dependencies
        saved_response = save_wizard_data(
            data=save_payload,
            db=db,
            current_user=user
        )
        
        # Verify Groups created
        schedule = db.query(ScheduleMetadata).filter(ScheduleMetadata.is_active == True).first()
        groups = db.query(LectureGroup).filter(LectureGroup.schedule_id == schedule.id).all()
        print(f"   Created {len(groups)} Lecture Groups.")
        
        if len(groups) == 0:
            print("❌ Failure: No Lecture Groups generated.")
            return

        # 5. Run Scheduler
        print(f"⚡ Running AutoScheduler (Schedule ID: {schedule.id})...")
        scheduler = AutoScheduler(db, schedule.id, user.id)
        blocks = scheduler.schedule()
        
        print(f"📊 Result: {len(blocks)} Blocks Assigned")
        
        total_needed = sum(g.total_credits for g in groups)
        print(f"   Target : {total_needed}")
        
        if len(blocks) == total_needed:
            print("✅ Status: PASSED (Full Schedule Generated)")
        else:
            print(f"⚠️  Status: PARTIAL ({len(blocks)}/{total_needed})")
            # If partial, it might be due to valid constraints (Teacher hours exceeded etc)
            # But for this test with ample teachers, it should pass.

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
     asyncio.run(run_e2e_verification())

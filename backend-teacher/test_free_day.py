from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.school_cache import SchoolCache
from app.models.existing_db import User, SchoolConfiguration, ScheduleMetadata, LectureBlock, LectureGroup, Teacher, Subject, Department, TeacherTimeOff
from app.services.scheduler import AutoScheduler

def test_free_day_constraint():
    db = SessionLocal()
    try:
        print("="*60)
        print("🧪 Testing 'Teacher Free Day' Constraint")
        print("="*60)

        # 1. Setup Data
        TEST_EMAIL = "freeday_test@test.com"
        user = db.query(User).filter(User.email == TEST_EMAIL).first()
        if user:
            # Cleanup
            db.query(LectureBlock).filter(LectureBlock.group.has(user_id=user.id)).delete(synchronize_session=False)
            db.query(LectureGroup).filter(LectureGroup.user_id == user.id).delete()
            db.query(TeacherTimeOff).filter(TeacherTimeOff.user_id == user.id).delete()
            db.query(Teacher).filter(Teacher.owner_id == user.id).delete()
            db.query(Subject).filter(Subject.user_id == user.id).delete()
            db.query(Department).filter(Department.user_id == user.id).delete()
            db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user.id).delete()
            db.delete(user)
            db.commit()

        user = User(email=TEST_EMAIL, password_hash="test", name="FreeDay Tester", user_type="teacher")
        db.add(user)
        db.commit()

        # Config
        config = SchoolConfiguration(
            user_id=user.id,
            school_name="FreeDay High",
            school_code="FD001",
            periods_per_day=7,
            days_per_week=5
        )
        db.add(config)
        
        # Teacher: Constraint Teacher
        teacher = Teacher(
            owner_id=user.id,
            name="Mr. WednesdayOff",
            teacher_number="FD_T01",
            max_hours_per_week=20,
            department_id=None
        )
        db.add(teacher)
        db.flush()

        # Subject
        subj = Subject(
            user_id=user.id,
            name="Math",
            required_hours=4,
            category="general",
            target_grade=1
        )
        db.add(subj)
        db.flush()

        # Constraint: Full Day Off on WED (Periods 1-7)
        print("   🔒 Setting WEDNESDAY as Free Day for Mr. WednesdayOff...")
        for p in range(1, 8):
            tto = TeacherTimeOff(
                user_id=user.id,
                teacher_id=teacher.id,
                day="WED",
                period=p,
                reason="Free Day"
            )
            db.add(tto)

        # 2. Create Schedule & Groups
        schedule = ScheduleMetadata(version_name="FreeDay Test", is_active=True)
        db.add(schedule)
        db.flush()

        # Create enough groups to force assignment
        # 4 Math classes (4 hours each) = 16 hours total. 
        # Teacher max is 20. Fits easily.
        # But verify WED is avoided.
        groups = []
        for c in range(1, 5):
            g = LectureGroup(
                schedule_id=schedule.id,
                subject_id=subj.id,
                teacher_id=teacher.id,
                grade=1,
                class_num=c,
                total_credits=4,
                slicing_option="1+1..."
            )
            db.add(g)
            groups.append(g)
        
        db.commit()

        # 3. Run Scheduler
        print("   ⚡ Running Scheduler...")
        scheduler = AutoScheduler(db, schedule.id, user.id)
        scheduler.schedule()

        # 4. Verify
        # Count blocks on WED for this teacher
        wed_blocks = db.query(LectureBlock).join(LectureGroup).filter(
            LectureGroup.teacher_id == teacher.id,
            LectureBlock.day == "WED"
        ).count()

        total_blocks = db.query(LectureBlock).join(LectureGroup).filter(
            LectureGroup.teacher_id == teacher.id
        ).count()

        print(f"   📊 Results: Total Assigned={total_blocks}, WED Assigned={wed_blocks}")

        if wed_blocks == 0 and total_blocks == 16:
            print("   ✅ Verified: No classes assigned on WED")
            print("✅ Passed")
        else:
            print("❌ Failed")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    test_free_day_constraint()

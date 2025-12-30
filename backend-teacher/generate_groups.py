
import sys
import os
import json

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.models.existing_db import User, Subject, SchoolConfiguration, LectureGroup, ScheduleMetadata, Teacher
from sqlalchemy import text

def generate_groups():
    db = SessionLocal()
    try:
        print("Starting Lecture Group Generation (Intent Creation)...")
        
        # 1. Find Target User
        user_res = db.execute(text("SELECT id FROM users ORDER BY id DESC LIMIT 1"))
        target_uid = user_res.first().id
        print(f"Target User ID: {target_uid}")
        
        # 2. Get School Config (for Class Counts)
        config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == target_uid).first()
        if not config:
            print("Error: No School Configuration found.")
            return

        # Parse class counts
        # config.class_counts is JSON string: [{"grade": 1, "classCount": 4}, ...]
        class_counts = {}
        if config.class_counts:
            try:
                grades_data = json.loads(config.class_counts)
                for g in grades_data:
                    class_counts[g['grade']] = g['classCount']
            except:
                print("Error parsing class_counts JSON")
        
        if not class_counts:
            # Fallback
            class_counts = {1: 3, 2: 3, 3: 3} # Default 3 classes per grade
        
        print(f"Class Counts: {class_counts}")

        # 3. Get Active Schedule (or create one)
        schedule = db.query(ScheduleMetadata).filter(ScheduleMetadata.is_active == True).first()
        if not schedule:
            print("Creating new active schedule...")
            schedule = ScheduleMetadata(version_name="Auto-Generated", is_active=True)
            db.add(schedule)
            db.commit()
            db.refresh(schedule)
        
        schedule_id = schedule.id
        print(f"Using Schedule ID: {schedule_id}")

        # 4. Get All Subjects
        subjects = db.query(Subject).filter(Subject.user_id == target_uid).all()
        print(f"Found {len(subjects)} subjects.")
        
        # Default Teacher (Pick first one or owner)
        default_teacher = db.query(Teacher).filter(Teacher.owner_id == target_uid).first()
        if not default_teacher:
            # Fallback to any teacher
            default_teacher = db.query(Teacher).first()
            
        default_teacher_id = default_teacher.id if default_teacher else 1

        created_count = 0
        
        # Clear existing groups for this schedule?
        # db.query(LectureGroup).filter(LectureGroup.schedule_id == schedule_id).delete()
        
        for subj in subjects:
            # If subject has target_grade, generate for that grade.
            # If target_grade is null (legacy data), AUTO-ASSIGN to Grade 1 (Cleanup).
            if not subj.target_grade:
                print(f"Subject '{subj.name}' has no target_grade. Defaulting to Grade 1.")
                grade = 1
            else:
                grade = subj.target_grade
            
            count = class_counts.get(grade, 0)
            
            # Resolve Teacher: If subject has dept, pick teacher from dept?
            # For now, use default_teacher to ensure it works.
            # (Refinement: Distribute among department teachers)
            
            for c_num in range(1, count + 1):
                # Check if exists
                exists = db.query(LectureGroup).filter(
                    LectureGroup.schedule_id == schedule_id,
                    LectureGroup.subject_id == subj.id,
                    LectureGroup.grade == grade,
                    LectureGroup.class_num == c_num
                ).first()
                
                if not exists:
                    new_group = LectureGroup(
                        schedule_id=schedule_id,
                        subject_id=subj.id,
                        teacher_id=default_teacher_id, # Temporary assignment
                        grade=grade,
                        class_num=c_num,
                        total_credits=subj.required_hours,
                        slicing_option="1+1+..." # logic needed
                    )
                    db.add(new_group)
                    created_count += 1
        
        db.commit()
        print(f"Successfully created {created_count} Lecture Groups.")
        
    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    generate_groups()

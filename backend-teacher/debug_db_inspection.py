
import sys
import os
import json

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.models.existing_db import User, Subject, SchoolConfiguration, LectureGroup, Teacher
def inspect_data():
    output_path = "debug_output.txt"
    db = SessionLocal()
    with open(output_path, "w", encoding="utf-8") as f:
        try:
            f.write("=== Database Inspection ===\n")
            
            # 1. User
            user = db.query(User).order_by(User.id.desc()).first()
            f.write(f"Target User: ID {user.id}, Email: {user.email}\n")
            
            # 2. School Configuration
            config = db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == user.id).first()
            if config:
                f.write(f"School Config Found: {config.school_name}\n")
                f.write(f"  - Class Counts (Raw): {config.class_counts}\n")
                # Try parse
                try:
                    parsed = json.loads(config.class_counts)
                    f.write(f"  - Parsed Grades: {parsed}\n")
                except:
                    f.write("  - JSON Parse Failed\n")
            else:
                f.write("No School Configuration Found!\n")

            # 3. Subjects
            subjects = db.query(Subject).filter(Subject.user_id == user.id).all()
            f.write(f"\nSubjects ({len(subjects)} total):\n")
            null_grade_count = 0
            for s in subjects[:10]: # Print first 10
                f.write(f"  - [{s.id}] {s.name}: Target Grade={s.target_grade}, Credits={s.required_hours}\n")
                if s.target_grade is None:
                    null_grade_count += 1
            
            if len(subjects) > 10:
                f.write(f"  ... and {len(subjects)-10} more.\n")
            
            f.write(f"  => Summary: {null_grade_count} subjects have NULL target_grade.\n")

            # 4. Lecture Groups (Intents)
            groups = db.query(LectureGroup).limit(5).all()
            total_groups = db.query(LectureGroup).count()
            f.write(f"\nLecture Groups (Total {total_groups}):\n")
            for g in groups:
                f.write(f"  - Group {g.id}: Grade {g.grade}-{g.class_num}, Subject {g.subject_id}\n")

        except Exception as e:
            f.write(f"Error: {e}\n")
        finally:
            db.close()
    
    print(f"Inspection written to {output_path}")

if __name__ == "__main__":
    inspect_data()

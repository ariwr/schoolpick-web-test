
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from app.models.existing_db import LectureBlock, LectureGroup, ScheduleMetadata

def cleanup_schedule(schedule_id=5):
    db = SessionLocal()
    try:
        print(f"=== Cleaning Schedule {schedule_id} ===")
        
        # 1. Delete Blocks
        deleted_blocks = db.query(LectureBlock).filter(LectureBlock.group_id.in_(
            db.query(LectureGroup.id).filter(LectureGroup.schedule_id == schedule_id)
        )).delete(synchronize_session=False)
        print(f"Deleted {deleted_blocks} Zombie Blocks.")
        
        # 2. Delete Groups
        deleted_groups = db.query(LectureGroup).filter(LectureGroup.schedule_id == schedule_id).delete(synchronize_session=False)
        print(f"Deleted {deleted_groups} Zombie Groups.")
        
        db.commit()
        print("Cleanup Complete. Schedule is now empty.")
        
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    cleanup_schedule()

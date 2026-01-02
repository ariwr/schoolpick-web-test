from app.database import SessionLocal
from app.models.school_cache import SchoolCache
from app.models.existing_db import LectureBlock, LectureGroup, Teacher, Subject

def inspect():
    db = SessionLocal()
    print("="*40)
    print("📅 Generated Schedule Inspection")
    print("="*40)

    blocks = db.query(LectureBlock).join(LectureBlock.group).all()
    print(f"Total Blocks Assigned: {len(blocks)}")

    print("-" * 60)
    print(f"{'Day':<5} | {'Period':<7} | {'Subject':<10} | {'Teacher':<10}")
    print("-" * 60)

    # Sort by Day, Period
    day_order = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4}
    blocks.sort(key=lambda b: (day_order.get(b.day, 9), b.period))

    for block in blocks[:20]: # Show first 20
        t_name = block.group.teacher.name if block.group.teacher else "Unassigned"
        s_name = block.group.subject.name if block.group.subject else "Unknown"
        print(f"{block.day:<5} | {block.period:<7} | {s_name:<10} | {t_name:<10}")

    if len(blocks) > 20:
        print(f"... and {len(blocks) - 20} more.")
    
    db.close()

if __name__ == "__main__":
    inspect()

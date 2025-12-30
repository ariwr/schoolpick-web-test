
from app.database import engine
from sqlalchemy import text
import pandas as pd

try:
    with engine.connect() as conn:
        print("--- Subjects ---")
        result = conn.execute(text("SELECT id, name, department_id, required_hours FROM subjects"))
        rows = result.fetchall()
        if not rows:
            print("No subjects found.")
        else:
            for r in rows:
                 print(r)

        print("\n--- Lecture Groups (Unassigned Cards Source?) ---")
        result = conn.execute(text("SELECT id, subject_id, teacher_id, grade, class_num FROM lecture_groups LIMIT 10"))
        rows = result.fetchall()
        if not rows:
            print("No lecture groups found.")
        else:
            for r in rows:
                print(r)
except Exception as e:
    print(f"Error: {e}")


import sys
import os

# Add parent directory to path so we can import app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal
from sqlalchemy import text

def cleanup():
    db = SessionLocal()
    try:
        print("Cleaning up 'Unknown Subject' entries...")
        result = db.execute(text("DELETE FROM subjects WHERE name = 'Unknown Subject'"))
        deleted = result.rowcount
        print(f"Deleted {deleted} spam subjects.")

        print("Fixing orphaned subjects (NULL user_id)...")
        # Find a user to assign to
        user_res = db.execute(text("SELECT id FROM users ORDER BY id ASC LIMIT 1"))
        user = user_res.first()
        if user:
            uid = user.id
            print(f"Assigning orphans to User ID: {uid}")
            fix_res = db.execute(text("UPDATE subjects SET user_id = :uid WHERE user_id IS NULL"), {"uid": uid})
            print(f"Fixed {fix_res.rowcount} orphaned subjects.")
        else:
            print("No users found to assign orphans to! (This should not happen if logged in)")
        
        db.commit()
        print("Cleanup Complete.")
    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    cleanup()
